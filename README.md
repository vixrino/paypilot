---
title: PayPilot
colorFrom: gray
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

# paypilot

A payroll agent for small French companies. You give it the HR export, it runs the month: pay,
payslips, the bank transfer file, journal entries and the bank reconciliation. It flags what looks
wrong and stops before anything touches money or the books.

Built with smolagents and Claude for the Hugging Face x Anthropic Agents Hackathon.

**Try it: https://vixrino.github.io/paypilot/**

That version runs entirely in your browser (Python on WebAssembly, hosted on GitHub Pages), so the
first load takes about a minute. It has no API key, so it runs the offline mode described below.

![The demo month, from the first tool call to the dashboard](docs/media/demo.gif)

## What it does

The agent has nine tools. Each one is plain Python; Claude only decides what to call next and
explains the results. It never does the arithmetic.

| Step | Tool | What comes out |
|---|---|---|
| Ingest | `load_hr_data` | employees, hours, overtime, bonuses, absences, IBANs |
| Validate | `validate_inputs` | bad IBANs, more than 48 h a week, missing fields, pay up more than 20% |
| Compute | `compute_payroll` | gross to net, overtime at +25% and +50%, contributions, tax at source |
| Check | `detect_anomalies` | duplicates, negative net, pay below minimum wage, unusual changes |
| Payslips | `generate_payslips` | one PDF per person, zipped |
| Payment | `create_sepa_file` | SEPA pain.001.001.03 XML, a draft that is never sent |
| Accounting | `post_journal_entries` | entries on 641, 645, 421, 431, 4421 and 512, checked to balance |
| Reconcile | `reconcile_bank` | transfers matched against the bank statement |
| Report | `generate_report` | a short markdown report for the month |

Payment and accounting are gated. The tools refuse to run until someone presses Approve, and the
card says exactly what is being released.

![The sign-off card while the payment step waits](docs/media/sign-off.png)

## The demo company

Atelier Nova SAS is made up: 25 employees, six months of history and a bank statement. Some mistakes
are planted on purpose:

- E025 is a copy of E008 (same name and IBAN). Its payment is held.
- E024 is paid below minimum wage.
- E012 did almost 52 hours a week and their net pay jumped 46%.
- The bank debited E017 €50 less than the transfer file said.

The run finds all four. The dashboard shows the cost split, the last six months and every line.

![Dashboard after the run](docs/media/dashboard.png)

Without an `ANTHROPIC_API_KEY` the app runs a scripted version: same tools, same gates, same audit
log, and the chat answers questions from the month's data ("why is E012 flagged?").

## Run it

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export ANTHROPIC_API_KEY=sk-ant-...   # optional
python app.py                         # http://127.0.0.1:7860
pytest
```

`python scripts/generate_data.py` rebuilds the demo data. `PAYPILOT_MODEL` picks another Claude
model (default `anthropic/claude-sonnet-5-5`). `python scripts/build_site.py` builds the in-browser version
into `site/`. Deploying, to GitHub Pages or a Hugging Face Space, is in [docs/DEPLOY.md](docs/DEPLOY.md).

## Layout

```
app.py              Gradio app: layout, handlers, rendering
agent/agent.py      smolagents ToolCallingAgent on Claude through LiteLLM
agent/pipeline.py   live runner and offline scripted runner, both stop at the gates
agent/answers.py    offline answers to common questions
agent/state.py      session, stages, approval gates
agent/audit.py      timestamped log of every call and approval
agent/tools/        the nine tools
config/rates.yaml   the payroll rates, editable
data/               demo company, history, bank statement
ui/                 theme, CSS, HTML pieces, charts
tests/              payroll maths, balance, SEPA schema, pipeline, agent loop
```

The only network call is to the Claude API. Gradio analytics are off, LiteLLM uses its local cost
map and the fonts (Inter, JetBrains Mono, both SIL OFL) are served by the app.

## Limits

This is a simplified French payroll model, not legal advice. The rates are illustrative and it
ignores collective agreements, part-time proration, benefits in kind, sick pay and DSN filing. All
the data is synthetic. Nothing is ever sent to a bank.

MIT licence. The two-minute pitch is in [docs/PITCH.md](docs/PITCH.md).
