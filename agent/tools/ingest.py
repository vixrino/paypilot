"""Tool 1 — load_hr_data: read the HR / time-tracking file."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from agent.state import DATA_DIR, PayrollSession, ToolError
from agent.tools.iban import normalize_iban

REQUIRED_COLUMNS = ["id", "nom", "salaire_base", "heures", "heures_sup", "primes", "absences", "iban"]
OPTIONAL_DEFAULTS = {"poste": "", "taux_pas": None}
NUMERIC = ["salaire_base", "heures", "heures_sup", "primes", "absences", "taux_pas"]

SAMPLE_FILE = DATA_DIR / "sample_company.csv"
HISTORY_FILE = DATA_DIR / "history.csv"


def read_table(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise ToolError(f"File not found: {path.name}")
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(path, dtype={"id": str, "iban": str})
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype={"id": str, "iban": str}, sep=None, engine="python")
    raise ToolError(f"Unsupported file type {path.suffix!r}: use CSV or XLSX.")


def load_hr_data(session: PayrollSession, file: str = "") -> str:
    path = Path(file) if file else SAMPLE_FILE
    df = read_table(path)
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ToolError(f"Missing required columns: {', '.join(missing_cols)}")
    for col, default in OPTIONAL_DEFAULTS.items():
        if col not in df.columns:
            df[col] = default
    for col in NUMERIC:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["id"] = df["id"].astype(str).str.strip()
    df["nom"] = df["nom"].fillna("").astype(str).str.strip()
    df["iban"] = df["iban"].fillna("").map(normalize_iban)

    session.employees = df.reset_index(drop=True)
    session.source_file = path.name
    # Reset downstream state: a new file invalidates previous results.
    session.issues, session.anomalies, session.on_hold = [], [], set()
    session.payroll = session.journal = session.sepa = session.reconciliation = None

    history_path = path.with_name("history.csv") if file else HISTORY_FILE
    if history_path.exists():
        session.history = pd.read_csv(history_path, dtype={"id": str})
    hist = f", history: {session.history['mois'].nunique()} months" if session.history is not None else ""
    return (
        f"Loaded {len(df)} employees from {path.name} for period {session.period}{hist}. "
        f"Total base salaries: {df['salaire_base'].sum():,.2f} EUR."
    )
