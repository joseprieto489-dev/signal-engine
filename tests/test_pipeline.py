"""Fast checks for the Signal Engine pipeline. Standard library only.

    python -m unittest discover -s tests -v
"""
import csv
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROLE_INBOX = r"^(sales|partnerships?|partners|info|hello|hi|contact|getstarted|support|team|marketing|press|growth|demo|business|bd|enterprise|inquiries|privacy|security|legal|careers|jobs|sellers|win|hey)$"


def load_module(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


normalize = load_module("clay/normalize_export.py", "normalize_export")
weekly = load_module("report/weekly_report.py", "weekly_report")


def read_data_js(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


class RefreshTest(unittest.TestCase):
    def test_latest_capture_wins_and_score_is_recomputed(self):
        rows = [{"company_slug": "acme", "fit_score": "80", "pre_score": "100", "final_score": "88",
                 "newest_posting": "2026-11-01", "captured_at": "2026-12-01", "why_now": "old text"}]
        latest = {"acme": {"company_slug": "acme", "pre_score": "50", "newest_posting": "2026-12-18",
                           "gtm_jobs_last_14d": "3", "captured_at": "2026-12-20"}}
        normalize.refresh(rows, latest)
        r = rows[0]
        self.assertEqual(r["pre_score"], "50")
        self.assertEqual(r["newest_posting"], "2026-12-18")
        self.assertEqual(r["final_score"], str(round(0.6 * 80 + 0.4 * 50)))
        self.assertEqual(r["clay_final_score"], "88")
        self.assertEqual(r["why_now_date"], "2026-12-01")
        self.assertEqual(r["captured_at"], "2026-12-20")
        self.assertEqual(r["in_latest_capture"], "yes")
        self.assertEqual(r["why_now"], "old text")  # Clay's AI text is kept

    def test_company_missing_from_capture_is_marked(self):
        rows = [{"company_slug": "gone", "fit_score": "70", "pre_score": "40", "captured_at": "2026-12-01"}]
        normalize.refresh(rows, {"other": {"company_slug": "other", "captured_at": "2026-12-20"}})
        self.assertEqual(rows[0]["in_latest_capture"], "no")
        self.assertEqual(rows[0]["gtm_jobs_last_14d"], "0")


class FreshnessTest(unittest.TestCase):
    def test_half_life(self):
        age, f = weekly.freshness({"captured_at": "2026-12-31", "newest_posting": "2026-12-01"})
        self.assertEqual(age, 30)
        self.assertAlmostEqual(f, 0.5)
        self.assertEqual(weekly.freshness({"captured_at": "2026-12-01", "newest_posting": "2026-12-01"}), (0, 1.0))

    def test_ended_signal(self):
        self.assertEqual(weekly.freshness({"in_latest_capture": "no"}), (None, 0.0))


class PublicDataTest(unittest.TestCase):
    """app/data.js is public: it must never hold names, personal emails or LinkedIn profiles."""

    def setUp(self):
        self.data = read_data_js(ROOT / "app" / "data.js")

    def test_marked_public(self):
        self.assertFalse(self.data["private"])
        self.assertTrue(self.data["accounts"])

    def test_no_personal_fields(self):
        raw = json.dumps(self.data)
        self.assertNotIn("linkedin.com/in/", raw)
        for a in self.data["accounts"]:
            self.assertNotIn("people", a)
            self.assertNotIn("dmName", a)
            # Only role inboxes (sales@, partnerships@...) may appear, never a person's address.
            for email in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", json.dumps(a)):
                self.assertRegex(email.split("@")[0].lower(), ROLE_INBOX, f"{a['slug']}: {email} looks personal")

    def test_scores_in_range(self):
        for a in self.data["accounts"]:
            for k in ("score", "fit", "signal"):
                self.assertTrue(0 <= a[k] <= 100, f"{a['slug']} {k}={a[k]}")


class BuildDataTest(unittest.TestCase):
    def test_sample_build_scrubs_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "data.js"
            subprocess.run([sys.executable, str(ROOT / "app" / "build_data.py"),
                            "--src", str(ROOT / "data" / "sample_clay_export.csv"), "--out", str(out)],
                           check=True, capture_output=True)
            data = read_data_js(out)
            with (ROOT / "data" / "sample_clay_export.csv").open(encoding="utf-8-sig") as f:
                people = {r["decision_maker_name"] for r in csv.DictReader(f) if r.get("decision_maker_name")}
            raw = json.dumps(data)
            for p in people:
                self.assertNotIn(p, raw)


if __name__ == "__main__":
    unittest.main()
