"""Build the daily outbox from the Clay export: the sending step, in dry-run mode.

Picks the hot accounts that are ready to contact (score at or above the threshold,
a named decision maker and an email draft), skips anyone already contacted, and writes:

  outreach/out/outbox_<date>.csv   one row per email, ready for review or a sequencer import
  outreach/out/eml/<company>.eml   one draft email per contact, openable in any mail app

Nothing is sent. Contacts are logged to outreach/contacted.csv only when you pass
--mark-sent after you have actually sent them, so tomorrow's run won't repeat them.

Usage:
    python outreach/build_outbox.py
    python outreach/build_outbox.py --threshold 60 --limit 10
    python outreach/build_outbox.py --mark-sent temporal,tines
"""
import argparse
import csv
from datetime import date
from email.message import EmailMessage
from pathlib import Path

OUT_DIR = Path("outreach/out")
CONTACTED = Path("outreach/contacted.csv")
SENDER = "Jose <you@example.com>"  # replace with your sending address when you go live


def to_int(value: object) -> int:
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return 0


def load_contacted() -> set[str]:
    if not CONTACTED.exists():
        return set()
    with open(CONTACTED, newline="", encoding="utf-8") as f:
        return {row["company_slug"] for row in csv.DictReader(f)}


def subject_for(row: dict) -> str:
    company = row.get("company_domain") or row["company_slug"]
    n = to_int(row.get("gtm_jobs_open"))
    roles = f"{n} GTM roles" if n > 1 else "a GTM role"
    return f"Pipeline while {company} hires {roles}"


def first_name(full_name: str) -> str:
    return full_name.split()[0] if full_name else ""


def personalize(body: str, name: str) -> str:
    """Clay drafts open with 'Hi there,'. Use the first name when we have one."""
    if name and body.lstrip().lower().startswith("hi there"):
        return body.replace("Hi there", f"Hi {name}", 1)
    return body


def build(export: str, threshold: int, limit: int) -> list[dict]:
    with open(export, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    done = load_contacted()
    ready = [
        r for r in rows
        if to_int(r.get("final_score")) >= threshold
        and r.get("decision_maker_name")
        and r.get("email_draft")
        and r["company_slug"] not in done
    ]
    ready.sort(key=lambda r: -to_int(r.get("final_score")))
    outbox = []
    for r in ready[:limit]:
        name = first_name(r["decision_maker_name"])
        outbox.append({
            "company_slug": r["company_slug"],
            "company_domain": r.get("company_domain", ""),
            "final_score": r.get("final_score", ""),
            "contact_name": r["decision_maker_name"],
            "contact_title": r.get("decision_maker_title", ""),
            "contact_linkedin": r.get("decision_maker_linkedin", ""),
            "contact_email": r.get("decision_maker_email", ""),  # empty until an email-finder column is added
            "subject": subject_for(r),
            "body": personalize(r["email_draft"], name),
            "signal": r.get("top_job_title", ""),
            "why_flagged": r.get("why_flagged", ""),
            "status": "draft",
        })
    return outbox


def write(outbox: list[dict]) -> Path:
    today = date.today().isoformat()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "eml").mkdir(exist_ok=True)
    csv_path = OUT_DIR / f"outbox_{today}.csv"
    if outbox:
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(outbox[0]))
            w.writeheader()
            w.writerows(outbox)
    for item in outbox:
        msg = EmailMessage()
        msg["From"] = SENDER
        msg["To"] = item["contact_email"] or f"{item['contact_name']} <email-not-found>"
        msg["Subject"] = item["subject"]
        msg["X-Unsent"] = "1"  # opens as an editable draft in Outlook and most mail apps
        msg.set_content(item["body"])
        (OUT_DIR / "eml" / f"{item['company_slug']}.eml").write_bytes(bytes(msg))
    return csv_path


def mark_sent(slugs: list[str]) -> None:
    new_file = not CONTACTED.exists()
    with open(CONTACTED, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["company_slug", "sent_on"])
        for slug in slugs:
            w.writerow([slug.strip(), date.today().isoformat()])
    print(f"Logged {len(slugs)} as contacted in {CONTACTED}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", default="data/clay_export.csv")
    ap.add_argument("--threshold", type=int, default=60)
    ap.add_argument("--limit", type=int, default=10, help="max emails per day")
    ap.add_argument("--mark-sent", default="", help="comma-separated company slugs you actually sent")
    args = ap.parse_args()

    if args.mark_sent:
        mark_sent([s for s in args.mark_sent.split(",") if s.strip()])
        return

    outbox = build(args.export, args.threshold, args.limit)
    if not outbox:
        print("Nothing ready: no new accounts above the threshold with a contact and a draft.")
        return
    path = write(outbox)
    print(f"DRY RUN: {len(outbox)} drafts written, nothing sent.")
    print(f"  Review: {path}")
    print(f"  Drafts: {OUT_DIR / 'eml'}")
    for item in outbox:
        print(f"  {item['final_score']:>3}  {item['company_domain'] or item['company_slug']:<20} {item['contact_name']} ({item['contact_title']})")


if __name__ == "__main__":
    main()
