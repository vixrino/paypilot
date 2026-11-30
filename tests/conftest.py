import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.state import PayrollSession, load_rates
from agent.tools.anomalies import detect_anomalies
from agent.tools.ingest import load_hr_data
from agent.tools.payroll import compute_payroll
from agent.tools.validate import validate_inputs


@pytest.fixture
def rates():
    return load_rates()


@pytest.fixture
def session(tmp_path):
    return PayrollSession(out_dir=tmp_path)


@pytest.fixture
def computed(session):
    """Session with sample data loaded, validated, computed and checked."""
    for fn in (load_hr_data, validate_inputs, compute_payroll, detect_anomalies):
        fn(session)
    return session
