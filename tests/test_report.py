from agent.tools.report import generate_report


def test_report_sections(computed):
    md = generate_report(computed)
    for section in ("## Key figures", "## Validation & anomalies", "## Actions required"):
        assert section in md
    assert "E025" in md and "duplicate" in md
    assert "not legal advice" in md
