"""Pipeline runners used by the UI.

* `run_agent`    — Claude (smolagents) orchestrates the tools and explains results.
* `run_scripted` — offline fallback without an API key: same tools, same gates,
                   same audit log, with templated narration.

Both append chat messages to `history` and yield it after every change, and both stop
at a human-approval gate until `session.approve(...)` is called.
"""

from __future__ import annotations

import time
from typing import Any, Iterator

from agent.prompts import DEMO_TASK, RESUME_TASK
from agent.state import APPROVAL_REQUIRED, GATED_TOOLS, TOOL_TO_STAGE, PayrollSession
from agent.tools import PIPELINE

Message = dict[str, Any]

NARRATION = {
    "load_hr_data": "Loading the HR and time-tracking file for the period.",
    "validate_inputs": "Checking IBANs, working hours, missing fields and month-over-month changes.",
    "compute_payroll": "Computing gross → net with the configured rates (deterministic code, no LLM maths).",
    "detect_anomalies": "Running anomaly rules on the computed payroll.",
    "generate_payslips": "Generating one PDF payslip per employee.",
    "create_sepa_file": "Preparing the SEPA salary transfer file — this needs your approval.",
    "post_journal_entries": "Posting the payroll journal entries — this needs your approval.",
    "reconcile_bank": "Matching transfers against the bank statement.",
    "generate_report": "Writing the monthly summary report.",
}


def _done(session: PayrollSession, name: str) -> bool:
    if name == "generate_report":
        return session.report_md is not None
    return session.stages[TOOL_TO_STAGE[name]] == "done"


def _explain_anomalies(session: PayrollSession) -> str:
    if not session.anomalies:
        return "No anomaly found: the payroll looks consistent with last month."
    lines = ["Here is what I found and why it matters:"]
    for a in session.anomalies:
        hold = " I put this payment **on hold**." if a["payment_hold"] else ""
        lines.append(f"- **{a['employee_id']} · {a['name']}** — {a['detail']}. {a['explanation']}{hold}")
    return "\n".join(lines)


def _final_summary(session: PayrollSession) -> str:
    p, rec = session.payroll, session.reconciliation or {}
    gaps = len(rec.get("mismatched", [])) + len(rec.get("missing", [])) + len(rec.get("unexpected", []))
    return (
        f"✅ **Payroll cycle {session.period} complete.**\n\n"
        f"- Gross payroll **{p['gross'].sum():,.2f} €**, net pay **{p['net_pay'].sum():,.2f} €**, "
        f"employer cost **{p['employer_cost'].sum():,.2f} €**\n"
        f"- {len(session.anomalies)} anomalies, {len(session.on_hold)} payment(s) on hold\n"
        f"- SEPA draft: {len(session.sepa['payments'])} transfers · journal balanced\n"
        f"- Bank reconciliation: {len(rec.get('matched', []))} matched, {gaps} discrepancy(ies)\n\n"
        "Download everything from the **Outputs** tab. _Simplified model with synthetic data — not legal advice._"
    )


def run_scripted(session: PayrollSession, history: list[Message], files: dict[str, str] | None = None
                 ) -> Iterator[list[Message]]:
    files = files or {}
    for name, fn in PIPELINE:
        if _done(session, name):
            continue
        history.append({"role": "assistant", "content": NARRATION[name],
                        "metadata": {"title": "🧠 Reasoning", "status": "done"}})
        msg = {"role": "assistant", "content": "_running…_", "metadata": {"title": f"🛠️ {name}", "status": "pending"}}
        history.append(msg)
        yield history
        kwargs = {}
        if name == "load_hr_data":
            kwargs["file"] = files.get("file", "")
        if name == "reconcile_bank":
            kwargs["statement_csv"] = files.get("statement", "")
        start = time.perf_counter()
        result = session.invoke(name, fn, actor="scripted", **kwargs)
        msg["content"] = result if name != "generate_report" else "Report written (see Outputs tab)."
        msg["metadata"].update(status="done", duration=round(time.perf_counter() - start, 2))
        time.sleep(0.15)  # let the timeline animate in the UI
        if result.startswith(APPROVAL_REQUIRED):
            gate = GATED_TOOLS[name]
            msg["metadata"]["title"] = f"⏸️ {name} — approval required"
            history.append({"role": "assistant", "content": (
                f"⏸️ **Human approval needed ({gate}).** Everything before this step is ready. "
                f"Review the Dashboard and Outputs, then click **Approve {gate}** to continue.")})
            yield history
            return
        if result.startswith("ERROR"):
            history.append({"role": "assistant", "content": f"❌ Stopped: {result}"})
            yield history
            return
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
