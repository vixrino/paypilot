# PayPilot — 2-minute pitch

**0:00 – 0:25 · The problem**
"Every month, millions of small companies run payroll with a spreadsheet, a payroll tool, a banking
portal and an accountant. One person copies numbers between five tools. A duplicate line means paying
someone twice; a typo means a salary below the legal minimum; an unbalanced journal means a week of
back-and-forth with the accountant. It's repetitive, high-stakes, and nobody enjoys it."

**0:25 – 1:25 · Live demo**
"This is PayPilot, an autonomous agent built with smolagents and Claude. I click *Run demo*."
- "The timeline lights up: it ingests the HR file, validates IBANs and working hours, computes gross to
  net. Every number comes from deterministic Python — Claude orchestrates and explains, it never does
  the maths."
- "It found three anomalies. A duplicate employee — it put that payment on hold. A salary below the
  minimum wage. And an employee doing 52 hours a week, with net pay up 46 %. It explains each one in
  plain language."
- "Now it wants to create the bank transfer file. It stops: sensitive step, human approval. I click
  *Approve*. Same for the accounting entries — debit equals credit, checked by code."
- "Last, it reconciles the bank statement and catches a €50 gap on one transfer."
- "Dashboard: payroll mass, employer cost, six-month trend. Outputs: 25 PDF payslips, a SEPA XML,
  journal entries, the monthly report — and a full audit log of every tool call."

**1:25 – 1:45 · Impact**
"A payroll cycle that takes a day of manual work runs in two minutes, with every sensitive action
approved by a human and every step auditable. Errors are caught *before* money leaves the account,
not after."

**1:45 – 2:00 · What's next**
"Next: real payroll rules per collective agreement, more countries, connectors to HR tools and bank
APIs with read-only reconciliation, and DSN filing. PayPilot: payroll on autopilot, with a human
co-pilot. Thank you!"
