import pytest

from agent.state import ToolError
from agent.tools.accounting import build_entries, check_balance, post_journal_entries
from agent.tools.sepa import create_sepa_file


@pytest.fixture
def posted(computed):
    computed.approve("payment")
    computed.approve("accounting")
    create_sepa_file(computed)
    post_journal_entries(computed)
    return computed


def test_debit_equals_credit(posted):
    j = posted.journal
    assert j["debit"].sum() == pytest.approx(j["credit"].sum(), abs=0.001)
    assert all(v == 0 for v in check_balance(j).values())


def test_accounts_used(posted):
    assert set(posted.journal["account"]) == {"641", "645", "421", "431", "4421", "512"}


def test_amounts_tie_to_payroll(posted):
    j, p = posted.journal, posted.payable
    assert j.loc[j.account == "641", "debit"].sum() == pytest.approx(p["gross"].sum(), abs=0.01)
    assert j.loc[j.account == "645", "debit"].sum() == pytest.approx(p["employer_contrib"].sum(), abs=0.01)
    assert j.loc[j.account == "512", "credit"].sum() == pytest.approx(posted.sepa["total"], abs=0.01)
    # 421 is cleared by the bank transfer
    acc421 = j[j.account == "421"]
    assert acc421["debit"].sum() == pytest.approx(acc421["credit"].sum(), abs=0.05)


def test_unbalanced_journal_is_rejected(computed, monkeypatch):
    import agent.tools.accounting as acc

    def broken(*args, **kwargs):
        df = build_entries(*args, **kwargs)
        df.loc[0, "debit"] += 100
        return df

    monkeypatch.setattr(acc, "build_entries", broken)
    with pytest.raises(ToolError, match="not balanced"):
        acc.post_journal_entries(computed)
