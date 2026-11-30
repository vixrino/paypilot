import zipfile

from agent.tools.payslips import generate_payslips


def test_one_pdf_per_employee(computed):
    generate_payslips(computed)
    with zipfile.ZipFile(computed.outputs["payslips_zip"]) as zf:
        names = zf.namelist()
        assert len(names) == 25
        assert all(n.endswith(".pdf") for n in names)
        assert zf.read(names[0])[:4] == b"%PDF"
