"""Normalize a raw Clay CSV export into data/clay_export.csv.

Clay exports columns with their display names ("Final Score", "Cold Email Generation").
The report and the dashboard expect snake_case names. This script maps one to the other,
adds a default status, and sorts by final score.

Usage:
    python clay/normalize_export.py path/to/signals-Default-view-export.csv
    python clay/normalize_export.py export.csv --out data/clay_export.csv
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

CLAY_TO_CANONICAL = {
    "Final Score": "final_score",
    "Fit Score": "fit_score",
    "Why Now": "why_now",
    "Reason": "reason",
    "Risk": "risk",
    "Company Domain": "company_domain",
    "Employee Range": "employee_range",
    "Cold Email Generation": "email_draft",
    "Full Name": "decision_maker_name",
    "Name People": "decision_maker_name",
    "Title People": "decision_maker_title",
    "Url People": "decision_maker_linkedin",
    "Job Title": "decision_maker_title",
    "LinkedIn Profile": "decision_maker_linkedin",
}
DROP = {"Outbound Lead Fit", "Find contacts at company"}  # raw AI object column, its fields are already extracted


def first_line(email: str) -> str:
    lines = [l.strip() for l in email.splitlines() if l.strip()]
    body = [l for l in lines if not l.lower().startswith(("hi ", "hello", "hey"))]
    return body[0] if body else ""


# Columns that come from signals/capture_signals.py. Clay passes them through unchanged.
SIGNAL_COLS = ["job_board", "signal_types", "gtm_jobs_open", "gtm_jobs_last_14d", "total_jobs_open",
               "top_job_title", "top_job_url", "top_job_location", "newest_posting", "all_gtm_titles",
               "signal_flags", "signal_count", "why_flagged", "tools_mentioned", "hiring_regions",
               "new_since_last_run", "pre_score"]


def num(value: object) -> float | None:
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return None


def refresh(rows: list[dict], latest: dict[str, dict]) -> None:
    """Overwrite signal columns with the latest capture and recompute the final score.

    - why_now_date keeps the date Clay wrote its AI text, so the app can say how old it is.
    - A company missing from the latest capture has no open GTM roles now: it keeps its old
      signals (they decay in the app) and gets in_latest_capture = no.
    - final_score = 0.6 x fit + 0.4 x pre_score, the same formula as the Clay column.
    """
    if not latest:
        return
    run_date = max((r.get("captured_at") or "") for r in latest.values())
    for r in rows:
        r.setdefault("why_now_date", r.get("captured_at", ""))
        if not r.get("clay_final_score"):
            r["clay_final_score"] = r.get("final_score", "")
        src = latest.get(r.get("company_slug", ""))
        if src:
            for col in SIGNAL_COLS:
                if col in src:
                    r[col] = src[col]
            r["in_latest_capture"] = "yes"
        else:
            r["in_latest_capture"] = "no"
            r["gtm_jobs_last_14d"] = "0"
        r["captured_at"] = run_date
        fit, pre = num(r.get("fit_score")), num(r.get("pre_score"))
        if fit is not None and pre is not None:
            r["final_score"] = str(round(0.6 * fit + 0.4 * pre))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ap.add_argument("--out", default="data/clay_export.csv")
    ap.add_argument("--signals", default="data/signals.csv",
                    help="latest capture; its signal columns are merged in by company_slug")
    args = ap.parse_args()

    with open(args.export, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    out_rows = []
    for row in rows:
        new = {}
        for key, value in row.items():
            if key in DROP:
                continue
            new[CLAY_TO_CANONICAL.get(key, key)] = (value or "").strip()
        new.setdefault("status", "New")
        if new.get("email_draft") and not new.get("first_line"):
            new["first_line"] = first_line(new["email_draft"])
        out_rows.append(new)

    # Refresh the signal columns from the latest capture, so a daily run updates timing without
    # re-running Clay. Fresh capture values win; Clay's AI columns (fit, why now, email) are kept.
    if Path(args.signals).exists():
        with open(args.signals, newline="", encoding="utf-8-sig") as f:
            latest = {r["company_slug"]: r for r in csv.DictReader(f)}
        refresh(out_rows, latest)
    def score(r: dict) -> float:
        try:
            return float(r.get("final_score") or r.get("pre_score") or 0)
        except ValueError:
            return 0.0

    out_rows.sort(key=score, reverse=True)
    fields = list(dict.fromkeys(k for r in out_rows for k in r))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out_rows)
    print(f"Wrote {len(out_rows)} rows to {args.out}")


if __name__ == "__main__":
    main()
