from agent.answers import answer
from agent.state import PayrollSession


def test_nothing_run_yet(tmp_path):
    assert "Run the demo month" in answer(PayrollSession(out_dir=tmp_path), "why is E012 flagged?")


def test_employee_by_id_lists_flag_and_warning(computed):
    text = answer(computed, "Why is E012 flagged?")
    assert "Yanis Faure" in text and "+46%" in text and "48 h" in text


def test_employee_by_name(computed):
    assert "below minimum wage" in answer(computed, "tell me about Noah Masson")


def test_on_hold(computed):
    assert "E025" in answer(computed, "Who is on hold?")


def test_totals(computed):
    assert "employer cost" in answer(computed, "What does it cost?")


def test_unknown_question(computed):
    assert answer(computed, "hello there") is None
