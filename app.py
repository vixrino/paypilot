"""PayPilot — Gradio app (this file IS the Hugging Face Space)."""

from __future__ import annotations

import os

# No network calls other than the Claude API: disable analytics/telemetry and remote cost maps.
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

from pathlib import Path  # noqa: E402

import gradio as gr  # noqa: E402
import pandas as pd  # noqa: E402

from agent.agent import MODEL_ID, has_api_key  # noqa: E402
from agent.pipeline import run_agent, run_scripted  # noqa: E402
from agent.state import OUTPUT_ROOT, PayrollSession  # noqa: E402
from ui import charts, components  # noqa: E402
from ui.theme import theme  # noqa: E402

ROOT = Path(__file__).resolve().parent
CSS = (ROOT / "ui" / "styles.css").read_text(encoding="utf-8")
LOGO_PATH = str(ROOT / "assets" / "logo.svg")

PAYROLL_COLUMNS = {"id": "ID", "nom": "Employee", "poste": "Role", "gross": "Gross €", "employee_contrib": "Empl. contrib €",
                   "pas": "Tax at source €", "net_pay": "Net pay €", "employer_cost": "Employer cost €"}
ANOMALY_COLUMNS = ["employee_id", "name", "rule", "severity", "detail", "payment_hold"]
AUDIT_HEADERS = ["time (UTC)", "actor", "action", "status", "ms", "summary"]

ABOUT_MD = f"""
## How PayPilot works

PayPilot is a **smolagents** `ToolCallingAgent` powered by **Claude** (`{MODEL_ID}` via LiteLLM).
The agent plans, calls tools and explains; **every number comes from deterministic Python tools**.

```mermaid
flowchart LR
    U([HR / finance user]) -->|chat, uploads, approvals| UI[Gradio app]
    UI --> A[smolagents ToolCallingAgent<br/>Claude via LiteLLM]
    A -->|tool calls| T{{Deterministic tools}}
    T --> I[load_hr_data] --> V[validate_inputs] --> C[compute_payroll] --> D[detect_anomalies]
    D --> P[generate_payslips] --> G1{{Approve payment}} --> S[create_sepa_file]
    S --> G2{{Approve accounting}} --> J[post_journal_entries] --> R[reconcile_bank] --> M[generate_report]
    T -.every call.-> L[(Audit log)]
    C -.rates.-> Y[(config/rates.yaml)]
```

### Stack
| Layer | Tech |
|---|---|
| UI / hosting | Gradio 5 on Hugging Face Spaces |
| Agent | smolagents `ToolCallingAgent` + `LiteLLMModel` |
| LLM | Anthropic Claude (`{MODEL_ID}`), key from the `ANTHROPIC_API_KEY` Space secret |
| Payroll maths | pandas, configurable `config/rates.yaml` |
| Documents | reportlab (PDF payslips), lxml (SEPA pain.001.001.03 XML) |
| Charts | Plotly |

### Guardrails
- **Human in the loop:** the agent cannot create the SEPA file or post journal entries until a human clicks *Approve*.
- **Audit trail:** every tool call and approval is timestamped (UTC), shown live and exportable as JSON.
- **No other network calls** than the Claude API: no analytics, no external fonts, the SEPA file is a draft that is never sent.
- **Offline mode:** without an API key the same tools run in a scripted order, so the demo always works.

### Limits
- Simplified French payroll model — **not legal advice**. Rates are illustrative; no collective agreements,
  no part-time proration, no benefits in kind, no DSN filing.
- Synthetic data only: every person, IBAN and company in the demo is fictional.
- The SEPA file is a draft for review; nothing is ever sent to a bank.

### Team
Built for the Hugging Face × Anthropic Agents Hackathon by **Team PayPilot**.
"""


# --------------------------------------------------------------------------- rendering
def _file(session: PayrollSession, key: str) -> str | None:
    path = session.outputs.get(key)
    return path if path and Path(path).exists() else None


