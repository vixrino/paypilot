"""Tool 6 — create_sepa_file: SEPA Credit Transfer pain.001.001.03 (DRAFT, never sent)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from lxml import etree

from agent.state import PayrollSession, ToolError
from agent.tools.iban import is_valid_iban

NS = "urn:iso:std:iso:20022:tech:xsd:pain.001.001.03"


def _sub(parent, tag, text=None, **attrs):
    el = etree.SubElement(parent, f"{{{NS}}}{tag}", **attrs)
    if text is not None:
        el.text = str(text)
    return el


def _amount(x: float) -> str:
    return str(Decimal(str(x)).quantize(Decimal("0.01")))


def build_pain001(payments: list[dict], company: dict, period: str, execution_date: str,
                  created: datetime | None = None) -> bytes:
    created = created or datetime.now(timezone.utc)
    msg_id = f"PAYPILOT-{period}-{created:%Y%m%d%H%M%S}"
    total = sum(Decimal(_amount(p["amount"])) for p in payments)
    root = etree.Element(f"{{{NS}}}Document", nsmap={None: NS})
    cst = _sub(root, "CstmrCdtTrfInitn")
    hdr = _sub(cst, "GrpHdr")
    _sub(hdr, "MsgId", msg_id)
    _sub(hdr, "CreDtTm", created.strftime("%Y-%m-%dT%H:%M:%S"))
    _sub(hdr, "NbOfTxs", len(payments))
    _sub(hdr, "CtrlSum", total)
    _sub(_sub(hdr, "InitgPty"), "Nm", company["name"])

    inf = _sub(cst, "PmtInf")
    _sub(inf, "PmtInfId", f"SAL-{period}")
    _sub(inf, "PmtMtd", "TRF")
    _sub(inf, "BtchBookg", "true")
    _sub(inf, "NbOfTxs", len(payments))
    _sub(inf, "CtrlSum", total)
    tp = _sub(inf, "PmtTpInf")
    _sub(_sub(tp, "SvcLvl"), "Cd", "SEPA")
    _sub(_sub(tp, "CtgyPurp"), "Cd", "SALA")
    _sub(inf, "ReqdExctnDt", execution_date)
    _sub(_sub(inf, "Dbtr"), "Nm", company["name"])
    _sub(_sub(_sub(inf, "DbtrAcct"), "Id"), "IBAN", company["iban"])
    _sub(_sub(_sub(inf, "DbtrAgt"), "FinInstnId"), "BIC", company["bic"])
    _sub(inf, "ChrgBr", "SLEV")
    for p in payments:
        tx = _sub(inf, "CdtTrfTxInf")
        _sub(_sub(tx, "PmtId"), "EndToEndId", p["end_to_end_id"])
        _sub(_sub(tx, "Amt"), "InstdAmt", _amount(p["amount"]), Ccy="EUR")
        _sub(_sub(tx, "Cdtr"), "Nm", p["name"][:70])
        _sub(_sub(_sub(tx, "CdtrAcct"), "Id"), "IBAN", p["iban"])
        _sub(_sub(tx, "RmtInf"), "Ustrd", p["remittance"][:140])
    return etree.tostring(root, pretty_print=True, xml_declaration=True, encoding="UTF-8")


def end_to_end_id(period: str, employee_id: str) -> str:
    return f"SAL-{period}-{employee_id}"


def create_sepa_file(session: PayrollSession, execution_date: str = "") -> str:
    payable = session.payable
    if payable.empty:
        raise ToolError("Nothing to pay.")
    bad = [r["id"] for r in payable.to_dict("records") if not is_valid_iban(r["iban"]) or r["net_pay"] <= 0]
    if bad:
        raise ToolError(f"Invalid IBAN or non-positive net for: {', '.join(bad)}")
    execution_date = execution_date or f"{session.period}-28"
    payments = [{
        "end_to_end_id": end_to_end_id(session.period, r["id"]), "amount": r["net_pay"], "name": r["nom"],
        "iban": r["iban"], "remittance": f"Salary {session.period} {r['id']}",
    } for r in payable.to_dict("records")]
    xml = build_pain001(payments, session.rates["company"], session.period, execution_date)
    path = session.output_path(f"sepa_salaries_{session.period}_DRAFT.xml")
    path.write_bytes(xml)
    total = sum(p["amount"] for p in payments)
    session.sepa = {"payments": payments, "total": round(total, 2), "execution_date": execution_date}
    session.outputs["sepa_xml"] = str(path)
    held = f" {len(session.on_hold)} payment(s) on hold were excluded." if session.on_hold else ""
    return (f"DRAFT SEPA file (pain.001.001.03) created with {len(payments)} transfers, total {total:,.2f} EUR, "
            f"execution date {execution_date}. It is NOT sent to any bank.{held}")
