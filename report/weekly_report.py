"""Weekly client report for IntentSignal, built from the Clay export.

Usage:
    python report/weekly_report.py --current data/clay_export.csv
    python report/weekly_report.py --current data/clay_export.csv --previous data/clay_export_last_week.csv

Writes report/out/weekly_report_<date>.md: a short update written the way you
would send it to a client's VP of Sales. Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from datetime import date
from pathlib import Path

# Clay sometimes names exported columns differently. Map alternatives to the names this script uses.
COLUMN_ALIASES = {
    "fit_score": ["icp_fit.fit_score", "icp_fit fit_score"],
    "reason": ["icp_fit.reason", "icp_fit reason"],
    "risk": ["icp_fit.risk", "icp_fit risk"],
    "decision_maker_name": ["decision_maker.name", "decision_maker name", "Full Name"],
    "decision_maker_title": ["decision_maker.title", "decision_maker title", "Job Title"],
    "decision_maker_linkedin": ["decision_maker.linkedin", "LinkedIn Profile"],
}

HOT_THRESHOLD = 60
HALF_LIFE_DAYS = 30  # timing keeps half its weight 30 days after the newest GTM post (same as the web app)


def load(path: str | None) -> list[dict]:
    if not path or not Path(path).exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for canonical, aliases in COLUMN_ALIASES.items():
            if not row.get(canonical):
                for alias in aliases:
                    if row.get(alias):
                        row[canonical] = row[alias]
                        break
        row["final_score_num"] = to_int(row.get("final_score")) or to_int(row.get("pre_score"))
        row["age_days"], row["freshness"] = freshness(row)
        fit = to_int(row.get("fit_score"))
        row["priority_now"] = (round(0.6 * fit + 0.4 * to_int(row.get("pre_score")) * row["freshness"])
                               if fit else row["final_score_num"])
    return rows


def freshness(row: dict) -> tuple[int | None, float]:
    """Days since the newest GTM post (at capture) and the decay factor 0.5 ** (age / 30)."""
    if (row.get("in_latest_capture") or "").lower() == "no":
        return None, 0.0
    try:
        age = (date.fromisoformat(row["captured_at"][:10]) - date.fromisoformat(row["newest_posting"][:10])).days
    except (KeyError, ValueError):
        return None, 1.0
    return max(age, 0), 0.5 ** (max(age, 0) / HALF_LIFE_DAYS)


def to_int(value: object) -> int:
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return 0


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def name(row: dict) -> str:
    return row.get("company_domain") or row.get("company_slug") or "unknown"


def build(current: list[dict], previous: list[dict], client: str, author: str) -> str:
    today = date.today()
    hot = sorted([r for r in current if r["final_score_num"] >= HOT_THRESHOLD], key=lambda r: -r["final_score_num"])
    prev_names = {name(r) for r in previous}
    new_accounts = [r for r in current if name(r) not in prev_names] if previous else []
    new_hot = [r for r in hot if name(r) not in prev_names] if previous else hot
    signal_counts = Counter(s.strip() for r in current for s in (r.get("signal_types") or "").split(";") if s.strip())
    with_dm = [r for r in hot if r.get("decision_maker_name")]
    approved = [r for r in current if (r.get("status") or "").lower() in ("approved", "sent")]

    lines: list[str] = []
    add = lines.append
    add(f"# {client} — Weekly signal report")
    add(f"Week of {today.isoformat()} · prepared by {author}\n")

    add("## TL;DR")
    if hot:
        top = hot[0]
        add(
            f"- **{len(hot)} accounts** scored {HOT_THRESHOLD}+ this week"
            + (f" ({len(new_hot)} new since last report)." if previous else ".")
        )
        add(f"- Strongest account: **{name(top)}** (score {top['final_score_num']}). {top.get('why_now') or top.get('reason') or ''}".rstrip())
    else:
        add(f"- No accounts above {HOT_THRESHOLD} this week. Recommendation below.")
    add(f"- {len(with_dm)} of {len(hot)} hot accounts have a named decision maker; {plural(len(approved), 'message')} approved or sent.\n")

    add("## Pipeline this week")
    add("| Metric | This week |" + (" Last week |" if previous else ""))
    add("|---|---|" + ("---|" if previous else ""))
    prev_hot = [r for r in previous if r["final_score_num"] >= HOT_THRESHOLD]
    metrics = [
        ("Companies with GTM hiring signals", len(current), len(previous)),
        (f"Hot accounts (score {HOT_THRESHOLD}+)", len(hot), len(prev_hot)),
        ("Hot accounts with decision maker", len(with_dm), None),
        ("Messages approved / sent", len(approved), None),
    ]
    for label, now, before in metrics:
        add(f"| {label} | {now} |" + (f" {before if before is not None else '—'} |" if previous else ""))
    if previous:
        add(f"\nNew companies entering the list: {len(new_accounts)}.")
    add("")

    add("## Top 10 accounts")
    add("| # | Account | Score | Now | Signal | Decision maker | Why now |")
    add("|---|---|---|---|---|---|---|")
    for i, r in enumerate(hot[:10], 1):
        dm = r.get("decision_maker_name") or "—"
        if r.get("decision_maker_title"):
            dm += f" ({r['decision_maker_title']})"
        signal = r.get("top_job_title") or r.get("signal_types") or ""
        why = (r.get("why_now") or r.get("reason") or "").replace("|", "/")
        add(f"| {i} | {name(r)} | {r['final_score_num']} | {r['priority_now']} | {signal} | {dm} | {why} |")
    add("")
    add("*Now* = priority now: the same score with timing halved every 30 days since the newest GTM post.\n")

    stale = [r for r in hot if r["freshness"] < 0.5]
    add("## Signal freshness")
    if stale:
        add(f"{plural(len(stale), 'hot account')} {'has' if len(stale) == 1 else 'have'} no GTM post in the last {HALF_LIFE_DAYS} days "
            "or no open GTM roles any more. I re-check these before any message:")
        for r in stale[:8]:
            why = "no open GTM roles in the latest capture" if r["age_days"] is None else f"newest GTM post {r['age_days']} days old"
            add(f"- {name(r)}: score {r['final_score_num']} → priority now {r['priority_now']} ({why})")
    else:
        add(f"Every hot account has a GTM post from the last {HALF_LIFE_DAYS} days.")
    add("")

    add("## Where the signals come from")
    for signal, count in signal_counts.most_common():
        add(f"- {signal}: {count} {'company' if count == 1 else 'companies'}")
    add("")

    flag_counts = Counter(f.strip() for r in current for f in (r.get("signal_flags") or "").split(";") if f.strip())
    if flag_counts:
        labels = {
            "velocity": "Hiring fast (2+ GTM roles in 14 days)",
            "outbound_from_scratch": "Building outbound from zero (first or founding SDR/AE)",
            "outbound_motion": "Outbound is core to the new roles",
            "outbound_tools": "Already pays for outbound tools",
            "expansion": "Hiring GTM in 2+ regions",
            "new_sales_leader": "New sales leader coming in",
        }
        add("## Buying signals found in job posts")
        for flag, count in flag_counts.most_common():
            add(f"- {labels.get(flag, flag)}: {count} {'company' if count == 1 else 'companies'}")
        multi = sorted((r for r in current if to_int(r.get("signal_count")) >= 3), key=lambda r: -r["final_score_num"])
        if multi:
            add(f"- **{len(multi)} accounts show 3+ signals at once**: {', '.join(name(r) for r in multi[:6])}")
        add("")

    add("## Recommendation for next week")
    add(recommendation(hot, with_dm, signal_counts))
    add("")
    add("## What I need from you")
    add("- Approve or skip the top 10 messages in the Clay view *Needs review* by Wednesday.")
    add("- Tell me if any account above is already in your pipeline so I can exclude it.")
    return "\n".join(lines) + "\n"


def recommendation(hot: list[dict], with_dm: list[dict], signal_counts: Counter) -> str:
    if not hot:
        return (
            "Volume is too low to start sequences. I will widen the seed list from ~100 to ~300 companies "
            "and lower the posting window from 45 to 60 days, then re-score."
        )
    missing_dm = len(hot) - len(with_dm)
    top_signal = signal_counts.most_common(1)[0][0] if signal_counts else "hiring"
    if with_dm:
        parts = [
            f"Start outreach with the top {min(len(with_dm), 10)} accounts that already have a decision maker; "
            f"the {top_signal} signal is the most common, so lead the first line with it."
        ]
    else:
        parts = [
            f"Run the decision-maker search (VP Sales / Head of Growth / RevOps) on the top {min(len(hot), 10)} accounts first, "
            f"then send the drafted emails; the {top_signal} signal is the most common, so lead the first line with it."
        ]
    if with_dm and missing_dm:
        parts.append(f"{plural(missing_dm, 'hot account')} still {'has' if missing_dm == 1 else 'have'} no contact; I'll run a second people search on those.")
    return " ".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--current", default="data/clay_export.csv")
    parser.add_argument("--previous", default=None)
    parser.add_argument("--client", default="IntentSignal")
    parser.add_argument("--author", default="Jose (GTM Engineer)")
    parser.add_argument("--outdir", default="report/out")
    args = parser.parse_args()

    current = load(args.current)
    if not current:
        print(f"No rows found in {args.current}. Export the Clay table first (see clay/CLAY_TABLE_SETUP.md).")
        return 1
    report = build(current, load(args.previous), args.client, args.author)
    out = Path(args.outdir) / f"weekly_report_{date.today().isoformat()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(f"Report written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
