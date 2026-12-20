"""Build app/data.js, the public data snapshot the web app reads.

    python app/build_data.py                         # from data/clay_export.csv
    python app/build_data.py --src data/sample_clay_export.csv

The Clay export holds real people (names, LinkedIn URLs), so it stays out of git.
This script keeps only what is safe to publish: company-level signals, scores,
the decision maker's *title*, and the email draft with any personal name removed.
In the app, "Load Clay export" reads the full CSV in your own browser to show names.
"""
import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

NAMES = {
    "customerio": "Customer.io", "cockroachlabs": "Cockroach Labs", "loopreturns": "Loop Returns",
    "motherduck": "MotherDuck", "posthog": "PostHog", "clickhouse": "ClickHouse",
    "aftership": "AfterShip", "secureframe": "Secureframe", "storyblok": "Storyblok",
}


def split(value: str, sep: str = ";") -> list[str]:
    return [v.strip() for v in (value or "").split(sep) if v.strip()]


def num(value: str) -> int:
    try:
        return round(float(value))
    except (TypeError, ValueError):
        return 0


def display_name(slug: str) -> str:
    return NAMES.get(slug, slug[:1].upper() + slug[1:])


def scrub(text: str, person: str) -> str:
    """Remove the decision maker's name from a draft so the public copy has none."""
    for part in split(person, " "):
        if len(part) > 2:
            text = re.sub(rf"\b{re.escape(part)}\b", "there" if text.startswith("Hi") else "", text)
    return re.sub(r"^Hi there( there)*,", "Hi there,", text)


def build(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        person = r.get("decision_maker_name", "")
        out.append({
            "slug": r["company_slug"],
            "name": display_name(r["company_slug"]),
            "domain": r.get("company_domain") or f"{r['company_slug']}.com",
            "board": r.get("job_board", ""),
            "score": num(r.get("final_score") or r.get("pre_score")),
            "fit": num(r.get("fit_score")),
            "signal": num(r.get("pre_score")),
            "roles": split(r.get("signal_types")),
            "gtmOpen": num(r.get("gtm_jobs_open")),
            "gtm14d": num(r.get("gtm_jobs_last_14d")),
            "totalOpen": num(r.get("total_jobs_open")),
            "topJob": r.get("top_job_title", "").strip(),
            "topJobUrl": r.get("top_job_url", ""),
            "location": r.get("top_job_location", ""),
            "newest": r.get("newest_posting", ""),
            "titles": [t.strip() for t in split(r.get("all_gtm_titles"), "|")],
            "whyNow": r.get("why_now", "").strip(),
            "reason": r.get("reason", "").strip(),
            "flags": split(r.get("signal_flags")),
            "evidence": split(r.get("why_flagged")),
            "tools": split(r.get("tools_mentioned")),
            "regions": split(r.get("hiring_regions")),
            "dmTitle": r.get("decision_maker_title", "").strip(),
            "hasDm": bool(person.strip()),
            "email": scrub(r.get("email_draft", "").strip(), person),
            "isNew": (r.get("new_since_last_run") or "").lower() in {"yes", "true", "1", "new"},
            # Set by clay/normalize_export.py when a newer capture refreshed the signal columns.
            "clayScore": num(r.get("clay_final_score")) or None,
            "whyNowDate": r.get("why_now_date", ""),
            "inLatest": (r.get("in_latest_capture") or "yes").lower() != "no",
        })
    return sorted(out, key=lambda a: -a["score"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT / "data" / "clay_export.csv"))
    ap.add_argument("--out", default=str(ROOT / "app" / "data.js"))
    ap.add_argument("--private", action="store_true",
                    help="also embed data/contacts.csv (names, emails) -> app/data.private.js, never commit it")
    args = ap.parse_args()
    if args.private and args.out.endswith("data.js"):
        args.out = args.out[:-len("data.js")] + "data.private.js"

    src = Path(args.src)
    if not src.exists():
        src = ROOT / "data" / "sample_clay_export.csv"
        print(f"No Clay export found, using {src.name} (fictional sample)")
    rows = list(csv.DictReader(src.open(encoding="utf-8-sig")))
    accounts = build(rows)
    captured = next((r.get("captured_at") for r in rows if r.get("captured_at")), str(date.today()))
    channels = ROOT / "data" / "company_channels.csv"
    if channels.exists():
        ch = {c["company_slug"]: c for c in csv.DictReader(channels.open(encoding="utf-8-sig"))}
        for a in accounts:
            c = ch.get(a["slug"])
            if c:
                a["inbox"] = {"email": c["inbox"], "area": c["inbox_area"], "status": c["inbox_status"],
                              "source": c["inbox_source"], "note": c["inbox_note"]}
    if args.private:
        contacts = ROOT / "data" / "contacts.csv"
        people = {}
        for c in csv.DictReader(contacts.open(encoding="utf-8-sig")):
            if c.get("name") and c["name"] != "NOT FOUND":
                people.setdefault(c["company_slug"], []).append({
                    "name": c["name"], "title": c.get("title", ""), "email": c.get("email", ""),
                    "emailStatus": c.get("email_status", ""), "phone": c.get("phone", ""),
                    "linkedin": c.get("linkedin", ""), "source": c.get("source_url", ""),
                    "sourceNote": c.get("source_note", ""),
                })
        for a in accounts:
            if a["slug"] in people:
                a["people"] = people[a["slug"]]
                a["hasDm"] = True
    payload = {"capturedAt": captured, "source": src.name, "private": args.private, "accounts": accounts}
    header = (
        ("// Generated by app/build_data.py --private. PRIVATE: contains names and emails. Never commit.\n"
         if args.private else
         "// Generated by app/build_data.py. Public snapshot: no personal names or contact details.\n"))
    Path(args.out).write_text(
        header + f"window.SIGNAL_DATA = {json.dumps(payload, indent=1, ensure_ascii=False)};\n",
        encoding="utf-8",
    )
    print(f"Wrote {args.out}: {len(accounts)} accounts from {src.name}")


if __name__ == "__main__":
    main()