def render(session: PayrollSession) -> tuple:
    audit_path = session.output_path(f"audit_log_{session.period}.json")
    audit_path.write_text(session.audit.to_json(), encoding="utf-8")
    if session.payroll is not None:
        payroll_df = session.payroll[list(PAYROLL_COLUMNS)].rename(columns=PAYROLL_COLUMNS)
        payroll_df.insert(3, "Status", ["on hold" if i in session.on_hold else "ok" for i in session.payroll["id"]])
    else:
        payroll_df = pd.DataFrame(columns=list(PAYROLL_COLUMNS.values()))
    anomalies_df = pd.DataFrame(session.anomalies, columns=ANOMALY_COLUMNS) if session.anomalies else \
        pd.DataFrame(columns=ANOMALY_COLUMNS)
    gate = session.pending_gate()
    sepa_preview = Path(session.outputs["sepa_xml"]).read_text(encoding="utf-8")[:6000] \
        if _file(session, "sepa_xml") else ""
    return (
        session,
        session.chat,
        components.timeline(session),
        components.gate_status(session),
        gr.update(interactive=gate == "payment", variant="primary" if gate == "payment" else "secondary"),
        gr.update(interactive=gate == "accounting", variant="primary" if gate == "accounting" else "secondary"),
        pd.DataFrame(session.audit.table(), columns=AUDIT_HEADERS),
        components.kpis(session),
        charts.cost_breakdown(session),
        charts.trend(session),
        payroll_df,
        anomalies_df,
        _file(session, "payslips_zip"),
        _file(session, "sepa_xml"),
        _file(session, "journal_csv"),
        _file(session, "report_md"),
        str(audit_path),
        session.report_md or "_The report appears here once the pipeline has run._",
        sepa_preview,
    )


# --------------------------------------------------------------------------- orchestration
def _runner(session: PayrollSession, files: dict, task: str | None):
    if has_api_key() and not getattr(session, "force_offline", False):
        return run_agent(session, session.chat, task=task, files=files)
    return run_scripted(session, session.chat, files=files)


def drive(session: PayrollSession, auto_approve: bool, files: dict, task: str | None = None):
    """Run the pipeline until it finishes or reaches a gate; auto-approve gates if asked."""
    while True:
        try:
            for _ in _runner(session, files, task):
                yield render(session)
        except Exception as exc:  # noqa: BLE001 - never crash the demo
            session.force_offline = True
            session.chat.append({"role": "assistant", "content": (
                f"⚠️ Claude is unavailable ({type(exc).__name__}: {str(exc)[:200]}). "
                "Switching to offline mode with the same deterministic tools.")})
            yield render(session)
            continue
        gate = session.pending_gate()
        if gate and auto_approve:
            session.approve(gate, actor="human (auto-approve)")
            session.chat.append({"role": "user", "content": f"✅ Approved **{gate}** (demo auto-approve)."})
            task = None
            continue
        break
    yield render(session)


def new_session(files: dict | None = None) -> PayrollSession:
    session = PayrollSession()
    session.files = files or {}
    return session


def run_demo(auto_approve: bool):
    session = new_session()
    session.chat.append({"role": "user", "content": "▶️ Run the full payroll cycle for the sample company."})
    yield from drive(session, auto_approve, {})


def run_on_files(hr_file: str | None, statement: str | None, auto_approve: bool):
    files = {"file": hr_file or "", "statement": statement or ""}
    session = new_session(files)
    name = Path(hr_file).name if hr_file else "the sample company"
    session.chat.append({"role": "user", "content": f"▶️ Run the payroll cycle on {name}."})
    yield from drive(session, auto_approve, files)


def approve(gate: str):
    def handler(session: PayrollSession | None, auto_approve: bool):
        if session is None or session.pending_gate() != gate:
            yield render(session or new_session())
            return
        session.approve(gate)
        session.chat.append({"role": "user", "content": f"✅ I approve the **{gate}** step."})
        yield from drive(session, auto_approve, getattr(session, "files", {}))
    return handler


def chat(message: str, session: PayrollSession | None, auto_approve: bool):
    session = session or new_session()
    message = (message or "").strip()
    if not message:
        yield render(session)
        return
    session.chat.append({"role": "user", "content": message})
    if has_api_key() and not getattr(session, "force_offline", False):
        yield from drive(session, auto_approve, getattr(session, "files", {}), task=message)
        return
    if any(w in message.lower() for w in ("run", "start", "go", "payroll", "continue", "lance")):
        yield from drive(session, auto_approve, getattr(session, "files", {}))
        return
    status = ", ".join(f"{k}: {v}" for k, v in session.stages.items())
    session.chat.append({"role": "assistant", "content": (
        "I'm running in **offline demo mode** (no `ANTHROPIC_API_KEY` set), so I can't hold a free-form "
        "conversation — but I can run the whole cycle with the same deterministic tools. Say **run** or click "
        f"**Run demo with sample company**.\n\nCurrent pipeline status: {status}.")})
    yield render(session)


def reset():
    return render(new_session())


