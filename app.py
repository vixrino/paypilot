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
from agent.answers import SUGGESTIONS, answer  # noqa: E402
from agent.pipeline import run_agent, run_scripted  # noqa: E402
from agent.state import OUTPUT_ROOT, PayrollSession  # noqa: E402
from ui import charts, components  # noqa: E402
from ui.theme import theme  # noqa: E402

ROOT = Path(__file__).resolve().parent
FONTS = ROOT / "assets" / "fonts"
gr.set_static_paths(paths=[FONTS])  # fonts are served by this app, never fetched from a font CDN


def _font_face(family: str, file: str, weight: str) -> str:
    url = f"/gradio_api/file={(FONTS / file).as_posix()}"
    return (f"@font-face {{ font-family: '{family}'; src: url('{url}'); font-weight: {weight}; "
            "font-style: normal; font-display: swap; }\n")


CSS = (_font_face("Inter", "Inter-Variable.woff2", "100 900")
       + _font_face("JetBrains Mono", "JetBrainsMono-Regular.ttf", "400")
       + (ROOT / "ui" / "styles.css").read_text(encoding="utf-8"))

PAYROLL_COLUMNS = {"id": "ID", "nom": "Employee", "poste": "Role", "gross": "Gross", "employee_contrib": "Contributions",
                   "pas": "Tax at source", "net_pay": "Net pay", "employer_cost": "Employer cost"}
ANOMALY_COLUMNS = ["employee_id", "name", "rule", "severity", "detail", "payment_hold"]
ANOMALY_HEADERS = {"employee_id": "ID", "name": "Employee", "rule": "Rule", "severity": "Severity", "detail": "Detail",
                   "payment_hold": "Held"}
RULE_NAMES = {"duplicate_employee": "Duplicate record", "below_minimum_wage": "Below minimum wage",
              "suspicious_variation": "Unusual change", "net_negative": "Negative net pay"}
AUDIT_HEADERS = ["Time (UTC)", "By", "Action", "Status", "ms", "Result"]

ABOUT_MD = f"""
### How it's built

A smolagents `ToolCallingAgent` running on Claude (`{MODEL_ID}`, through LiteLLM). In live mode Claude picks
the next tool and explains what it found. Without a key the same tools run in a fixed order. Every number comes from
plain Python, and Claude cannot skip a sign-off: the two gated tools refuse to run until a person approves.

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
Built for the Hugging Face × Anthropic Agents Hackathon by **Team paypilot**.
"""


EMPTY_CHAT = """**Nothing has run yet.**

Press **Run the demo month** above. The agent reads 25 employees, checks them, computes pay and flags anything odd.
It stops twice and waits for you: before the bank transfer file, and before the journal entries.

The first sign-off comes up after about 3 seconds. You can ask questions here at any point."""


# --------------------------------------------------------------------------- rendering
def _file(session: PayrollSession, key: str) -> str | None:
    path = session.outputs.get(key)
    return path if path and Path(path).exists() else None


def render(session: PayrollSession) -> tuple:
    audit_path = session.output_path(f"audit_log_{session.period}.json")
    audit_path.write_text(session.audit.to_json(), encoding="utf-8")
    if session.payroll is not None:
        payroll_df = session.payroll[list(PAYROLL_COLUMNS)].rename(columns=PAYROLL_COLUMNS)
        payroll_df["Employee"] = [f"{n} · held" if i in session.on_hold else n
                                  for i, n in zip(session.payroll["id"], payroll_df["Employee"])]
        for col in list(PAYROLL_COLUMNS.values())[3:]:
            payroll_df[col] = payroll_df[col].map(lambda v: f"{v:,.2f}")
    else:
        payroll_df = pd.DataFrame(columns=list(PAYROLL_COLUMNS.values()))
    anomalies_df = pd.DataFrame(session.anomalies or [], columns=ANOMALY_COLUMNS).rename(columns=ANOMALY_HEADERS)
    anomalies_df["Held"] = anomalies_df["Held"].map({True: "Yes", False: "—"})
    anomalies_df["Rule"] = anomalies_df["Rule"].map(lambda r: RULE_NAMES.get(r, r))
    anomalies_df["Severity"] = anomalies_df["Severity"].str.capitalize()
    gate = session.pending_gate()
    sepa_preview = Path(session.outputs["sepa_xml"]).read_text(encoding="utf-8")[:6000] \
        if _file(session, "sepa_xml") else ""
    return (
        session,
        session.chat,
        components.timeline(session),
        components.gate_status(session),
        gr.update(interactive=gate == "payment", variant="primary" if gate == "payment" else "secondary",
                  visible=not session.approvals["payment"]),
        gr.update(interactive=gate == "accounting", variant="primary" if gate == "accounting" else "secondary",
                  visible=not session.approvals["accounting"]),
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
        session.report_md or "Nothing yet. The report is written at the end of the run.",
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
                f"Claude is unavailable ({type(exc).__name__}: {str(exc)[:200]}). "
                "Switching to offline mode with the same deterministic tools.")})
            yield render(session)
            continue
        gate = session.pending_gate()
        if gate and auto_approve:
            session.approve(gate, actor="human (auto-approve)")
            session.chat.append({"role": "user", "content": f"Approved {gate} (auto-approve)."})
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
    session.chat.append({"role": "user", "content": "Run November for the demo company."})
    yield from drive(session, auto_approve, {})


