"""Tool 9 — generate_report: monthly markdown summary for the finance team."""

from __future__ import annotations

from agent.state import PayrollSession
from agent.tools.payroll import DISCLAIMER


def eur(x: float) -> str:
    return f"{x:,.2f} €"


def build_report(session: PayrollSession) -> str:
    p = session.require("payroll", "compute_payroll")
    out = [f"# PayPilot — Payroll report {session.period}", "",
           f"*Company:* {session.rates['company']['name']} · *Source:* {session.source_file} · _{DISCLAIMER}_", "",
           "## Key figures", "", "| Metric | Amount |", "|---|---:|",
           f"| Employees processed | {len(p)} ({len(session.on_hold)} payment(s) on hold) |",
           f"| Gross payroll | {eur(p['gross'].sum())} |",
           f"| Employee contributions | {eur(p['employee_contrib'].sum())} |",
           f"| Income tax withheld | {eur(p['pas'].sum())} |",
           f"| Net pay | {eur(p['net_pay'].sum())} |",
           f"| Employer contributions | {eur(p['employer_contrib'].sum())} |",
           f"| **Total employer cost** | **{eur(p['employer_cost'].sum())}** |",
           f"| Transfers prepared | {len(session.sepa['payments']) if session.sepa else 0} "
           f"({eur(session.sepa['total']) if session.sepa else '—'}) |", ""]

    hist = session.history
    if hist is not None and not hist.empty:
        prev_month = hist["mois"].max()
        prev = hist[hist["mois"] == prev_month]["brut"].sum()
        out += [f"Gross payroll vs {prev_month}: {(p['gross'].sum() - prev) / prev:+.1%}.", ""]

    out += ["## Validation & anomalies", ""]
    if not session.issues and not session.anomalies:
        out.append("No issue detected.")
    for i in session.issues:
        out.append(f"- Warning · **{i['employee_id']} {i['name']}** — {i['check']}: {i['detail']}")
    for a in session.anomalies:
        hold = " · **payment on hold**" if a["payment_hold"] else ""
        out.append(f"- Flag · **{a['employee_id']} {a['name']}** — {a['rule']} ({a['severity']}): {a['detail']}{hold}")
    out.append("")

    out += ["## Accounting", ""]
    if session.journal is not None:
        out.append(f"{len(session.journal)} journal lines posted, debit = credit = {eur(session.journal['debit'].sum())}.")
    else:
        out.append("Journal entries not posted yet.")
    out += ["", "## Bank reconciliation", ""]
    rec = session.reconciliation
    if rec:
        out.append(f"{len(rec['matched'])} transfers matched.")
        for m in rec["mismatched"]:
            out.append(f"- Mismatch · {m['reference']} ({m['name']}): expected {eur(m['expected'])}, bank {eur(m['bank'])}")
        for m in rec["missing"]:
            out.append(f"- Missing · {m['reference']} ({m['name']}) missing from statement")
        for u in rec["unexpected"]:
            out.append(f"- Unexpected · bank line {u['reference']} {eur(u['bank'])}")
    else:
        out.append("Not reconciled yet.")

    actions = []
    for a in session.anomalies:
        if a["rule"] == "duplicate_employee":
            actions.append(f"HR: confirm or delete duplicate record {a['employee_id']} ({a['name']}).")
        elif a["rule"] == "below_minimum_wage":
            actions.append(f"HR: raise {a['employee_id']} ({a['name']}) to at least SMIC and pay the arrears.")
        elif a["rule"] == "suspicious_variation":
            actions.append(f"Manager: confirm overtime/bonus for {a['employee_id']} ({a['name']}).")
        elif a["rule"] == "net_negative":
            actions.append(f"Payroll: fix negative net for {a['employee_id']} ({a['name']}).")
    for i in session.issues:
        if i["check"] == "hours_over_limit":
            actions.append(f"Compliance: {i['employee_id']} exceeds the 48h weekly limit — review schedule.")
    if rec:
        for m in rec["mismatched"]:
            actions.append(f"Treasury: investigate {eur(abs(m['difference']))} gap on {m['reference']} with the bank.")
        for m in rec["missing"]:
            actions.append(f"Treasury: transfer {m['reference']} not found on the statement.")
    if session.journal is None:
        actions.append("Finance: approve and post journal entries.")
    if not session.sepa:
        actions.append("Finance: approve the SEPA payment file.")
    out += ["", "## Actions required", ""] + ([f"{n}. {a}" for n, a in enumerate(dict.fromkeys(actions), 1)] or ["None."])
    return "\n".join(out) + "\n"


def generate_report(session: PayrollSession) -> str:
    md = build_report(session)
    path = session.output_path(f"payroll_report_{session.period}.md")
    path.write_text(md, encoding="utf-8")
    session.report_md = md
    session.outputs["report_md"] = str(path)
    return md
