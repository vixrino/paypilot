"""Generate the synthetic demo dataset (fully fictional people and banks).

    python scripts/generate_data.py

Writes data/sample_company.csv (25 employees, 3 deliberate anomalies),
data/history.csv (6 previous months) and data/bank_statement.csv (1 deliberate gap).
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.state import load_rates  # noqa: E402
from agent.tools.iban import make_iban  # noqa: E402
from agent.tools.payroll import compute_employee, r2  # noqa: E402
from agent.tools.sepa import end_to_end_id  # noqa: E402

PERIOD = "2026-11"
HISTORY_MONTHS = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]

PEOPLE = [
    ("Camille Moreau", "CEO", 6200), ("Hugo Lefèvre", "CTO", 5600), ("Léa Garnier", "Head of Sales", 4800),
    ("Nathan Rousseau", "Senior Developer", 4300), ("Chloé Fontaine", "Product Designer", 3600),
    ("Jules Mercier", "Developer", 3400), ("Inès Chevalier", "Accountant", 3100), ("Maxime Bonnet", "Developer", 3300),
    ("Manon Lambert", "Account Executive", 2900), ("Théo Girard", "Support Lead", 2700),
    ("Emma Dupuis", "Marketing Manager", 3500), ("Yanis Faure", "Warehouse Operator", 2100),
    ("Sarah Roche", "Office Manager", 2400), ("Enzo Blanc", "Data Analyst", 3200),
    ("Zoé Guérin", "HR Officer", 2800), ("Adam Perrin", "Technician", 2300), ("Alice Morel", "Customer Success", 2500),
    ("Raphaël Marchand", "Sales Rep", 2600), ("Jade Lemaire", "QA Engineer", 3000),
    ("Gabriel Dumont", "DevOps Engineer", 3900), ("Louise Barbier", "Intern Coordinator", 2200),
    ("Arthur Picard", "Logistics", 2150), ("Lina Colin", "Junior Developer", 2600),
    ("Noah Masson", "Technician", 1500),  # anomaly 2: below SMIC
]


def fake_iban(rng: random.Random) -> str:
    bban = f"{rng.randint(10000, 99999)}{rng.randint(10000, 99999)}{rng.randint(10**10, 10**11 - 1)}{rng.randint(10, 99)}"
    return make_iban("FR", bban)


def main() -> None:
    rng = random.Random(42)
    rates = load_rates()
    rows = []
    for n, (name, job, base) in enumerate(PEOPLE, start=1):
        rows.append({
            "id": f"E{n:03d}", "nom": name, "poste": job, "salaire_base": float(base), "heures": 151.67,
            "heures_sup": rng.choice([0, 0, 0, 2, 4, 6, 8]), "primes": rng.choice([0, 0, 0, 100, 150, 250]),
            "absences": rng.choice([0, 0, 0, 0, 1]), "taux_pas": rng.choice([0.0, 0.021, 0.045, 0.062, 0.083, 0.11]),
            "iban": fake_iban(rng),
        })
    # anomaly 3: excessive overtime (> 48h/week) and a big jump vs last month
    rows[11].update(heures_sup=72, primes=0, absences=0)
    # anomaly 1: duplicate record of E008 (same person, same IBAN, new id)
    rows.append({**rows[7], "id": "E025"})
    company = pd.DataFrame(rows)
    company.to_csv(ROOT / "data" / "sample_company.csv", index=False)

    # 6 months of history for the 24 real employees, with mild growth and noise
    hist = []
    for m_idx, month in enumerate(HISTORY_MONTHS):
        for row in rows[:24]:
            base = row["salaire_base"] * (1 - 0.004 * (len(HISTORY_MONTHS) - m_idx))
            past = {**row, "salaire_base": round(base, 2), "heures_sup": rng.choice([0, 0, 2, 4, 6]),
                    "primes": rng.choice([0, 0, 0, 100, 150]), "absences": 0}
            if row["id"] == "E012":
                past["heures_sup"] = rng.choice([4, 6, 8])
            res, _ = compute_employee(past, rates)
            hist.append({"mois": month, "id": row["id"], "nom": row["nom"], "brut": res["gross"],
                         "net": res["net_pay"], "cout_employeur": res["employer_cost"]})
    pd.DataFrame(hist).to_csv(ROOT / "data" / "history.csv", index=False)

    # Bank statement: what the bank actually debited (duplicate E025 is on hold, so not paid)
    lines = [
        {"date": f"{PERIOD}-03", "label": "RENT NOVEMBER - SCI LES TILLEULS", "reference": "LOYER-1126", "amount": -3200.00},
        {"date": f"{PERIOD}-12", "label": "SUPPLIER INV-88231", "reference": "INV-88231", "amount": -1840.50},
        {"date": f"{PERIOD}-20", "label": "CUSTOMER PAYMENT ACME", "reference": "FAC-2026-311", "amount": 12400.00},
    ]
    for row in rows[:24]:
        res, _ = compute_employee(row, rates)
        amount = res["net_pay"]
        if row["id"] == "E017":  # deliberate gap: bank debited 50 EUR less than instructed
            amount = r2(amount - 50)
        lines.append({"date": f"{PERIOD}-28", "label": f"SEPA SALARY {row['nom'].upper()}",
                      "reference": end_to_end_id(PERIOD, row["id"]), "amount": -amount})
    pd.DataFrame(lines).to_csv(ROOT / "data" / "bank_statement.csv", index=False)
    print(f"Wrote {len(company)} employees, {len(hist)} history rows, {len(lines)} bank lines.")


if __name__ == "__main__":
    main()
