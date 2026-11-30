"""Answers to common questions from the session data, without a model (used in offline mode)."""

from __future__ import annotations

import re

from agent.state import PayrollSession

SUGGESTIONS = ["Why is E012 flagged?", "Who is on hold?", "What does November cost?", "What did the bank miss?"]
RULE_NAMES = {"duplicate_employee": "duplicate record", "below_minimum_wage": "below minimum wage",
              "suspicious_variation": "unusual change", "net_negative": "negative net pay"}


def _eur(x: float) -> str:
    return f"€{x:,.2f}"


def _find_employee(session: PayrollSession, text: str):
    p = session.payroll if session.payroll is not None else session.employees
    if p is None:
        return None
    if m := re.search(r"\bE\d{3}\b", text, re.I):
        rows = p[p["id"].str.upper() == m.group(0).upper()]
        return rows.iloc[0] if len(rows) else None
    low = text.lower()
    for _, row in p.iterrows():
        name = str(row["nom"]).lower()
        if name in low or name.split()[-1] in low.split():
            return row
    return None


def _employee(session: PayrollSession, row) -> str:
    eid, name = row["id"], row["nom"]
    lines = [f"**{eid} · {name}**" + (f", {row['poste']}" if "poste" in row else "")]
    if "gross" in row:
        lines.append(f"- Gross {_eur(row['gross'])}, contributions {_eur(row['employee_contrib'])}, "
                     f"tax at source {_eur(row['pas'])}, net pay **{_eur(row['net_pay'])}**")
    flags = [a for a in session.anomalies if a["employee_id"] == eid]
    issues = [i for i in session.issues if i["employee_id"] == eid]
    for a in flags:
        lines.append(f"- Flag, {RULE_NAMES.get(a['rule'], a['rule'])}: {a['detail']}. {a['explanation']}")
    for i in issues:
        lines.append(f"- Input warning: {i['detail']}")
    if eid in session.on_hold:
        lines.append("- Payment is **on hold** and left out of the transfer file.")
    if not flags and not issues:
        lines.append("- Nothing flagged for this person.")
    return "\n".join(lines)


def answer(session: PayrollSession, question: str) -> str | None:
    """Return a markdown answer, or None when the question isn't one we can answer from data."""
    q = question.lower()
    if session.payroll is None and session.employees is None:
        return "Nothing has run yet. Press **Run the demo month** first, then ask again."
    if (row := _find_employee(session, question)) is not None:
        return _employee(session, row)
    p = session.payroll
    if p is None:
        return None
    if any(w in q for w in ("hold", "held", "blocked")):
        if not session.on_hold:
            return "Nobody is on hold this month."
        names = p.set_index("id").loc[sorted(session.on_hold), "nom"]
        return "On hold, not in the transfer file:\n" + "\n".join(f"- **{i} · {n}**" for i, n in names.items())
    if any(w in q for w in ("flag", "anomal", "problem", "wrong")):
        if not session.anomalies:
            return "No flags this month."
        return "\n".join(f"- **{a['employee_id']} · {a['name']}**: {RULE_NAMES.get(a['rule'], a['rule'])}, "
                         f"{a['detail']}" for a in session.anomalies)
    if any(w in q for w in ("cost", "total", "how much", "spend", "gross", "net")):
        return (f"{session.period}: gross payroll **{_eur(p['gross'].sum())}**, net paid "
                f"**{_eur(p['net_pay'].sum())}**, employer contributions {_eur(p['employer_contrib'].sum())}, "
                f"total employer cost **{_eur(p['employer_cost'].sum())}**.")
    if any(w in q for w in ("bank", "reconcil", "statement", "miss", "gap")):
        rec = session.reconciliation
        if not rec:
            return "The bank check runs last, after both sign-offs."
        out = [f"{len(rec['matched'])} transfers matched the statement."]
        out += [f"- **{m['name']}**: sent {_eur(m['expected'])}, bank shows {_eur(m['bank'])} "
                f"({m['difference']:+,.2f})" for m in rec["mismatched"]]
        out += [f"- **{m['name']}**: {_eur(m['expected'])} not on the statement" for m in rec["missing"]]
        return "\n".join(out)
    return None
