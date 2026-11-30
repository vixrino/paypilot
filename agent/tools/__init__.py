"""smolagents @tool wrappers around the deterministic tools.

The code computes; the LLM only orchestrates and explains. Each wrapper is bound
to one PayrollSession and goes through `session.invoke`, which audits the call and
enforces human approval gates.
"""

from __future__ import annotations

from agent.state import PayrollSession
from agent.tools.accounting import post_journal_entries as _post
from agent.tools.anomalies import detect_anomalies as _detect
from agent.tools.ingest import load_hr_data as _load
from agent.tools.payroll import compute_payroll as _compute
from agent.tools.payslips import generate_payslips as _payslips
from agent.tools.reconcile import reconcile_bank as _reconcile
from agent.tools.report import generate_report as _report
from agent.tools.sepa import create_sepa_file as _sepa
from agent.tools.validate import validate_inputs as _validate

# Deterministic pipeline order (also used by the offline scripted runner).
PIPELINE = [
    ("load_hr_data", _load), ("validate_inputs", _validate), ("compute_payroll", _compute),
    ("detect_anomalies", _detect), ("generate_payslips", _payslips), ("create_sepa_file", _sepa),
    ("post_journal_entries", _post), ("reconcile_bank", _reconcile), ("generate_report", _report),
]


def build_tools(session: PayrollSession, actor: str = "agent") -> list:
    """Return the 9 smolagents tools bound to `session`."""
    from smolagents import tool  # imported here so the offline app runs without smolagents installed

    sources = {"file": "", "statement": ""}

    @tool
    def load_hr_data(file: str = "") -> str:
        """Load the HR and time-tracking file (CSV or XLSX) for the payroll period.

        Args:
            file: Path of the uploaded file. Leave empty to use the file provided by the user in the UI (or the sample company).
        """
        return session.invoke("load_hr_data", _load, actor=actor, file=file or sources["file"])

    @tool
    def validate_inputs() -> str:
        """Check data quality: invalid IBANs, more than 48 hours per week, missing fields, and changes of more than 20% vs the previous month."""
        return session.invoke("validate_inputs", _validate, actor=actor)

    @tool
    def compute_payroll(country: str = "FR") -> str:
        """Compute gross to net pay for every employee with the configurable simplified rates (overtime +25%/+50%, social contributions, income tax at source). Simplified model, not legal advice.

        Args:
            country: Country code of the rate table to use. Only "FR" is configured.
        """
        return session.invoke("compute_payroll", _compute, actor=actor, country=country)

    @tool
    def detect_anomalies() -> str:
        """Run anomaly rules on the computed payroll: duplicates, negative net, pay below minimum wage, suspicious month-over-month changes. Duplicates are put on payment hold."""
        return session.invoke("detect_anomalies", _detect, actor=actor)

    @tool
    def generate_payslips() -> str:
        """Generate one PDF payslip per employee and bundle them in a ZIP file."""
        return session.invoke("generate_payslips", _payslips, actor=actor)

    @tool
    def create_sepa_file(execution_date: str = "") -> str:
        """Create the DRAFT SEPA credit-transfer file (pain.001.001.03 XML) for net salaries. It is never sent. Requires human approval of the 'payment' gate.

        Args:
            execution_date: Requested execution date YYYY-MM-DD. Leave empty for the 28th of the period.
        """
        return session.invoke("create_sepa_file", _sepa, actor=actor, execution_date=execution_date)

    @tool
    def post_journal_entries() -> str:
        """Post payroll journal entries (accounts 641, 645, 421, 431, 4421, 512) to CSV and check that debit equals credit. Requires human approval of the 'accounting' gate."""
        return session.invoke("post_journal_entries", _post, actor=actor)

    @tool
    def reconcile_bank(statement_csv: str = "") -> str:
        """Match the SEPA transfers against the bank statement and list discrepancies.

        Args:
            statement_csv: Path of the bank statement CSV. Leave empty to use the statement provided in the UI (or the sample).
        """
        return session.invoke("reconcile_bank", _reconcile, actor=actor,
                              statement_csv=statement_csv or sources["statement"])

    @tool
    def generate_report() -> str:
        """Write the monthly payroll summary in markdown: payroll mass, employer cost, anomalies, required actions."""
        return session.invoke("generate_report", _report, actor=actor)

    tools = [load_hr_data, validate_inputs, compute_payroll, detect_anomalies, generate_payslips,
             create_sepa_file, post_journal_entries, reconcile_bank, generate_report]
    # Let the UI point the tools at uploaded files without exposing paths to the model.
    for t in tools:
        t.sources = sources
    return tools
