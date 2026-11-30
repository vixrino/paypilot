import pandas as pd
import pytest

from agent.state import ToolError
from agent.tools.ingest import load_hr_data


def test_loads_sample(session):
    msg = load_hr_data(session)
    assert len(session.employees) == 25
    assert session.history is not None and session.history["mois"].nunique() == 6
    assert "25 employees" in msg


def test_loads_xlsx(session, tmp_path):
    df = pd.read_csv("data/sample_company.csv", dtype={"id": str})
    path = tmp_path / "hr.xlsx"
    df.to_excel(path, index=False)
    load_hr_data(session, str(path))
    assert len(session.employees) == 25


def test_missing_columns(session, tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("id,nom\nE1,Test\n")
    with pytest.raises(ToolError, match="Missing required columns"):
        load_hr_data(session, str(path))
