from decimal import Decimal
from pathlib import Path

import pytest
from lxml import etree

from agent.state import PayrollSession
from agent.tools.sepa import NS, build_pain001, create_sepa_file

XSD = Path(__file__).parent / "schemas" / "pain.001.001.03.subset.xsd"


@pytest.fixture
def sepa_doc(computed):
    computed.approve("payment")
    create_sepa_file(computed)
    return computed, etree.parse(computed.outputs["sepa_xml"])


def test_validates_against_schema(sepa_doc):
    _, doc = sepa_doc
    schema = etree.XMLSchema(etree.parse(str(XSD)))
    schema.assertValid(doc)


def test_counts_and_control_sum(sepa_doc):
    session, doc = sepa_doc
    ns = {"p": NS}
    amounts = [Decimal(a.text) for a in doc.findall(".//p:InstdAmt", ns)]
    assert doc.findtext(".//p:GrpHdr/p:NbOfTxs", namespaces=ns) == str(len(amounts)) == "24"
    assert Decimal(doc.findtext(".//p:GrpHdr/p:CtrlSum", namespaces=ns)) == sum(amounts)
    assert doc.findtext(".//p:CtgyPurp/p:Cd", namespaces=ns) == "SALA"
    assert all(a.get("Ccy") == "EUR" for a in doc.findall(".//p:InstdAmt", ns))


def test_held_payment_excluded(sepa_doc):
    session, doc = sepa_doc
    ids = [e.text for e in doc.findall(".//{%s}EndToEndId" % NS)]
    assert "SAL-2026-11-E025" not in ids
    assert "SAL-2026-11-E008" in ids


def test_schema_rejects_bad_document():
    xml = build_pain001([{"end_to_end_id": "X" * 40, "amount": 10, "name": "A", "iban": "FR76",
                          "remittance": "r"}], PayrollSession().rates["company"], "2026-11", "2026-11-28")
    schema = etree.XMLSchema(etree.parse(str(XSD)))
    assert not schema.validate(etree.fromstring(xml))
