import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.state import PayrollSession, load_rates  # noqa: E402
from agent.tools.anomalies import detect_anomalies  # noqa: E402
from agent.tools.ingest import load_hr_data  # noqa: E402
from agent.tools.payroll import compute_payroll  # noqa: E402
from agent.tools.validate import validate_inputs  # noqa: E402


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
