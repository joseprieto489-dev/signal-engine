"""Capture hiring signals from public job boards (Greenhouse, Lever, Ashby).

Why hiring is a signal for IntentSignal: a company that is hiring SDRs, BDRs,
RevOps or GTM Engineers is investing in outbound right now. That is the moment
an agency that builds signal-based lead systems in Clay is most useful.

Usage:
    python signals/capture_signals.py
    python signals/capture_signals.py --seed data/seed_companies.txt --out data/signals.csv --days 45

Besides the job title, the script reads each GTM job description for extra signals
(outbound from scratch, outbound motion, sales tools, regional expansion) and explains
every flag in plain English in the why_flagged column. Each run is saved in data/history/
so the next run can mark companies that are new since last time.

Output: one row per company with at least one matching job, ready to import into Clay.
Only the Python standard library is used, so there is nothing to install.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Roles that mean "this company is building or scaling outbound".
# Each pattern has a weight used for a simple pre-score before Clay.
ROLE_PATTERNS: list[tuple[str, re.Pattern[str], int]] = [
    ("GTM Engineer", re.compile(r"\bgtm engineer|go[- ]to[- ]market engineer|growth engineer", re.I), 30),
    ("RevOps", re.compile(r"\brev(enue)?\s?ops|revenue operations|sales operations|sales ops", re.I), 25),
    ("SDR/BDR", re.compile(r"\b(sdr|bdr)\b|sales development|business development rep", re.I), 20),
    ("Demand Gen", re.compile(r"demand gen|growth market|lifecycle market|abm", re.I), 15),
    ("Sales Leadership", re.compile(r"(head|vp|director) of (sales|revenue|growth)|chief revenue", re.I), 20),
    ("Account Executive", re.compile(r"account executive", re.I), 5),
]

USER_AGENT = "signal-engine/1.0 (portfolio project)"


def http_json(url: str) -> object | None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None


def parse_date(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):  # Lever uses epoch milliseconds
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def strip_html(value: str) -> str:
    """Greenhouse returns escaped HTML: unescape it, then drop the tags."""
    text = html.unescape(html.unescape(value or ""))
    return re.sub(r"<[^>]+>", " ", text)


def fetch_greenhouse(slug: str) -> list[dict] | None:
    data = http_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    if not isinstance(data, dict) or "jobs" not in data:
        return None
    return [
        {
            "title": j.get("title", ""),
            "url": j.get("absolute_url", ""),
            "location": (j.get("location") or {}).get("name", ""),
            # updated_at changes on any bulk edit; first_published is the real posting date.
            "posted": parse_date(j.get("first_published") or j.get("updated_at")),
            "text": strip_html(j.get("content", "")),
        }
        for j in data["jobs"]
    ]


def fetch_lever(slug: str) -> list[dict] | None:
    data = http_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    if not isinstance(data, list):
        return None
    return [
        {
            "title": j.get("text", ""),
            "url": j.get("hostedUrl", ""),
            "location": (j.get("categories") or {}).get("location", ""),
            "posted": parse_date(j.get("createdAt")),
            "text": " ".join(
                [j.get("descriptionPlain", ""), j.get("additionalPlain", "")]
                + [strip_html(x.get("content", "")) for x in j.get("lists") or []]
            ),
        }
        for j in data
    ]


def fetch_ashby(slug: str) -> list[dict] | None:
    data = http_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    if not isinstance(data, dict) or "jobs" not in data:
        return None
    return [
        {
            "title": j.get("title", ""),
            "url": j.get("jobUrl", ""),
            "location": j.get("location", ""),
            "posted": parse_date(j.get("publishedAt")),
            "text": j.get("descriptionPlain", ""),
        }
        for j in data["jobs"]
    ]


FETCHERS = [("greenhouse", fetch_greenhouse), ("lever", fetch_lever), ("ashby", fetch_ashby)]


def classify(title: str) -> tuple[str, int] | None:
    for label, pattern, weight in ROLE_PATTERNS:
        if pattern.search(title):
            return label, weight
    return None


def capture(slug: str, since: datetime) -> dict | None:
    for board, fetch in FETCHERS:
        jobs = fetch(slug)
        if jobs is None:
            continue
        matches = []
        for job in jobs:
            hit = classify(job["title"])
            if not hit:
                continue
            if job["posted"] and job["posted"] < since:
                continue
            matches.append({**job, "signal": hit[0], "weight": hit[1]})
        return {"slug": slug, "board": board, "total_jobs": len(jobs), "matches": matches}
    return None


VELOCITY_DAYS = 14  # "hiring velocity" window
VELOCITY_MIN_JOBS = 2  # GTM jobs in the window needed for the bonus
VELOCITY_POINTS = 10


def count_recent(matches: list[dict], days: int = VELOCITY_DAYS) -> int:
    """GTM jobs posted in the last N days. Jobs without a date are not counted."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    return sum(1 for m in matches if m["posted"] and m["posted"] >= cutoff)


