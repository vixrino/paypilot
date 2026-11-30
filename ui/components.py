"""HTML fragments: nav, hero, app window title bar, pipeline steps, KPIs, approvals, page sections."""

from __future__ import annotations

import html
from pathlib import Path

from agent.state import STAGES, PayrollSession

LOGO = (Path(__file__).resolve().parent.parent / "assets" / "logo.svg").read_text(encoding="utf-8")
STATUS_TEXT = {"pending": "queued", "running": "running", "done": "done", "blocked": "sign-off", "error": "failed"}


def nav(live: bool) -> str:
    status = ('<span class="status live"><i></i>Claude connected</span>' if live else
              '<span class="status"><i></i><b class="long">Offline · scripted run, same tools, no Claude</b><b class="short">Offline</b></span>')
    return f"""
<nav id="pp-nav">
  <div class="mark">{LOGO}<span>paypilot</span></div>
  <div class="links"><a href="#pp-window">Product</a><a href="#how">How it works</a><a href="#guardrails">Guardrails</a></div>
  {status}
</nav>"""


def hero() -> str:
    return """
<section id="pp-hero">
  <div class="eyebrow pp-rise" style="animation-delay:.05s">Payroll · Payments · Accounting</div>
  <h1 class="pp-rise" style="animation-delay:.12s">Catches payroll mistakes <br>before the money goes out.</h1>
  <p class="pp-rise" style="animation-delay:.2s">paypilot reads your HR export, computes pay in plain Python and flags what looks wrong:
  a duplicate employee, pay under minimum wage, a 46% jump. Then it waits for you twice, before the bank
  transfer file and before the journal entries.</p>
</section>"""


def meta() -> str:
    return ('<div id="pp-meta">Demo company: Atelier Nova SAS · 25 employees · November 2026 · '
            'synthetic data</div>')


def titlebar(session: PayrollSession | None = None) -> str:
    period = session.period if session else "2026-11"
    return (
        '<div class="pp-titlebar"><span class="dot" style="background:#ff5f57"></span>'
        '<span class="dot" style="background:#febc2e"></span><span class="dot" style="background:#28c840"></span>'
        f'<div class="title">paypilot · Atelier Nova SAS · {period}</div></div>'
    )


def timeline(session: PayrollSession) -> str:
    items = []
    for n, (stage, _tool) in enumerate(STAGES, start=1):
        status = session.stages[stage]
        items.append(f'<div class="step {status}"><div class="n">{n:02d}</div><div class="name">{stage}</div>'
                     f'<div class="st">{STATUS_TEXT[status]}</div><div class="bar"></div></div>')
    return f'<div class="pp-steps" role="list" aria-label="Payroll pipeline">{"".join(items)}</div>'


def _eur(x: float) -> str:
    return f"€{x:,.0f}"


def kpis(session: PayrollSession) -> str:
    p = session.payroll
    if p is None:
        cards = [("Gross payroll", "—", "Run the demo to fill this in"), ("Employer cost", "—", ""),
                 ("Employees", "—", ""), ("Flags", "—", "")]
    else:
        cards = [
            ("Gross payroll", _eur(p["gross"].sum()), f"{_eur(p['net_pay'].sum())} net to employees"),
            ("Employer cost", _eur(p["employer_cost"].sum()),
             f"{p['employer_contrib'].sum() / p['gross'].sum():.0%} on top of gross"),
            ("Employees", str(len(p)), f"{len(session.on_hold)} payment held"),
            ("Flags", str(len(session.anomalies)), f"{len(session.issues)} input warnings"),
        ]
    out = [f'<div class="pp-kpi"><div class="pp-label">{label}</div><div class="v">{value}</div>'
           f'<div class="s">{html.escape(sub)}</div></div>' for label, value, sub in cards]
    return f'<div class="pp-kpis">{"".join(out)}</div>'


