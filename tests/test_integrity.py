"""Negative controls for publication links, screening and individual review."""
import csv
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import survey
from common import dedup_key
from integrity import change_signals
from merge_dedup import merge
from reconcile import reconcile


class Integrity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.w = dict(id="w", title="Regional employment in rural labour markets", doi="10.1010/main",
                      verification="published_verified", reading_depth="abstract")
        self.rows = [dict(self.w), dict(title="Rainfall", doi="10.1010/rain"),
                     dict(title="Cloud types", doi="10.1010/cloud")]
        self.source = dict(url="https://example.org/record", checked="2025-06-01", note="Appendix A")
        self.review = dict(resources={"w": dict(status="na", note="Comment based on public records")})
        self.analysis = dict(claims=[dict(text="Employment increased", evidence=[
            dict(work="w", level="abstract", finding="A change", chart=dict(rows=[["A", 2]]))])])
        self.meta = dict(review_required=True)
        self.sheet()

    def sheet(self, keys=None, decisions=("1", "0", "0"), reasons=("", "Weather", "Clouds")):
        if keys is None:
            keys = [dedup_key(r) for r in self.rows]
        with (self.p/"screening.csv").open("w", encoding="utf-8", newline="") as f:
            out = csv.writer(f)
            out.writerow(["key", "include", "reason"])
            out.writerows(zip(keys, decisions, reasons))

    def result(self):
        survey.write_jsonl(self.p/"candidates.jsonl", self.rows)
        for stem, data in (("analysis", self.analysis), ("review", self.review), ("meta", self.meta)):
            survey.save(self.p/(stem+".json"), data)
        return reconcile(self.p, [self.w], [])

    def errors(self):
        return "\n".join(self.result()["issues"])

    def test_excluded_notice_binds_corrected_evidence_and_chart(self):
        self.rows[1]["title"] = "Author Correction: Regional employment in rural labor markets"
        self.w["verification"] = "corrected"
        result = self.result()
        row, = result["changes"]
        self.assertEqual(row["affected"], ["claims/0"])
        self.assertIn("review.changes", result["issues"][0])
        decision = dict(self.source, effect="corrected", fingerprint=row["fingerprint"])
        self.review["changes"] = {"w": {row["key"]: decision}}
        self.assertFalse(self.errors())
        self.analysis["claims"][0]["evidence"][0]["chart"]["rows"][0][1] = 3
        self.assertIn("fingerprint changed", self.errors())

    def test_identifier_and_multilingual_notices(self):
        w = dict(id="a", pmid="12345", title="古代河流与城址变迁")
        for row in (dict(title="勘误：古代河流与城址变迁"),
                    dict(title="Correction to 古代河流与城址变迁"),
                    dict(title="Unrelated title", review_alerts=[dict(type="ErratumFor", pmid="12345")])):
            self.assertIn(("a", dedup_key(row)), change_signals([w], [row]))
        self.assertFalse(change_signals([w], [dict(title="勘误：港口与航线")]))
        self.rows[2]["review_alerts"] = [dict(type="RetractionOf", doi=self.w["doi"])]
        change, = self.result()["changes"]
        decision = dict(self.source, effect="unchanged", fingerprint=change["fingerprint"])
        self.review["changes"] = {"w": {change["key"]: decision}}
        self.assertIn("resolve the retraction", self.errors())
        decision["effect"] = "retracted"
        self.assertIn("verification=retracted", self.errors())

    def test_preprint_upgrade_and_alert_preservation(self):
        self.w.update(verification="preprint", doi="10.1101/2024.01.01.123456")
        self.rows[0].update(doi=self.w["doi"], published="10.1010/article")
        self.sheet()
        self.assertIn("version_check", self.errors())
        self.w["version_check"] = self.source
        self.assertIn("publication doi:10.1010/article", self.errors())
        self.w.update(verification="published_verified", preprint_doi=self.w["doi"], doi="10.1010/article")
        self.assertFalse(self.errors())
        pre = dict(self.rows[0], is_preprint=True, review_alerts=[dict(type="Editorial concern")])
        file = self.p/"records.jsonl"
        survey.write_jsonl(file, [pre, dict(self.w, venue="Journal", is_preprint=False)])
        merged, = merge([str(file)])
        self.assertEqual(merged["review_alerts"], pre["review_alerts"])

    def test_membership_duplicates_subset_and_counts(self):
        self.assertFalse(self.errors())
        self.sheet(keys=["doi:10.1010/main"]*3)
        self.assertIn("duplicate", self.errors())
        self.sheet(decisions=("0", "1", "0"), reasons=("Other", "", "Clouds"))
        self.assertIn("one distinct included", self.errors())
        self.sheet(decisions=("1", "1", "0"))
        self.assertIn("selection_note", self.errors())
        self.review["selection_note"] = "Only historical records are profiled individually"
        self.assertFalse(self.errors())
        self.analysis["flow"] = {"included": 1}
        self.assertIn("analysis.flow.included", self.errors())

    def test_bulk_exclusions_require_a_real_example(self):
        self.sheet(reasons=("", "  ", "Clouds"))
        self.assertIn("without reasons", self.errors())
        self.sheet(reasons=("", "Atmospheric", "Atmospheric"))
        rule = dict(criterion="No employment outcome", sample="doi:10.1010/main", why="Rainfall only")
        self.review["exclusion_rules"] = {"Atmospheric": rule}
        self.assertIn("checked example", self.errors())
        rule["sample"] = "doi:10.1010/rain"
        self.assertFalse(self.errors())

    def test_raw_pool_rechecked_and_hidden_alert_recovered(self):
        q = dict(source="local", file="records.json")
        survey.save(self.p/"plan.json", dict(mode="standard", queries=[q]))
        path, state = survey.paths(self.p, q, "standard")
        path.parent.mkdir(parents=True)
        raw = [dict(r) for r in self.rows]
        raw[0]["review_alerts"] = [dict(type="retraction_flag")]
        survey.write_jsonl(path, raw)
        survey.save(state, dict(status="success", count=len(raw), hash=survey.digest(path.read_bytes())))
        self.assertIn("retraction_flag", self.errors())
        self.rows[2]["doi"] = "10.1010/extra"
        self.sheet()
        self.assertIn("untracked candidates", self.errors())
        path.write_bytes(path.read_bytes()+b"\n")
        self.assertIn("changed search batches", self.errors())

    def test_checked_unknowns_and_depth(self):
        self.meta.update(require_location_review=True, location_policy="First affiliation")
        self.w["location"] = dict(basis="No affiliation in the record", checked="2025-01-01")
        self.review["resources"]["w"]["status"] = "unknown"
        self.w.pop("reading_depth")
        errors = self.errors()
        for token in ("institution", "reading_depth", "unknown resource"):
            self.assertIn(token, errors)
        self.w["location"]["url"] = self.source["url"]
        self.review["resources"]["w"].update(self.source)
        self.w["reading_depth"] = "abstract"
        self.analysis["claims"][0]["evidence"][0]["level"] = "full_text"
        self.assertIn("exceeds", self.errors())
        self.w["reading_depth"] = "excerpt"
        self.assertFalse(self.errors())
        self.w["location"].update(status="na", url="", basis="Anonymous archive")
        self.assertFalse(self.errors())


if __name__ == "__main__":
    unittest.main()
