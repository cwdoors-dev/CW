# Help Desk Ticket Analyzer

This repo now includes a lightweight Python analyzer for help desk ticket exports.

## What it does

- Detects likely columns (`subject`, `status`, `priority`, `created`, `closed`, `assignee`, etc.)
- Buckets tickets into practical intent categories (password/access, network/VPN, software, hardware, etc.)
- Calculates trend and workload signals:
  - category volume
  - status/priority distribution
  - month-over-month volume (if dates parse)
  - top assignees
  - top keywords
  - median / p75 / p90 resolution time
- Produces auto-response templates for top categories
- Suggests chatbot intents and rollout recommendations
- Writes results to a Markdown report

## Run

```bash
python3 ticket_insights.py "/path/to/ticket_export.csv" --output ticket_analysis_report.md
```

For your original file path in Windows, copy the CSV into this environment and run:

```bash
python3 ticket_insights.py "ticket_export (1).csv" --output ticket_analysis_report.md
```

## Output

A generated report with:

1. Trend snapshot
2. Resolution-time metrics
3. Recurring issue signatures
4. Auto-response templates and chatbot intents
5. Concrete operational recommendations
