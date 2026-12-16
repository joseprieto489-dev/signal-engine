"""Capture hiring signals from public job boards (Greenhouse, Lever, Ashby).

Why hiring is a signal for IntentSignal: a company that is hiring SDRs, BDRs,
RevOps or GTM Engineers is investing in outbound right now. That is the moment
an agency that builds signal-based lead systems in Clay is most useful.

Usage:
    python signals/capture_signals.py
    python signals/capture_signals.py --seed data/seed_companies.txt --out data/signals.csv --days 45

Output: one row per company with at least one matching job, ready to import into Clay.
Only the Python standard library is used, so there is nothing to install.
"""

from __future__ import annotations

import argparse
import csv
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


def fetch_greenhouse(slug: str) -> list[dict] | None:
    data = http_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs")
    if not isinstance(data, dict) or "jobs" not in data:
        return None
    return [
        {
            "title": j.get("title", ""),
            "url": j.get("absolute_url", ""),
            "location": (j.get("location") or {}).get("name", ""),
            "posted": parse_date(j.get("updated_at")),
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


def pre_score(matches: list[dict], total_jobs: int) -> int:
    """0-100 score before Clay: role weight + volume of GTM hiring + company size fit.

    IntentSignal sells to B2B SaaS with $3M-$200M revenue (roughly 25-1000 employees).
    Open-job count is a rough size proxy: 5-80 open jobs fits; 150+ usually means an
    enterprise that already has an in-house outbound team, so it loses points.
    """
    role_points = sum(sorted({m["weight"] for m in matches}, reverse=True)[:3])
    volume_points = min(len(matches) * 5, 25)
    if 5 <= total_jobs <= 80:
        size_points = 15
    elif total_jobs <= 150:
        size_points = 5
    else:
        size_points = -15
    return max(0, min(role_points + volume_points + size_points, 100))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", default="data/seed_companies.txt")
    parser.add_argument("--out", default="data/signals.csv")
    parser.add_argument("--days", type=int, default=45, help="only count jobs posted in the last N days")
    args = parser.parse_args()

    slugs = [
        line.strip()
        for line in Path(args.seed).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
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
            rows.append(
                {
                    "company_slug": slug,
                    "job_board": result["board"],
                    "signal_types": "; ".join(sorted({m["signal"] for m in matches})),
                    "gtm_jobs_open": len(matches),
                    "total_jobs_open": result["total_jobs"],
                    "top_job_title": top["title"],
                    "top_job_url": top["url"],
                    "top_job_location": top["location"],
                    "newest_posting": newest.date().isoformat() if newest else "",
                    "all_gtm_titles": " | ".join(m["title"] for m in matches[:8]),
                    "pre_score": pre_score(matches, result["total_jobs"]),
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

    print(f"\n{len(rows)} companies with GTM hiring signals -> {out}")
    if missing:
        print(f"{len(missing)} slugs had no public board: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