# --------------------------------------------------------------------------- layout
with gr.Blocks(theme=theme, css=CSS, title="PayPilot — autonomous payroll agent", analytics_enabled=False) as demo:
    state = gr.State(None)
    hero = gr.HTML(components.hero(has_api_key()))
    with gr.Row(equal_height=True):
        demo_btn = gr.Button("▶  Run demo with sample company", variant="primary", size="lg", elem_id="demo-btn",
                             scale=3)
        auto_box = gr.Checkbox(label="Auto-approve gates (demo only)", value=False, scale=1)
        reset_btn = gr.Button("Reset", variant="secondary", size="lg", scale=1)

    with gr.Tabs():
        with gr.Tab("Agent", id="agent"):
            timeline = gr.HTML()
            with gr.Row():
                with gr.Column(scale=3):
                    chatbot = gr.Chatbot(type="messages", height=580, show_copy_button=True, label="PayPilot agent",
                                         avatar_images=(None, LOGO_PATH), layout="panel",
                                         placeholder="**Click “Run demo with sample company”** to watch the agent "
                                                     "run a full payroll cycle, step by step.")
                    with gr.Row():
                        msg = gr.Textbox(placeholder="Ask PayPilot… e.g. “Why is E012 flagged?”", show_label=False,
                                         scale=5, container=False)
                        send = gr.Button("Send", variant="primary", scale=1)
                with gr.Column(scale=2):
                    with gr.Group(elem_id="gate-panel"):
                        gate_md = gr.Markdown(elem_classes="gate-status")
                        approve_pay = gr.Button("Approve payment (SEPA file)", interactive=False)
                        approve_acc = gr.Button("Approve accounting (journal entries)", interactive=False)
                    with gr.Accordion("Use your own files", open=False):
                        hr_file = gr.File(label="HR / time file (CSV or XLSX)", file_types=[".csv", ".xlsx"],
                                          type="filepath")
                        stmt_file = gr.File(label="Bank statement (CSV)", file_types=[".csv"], type="filepath")
                        run_files = gr.Button("Run on my files", variant="secondary")
                    gr.Markdown("Simplified model, synthetic data — **not legal advice**. "
                                "The SEPA file is a draft and is never sent.", elem_classes="disclaimer")
            with gr.Accordion("Audit log (every tool call, timestamped)", open=False):
                audit_df = gr.Dataframe(headers=AUDIT_HEADERS, wrap=True, interactive=False)

        with gr.Tab("Dashboard", id="dashboard"):
            kpis = gr.HTML()
            with gr.Row():
                chart_split = gr.Plot(show_label=False)
                chart_trend = gr.Plot(show_label=False)
            gr.Markdown("#### Anomalies")
            anomalies_df = gr.Dataframe(interactive=False, wrap=True)
            gr.Markdown("#### Payroll by employee")
            payroll_df = gr.Dataframe(interactive=False)

        with gr.Tab("Outputs", id="outputs"):
            with gr.Row():
                f_zip = gr.File(label="Payslips (ZIP of PDFs)", interactive=False)
                f_sepa = gr.File(label="SEPA pain.001 XML (draft)", interactive=False)
                f_journal = gr.File(label="Journal entries (CSV)", interactive=False)
            with gr.Row():
                f_report = gr.File(label="Monthly report (Markdown)", interactive=False)
                f_audit = gr.File(label="Audit log (JSON)", interactive=False)
            with gr.Accordion("Report preview", open=True):
                report_md = gr.Markdown()
            with gr.Accordion("SEPA XML preview", open=False):
                sepa_code = gr.Code(language="html", interactive=False, show_label=False)

        with gr.Tab("About", id="about"):
            gr.Markdown(ABOUT_MD)

    OUTPUTS = [state, chatbot, timeline, gate_md, approve_pay, approve_acc, audit_df, kpis, chart_split, chart_trend,
               payroll_df, anomalies_df, f_zip, f_sepa, f_journal, f_report, f_audit, report_md, sepa_code]

    demo.load(reset, outputs=OUTPUTS)
    demo_btn.click(run_demo, inputs=[auto_box], outputs=OUTPUTS)
    run_files.click(run_on_files, inputs=[hr_file, stmt_file, auto_box], outputs=OUTPUTS)
    reset_btn.click(reset, outputs=OUTPUTS)
    approve_pay.click(approve("payment"), inputs=[state, auto_box], outputs=OUTPUTS)
    approve_acc.click(approve("accounting"), inputs=[state, auto_box], outputs=OUTPUTS)
    for trigger in (send.click, msg.submit):
        trigger(chat, inputs=[msg, state, auto_box], outputs=OUTPUTS).then(lambda: "", outputs=msg)


if __name__ == "__main__":
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    demo.queue(default_concurrency_limit=8).launch(allowed_paths=[str(OUTPUT_ROOT)])
