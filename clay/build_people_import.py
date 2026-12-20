"""Turn data/contacts.csv into a CSV ready to import as a "People" table in Clay.

Importing a CSV into Clay costs no credits. Each row carries the company domain,
so in Clay you can add a lookup column to the "signals" table and pull the
account's Final Score and Why Now next to every person.

Usage:
    python clay/build_people_import.py
Output (gitignored, it holds real names):
    data/clay_people_import.csv
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTACTS = ROOT / "data" / "contacts.csv"
EXPORT = ROOT / "data" / "clay_export.csv"
OUT = ROOT / "data" / "clay_people_import.csv"

COLUMNS = [
    "Company Domain", "Company", "Final Score", "Full Name", "First Name", "Last Name",
    "Job Title", "LinkedIn URL", "Email (guess)", "Email Status", "Source",
]


def main() -> None:
    accounts = {}
    with EXPORT.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            accounts[r["company_slug"]] = r

    rows = []
    with CONTACTS.open(newline="", encoding="utf-8") as f:
        for c in csv.DictReader(f):
            name = (c.get("name") or "").strip()
            if not name:
                continue
            acc = accounts.get(c["company_slug"], {})
            first, _, last = name.partition(" ")
            rows.append({
                "Company Domain": acc.get("company_domain") or acc.get("domain") or "",
                "Company": acc.get("company_name") or c["company_slug"],
                "Final Score": acc.get("final_score", ""),
                "Full Name": name,
                "First Name": first,
                "Last Name": last,
                "Job Title": c.get("title", ""),
                "LinkedIn URL": c.get("linkedin", ""),
                "Email (guess)": c.get("email", ""),
                "Email Status": c.get("email_status") or "pattern guess, unverified",
                "Source": c.get("source_note", ""),
            })

    rows.sort(key=lambda r: -float(r["Final Score"] or 0))
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} people to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
