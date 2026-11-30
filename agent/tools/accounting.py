"""Tool 7 — post_journal_entries: payroll journal (French chart of accounts) with debit = credit control."""

from __future__ import annotations

import calendar

import pandas as pd

from agent.state import PayrollSession, ToolError
from agent.tools.payroll import r2

ACCOUNTS = {
    "641": "Rémunérations du personnel",
    "645": "Charges de sécurité sociale",
    "421": "Personnel - rémunérations dues",
    "431": "Sécurité sociale (URSSAF)",
    "4421": "État - prélèvement à la source",
    "512": "Banque",
}
COLUMNS = ["journal", "date", "account", "account_label", "label", "debit", "credit"]


def period_end(period: str) -> str:
    year, month = map(int, period.split("-"))
    return f"{period}-{calendar.monthrange(year, month)[1]:02d}"


def build_entries(payable: pd.DataFrame, period: str, sepa_total: float | None) -> pd.DataFrame:
    date = period_end(period)
    gross, emp, er = payable["gross"].sum(), payable["employee_contrib"].sum(), payable["employer_contrib"].sum()
    pas, net = payable["pas"].sum(), payable["net_pay"].sum()
    rows = [
        ("PAIE", "641", f"Gross salaries {period}", gross, 0),
        ("PAIE", "431", f"Employee contributions {period}", 0, emp),
        ("PAIE", "4421", f"Income tax withheld {period}", 0, pas),
        ("PAIE", "421", f"Net salaries due {period}", 0, net),
        ("PAIE", "645", f"Employer contributions {period}", er, 0),
        ("PAIE", "431", f"Employer contributions {period}", 0, er),
    ]
    if sepa_total is not None:
        rows += [("BQ", "421", f"Salary transfer {period}", sepa_total, 0),
                 ("BQ", "512", f"Salary transfer {period}", 0, sepa_total)]
    df = pd.DataFrame([
        {"journal": j, "date": date, "account": a, "account_label": ACCOUNTS[a], "label": label,
         "debit": r2(d), "credit": r2(c)} for j, a, label, d, c in rows
    ], columns=COLUMNS)
    # Absorb cent-level rounding from summing per-employee values into the net line.
    paie = df["journal"] == "PAIE"
    diff = r2(df.loc[paie, "debit"].sum() - df.loc[paie, "credit"].sum())
    if diff and abs(diff) < 0.05:
        idx = df.index[paie & (df["account"] == "421")][0]
        df.loc[idx, "credit"] = r2(df.loc[idx, "credit"] + diff)
    return df


def check_balance(df: pd.DataFrame) -> dict[str, float]:
    """Debit minus credit per journal; every value must be 0."""
    return {j: r2(g["debit"].sum() - g["credit"].sum()) for j, g in df.groupby("journal")}


def post_journal_entries(session: PayrollSession) -> str:
    payable = session.payable
    sepa_total = session.sepa["total"] if session.sepa else None
    df = build_entries(payable, session.period, sepa_total)
    unbalanced = {j: d for j, d in check_balance(df).items() if d != 0}
    if unbalanced:
        raise ToolError(f"Journal not balanced (debit - credit): {unbalanced}")
    path = session.output_path(f"journal_entries_{session.period}.csv")
    df.to_csv(path, index=False)
    session.journal = df
    session.outputs["journal_csv"] = str(path)
    note = "" if sepa_total is not None else " Bank journal skipped: no SEPA file yet."
    return (f"Posted {len(df)} journal lines ({df['journal'].nunique()} journal(s)); "
            f"total debit = total credit = {df['debit'].sum():,.2f} EUR. Balanced.{note}")
