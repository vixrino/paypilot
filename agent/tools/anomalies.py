"""Tool 4 — detect_anomalies: deterministic rules; the LLM explains the findings."""

from __future__ import annotations

from agent.state import PayrollSession

LABELS = {"duplicate_employee": "Duplicate record", "below_minimum_wage": "Below minimum wage",
          "suspicious_variation": "Unusual change", "net_negative": "Negative net pay"}
EXPLANATIONS = {
    "duplicate_employee": "Two records share the same name or IBAN: paying both would double-pay one person. "
                          "Payment for the later record is put on hold until HR confirms.",
    "net_negative": "Deductions exceed gross pay; the net cannot be paid as computed.",
    "below_minimum_wage": "The hourly base is below the legal minimum wage (SMIC): the contract or the input "
                          "must be corrected and the difference regularised.",
    "suspicious_variation": "Net pay moved by more than the configured threshold vs last month; "
                            "check overtime, bonuses or absences before paying.",
}


def _prev_net(session: PayrollSession) -> dict[str, float]:
    hist = session.history
    if hist is None or hist.empty:
        return {}
    last = hist[hist["mois"] == hist["mois"].max()]
    return dict(zip(last["id"].astype(str), last["net"].astype(float), strict=True))


def detect_anomalies(session: PayrollSession) -> str:
    p = session.require("payroll", "compute_payroll")
    rates = session.rates
    found: list[dict] = []

    def add(row, rule, severity, detail, hold=False):
        found.append({
            "employee_id": row["id"], "name": row["nom"], "rule": rule, "severity": severity,
            "detail": detail, "explanation": EXPLANATIONS[rule], "payment_hold": hold,
        })

    seen_iban, seen_name = {}, {}
    for _, row in p.iterrows():
        key_name = row["nom"].lower()
        dup_of = seen_iban.get(row["iban"]) or seen_name.get(key_name)
        if dup_of:
            add(row, "duplicate_employee", "high", f"Same name/IBAN as {dup_of}", hold=True)
        seen_iban.setdefault(row["iban"], row["id"])
        seen_name.setdefault(key_name, row["id"])

        if row["net_pay"] < 0:
            add(row, "net_negative", "high", f"Net pay {row['net_pay']:,.2f} EUR", hold=True)

        if row["hourly_rate"] < rates["smic_hourly"]:
            add(row, "below_minimum_wage", "high",
                f"Hourly base {row['hourly_rate']:.2f} EUR < SMIC {rates['smic_hourly']:.2f} EUR")

    prev = _prev_net(session)
    limit = rates["thresholds"]["variation_pct"]
    for _, row in p.iterrows():
        if row["id"] in prev and prev[row["id"]] > 0:
            change = (row["net_pay"] - prev[row["id"]]) / prev[row["id"]]
            if abs(change) > limit:
                add(row, "suspicious_variation", "medium",
                    f"Net {row['net_pay']:,.2f} vs {prev[row['id']]:,.2f} last month ({change:+.0%})")

    session.anomalies = found
    session.on_hold = {a["employee_id"] for a in found if a["payment_hold"]}
    if not found:
        return "No anomalies detected."
    lines = [f"- [{a['severity']}] {a['employee_id']} {a['name']}: {a['rule']} — {a['detail']}"
             + (" (PAYMENT ON HOLD)" if a["payment_hold"] else "") for a in found]
    return (f"{len(found)} anomaly(ies) detected; {len(session.on_hold)} payment(s) put on hold:\n"
            + "\n".join(lines) + "\nExplain each finding to the user in plain language.")
