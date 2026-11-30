import pandas as pd
import pytest

from agent.state import ToolError
from agent.tools.reconcile import reconcile, reconcile_bank
from agent.tools.sepa import create_sepa_file


def test_requires_sepa(computed):
    with pytest.raises(ToolError):
        reconcile_bank(computed)


def test_sample_has_one_gap(computed):
    computed.approve("payment")
    create_sepa_file(computed)
    reconcile_bank(computed)
    r = computed.reconciliation
    assert len(r["matched"]) == 23
    assert [m["reference"] for m in r["mismatched"]] == ["SAL-2026-11-E017"]
    assert r["mismatched"][0]["difference"] == -50.0
    assert r["missing"] == [] and r["unexpected"] == []
    assert r["ignored_lines"] == 3


def test_missing_and_unexpected():
    payments = [{"end_to_end_id": "SAL-2026-11-A", "amount": 100.0, "name": "A"}]
    stmt = pd.DataFrame([{"date": "d", "label": "x", "reference": "SAL-2026-11-B", "amount": -5.0}])
    r = reconcile(payments, stmt, "2026-11")
    assert r["missing"][0]["reference"] == "SAL-2026-11-A"
    assert r["unexpected"][0]["reference"] == "SAL-2026-11-B"
