"""Tool 3 — compute_payroll: gross → net with a simplified, configurable French model.

DISCLAIMER: simplified model, not legal advice. Rates live in config/rates.yaml.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from agent.state import PayrollSession, ToolError

DISCLAIMER = "Simplified model, not legal advice. Synthetic data only."


def r2(x: float) -> float:
    return round(float(x) + 1e-9, 2)


def _num(value: Any) -> float:
    return 0.0 if value is None or pd.isna(value) else float(value)


def gross_components(row: pd.Series | dict, rates: dict) -> dict[str, float]:
    base = _num(row["salaire_base"])
    hourly = base / rates["monthly_hours"]
    ot = max(_num(row["heures_sup"]), 0.0)
    t1_cap = rates["overtime"]["tier1_hours_month"]
    ot1, ot2 = min(ot, t1_cap), max(ot - t1_cap, 0.0)
    ot1_pay = r2(ot1 * hourly * (1 + rates["overtime"]["tier1_rate"]))
    ot2_pay = r2(ot2 * hourly * (1 + rates["overtime"]["tier2_rate"]))
    bonus = r2(_num(row["primes"]))
    absence = r2(_num(row["absences"]) * base / rates["working_days_month"])
    gross = r2(base + ot1_pay + ot2_pay + bonus - absence)
    return {
        "base": r2(base), "hourly_rate": r2(hourly), "ot25_hours": r2(ot1), "ot25_pay": ot1_pay,
        "ot50_hours": r2(ot2), "ot50_pay": ot2_pay, "bonus": bonus, "absence_deduction": absence, "gross": gross,
    }


def _assiette(kind: str, gross: float, rates: dict) -> float:
    if kind == "gross":
        return gross
    if kind == "capped":
        return min(gross, rates["pmss"])
    if kind == "csg":
        return gross * rates["csg_base_ratio"]
    raise ToolError(f"Unknown contribution base {kind!r} in rates.yaml")


def contribution_lines(gross: float, rates: dict) -> list[dict[str, Any]]:
    """One line per contribution code with employee and employer amounts."""
    lines: dict[str, dict[str, Any]] = {}
    for side in ("employee", "employer"):
        for c in rates[f"{side}_contributions"]:
            base = max(_assiette(c["base"], gross, rates), 0.0)
            line = lines.setdefault(c["code"], {
                "code": c["code"], "label": c["label"], "base": r2(base),
                "employee_rate": 0.0, "employee": 0.0, "employer_rate": 0.0, "employer": 0.0, "taxable": False,
            })
            line[f"{side}_rate"] = c["rate"]
            line[side] = r2(base * c["rate"])
            line["taxable"] = line["taxable"] or bool(c.get("taxable"))
    return list(lines.values())


def compute_employee(row: pd.Series | dict, rates: dict) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    g = gross_components(row, rates)
    lines = contribution_lines(g["gross"], rates)
    employee_contrib = r2(sum(line["employee"] for line in lines))
    employer_contrib = r2(sum(line["employer"] for line in lines))
    net_before_tax = r2(g["gross"] - employee_contrib)
    non_deductible = r2(sum(line["employee"] for line in lines if line["taxable"]))
    taxable = r2(net_before_tax + non_deductible)
    pas_rate = _num(row.get("taux_pas")) if not pd.isna(row.get("taux_pas", None)) else rates["default_pas_rate"]
    pas = r2(max(taxable, 0.0) * pas_rate)
    net_pay = r2(net_before_tax - pas)
    result = {
        "id": str(row["id"]), "nom": row["nom"], "poste": row.get("poste", ""), "iban": row["iban"],
        **g,
        "employee_contrib": employee_contrib,
        "employer_contrib": employer_contrib,
        "net_before_tax": net_before_tax,
        "net_taxable": taxable,
        "pas_rate": pas_rate,
        "pas": pas,
        "net_pay": net_pay,
        "employer_cost": r2(g["gross"] + employer_contrib),
    }
    return result, lines


def compute_payroll(session: PayrollSession, country: str = "FR") -> str:
    if country.upper() != session.rates.get("country", "FR"):
        raise ToolError(f"Only {session.rates.get('country')} rates are configured (got {country!r}).")
    df = session.require("employees", "load_hr_data")
    blocking = {i["employee_id"] for i in session.issues if i["severity"] == "error"}
    rows, contributions = [], {}
    for _, emp in df.iterrows():
        if emp["id"] in blocking:
            continue
        res, lines = compute_employee(emp, session.rates)
        rows.append(res)
        contributions[res["id"]] = lines
    session.payroll = pd.DataFrame(rows)
    session.contributions = contributions
    p = session.payroll
    skipped = f" Skipped {len(blocking)} record(s) with validation errors." if blocking else ""
    return (
        f"Payroll computed for {len(p)} employees ({DISCLAIMER}) "
        f"Gross: {p['gross'].sum():,.2f} EUR · employee contributions: {p['employee_contrib'].sum():,.2f} · "
        f"withholding tax: {p['pas'].sum():,.2f} · net to pay: {p['net_pay'].sum():,.2f} · "
        f"employer contributions: {p['employer_contrib'].sum():,.2f} · "
        f"total employer cost: {p['employer_cost'].sum():,.2f} EUR.{skipped}"
    )
