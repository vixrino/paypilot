---
title: PayPilot
emoji: 💸
colorFrom: indigo
colorTo: green
sdk: gradio
sdk_version: 5.50.0
python_version: "3.11"
app_file: app.py
pinned: true
license: mit
short_description: Claude agent that checks payroll before you pay
tags: [agents, smolagents, anthropic, claude, finance, payroll]
---

# 💸 PayPilot

> **A Claude agent that runs a French payroll month, catches errors before payment, and waits for your approval.**

Built for the **Hugging Face × Anthropic Agents Hackathon** with **smolagents** and **Claude**.

## The problem

Every month, a small company's payroll goes through the same fragile chain: HR spreadsheet → payroll
calculation → checks → payslips → bank transfer → accounting entries → bank reconciliation.
In an SME this is often one person, five tools and a lot of copy-paste. Errors are expensive
(a duplicate payment, a salary below minimum wage, an unbalanced journal) and usually found too late.

## The solution

PayPilot is an agent that runs the **whole cycle** and asks a human **only when it matters**:

| Step | Tool (deterministic Python) | Output |
|---|---|---|
| Ingest | `load_hr_data` | employees, hours, overtime, bonuses, absences, IBAN |
| Validate | `validate_inputs` | invalid IBAN, > 48 h/week, missing fields, > 20 % vs last month |
| Compute | `compute_payroll` | gross → net, overtime +25 % / +50 %, contributions, tax at source |
| Check | `detect_anomalies` | duplicates, negative net, below SMIC, suspicious variations (rule-based; Claude rewords them in live mode) |
| Payslips | `generate_payslips` | one PDF per employee + ZIP |
| Payment | `create_sepa_file` 🔒 | SEPA pain.001.001.03 XML **draft** (never sent) |
| Accounting | `post_journal_entries` 🔒 | 641 / 645 / 421 / 431 / 4421 / 512 entries, debit = credit check |
| Reconcile | `reconcile_bank` | matches transfers vs bank statement, lists gaps |
| Report | `generate_report` | monthly markdown summary and required actions |

🔒 = **human-in-the-loop**: the agent stops and the user must click **Approve** in the UI.

**The code computes, the LLM orchestrates and explains.** Claude never does arithmetic: it decides
which tool to call, reads the results and explains anomalies in plain language.

## Demo

Click **“Run demo with sample company”**. The synthetic company *Atelier Nova SAS* (25 employees) contains:

- 3 deliberate anomalies: a **duplicate employee** (E025, payment put on hold), a **salary below SMIC** (E024)
  and **excessive overtime** with a +46 % jump (E012);
- 1 deliberate bank discrepancy: transfer **E017** was debited **€50 less** than instructed.

Watch the pipeline timeline light up, approve the payment and accounting steps, then open
**Dashboard** (KPIs and charts) and **Outputs** (payslips ZIP, SEPA XML, journal CSV, report, audit log).

Without an `ANTHROPIC_API_KEY`, the app runs in **offline demo mode**: same tools, same gates and audit
log, with templated narration instead of Claude.

## Architecture

```mermaid
flowchart LR
    U([User]) -->|chat · uploads · approvals| UI[Gradio app]
    UI --> A[smolagents ToolCallingAgent<br/>Claude via LiteLLM]
    A -->|tool calls| T{{9 deterministic tools}}
    T --> L[(Audit log JSON)]
    T --> Y[(config/rates.yaml)]
    T --> O[/PDF · XML · CSV · MD/]
```

```
app.py                 Gradio UI (hero, Agent, Dashboard, Outputs, About)
agent/agent.py         smolagents ToolCallingAgent + LiteLLMModel("anthropic/claude-sonnet-5-5")
agent/pipeline.py      agent runner + offline scripted runner, both gate-aware
agent/state.py         per-user session, stage tracking, approval gates
agent/audit.py         timestamped audit log
agent/tools/*.py       the 9 deterministic tools (+ IBAN helpers) and their @tool wrappers
config/rates.yaml      simplified, editable French payroll rates
data/                  synthetic sample company, 6-month history, bank statement
scripts/generate_data.py   regenerates the synthetic dataset
tests/                 pytest: payroll maths, accounting balance, SEPA schema, pipeline, agent loop
```

**Guardrails**
- Human approval before the SEPA file and the journal entries.
- Audit log of every tool call and decision (UTC timestamps), shown live and exportable as JSON.
- No network calls other than the Claude API (Gradio analytics off, no external fonts, LiteLLM local cost map).

## Run locally

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export ANTHROPIC_API_KEY=sk-ant-...   # optional: without it, offline demo mode
pytest                                # 32 tests
python app.py                         # http://127.0.0.1:7860
```

Regenerate the synthetic data with `python scripts/generate_data.py`.
Use another model with `PAYPILOT_MODEL=anthropic/<model-id>`.

## Limits

- **Simplified model, not legal advice.** Illustrative rates; no collective agreements, part-time
  proration, benefits in kind, sick-pay rules or DSN filing.
- **Synthetic data only.** Every person, IBAN and company is fictional.
- The SEPA file is a **draft** for review; nothing is ever sent to a bank.
- One country (FR) is configured; other countries need a new `rates.yaml`.

## Team

Team PayPilot — Hugging Face × Anthropic Agents Hackathon. See [docs/PITCH.md](docs/PITCH.md) for the
2-minute pitch and [docs/DEPLOY.md](docs/DEPLOY.md) for deployment.

License: MIT.
