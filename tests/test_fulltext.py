"""Offline handoff, PDF intake and versioned evidence review."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"scripts")]
import fulltext
import survey

SAMPLE = ROOT/"examples"/"agent-science-mini"


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.private = self.p/".survey"/"fulltext"
        for filename in (*fulltext.DOCUMENTS, "analysis.json", "fulltext_requests.json"):
            if (SAMPLE/filename).exists():
                shutil.copyfile(SAMPLE/filename, self.p/filename)
        self.works = survey.read(self.p/"works.json")
        self.articles = {w["id"]:w for w in self.works}
        self.baseline = (self.p/"analysis.json").read_bytes()

    def cli(self, command, *args, code=0):
        result = subprocess.run([sys.executable, "-B", ROOT/"survey.py", command, self.p,
                                 "--offline", "--no-map", *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout+result.stderr)
        return result.stdout+result.stderr

    def test_request(self):
        message = self.cli("request")
        self.assertIn("10.1038/s41586-025-09640-5", message)
        self.assertNotIn("10.1038/s41586-026-10644-y", message)
        sources = survey.read(self.p/"out/fulltext/sources.json")
        self.assertEqual(len(sources), 1)
        self.assertIn("PMC13345910", sources[0]["open_url"])
        self.assertEqual(len(survey.read(self.p/"out/fulltext/requests.json")), 1)
        self.assertFalse(self.private.exists())
        self.assertEqual((self.p/"analysis.json").read_bytes(), self.baseline)
        self.assertTrue(fulltext.csv_cell("  =SUM(A1)").startswith("'"))
        analysis = survey.read(self.p/"analysis.json")
        rows = fulltext.requested(self.works, analysis)
        self.assertTrue(any(not r["doi"] and r["url"] for r in rows))
        self.assertFalse(fulltext.requested(self.works, analysis, []))
        with self.assertRaises(ValueError):
            fulltext.requested(self.works, analysis, [dict(work="co-scientist", open_url="file:///test")])

    def test_wrong_edition_or_reference_is_not_a_match(self):
        w = self.articles["co-scientist"]
        self.assertEqual(fulltext.identify(w["title"]+"\nDOI:"+w["doi"], self.works),w["id"])
        late_doi = w["title"] + "\n" + "example "*700 + "\nhttps://doi.org/" + w["doi"]
        self.assertEqual(fulltext.identify(late_doi, self.works), w["id"])
        for header in (w["title"]+"\narXiv:2502.18864", "Other paper\n"+w["doi"],
                       w["title"]+"\nReferences\n"+w["doi"], w["title"]+"\n10.9999/other"):
            with self.assertRaises(ValueError):
                fulltext.identify(header,self.works)
        # A preprint is a match only for a request for that preprint.
        w = self.articles["mle"]
        with self.assertRaises(ValueError):
            fulltext.identify(w["title"]+"\narXiv:"+w["arxiv"], self.works)
        w = self.articles["scientist"]
        self.assertEqual(fulltext.identify(w["title"]+"\narXiv:"+w["arxiv"], self.works), "scientist")

    def test_unreadable(self):
        bad = self.p/"bad.pdf"
        bad.write_text("not a PDF", encoding="utf-8")
        result = self.cli("receive","--files",bad,code=2)
        self.assertIn("skipped",result)
        self.assertFalse(survey.read(self.private/"state.json")["received"])

    def receive_mock(self, k):
        w = self.articles[k]
        pages = [w["title"]+"\n"+w["doi"], "This private test string stays out of the public report."]
        with patch.object(fulltext, "extract",return_value=(fulltext.fingerprint(pages), pages)):
            with patch.object(sys, "argv", ["survey.py","receive",str(self.p),"--files","download.pdf"]):
                self.assertEqual(survey.main(),0)
        state = survey.read(self.private/"state.json")
        forms = [survey.read(f) for f in self.private.glob("review-*.json")]
        form = next(f for f in forms if any(row["work"] == k for row in f["edits"]))
        for row in form["edits"]:
            row.update(edition_checked=True,decision="qualify",page=2,anchor="private test string",
                       summary="Revised assessment "+k, finding="New finding "+k)
        checked = self.private/"checked.json"
        survey.save(checked,form)
        return state, checked

    def test_review_invalidates_only_affected_display(self):
        analysis = survey.read(self.p/"analysis.json")
        affected = analysis["claims"][1]
        affected["evidence"][1]["chart"] = dict(metric="Test",unit="%",rows=[["A",9]])
        survey.save(self.p/"analysis.json", analysis)
        state, checked = self.receive_mock("co-scientist")
        revised, _ = fulltext.apply_review(analysis, survey.read(checked), state, self.private)
        item = revised["claims"][1]
        self.assertEqual(item["focus"], {"order":2})
        self.assertNotIn("chart",item["evidence"][1])
        self.assertIn("chart",affected["evidence"][1])
        self.assertEqual(revised["claims"][0], analysis["claims"][0])

    def test_cumulative_revisions(self):
        self.cli("build","--strict")
        original = (self.p/"out/survey.html").read_bytes()
        state, checked = self.receive_mock("co-scientist")
        self.assertEqual(len(state["received"]),1)
        self.assertEqual(len(survey.read(self.p/"out/fulltext/requests.json")),1)
        self.assertEqual((self.p/"analysis.json").read_bytes(), self.baseline)
        self.cli("revise","--review",checked)
        first_dir = self.p/"out/revisions"/survey.read(self.private/"state.json")["latest"]
        first = (first_dir/"survey.html").read_bytes()
        self.assertNotIn(b"private test string",first)
        self.assertNotIn(str(self.private).encode(),first)
        self.assertIn(b"New finding co-scientist",first)
        self.assertIn("stale",self.cli("revise","--review",checked,code=1))
        state, checked = self.receive_mock("crest")
        self.cli("revise","--review",checked)
        latest = self.p/"out/revisions"/survey.read(self.private/"state.json")["latest"]
        analysis = survey.read(latest/"analysis.json")
        self.assertEqual([e["level"] for e in analysis["claims"][1]["evidence"]],["full_text","full_text"])
        self.assertEqual(analysis["claims"][1]["evidence"][0]["finding"],"New finding co-scientist")
        self.assertEqual((first_dir/"survey.html").read_bytes(),first)
        self.assertEqual((self.p/"out/survey.html").read_bytes(),original)
        self.assertFalse(survey.read(latest/"fulltext_requests.json"))
        self.assertEqual((self.p/"analysis.json").read_bytes(), self.baseline)

    def test_anchor_and_state(self):
        state, checked = self.receive_mock("co-scientist")
        analysis = survey.read(self.p/"analysis.json")
        for change in (dict(page=1),dict(anchor="wrong excerpt"),dict(edition_checked=False),
                       dict(work="crest"),dict(sha="0"*64),dict(decision="insufficient",stance="support")):
            form = survey.read(checked)
            form["edits"][0].update(change)
            with self.assertRaises(ValueError):
                fulltext.apply_review(analysis,form,state,self.private)
        self.assertFalse((self.p/"out/revisions").exists())
        (self.private/(state["received"]["co-scientist"]["sha"]+".json")).write_text("[]")
        self.assertIn("altered",self.cli("revise","--review",checked,code=1))
        self.assertFalse((self.p/"out/revisions").exists())
        survey.save(self.p/"works.json",self.works[:-1])
        self.assertIn("source works",self.cli("request",code=1))
