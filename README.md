# Signal Engine for IntentSignal

**Which B2B SaaS companies need an outbound agency right now?** This project finds them, scores them, and drafts the first message, using Clay for enrichment and code built with Claude Code for signal capture, prioritization and client reporting.

The client in this project is IntentSignal itself, a signal-based cold email agency for B2B SaaS with $3M-$200M in revenue: the system builds IntentSignal's own outbound list.

## The signal

A company that is hiring SDRs, BDRs, RevOps or a GTM Engineer is investing in outbound **this quarter**. New SDRs take months to ramp; an agency like IntentSignal can produce meetings in weeks. The script also uses open-job count as a size proxy, so enterprises (150+ open jobs) lose points.

## How it works

```
 Public job boards            Clay table                    Claude Code tools
 (Greenhouse/Lever/Ashby)
        │                         │                               │
  1. capture_signals.py ──CSV──► 2. enrich + AI score ──CSV──► 3. dashboard (priority view)
     rule-based pre-score         decision maker (score ≥ 60)   4. weekly_report.py (client update)
                                  why-now + email draft
```

| Step | Where | What it does |
|---|---|---|
| 1. Capture | `signals/capture_signals.py` | Reads public job boards for ~130 mid-size B2B SaaS companies, keeps GTM roles posted in the last 45 days, gives a 0–100 pre-score by role type and hiring volume. |
| 2. Enrich & score | Clay ([setup guide](clay/CLAY_TABLE_SETUP.md)) | Company profile, AI fit score against IntentSignal's ICP, decision maker, why-now, and an 80-word email that only uses facts from earlier columns. |
| 3. Prioritize | `app/` ([details](app/README.md)) | Web app: overview with a fit-versus-timing matrix, ranked pipeline with filters, account view with evidence and the first email, approve or skip, and the client report. |
| 4. Report | `report/weekly_report.py` | Weekly update for the client's VP of Sales: what came in, top 10, what changed vs last week, recommendation and asks. |

### Expert layer ([details](docs/EXPERT_UPGRADES.md))
- **Signal decay.** Priority now = 0.6 × fit + 0.4 × timing × freshness, with timing halved every 30 days since the newest GTM post.
- **Daily refresh, no credits.** Clay enriches once; `run_daily.py` refreshes the signal columns from the job boards and recomputes the score.
- **Why-now chain, data confidence and a send gate.** Only emails that Clay's waterfall marks valid can be sent.
- **Tiers that decide effort** and a **Results view** with deliverability checks and signal lift (learning loop).
- **Tests on every push**, including a privacy test on the public data and a browser smoke test.

### Design decisions
- **Two-layer scoring.** A free rule-based score in code, then an AI fit score in Clay. Final = 60% fit + 40% signal.
- **Credits only where they matter.** Paid enrichment (people search) runs only on rows with score ≥ 60. AI columns use our own Anthropic key, so they cost actions, not data credits.
- **No invented claims.** Every AI prompt is limited to facts from earlier columns.
- **Zero dependencies.** Python standard library and one HTML file, so anyone on the client's team can run it.
- **Reusable.** Swap the seed list, the role patterns and the ICP prompt and it works for another client.

## Run it

```bash
# 1. Capture signals (about 1-2 minutes)
python signals/capture_signals.py            # -> data/signals.csv

# 2. Import data/signals.csv into Clay and follow clay/CLAY_TABLE_SETUP.md
#    Export the table (Tools > Export > Download CSV), then normalize the column names:
python clay/normalize_export.py ~/Downloads/signals-Default-view-export-*.csv

# 3. Web app
python app/build_data.py                     # public snapshot -> app/data.js
python -m http.server 8000                   # then open http://localhost:8000/app/

# 4. Weekly client report
python report/weekly_report.py --current data/clay_export.csv
python report/weekly_report.py --current data/clay_export.csv --previous data/clay_export_prev.csv
```

`data/sample_clay_export.csv` is **fictional sample data** for testing the dashboard and report only.

```bash
# Tests (also run by GitHub Actions on every push)
python -m unittest discover -s tests -v      # pipeline + privacy of app/data.js
node tests/smoke.js                          # every view in a real browser (needs playwright)
```

## What I'd add for a real client
- Clay webhook instead of CSV, on a daily schedule.
- Push approved rows to HubSpot or Salesforce and a sequencer.
- More signals: funding rounds, new sales leaders, tech-stack changes, website visits.
- Outcomes from the sending tool (Instantly, Smartlead) through a webhook into the Results view, instead of logging by hand.

Built with Claude Code and Clay.

## Daily run

```
python run_daily.py                       # capture signals, rebuild outbox and report
python run_daily.py --clay-export PATH    # after exporting a fresh Clay table
```

Signals are documented in [docs/SIGNALS.md](docs/SIGNALS.md): hiring velocity, outbound
from scratch, outbound motion, outbound tools, regional expansion and new sales leaders,
each explained per company in the `why_flagged` column. The sending step
(`outreach/build_outbox.py`) is a dry run: it writes reviewable drafts and never sends.