def gate_status(session: PayrollSession) -> str:
    rows = []
    for gate, stage, what in (("payment", "Payment", "SEPA transfer file"),
                              ("accounting", "Accounting", "Journal entries")):
        if session.approvals[gate]:
            when = next((e.timestamp[11:16] for e in reversed(session.audit.entries)
                         if e.action == f"approve_{gate}"), "")
            state, cls = f"signed off {when} UTC".replace("  ", " "), "ok"
        elif session.stages[stage] == "blocked":
            state, cls = "waiting for you", "waiting"
            what = f"{what}<div class=\"pp-ask\">{_approving(session, gate)}</div>"
        else:
            state, cls = "not reached", ""
        rows.append(f'<div class="pp-gate"><div><div>{gate.title()}</div><div class="what">{what}</div></div>'
                    f'<div class="state {cls}">{state}</div></div>')
    catch = ""
    if session.anomalies and not session.approvals["payment"]:
        held = ", ".join(sorted(session.on_hold))
        catch = (f'<div class="pp-catch"><b>{len(session.anomalies)} problem{"s" if len(session.anomalies) > 1 else ""} '
                 'caught before paying.</b> '
                 + (f"{held} is on hold. " if held else "") + "Details in Dashboard → Flags.</div>")
    return '<div class="pp-label">Sign-off</div>' + catch + "".join(rows)


def _approving(session: PayrollSession, gate: str) -> str:
    """One line saying exactly what the approve button will release."""
    pay = session.payable
    held = len(session.on_hold)
    if gate == "payment":
        return (f"{len(pay)} transfers · <b>€{pay['net_pay'].sum():,.2f}</b> · "
                f"<span class=\"nw\">paid {session.period}-28</span>"
                + (f" · {held} held back" if held else ""))
    from agent.tools.accounting import build_entries
    df = build_entries(pay, session.period, (session.sepa or {}).get("total"))
    return f"{len(df)} journal lines · <b>€{df['debit'].sum():,.2f}</b> debit = credit"


def heading(n: str, text: str) -> str:
    return f'<div class="pp-h"><span class="pp-mono">{n}</span>{text}</div>'


STEPS = [
    ("Reads your HR export", "CSV or Excel straight from your HR tool. Salaries, hours, overtime, bonuses, "
                             "absences and bank details."),
    ("Checks it before paying anyone", "Bad IBANs, people over 48 hours a week, missing fields, and anyone whose "
                                       "pay moved more than 20% since last month."),
    ("Does the maths in code", "Gross to net, overtime at +25% and +50%, contributions and tax at source, all from an "
                               "editable rate file. The model never does arithmetic."),
    ("Prepares the money and the books", "Payslips as PDFs, a SEPA transfer file and journal entries that must "
                                         "balance before they are written."),
    ("Closes the loop with the bank", "Matches every transfer against the bank statement and tells you what "
                                      "didn't land."),
]

GUARDRAILS = [
    ("You approve payments", "No transfer file is created until someone clicks approve. Same for the accounting "
                             "entries."),
    ("Every step is logged", "Each tool call and each approval is timestamped and exportable as JSON."),
    ("No outside calls except Claude", "No analytics, fonts served by the app itself. Offline mode makes no calls at all. The SEPA "
                                    "file is a draft and is never sent to a bank."),
]


def _rows(items: list[tuple[str, str]]) -> str:
    return "".join(f'<div class="pp-row"><div class="n">{i:02d}</div><h3>{t}</h3><p>{d}</p></div>'
                   for i, (t, d) in enumerate(items, start=1))


def sections() -> str:
    return f"""
<section class="pp-section" id="how">
  <h2>What happens when you press Run</h2>
  <p>Eight steps, the same ones a payroll accountant does at month end. Each one is a tool call you can open in the chat.</p>
  <div class="pp-list">{_rows(STEPS)}</div>
</section>
<section class="pp-section" id="guardrails">
  <h2>It asks before it acts.</h2>
  <p>Paying someone twice is hard to undo. So two steps always wait for a person: the transfer file and the books.</p>
  <div class="pp-list">{_rows(GUARDRAILS)}</div>
</section>
<div class="pp-foot"><span>paypilot · Hugging Face × Anthropic Agents Hackathon</span>
<span>Simplified French payroll model. Not legal advice. Synthetic data only.</span></div>"""
