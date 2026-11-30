from agent.pipeline import run_scripted
from agent.state import PayrollSession


def drain(gen):
    out = None
    for out in gen:
        pass
    return out


def test_scripted_stops_at_each_gate_then_completes(tmp_path):
    s = PayrollSession(out_dir=tmp_path)
    history = []
    drain(run_scripted(s, history))
    assert s.stages["Payment"] == "blocked" and s.pending_gate() == "payment"
    assert s.sepa is None
    assert "Approve payment" in history[-1]["content"]

    s.approve("payment")
    drain(run_scripted(s, history))
    assert s.sepa is not None and s.pending_gate() == "accounting"
    assert s.journal is None

    s.approve("accounting")
    drain(run_scripted(s, history))
    assert all(v == "done" for v in s.stages.values())
    assert set(s.outputs) == {"payslips_zip", "sepa_xml", "journal_csv", "report_md"}
    assert "is closed" in history[-1]["content"]


def test_audit_log_records_every_call(tmp_path):
    s = PayrollSession(out_dir=tmp_path)
    drain(run_scripted(s, []))
    actions = [e.action for e in s.audit.entries]
    assert actions[:6] == ["load_hr_data", "validate_inputs", "compute_payroll", "detect_anomalies",
                           "generate_payslips", "create_sepa_file"]
    assert s.audit.entries[-1].status == "blocked"
    s.approve("payment")
    assert s.audit.entries[-1].actor == "human" and s.audit.entries[-1].status == "approved"
    import json
    assert len(json.loads(s.audit.to_json())) == len(s.audit)


def test_tool_errors_are_reported_not_raised(tmp_path):
    from agent.tools.payroll import compute_payroll

    s = PayrollSession(out_dir=tmp_path)
    result = s.invoke("compute_payroll", compute_payroll)
    assert result.startswith("ERROR") and "load_hr_data" in result
    assert s.stages["Compute"] == "error"
