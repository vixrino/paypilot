def test_three_planted_anomalies(computed):
    rules = {(a["employee_id"], a["rule"]) for a in computed.anomalies}
    assert rules == {
        ("E025", "duplicate_employee"),
        ("E024", "below_minimum_wage"),
        ("E012", "suspicious_variation"),
    }
    assert computed.on_hold == {"E025"}


def test_negative_net_is_flagged(computed):
    from agent.tools.anomalies import detect_anomalies

    computed.payroll.loc[0, "net_pay"] = -10.0
    detect_anomalies(computed)
    assert any(a["rule"] == "net_negative" and a["payment_hold"] for a in computed.anomalies)
