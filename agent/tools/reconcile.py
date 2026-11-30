"""Tool 8 — reconcile_bank: match SEPA transfers against the bank statement."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from agent.state import DATA_DIR, PayrollSession, ToolError
from agent.tools.payroll import r2

STATEMENT_FILE = DATA_DIR / "bank_statement.csv"


def reconcile(payments: list[dict], statement: pd.DataFrame, period: str) -> dict:
    stmt = statement.copy()
    stmt["reference"] = stmt["reference"].fillna("").astype(str)
    salary = stmt[stmt["reference"].str.startswith(f"SAL-{period}-")]
    by_ref = {r["reference"]: r for r in salary.to_dict("records")}
    matched, mismatched, missing = [], [], []
    for p in payments:
        line = by_ref.pop(p["end_to_end_id"], None)
        if line is None:
            missing.append({"reference": p["end_to_end_id"], "name": p["name"], "expected": p["amount"]})
            continue
        paid = r2(-float(line["amount"]))  # debits are negative on the statement
        if abs(paid - p["amount"]) >= 0.01:
            mismatched.append({"reference": p["end_to_end_id"], "name": p["name"], "expected": p["amount"],
                               "bank": paid, "difference": r2(paid - p["amount"])})
        else:
            matched.append(p["end_to_end_id"])
    unexpected = [{"reference": ref, "label": line["label"], "bank": r2(-float(line["amount"]))}
                  for ref, line in by_ref.items()]
    return {"matched": matched, "mismatched": mismatched, "missing": missing, "unexpected": unexpected,
            "ignored_lines": int(len(stmt) - len(salary))}


def reconcile_bank(session: PayrollSession, statement_csv: str = "") -> str:
    if not session.sepa:
        raise ToolError("Missing prerequisite: run `create_sepa_file` first.")
    path = Path(statement_csv) if statement_csv else STATEMENT_FILE
    if not path.exists():
        raise ToolError(f"Bank statement not found: {path.name}")
    stmt = pd.read_csv(path, dtype={"reference": str})
    for col in ("date", "label", "reference", "amount"):
        if col not in stmt.columns:
            raise ToolError(f"Bank statement is missing column {col!r}")
    res = reconcile(session.sepa["payments"], stmt, session.period)
    session.reconciliation = res
    gaps = len(res["mismatched"]) + len(res["missing"]) + len(res["unexpected"])
    lines = [f"- amount mismatch {m['reference']} ({m['name']}): expected {m['expected']:,.2f}, bank {m['bank']:,.2f} "
             f"(diff {m['difference']:+,.2f})" for m in res["mismatched"]]
    lines += [f"- missing in bank: {m['reference']} ({m['name']}) {m['expected']:,.2f}" for m in res["missing"]]
    lines += [f"- unexpected bank line: {u['reference']} {u['label']} {u['bank']:,.2f}" for u in res["unexpected"]]
    head = (f"Reconciled {len(res['matched'])}/{len(session.sepa['payments'])} transfers "
            f"({res['ignored_lines']} non-salary bank lines ignored).")
    return head + (f" {gaps} discrepancy(ies):\n" + "\n".join(lines) if gaps else " No discrepancies.")