# --- Signals read from the job descriptions -------------------------------------
# Each signal adds points and one plain-English reason to why_flagged.

SCRATCH_PATTERN = re.compile(
    r"first (sdr|bdr|sales hire|sales development)|founding (sdr|bdr|ae|account executive|gtm|sales)"
    r"|build (out )?(our|the) (outbound|sales development|sdr|bdr) (motion|team|function)"
    r"|\b0\s?(to|-|→)\s?1\b|zero to one|build(ing)? (the|our) (outbound|sales) playbook",
    re.I,
)
OUTBOUND_PATTERN = re.compile(
    r"\boutbound\b|cold (call|email|outreach)|prospecting|pipeline generation|book(ing)? meetings", re.I
)
# Outbound tools: if a company already pays for these, it runs (or wants) an outbound motion.
OUTBOUND_TOOLS = ["Clay", "Apollo", "Outreach", "Salesloft", "Instantly", "Smartlead", "lemlist",
                  "ZoomInfo", "Lusha", "Seamless", "Cognism", "6sense", "Bombora"]
OTHER_TOOLS = ["Salesforce", "HubSpot", "Gong", "Chorus", "Marketo", "Pardot", "LinkedIn Sales Navigator"]
REGIONS = {
    "EMEA": re.compile(r"emea|europe|\buk\b|united kingdom|london|germany|berlin|munich|dach|france|paris"
                       r"|netherlands|amsterdam|benelux|spain|madrid|ireland|dublin|nordics|stockholm|israel", re.I),
    "APAC": re.compile(r"apac|asia|australia|sydney|singapore|japan|tokyo|india|bangalore|new zealand", re.I),
    "LATAM": re.compile(r"latam|latin america|brazil|são paulo|sao paulo|mexico|colombia|bogot|argentina", re.I),
    "North America": re.compile(r"\bus\b|usa|united states|north america|canada|toronto|new york|nyc|san francisco"
                                r"|remote.{0,5}(us|usa)", re.I),
}

SCRATCH_POINTS = 10   # building outbound from zero: the best moment for an agency
OUTBOUND_POINTS = 5   # descriptions talk about outbound / prospecting / booking meetings
OUTBOUND_MIN_MENTIONS = 5  # one passing mention is common; 5+ means outbound is core to the role
TOOLS_POINTS = 5      # already pays for outbound tools
EXPANSION_POINTS = 5  # hiring GTM in 2+ regions = new markets that need pipeline
LEADER_REASON = "a new sales leader is coming in and will want early pipeline wins"


def find_tools(text: str) -> list[str]:
    return [t for t in OUTBOUND_TOOLS + OTHER_TOOLS if re.search(rf"\b{re.escape(t)}\b", text)]


def description_signals(matches: list[dict], recent_jobs: int, slug: str = "") -> dict:
    """Read the GTM job descriptions and locations; return flags, points and reasons."""
    text = " ".join(m.get("text", "") for m in matches)
    tools = [t for t in find_tools(text) if t.lower() != slug.lower()]  # a vendor's own product isn't a signal
    regions = sorted({r for m in matches for r, pat in REGIONS.items() if pat.search(m.get("location", "") or "")})
    flags, reasons, points = [], [], 0

    if recent_jobs >= VELOCITY_MIN_JOBS:
        flags.append("velocity")
        reasons.append(f"{recent_jobs} GTM roles posted in the last {VELOCITY_DAYS} days")
        points += VELOCITY_POINTS
    scratch = SCRATCH_PATTERN.search(text)
    if scratch:
        flags.append("outbound_from_scratch")
        reasons.append(f'a job post says "{scratch.group(0).strip()}", so outbound is being built from zero')
        points += SCRATCH_POINTS
    outbound_hits = len(OUTBOUND_PATTERN.findall(text))
    if outbound_hits >= OUTBOUND_MIN_MENTIONS:
        flags.append("outbound_motion")
        reasons.append(f"job posts mention outbound or prospecting {outbound_hits} times")
        points += OUTBOUND_POINTS
    outbound_tools = [t for t in tools if t in OUTBOUND_TOOLS]
    if outbound_tools:
        flags.append("outbound_tools")
        reasons.append(f"already uses outbound tools ({', '.join(outbound_tools[:4])})")
        points += TOOLS_POINTS
    if len(regions) >= 2:
        flags.append("expansion")
        reasons.append(f"hiring GTM in {len(regions)} regions ({', '.join(regions)})")
        points += EXPANSION_POINTS
    if any(m["signal"] == "Sales Leadership" for m in matches):
        flags.append("new_sales_leader")
        reasons.append(LEADER_REASON)  # already weighted as a role, so no extra points

    return {
        "flags": flags,
        "points": points,
        "why": "; ".join(reasons),
        "tools": tools,
        "regions": regions,
    }


