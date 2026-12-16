"""Normalize a raw Clay CSV export into data/clay_export.csv.

Clay exports columns with their display names ("Final Score", "Cold Email Generation").
The report and the dashboard expect snake_case names. This script maps one to the other,
adds a default status, and sorts by final score.

Usage:
    python clay/normalize_export.py path/to/signals-Default-view-export.csv
    python clay/normalize_export.py export.csv --out data/clay_export.csv
"""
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

    # Merge the newest signal columns (why_flagged, tools, regions...) so the report and
    # dashboard show them even if the Clay table was built from an older capture.
    merge_cols = ["signal_flags", "signal_count", "why_flagged", "tools_mentioned",
                  "hiring_regions", "gtm_jobs_last_14d", "new_since_last_run"]
    if Path(args.signals).exists():
        with open(args.signals, newline="", encoding="utf-8-sig") as f:
            latest = {r["company_slug"]: r for r in csv.DictReader(f)}
        for r in out_rows:
            src = latest.get(r.get("company_slug", ""), {})
            for col in merge_cols:
                if not r.get(col) and src.get(col):
                    r[col] = src[col]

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
