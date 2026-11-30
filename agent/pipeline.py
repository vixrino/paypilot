"""Pipeline runners used by the UI.

* `run_agent`    — Claude (smolagents) orchestrates the tools and explains results.
* `run_scripted` — offline fallback without an API key: same tools, same gates,
                   same audit log, with templated narration.

Both append chat messages to `history` and yield it after every change, and both stop
at a human-approval gate until `session.approve(...)` is called.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any

from agent.prompts import DEMO_TASK, RESUME_TASK
from agent.state import APPROVAL_REQUIRED, GATED_TOOLS, TOOL_TO_STAGE, PayrollSession
from agent.tools import PIPELINE

Message = dict[str, Any]

NARRATION = {
    "load_hr_data": "Reading the HR export for the month.",
    "validate_inputs": "Checking bank details, hours and anything that moved since last month.",
    "compute_payroll": "Running gross to net with the rate file.",
    "detect_anomalies": "Looking for duplicates, minimum-wage issues and odd jumps.",
    "generate_payslips": "Writing the payslips.",
    "create_sepa_file": "Next is the transfer file. That one needs your sign-off.",
    "post_journal_entries": "Next are the journal entries. Those need your sign-off too.",
    "reconcile_bank": "Matching the transfers against the bank statement.",
    "generate_report": "Writing up the month.",
}


def _done(session: PayrollSession, name: str) -> bool:
    if name == "generate_report":
        return session.report_md is not None
    return session.stages[TOOL_TO_STAGE[name]] == "done"


def _explain_anomalies(session: PayrollSession) -> str:
    if not session.anomalies:
        return "No anomaly found: the payroll looks consistent with last month."
    n = len(session.anomalies)
    lines = [f"{_plural(n, 'rule')} fired. These come from code, not from the model. Check them before paying:"]
    for a in session.anomalies:
        hold = " I put this payment **on hold**." if a["payment_hold"] else ""
        lines.append(f"- **{a['employee_id']} · {a['name']}** — {a['detail']}. {a['explanation']}{hold}")
    return "\n".join(lines)


def _plural(n: int, word: str, plural: str | None = None) -> str:
    return f"{n} {word if n == 1 else (plural or word + 's')}"


def _final_summary(session: PayrollSession) -> str:
    p, rec = session.payroll, session.reconciliation or {}
    gaps = len(rec.get("mismatched", [])) + len(rec.get("missing", [])) + len(rec.get("unexpected", []))
    held = f", {_plural(len(session.on_hold), 'payment')} held" if session.on_hold else ""
    return (
        f"**{session.period} is closed.**\n\n"
        f"- Gross payroll **€{p['gross'].sum():,.2f}**, net pay **€{p['net_pay'].sum():,.2f}**, "
        f"employer cost **€{p['employer_cost'].sum():,.2f}**\n"
        f"- {_plural(len(session.anomalies), 'flag')}{held}\n"
        f"- SEPA draft with {_plural(len(session.sepa['payments']), 'transfer')}, journal balanced\n"
        f"- Bank: {len(rec.get('matched', []))} matched, {_plural(gaps, 'gap')} to look at\n"
        + "".join(f"  - {m['name']}: sent €{m['expected']:,.2f}, the bank shows €{m['bank']:,.2f} "
                  f"({m['difference']:+,.2f})\n" for m in rec.get("mismatched", []))
        + "".join(f"  - {m['name']}: €{m['expected']:,.2f} not on the statement\n" for m in rec.get("missing", []))
        + "\nFiles are in the **Outputs** tab."
    )


def _explain_issues(session: PayrollSession) -> str | None:
    if not session.issues:
        return None
    lines = ["Before computing anything, a few input warnings:"]
    lines += [f"- **{i['employee_id']} · {i['name']}**: {i['detail']}" for i in session.issues]
    return "\n".join(lines)


def run_scripted(session: PayrollSession, history: list[Message], files: dict[str, str] | None = None
                 ) -> Iterator[list[Message]]:
    files = files or {}
    for name, fn in PIPELINE:
        if _done(session, name):
            continue
        msg = {"role": "assistant", "content": f"_{NARRATION[name]}_",
               "metadata": {"title": f"Tool · {name}", "status": "pending"}}
        history.append(msg)
        yield history
        kwargs = {}
        if name == "load_hr_data":
            kwargs["file"] = files.get("file", "")
        if name == "reconcile_bank":
            kwargs["statement_csv"] = files.get("statement", "")
        start = time.perf_counter()
        result = session.invoke(name, fn, actor="scripted", **kwargs)
        msg["content"] = f"_{NARRATION[name]}_\n\n" + (result if name != "generate_report"
                                                         else "Report written (see Outputs tab).")
        msg["metadata"].update(status="done", duration=round(time.perf_counter() - start, 2))
        time.sleep(0.15)  # let the timeline animate in the UI
        if result.startswith(APPROVAL_REQUIRED):
            gate = GATED_TOOLS[name]
            msg["metadata"]["title"] = f"Tool · {name} · waiting for sign-off"
            history.append({"role": "assistant", "content": (
                f"Everything before the **{gate}** step is done. Every amount was computed by code; I only ran "
                f"the steps and reported what the rules caught. Check the Dashboard, then press **Approve {gate}**.")})
            yield history
            return
        if result.startswith("ERROR"):
            history.append({"role": "assistant", "content": f"I stopped here. {result}"})
            yield history
            return
        if name == "validate_inputs" and (note := _explain_issues(session)):
            history.append({"role": "assistant", "content": note})
        if name == "detect_anomalies":
            history.append({"role": "assistant", "content": _explain_anomalies(session)})
        yield history
    history.append({"role": "assistant", "content": _final_summary(session)})
    yield history


def run_agent(session: PayrollSession, history: list[Message], task: str | None = None,
              files: dict[str, str] | None = None, model=None) -> Iterator[list[Message]]:
    """Run (or resume) the Claude agent. The agent is cached on the session to keep its memory."""
    from agent.agent import build_agent, stream_agent

    agent = getattr(session, "_agent", None)
    reset = agent is None
    if agent is None:
        agent = build_agent(session, model=model)
        session._agent = agent
    agent.paypilot_sources.update(files or {})
    if task is None:
        gate = next((g for g in ("payment", "accounting") if session.approvals[g]
                     and session.stages[TOOL_TO_STAGE[_tool_for(g)]] in ("pending", "blocked")), None)
        task = RESUME_TASK.format(gate=gate) if gate else DEMO_TASK.format(period=session.period)
    yield from stream_agent(agent, task, history, reset=reset)


def _tool_for(gate: str) -> str:
    return next(t for t, g in GATED_TOOLS.items() if g == gate)
