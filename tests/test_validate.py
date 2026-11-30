from agent.tools.iban import is_valid_iban, make_iban
from agent.tools.ingest import load_hr_data
from agent.tools.validate import validate_inputs


def test_iban_checksum():
    assert is_valid_iban("FR76 3000 6000 0112 3456 7890 189")
    assert not is_valid_iban("FR7630006000011234567890188")
    assert not is_valid_iban("FR76300060000112345")
    assert is_valid_iban(make_iban("DE", "370400440532013000"))


def test_sample_flags_overtime(session):
    load_hr_data(session)
    validate_inputs(session)
    checks = {(i["employee_id"], i["check"]) for i in session.issues}
    assert ("E012", "hours_over_limit") in checks
    assert ("E012", "variation_vs_last_month") in checks
    assert not any(i["severity"] == "error" for i in session.issues)


def test_invalid_iban_and_missing(session):
    load_hr_data(session)
    session.employees.loc[0, "iban"] = "FR0000000000000000000000000"
    session.employees.loc[1, "nom"] = ""
    validate_inputs(session)
    by_id = {i["employee_id"]: i["check"] for i in session.issues}
    assert by_id["E001"] == "invalid_iban"
    assert by_id["E002"] == "missing_fields"