def pre_score(matches: list[dict], total_jobs: int, recent_jobs: int = 0, bonus_points: int | None = None) -> int:
    """0-100 score before Clay: role weight + volume of GTM hiring + company size fit + hiring velocity.

    IntentSignal sells to B2B SaaS with $3M-$200M revenue (roughly 25-1000 employees).
    Open-job count is a rough size proxy: 5-80 open jobs fits; 150+ usually means an
    enterprise that already has an in-house outbound team, so it loses points.
    Hiring velocity: 2+ GTM jobs posted in the last 14 days means outbound is being built now.

    The raw points are rescaled to 0-100 (instead of capped at 100) so that strong
    companies don't all tie at 100 and every signal still moves the ranking.
    """
    role_points = sum(sorted({m["weight"] for m in matches}, reverse=True)[:3])
    volume_points = min(len(matches) * 5, 25)
    if 5 <= total_jobs <= 80:
        size_points = 15
    elif total_jobs <= 150:
        size_points = 5
    else:
        size_points = -15
    if bonus_points is None:  # old behaviour: velocity only
        bonus_points = VELOCITY_POINTS if recent_jobs >= VELOCITY_MIN_JOBS else 0
    raw = role_points + volume_points + size_points + bonus_points
    return max(0, round(raw * 100 / MAX_RAW_POINTS))


# Best possible raw score: top 3 role weights + max volume + best size fit + every signal bonus.
MAX_RAW_POINTS = (
    sum(sorted((w for _, _, w in ROLE_PATTERNS), reverse=True)[:3]) + 25 + 15
    + VELOCITY_POINTS + SCRATCH_POINTS + OUTBOUND_POINTS + TOOLS_POINTS + EXPANSION_POINTS
)

# IntentSignal's current clients: never prospect them.
EXCLUDE = {"route", "gainsight", "upside", "clozd", "otter", "otterai", "bluecore"}
HISTORY_DIR = Path("data/history")


def previous_snapshot() -> set[str]:
    """Company slugs from the most recent earlier run, to flag what is new."""
    today = datetime.now(timezone.utc).date().isoformat()
    files = sorted(p for p in HISTORY_DIR.glob("signals_*.csv") if today not in p.name)
    if not files:
        return set()
    with files[-1].open(newline="", encoding="utf-8") as f:
        return {row["company_slug"] for row in csv.DictReader(f)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", default="data/seed_companies.txt")
    parser.add_argument("--out", default="data/signals.csv")
    parser.add_argument("--days", type=int, default=45, help="only count jobs posted in the last N days")
    args = parser.parse_args()

    slugs = [
        line.strip()
        for line in Path(args.seed).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#") and line.strip().lower() not in EXCLUDE
    ]
    seen_before = previous_snapshot()
    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    rows, missing = [], []

    for i, slug in enumerate(slugs, 1):
        result = capture(slug, since)
        if result is None:
            missing.append(slug)
            print(f"[{i}/{len(slugs)}] {slug}: no public job board found")
            continue
        matches = result["matches"]
        print(f"[{i}/{len(slugs)}] {slug} ({result['board']}): {len(matches)} GTM jobs of {result['total_jobs']}")
        if matches:
            matches.sort(key=lambda m: (-m["weight"], m["title"]))
            top = matches[0]
            newest = max((m["posted"] for m in matches if m["posted"]), default=None)
            recent = count_recent(matches)
            sig = description_signals(matches, recent, slug)
            rows.append(
                {
                    "company_slug": slug,
                    "job_board": result["board"],
                    "signal_types": "; ".join(sorted({m["signal"] for m in matches})),
                    "gtm_jobs_open": len(matches),
                    "gtm_jobs_last_14d": recent,
                    "total_jobs_open": result["total_jobs"],
                    "top_job_title": top["title"],
                    "top_job_url": top["url"],
                    "top_job_location": top["location"],
                    "newest_posting": newest.date().isoformat() if newest else "",
                    "all_gtm_titles": " | ".join(m["title"] for m in matches[:8]),
                    "signal_flags": "; ".join(sig["flags"]),
                    "signal_count": len(sig["flags"]),
                    "why_flagged": sig["why"],
                    "tools_mentioned": "; ".join(sig["tools"]),
                    "hiring_regions": "; ".join(sig["regions"]),
                    "new_since_last_run": "yes" if seen_before and slug not in seen_before else "",
                    "pre_score": pre_score(matches, result["total_jobs"], recent, sig["points"]),
                    "captured_at": datetime.now(timezone.utc).date().isoformat(),
                }
            )
        time.sleep(0.3)  # be polite to public APIs

    rows.sort(key=lambda r: -r["pre_score"])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if rows:
        with out.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        HISTORY_DIR.mkdir(parents=True, exist_ok=True)
        snapshot = HISTORY_DIR / f"signals_{datetime.now(timezone.utc).date().isoformat()}.csv"
        snapshot.write_bytes(out.read_bytes())

    print(f"\n{len(rows)} companies with GTM hiring signals -> {out}")
    if seen_before:
        new = [r["company_slug"] for r in rows if r["new_since_last_run"]]
        print(f"{len(new)} new since last run: {', '.join(new) or 'none'}")
    if missing:
        print(f"{len(missing)} slugs had no public board: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
