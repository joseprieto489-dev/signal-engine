# Signals: what Signal Engine looks for and why

Every signal comes from public job boards (Greenhouse, Lever, Ashby): the job titles,
the posting dates, the locations and the full job descriptions. Each one adds points to
`pre_score` and one plain-English sentence to `why_flagged`, so a client can always see
why an account is on the list.

| Signal (`signal_flags`) | How it's detected | Points | Why it means "buy now" |
|---|---|---|---|
| GTM roles (title) | Job title matches GTM Engineer, RevOps, SDR/BDR, Demand Gen, Sales Leadership, AE | 5 to 30 per role type (top 3) | They are investing in outbound this quarter |
| `velocity` | 2+ GTM roles first published in the last 14 days | +10 | Outbound is being built now, not someday |
| `outbound_from_scratch` | Description says "first SDR", "founding BDR/AE", "build our outbound motion", "0 to 1" | +10 | No in-house machine yet: the best moment for an agency |
| `outbound_motion` | Descriptions mention outbound, prospecting, cold email or booking meetings 5+ times | +5 | Outbound is core to the new roles, not a side task |
| `outbound_tools` | Descriptions name Clay, Apollo, Outreach, Salesloft, ZoomInfo, Instantly... | +5 | They already pay for outbound; budget exists |
| `expansion` | GTM roles in 2+ regions (North America, EMEA, APAC, LATAM) | +5 | New markets need pipeline before local reps ramp |
| `new_sales_leader` | VP/Head of Sales, CRO role open | (counted in role weight) | A new leader wants early pipeline wins |
| Company size | Open-job count as a size proxy: 5-80 best, 150+ penalized | +15 / +5 / -15 | IntentSignal's ICP is $3M-$200M SaaS, not enterprises |

`pre_score` is rescaled to 0-100 against the best possible total, so strong accounts
don't tie at 100. IntentSignal's current clients are excluded (`EXCLUDE` in the script).

Other columns: `signal_count` (how many flags), `tools_mentioned` (full stack seen in job
posts, useful for personalization), `hiring_regions`, and `new_since_last_run` (each run is
saved in `data/history/`, so the next run marks companies that just appeared).

## Daily refresh

`run_daily.py` captures again and `clay/normalize_export.py` merges the new signal columns into the
Clay export, recomputing the final score. Clay's AI columns are kept; no Clay credits are spent.

## Freshness (signal decay)

Signals lose value as the posts age. The app multiplies timing by
`0.5 ^ (days since the newest GTM post ÷ 30)` to get **priority now**
(`0.6 × fit + 0.4 × timing × freshness`). Fresh: 14 days or less; cooling: up to 30; stale: older.
See `docs/EXPERT_UPGRADES.md`.

## Results on 16 Dec 2026 (40 companies)

- Outbound is core to the new roles: 24 companies
- Already pays for outbound tools: 19
- Hiring GTM in 2+ regions: 14
- Hiring fast: 12
- Building outbound from zero: 2 (Pigment "founding BDR", Vanta "Founding Account Executive")
- 9 accounts show 3+ signals at once; Temporal leads with 4.

## Ideas for next signals (need sources beyond job boards)

- Funding rounds (Crunchbase or a Clay enrichment): fresh money means a hiring plan.
- New VP of Sales started in the last 90 days (LinkedIn job-change data in Clay).
- Website changes: new pricing page or "book a demo" flows (Clay web scraper).
