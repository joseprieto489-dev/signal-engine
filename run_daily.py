"""One command for the daily run.

    python run_daily.py                       # capture signals, then outbox + report from the last Clay export
    python run_daily.py --clay-export PATH    # also normalize a fresh Clay CSV export first
    python run_daily.py --skip-capture        # reuse today's signals.csv

Steps:
  1. signals/capture_signals.py  -> data/signals.csv (+ data/history/ snapshot, new_since_last_run)
  2. (manual, in Clay) import signals.csv, let the AI and people columns run, export CSV
  3. clay/normalize_export.py    -> data/clay_export.csv (signal columns merged in)
  4. outreach/build_outbox.py    -> outreach/out/ drafts (dry run, nothing is sent)
  5. report/weekly_report.py     -> report/out/weekly_report_<date>.md
  6. app/build_data.py           -> app/data.js (public snapshot for the web app)
"""
import argparse
import subprocess
import sys
from pathlib import Path


def run(step: str, args: list[str]) -> None:
    print(f"\n=== {step} ===", flush=True)
    result = subprocess.run([sys.executable, *args])
    if result.returncode != 0:
        sys.exit(f"Step failed: {step}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clay-export", help="path to a raw Clay CSV export to normalize first")
    ap.add_argument("--skip-capture", action="store_true")
    args = ap.parse_args()

    if not args.skip_capture:
        run("1. Capture hiring signals", ["signals/capture_signals.py"])
    if args.clay_export:
        run("3. Normalize Clay export", ["clay/normalize_export.py", args.clay_export])
    elif Path("data/clay_raw_export.csv").exists():
        run("3. Re-merge latest signals into the Clay export", ["clay/normalize_export.py", "data/clay_raw_export.csv"])
    if not Path("data/clay_export.csv").exists():
        print("\nNo Clay export yet: import data/signals.csv into Clay, export it, and run again with --clay-export.")
        return
    run("4. Build today's outbox (dry run)", ["outreach/build_outbox.py"])
    run("5. Write the client report", ["report/weekly_report.py", "--current", "data/clay_export.csv"])
    run("6. Refresh the web app data", ["app/build_data.py"])
    print("\nDone. Open app/index.html (or run python -m http.server and go to /app/) to review accounts.")


if __name__ == "__main__":
    main()
