"""Per-user payroll session: data, results, approvals, pipeline status and audit log."""

from __future__ import annotations

import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import yaml

from agent.audit import AuditLog

ROOT = Path(__file__).resolve().parent.parent
RATES_PATH = ROOT / "config" / "rates.yaml"
DATA_DIR = ROOT / "data"
OUTPUT_ROOT = Path(tempfile.gettempdir()) / "paypilot"

# Pipeline stages shown in the UI timeline, and the tool that completes each one.
STAGES: list[tuple[str, str]] = [
    ("Ingest", "load_hr_data"),
    ("Validate", "validate_inputs"),
    ("Compute", "compute_payroll"),
    ("Check", "detect_anomalies"),
    ("Payslips", "generate_payslips"),
    ("Payment", "create_sepa_file"),
    ("Accounting", "post_journal_entries"),
    ("Reconcile", "reconcile_bank"),
]
TOOL_TO_STAGE = {tool: stage for stage, tool in STAGES}

# Tools that need an explicit human approval before running.
GATED_TOOLS = {"create_sepa_file": "payment", "post_journal_entries": "accounting"}

APPROVAL_REQUIRED = "APPROVAL_REQUIRED"


def load_rates(path: Path | str = RATES_PATH) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _new_out_dir() -> Path:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="run_", dir=OUTPUT_ROOT))


class ToolError(Exception):
    """Raised by a tool when a precondition or input is invalid."""


class ApprovalRequired(Exception):
    """Raised by a gated tool when the human has not approved yet."""


@dataclass
class PayrollSession:
    period: str = "2026-11"
    rates: dict[str, Any] = field(default_factory=load_rates)
    employees: pd.DataFrame | None = None
    history: pd.DataFrame | None = None
    source_file: str | None = None
    issues: list[dict[str, Any]] = field(default_factory=list)
    payroll: pd.DataFrame | None = None
    contributions: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    anomalies: list[dict[str, Any]] = field(default_factory=list)
    on_hold: set[str] = field(default_factory=set)
    journal: pd.DataFrame | None = None
    sepa: dict[str, Any] | None = None
    reconciliation: dict[str, Any] | None = None
    report_md: str | None = None
    outputs: dict[str, str] = field(default_factory=dict)
    approvals: dict[str, bool] = field(default_factory=lambda: {"payment": False, "accounting": False})
    stages: dict[str, str] = field(default_factory=lambda: {s: "pending" for s, _ in STAGES})
    audit: AuditLog = field(default_factory=AuditLog)
    chat: list[dict[str, Any]] = field(default_factory=list)
    out_dir: Path = field(default_factory=lambda: _new_out_dir())

    # ------------------------------------------------------------------ helpers
    def require(self, attr: str, tool: str) -> Any:
        value = getattr(self, attr)
        if value is None or (isinstance(value, pd.DataFrame) and value.empty):
            raise ToolError(f"Missing prerequisite: run `{tool}` first.")
        return value

    def approve(self, gate: str, actor: str = "human") -> None:
        if gate not in self.approvals:
            raise ValueError(f"Unknown gate {gate!r}")
        self.approvals[gate] = True
        stage = "Payment" if gate == "payment" else "Accounting"
        if self.stages.get(stage) == "blocked":
            self.stages[stage] = "pending"
        self.audit.record(
            f"approve_{gate}", actor=actor, status="approved", summary=f"{gate} gate approved by {actor}"
        )

    def pending_gate(self) -> str | None:
        """The gate currently blocking the pipeline, if any."""
        for tool, gate in GATED_TOOLS.items():
            if self.stages[TOOL_TO_STAGE[tool]] == "blocked" and not self.approvals[gate]:
                return gate
        return None

    def invoke(self, name: str, fn: Callable[..., str], actor: str = "agent", **kwargs: Any) -> str:
        """Run a deterministic tool with audit logging, gating and stage tracking.

        Always returns a string (never raises) so the LLM can read the outcome.
        """
        stage = TOOL_TO_STAGE.get(name)
        if stage:
            self.stages[stage] = "running"
        start = time.perf_counter()
        try:
            gate = GATED_TOOLS.get(name)
            if gate and not self.approvals[gate]:
                raise ApprovalRequired(gate)
            result = fn(self, **kwargs)
            status = "ok"
            if stage:
                self.stages[stage] = "done"
        except ApprovalRequired as exc:
            result = (
                f"{APPROVAL_REQUIRED}: `{name}` is a sensitive action and needs human approval "
                f"(gate: {exc.args[0]}). Stop now and ask the user to click 'Approve {exc.args[0]}'."
            )
            status = "blocked"
            if stage:
                self.stages[stage] = "blocked"
        except ToolError as exc:
            result = f"ERROR: {exc}"
            status = "error"
            if stage:
                self.stages[stage] = "error"
        except Exception as exc:  # noqa: BLE001 - surfaced to the agent and audit log
            result = f"ERROR: {type(exc).__name__}: {exc}"
            status = "error"
            if stage:
                self.stages[stage] = "error"
        duration = (time.perf_counter() - start) * 1000
        self.audit.record(name, actor=actor, status=status, summary=result, args=kwargs, duration_ms=duration)
        return result

    def output_path(self, filename: str) -> Path:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        return self.out_dir / filename

    @property
    def payable(self) -> pd.DataFrame:
        """Payroll rows that will actually be paid (excludes employees on hold)."""
        df = self.require("payroll", "compute_payroll")
        return df[~df["id"].isin(self.on_hold)]
