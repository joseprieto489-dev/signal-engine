# Expert upgrades (Dec 2026)

An audit of Signal Engine against current signal-based outbound practice, and the six upgrades
that came out of it. Everything runs in the browser from the same public data: no Clay credits,
no new sources, and nothing is sent.

## What the audit found

| Area | Weakness before | Upgrade |
|---|---|---|
| Scoring | A job post from 40 days ago counted as much as one from yesterday | Signal freshness and "Priority now" |
| Why now | One AI sentence; hard to check, easy to sound generic | Why-now chain: what we saw → what it means → what we say |
| Contacts | 64 emails are pattern guesses, and nothing stopped them from being sent | Data confidence score and a send gate |
| Effort | Every account got the same 8-step sequence | Tiers that decide effort (contacts, personalization, reply SLA) |
| Learning | No outcomes, so the signal weights could never improve | Results view: outcome logging, health checks, signal lift |
| Client report | Showed lists, not health or progress | Freshness, data quality and results sections |

## The upgrades

### 1. Signal freshness and Priority now
`freshness = 0.5 ^ (days since the newest GTM post ÷ 30)`, and
`priority now = 0.6 × fit + 0.4 × timing × freshness`. The Clay score stays as captured; the app
shows both. Example (capture of Dec 20): Clay scored Lemlist 83 on Dec 16; its newest GTM post is
now 37 days old, so priority now is 53 and it moves to the Tier 3 watch list. Pipeline → Sort → "Priority now".

> **Say it:** "Signals decay. I halve the timing score every 30 days since the newest job post, so an old post stops looking urgent."

### 2. Why-now chain
For each signal the account view shows **what we saw** (the job-post evidence), **what it means**
for the buyer, and **what we say** in the message, plus the stack strength (single, moderate,
strong) and the date the why-now expires.

> **Say it:** "Every message angle traces back to a fact in a job post, and every why-now has an expiry date."

### 3. Data confidence and the send gate
Four parts of 25 points: evidence, freshness, contacts found (of 3), and email quality
(verified 25, catch-all 14, pattern guess 8, company inbox 4). The gate: an email goes out only
when Clay's email waterfall marks it **valid**; catch-all only for Tier 1 in small volume;
pattern guesses never. Today all 64 private contacts are pattern guesses, so the gate says
"Verify emails first" everywhere, which is the honest answer.

> **Say it:** "Before I spend a client's domain reputation, I score how much I trust the data, and nothing unverified gets sent."

### 4. Tiers that decide effort
| Tier | Rule | Play |
|---|---|---|
| Tier 1 | Priority now 80+ | 3 contacts, hand-written first line, all 8 touches, reply within 4 hours |
| Tier 2 | 60 to 79 | 2 contacts, custom opener on the template, email + LinkedIn, reply within 24 hours |
| Tier 3 | Below 60 | Watch list: re-check every run, promote on a new signal |

> **Say it:** "The score doesn't just sort the list; it decides how much human effort each account gets."

### 5. Results and learning loop (new "Results" view)
- Log an outcome per contact in the account view (meeting, positive, not now, no reply, bounced, opted out). Stored in this browser only (`se.outcome`).
- Health checks against deliverability limits: bounce under 2%, spam complaints under 0.3% (Gmail's limit, aim for 0.1%), reply rate 3–5% baseline and 8%+ top tier.
- "Does the score predict results?": positive-reply rate by tier. If Tier 1 doesn't beat Tier 3, fix the score, not the copy.
- Signal lift: positive rate with the signal ÷ overall rate. Suggests new points only with 20+ contacts, moves at most ±50% per review, and a person decides.
- **Show simulated outcomes** fills the view with clearly labeled, deterministic fake results so the loop can be shown in a demo. It never mixes with real logged outcomes. Note how "Building outbound from zero" shows 0% on 6 contacts: that is exactly why the 20-contact rule exists.

> **Say it:** "The system learns: I measure positive replies by signal and by tier, and re-weight the signals once there's enough data, never on five emails."

### 6. A better client report
New sections: signal freshness (which hot accounts are going stale), data quality and send gate
(how many contacts are verified and ready), and results so far. The top-10 table shows the score
and priority now side by side.

> **Say it:** "The weekly report tells the client what's fresh, what's safe to send and what's working, not just a list of names."

### 7. Daily refresh without Clay credits
`clay/normalize_export.py` now overwrites the signal columns (posts, dates, flags, pre-score) with the
latest capture and recomputes `final_score = 0.6 × fit + 0.4 × pre_score`. Clay's AI columns (fit,
why now, email) are kept and dated (`why_now_date`), and Clay's original score is kept as
`clay_final_score`. A company with no open GTM roles in the latest capture is marked
`in_latest_capture = no`, and the app treats its signal as ended. One command: `python run_daily.py`.

> **Say it:** "Clay enriches each account once; the timing refreshes every day from the job boards for free, so the list is never stale."

### 8. Tests on every change
`tests/test_pipeline.py` checks the refresh, the decay math and, most important, that the public
`app/data.js` never contains a person's name, LinkedIn or personal email. `tests/smoke.js` opens every
view in a real browser and fails on any JavaScript error. GitHub Actions runs both on every push.

> **Say it:** "Every push is tested, including a privacy test that fails the build if a person's data ever reaches the public site."

## What this does not do (yet)
- Freshness uses the newest post per account. Per-post dates would make it sharper; the capture script has them.
- All signals come from one source (job boards). Stacking across categories (company, people, intent) is the next step: funding, new sales leader start dates, website changes.
- Outcomes are logged by hand. In production they come from the sending tool (Instantly, Smartlead) through a webhook into the Clay table.

## Sources
- Signal decay and expiry rules: [Unify, signal half-life](https://www.unifygtm.com/explore/signal-decay-half-life-of-buying-signals)
- Signal stacking, 30-day default freshness: [Prospeo, signal stacking](https://prospeo.io/s/signal-stacking)
- Tiering effort by tier: [Octave, GTM engineer's guide to account tiering](https://www.octavehq.com/post/gtm-engineers-guide-to-account-tiering)
- Email verification statuses: [Clay University](https://university.clay.com/docs/email-verification-statuses)
- Deliverability limits (bounces under 2%, Gmail 0.3% spam rate): [Instantly deliverability guide](https://instantly.ai/blog/how-to-achieve-90-cold-email-deliverability-in-2025/)
- Reply-rate benchmarks: [Apollo, reply-rate benchmarks](https://www.apollo.io/insights/what-is-a-good-benchmark-for-reply-rates-in-cold-outreach)
