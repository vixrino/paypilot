"""HTML fragments: hero, live pipeline timeline, KPI cards, approval status."""

from __future__ import annotations

import html
from pathlib import Path

from agent.state import STAGES, PayrollSession

LOGO = (Path(__file__).resolve().parent.parent / "assets" / "logo.svg").read_text(encoding="utf-8")
ICONS = {"pending": "", "running": "…", "done": "✓", "blocked": "⏸", "error": "!"}
SUBTITLES = {"pending": "waiting", "running": "running", "done": "done", "blocked": "needs approval", "error": "error"}


def hero(live: bool) -> str:
    mode = ('<span class="chip live">● Claude agent live</span>' if live else
            '<span class="chip offline">● Offline demo mode (no API key): deterministic narration</span>')
    return f"""
<div id="hero">
  <div class="brand">{LOGO}<h1>PayPilot</h1></div>
  <p class="pitch">An autonomous AI agent that streamlines and automates payroll and end-to-end financial workflows.</p>
  <div class="chips">
    <span class="chip">HR data → payslips → SEPA → accounting → bank reconciliation</span>
    <span class="chip">Human approval on every sensitive step</span>
    <span class="chip">smolagents × Claude</span>{mode}
  </div>
</div>"""


def timeline(session: PayrollSession) -> str:
    items = []
    for n, (stage, _tool) in enumerate(STAGES, start=1):
        status = session.stages[stage]
        icon = ICONS[status] or str(n)
        items.append(f'<div class="stage {status}"><div class="dot">{icon}</div>'
                     f'<div class="label">{stage}</div><div class="sub">{SUBTITLES[status]}</div></div>')
    return f'<div class="timeline" role="list" aria-label="Payroll pipeline">{"".join(items)}</div>'


def _eur(x: float) -> str:
    return f"{x:,.0f} €".replace(",", " ")


def kpis(session: PayrollSession) -> str:
    p = session.payroll
    if p is None:
        cards = [("Gross payroll", "—", "run the pipeline"), ("Employer cost", "—", ""), ("Employees", "—", ""),
                 ("Anomalies", "—", "")]
        alert = False
    else:
        n_anom = len(session.anomalies)
        cards = [
            ("Gross payroll", _eur(p["gross"].sum()), f"net pay {_eur(p['net_pay'].sum())}"),
            ("Employer cost", _eur(p["employer_cost"].sum()),
             f"+{p['employer_contrib'].sum() / p['gross'].sum():.0%} on top of gross"),
            ("Employees", str(len(p)), f"{len(session.on_hold)} payment(s) on hold"),
            ("Anomalies", str(n_anom), f"{len(session.issues)} validation warning(s)"),
        ]
        alert = n_anom > 0
    out = []
    for i, (label, value, sub) in enumerate(cards):
        cls = "kpi alert" if alert and i == 3 else "kpi"
        out.append(f'<div class="{cls}"><div class="k-label">{label}</div><div class="k-value">{value}</div>'
                   f'<div class="k-sub">{html.escape(sub)}</div></div>')
    return f'<div class="kpis">{"".join(out)}</div>'


def gate_status(session: PayrollSession) -> str:
    rows = []
    for gate, stage, what in (("payment", "Payment", "SEPA salary transfer file"),
                              ("accounting", "Accounting", "payroll journal entries")):
        if session.approvals[gate]:
            state = "✅ approved"
        elif session.stages[stage] == "blocked":
            state = "⏸️ **waiting for your approval**"
        else:
            state = "🔒 locked until reached"
        rows.append(f"- **{gate.title()}** ({what}): {state}")
    return "#### Human approvals\n" + "\n".join(rows)
