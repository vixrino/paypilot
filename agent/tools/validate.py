"""Tool 2 — validate_inputs: data-quality checks before computing payroll."""

from __future__ import annotations

import pandas as pd

from agent.state import PayrollSession
from agent.tools.iban import is_valid_iban

CHECKED_FIELDS = ["nom", "salaire_base", "heures", "iban"]


def previous_month_gross(session: PayrollSession) -> dict[str, float]:
    hist = session.history
    if hist is None or hist.empty:
        return {}
    last = hist[hist["mois"] == hist["mois"].max()]
    return dict(zip(last["id"].astype(str), last["brut"].astype(float), strict=True))


def estimate_gross(row: pd.Series, rates: dict) -> float:
    """Gross estimate from inputs only (same formula as compute_payroll, no contributions)."""
    from agent.tools.payroll import gross_components

    return gross_components(row, rates)["gross"]


def validate_inputs(session: PayrollSession) -> str:
    df = session.require("employees", "load_hr_data")
    rates = session.rates
    issues: list[dict] = []

    def add(row, check, severity, detail):
        issues.append({"employee_id": row["id"], "name": row["nom"], "check": check, "severity": severity, "detail": detail})

    prev = previous_month_gross(session)
    max_week = rates["max_weekly_hours"]
    for _, row in df.iterrows():
        missing = [f for f in CHECKED_FIELDS if pd.isna(row[f]) or str(row[f]).strip() == ""]
        if missing:
            add(row, "missing_fields", "error", f"Missing: {', '.join(missing)}")
            continue
        if not is_valid_iban(row["iban"]):
            add(row, "invalid_iban", "error", f"IBAN fails checksum/length: {row['iban']}")
        weekly = (row["heures"] + (row["heures_sup"] or 0)) / rates["weeks_per_month"]
        if weekly > max_week:
            add(row, "hours_over_limit", "warning", f"{weekly:.1f} h/week > legal max {max_week} h")
        if row["id"] in prev and prev[row["id"]] > 0:
            est = estimate_gross(row, rates)
            change = (est - prev[row["id"]]) / prev[row["id"]]
            if abs(change) > rates["thresholds"]["variation_pct"]:
                add(row, "variation_vs_last_month", "warning",
                    f"Estimated gross {est:,.2f} vs {prev[row['id']]:,.2f} last month ({change:+.0%})")

    session.issues = issues
    errors = sum(i["severity"] == "error" for i in issues)
    if not issues:
        return f"All {len(df)} employee records passed validation."
    lines = [f"- [{i['severity']}] {i['employee_id']} {i['name']}: {i['check']} — {i['detail']}" for i in issues]
    return f"Validation found {len(issues)} issue(s) ({errors} error(s)):\n" + "\n".join(lines)