def run_on_files(hr_file: str | None, statement: str | None, auto_approve: bool):
    files = {"file": hr_file or "", "statement": statement or ""}
    session = new_session(files)
    name = Path(hr_file).name if hr_file else "the sample company"
    session.chat.append({"role": "user", "content": f"Run the month on {name}."})
    yield from drive(session, auto_approve, files)


def approve(gate: str):
    def handler(session: PayrollSession | None, auto_approve: bool):
        if session is None or session.pending_gate() != gate:
            yield render(session or new_session())
            return
        session.approve(gate)
        session.chat.append({"role": "user", "content": f"Approved: {gate}."})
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
    reply = answer(session, message)
    if reply is None:
        reply = ("Without an API key I can only answer from this month's data. Try a question about an employee "
                 "(an ID like E012 or a name), who is on hold, the flags, the total cost or the bank check.")
    session.chat.append({"role": "assistant", "content": reply})
    yield render(session)


def ask(question: str):
    def handler(session: PayrollSession | None, auto_approve: bool):
        yield from chat(question, session, auto_approve)
    return handler


def lock():
    return [gr.update(interactive=False)] * 3 + [gr.update(value="Running…", interactive=False)]


def unlock():
    return [gr.update(interactive=True)] * 3 + [gr.update(value="Run the demo month", interactive=True)]


def reset():
    return render(new_session())


# --------------------------------------------------------------------------- layout
with gr.Blocks(theme=theme, css=CSS, title="paypilot", analytics_enabled=False) as demo:
    state = gr.State(None)
    gr.HTML(components.nav(has_api_key()))
    gr.HTML(components.hero())
    with gr.Row(elem_id="pp-cta"):
        demo_btn = gr.Button("Run the demo month", variant="primary", elem_id="demo-btn")
        reset_btn = gr.Button("Start over", variant="secondary", elem_id="reset-btn")
        auto_box = gr.Checkbox(label="Approve automatically (demo only)", value=False, elem_id="auto-box",
                               container=False)
    gr.HTML(components.meta())

    with gr.Column(elem_id="pp-window"):
        gr.HTML(components.titlebar())
        with gr.Tabs():
            with gr.Tab("Agent", id="agent"):
                timeline = gr.HTML()
                with gr.Row():
                    with gr.Column(scale=3):
                        chatbot = gr.Chatbot(type="messages", height=560, show_label=False, elem_id="pp-chat",
                                             layout="bubble",
                                             placeholder=EMPTY_CHAT)
                        with gr.Row():
                            msg = gr.Textbox(placeholder="Ask something, e.g. why is E012 flagged?",
                                             show_label=False, scale=5, container=False)
                            send = gr.Button("Send", variant="secondary", scale=1, min_width=80, elem_id="pp-send")
                        with gr.Row(elem_id="pp-chips"):
                            chips = [gr.Button(q, size="sm", variant="secondary", elem_classes="pp-chip")
                                     for q in SUGGESTIONS]
                    with gr.Column(scale=2, elem_id="pp-side"):
                        with gr.Group(elem_id="pp-approvals"):
                            gate_md = gr.HTML()
                            approve_pay = gr.Button("Approve payment", interactive=False, size="md")
                            approve_acc = gr.Button("Approve accounting", interactive=False, size="md")
                        with gr.Accordion("Use your own files", open=False):
                            hr_file = gr.File(label="HR export (CSV or XLSX)", file_types=[".csv", ".xlsx"],
                                              type="filepath")
                            stmt_file = gr.File(label="Bank statement (CSV)", file_types=[".csv"], type="filepath")
                            run_files = gr.Button("Run on these files", variant="secondary")
                        gr.HTML('<p class="pp-note">Simplified French payroll model, not legal advice. '
                                'The transfer file is a draft and is never sent to a bank.</p>')
                with gr.Accordion("Activity log", open=False):
                    audit_df = gr.Dataframe(headers=AUDIT_HEADERS, wrap=True, interactive=False)

            with gr.Tab("Dashboard", id="dashboard"):
                kpis = gr.HTML()
                with gr.Row():
                    with gr.Column():
                        gr.HTML(components.heading("01", "Where the money goes"))
                        chart_split = gr.Plot(show_label=False, container=False, elem_id="pp-split")
                    with gr.Column():
                        gr.HTML(components.heading("02", "Last six months"))
                        chart_trend = gr.Plot(show_label=False, container=False, elem_id="pp-trend")
                gr.HTML(components.heading("03", "Flags"))
                anomalies_df = gr.Dataframe(interactive=False, wrap=True, show_label=False)
                gr.HTML(components.heading("04", "Everyone this month"))
                payroll_df = gr.Dataframe(interactive=False, show_label=False, elem_id="pp-payroll")

            with gr.Tab("Outputs", id="outputs"):
                with gr.Row():
                    f_zip = gr.File(label="Payslips · ZIP", interactive=False)
                    f_sepa = gr.File(label="SEPA transfer · XML draft", interactive=False)
                    f_journal = gr.File(label="Journal entries · CSV", interactive=False)
                with gr.Row():
                    f_report = gr.File(label="Monthly report · Markdown", interactive=False)
                    f_audit = gr.File(label="Activity log · JSON", interactive=False)
                gr.HTML(components.heading("01", "Report"))
                report_md = gr.Markdown()
                with gr.Accordion("SEPA file", open=False):
                    sepa_code = gr.Code(language="html", interactive=False, show_label=False)

            with gr.Tab("About", id="about"):
                gr.Markdown(ABOUT_MD)

    gr.HTML(components.sections())

    OUTPUTS = [state, chatbot, timeline, gate_md, approve_pay, approve_acc, audit_df, kpis, chart_split, chart_trend,
               payroll_df, anomalies_df, f_zip, f_sepa, f_journal, f_report, f_audit, report_md, sepa_code]

    demo.load(reset, outputs=OUTPUTS)
    LOCKED = [reset_btn, run_files, send, demo_btn]
    demo_btn.click(lock, outputs=LOCKED,
                   js="() => { document.getElementById('pp-window')?.scrollIntoView({behavior: 'smooth'}); }") \
        .then(run_demo, inputs=[auto_box], outputs=OUTPUTS).then(unlock, outputs=LOCKED)
    run_files.click(lock, outputs=LOCKED).then(run_on_files, inputs=[hr_file, stmt_file, auto_box], outputs=OUTPUTS) \
        .then(unlock, outputs=LOCKED)
    for chip, question in zip(chips, SUGGESTIONS):
        chip.click(ask(question), inputs=[state, auto_box], outputs=OUTPUTS)
    reset_btn.click(reset, outputs=OUTPUTS)
    approve_pay.click(approve("payment"), inputs=[state, auto_box], outputs=OUTPUTS)
    approve_acc.click(approve("accounting"), inputs=[state, auto_box], outputs=OUTPUTS)
    for trigger in (send.click, msg.submit):
        trigger(chat, inputs=[msg, state, auto_box], outputs=OUTPUTS).then(lambda: "", outputs=msg)


if __name__ == "__main__":
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    demo.queue(default_concurrency_limit=8).launch(allowed_paths=[str(OUTPUT_ROOT)],
                                                   favicon_path=str(ROOT / "assets" / "logo.svg"))
