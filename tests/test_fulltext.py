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

    def test_approval_and_delivery_readback(self):
        config = self.p/"fulltext_requests.json"
        original = config.read_bytes()
        config.unlink()
        self.cli("request")
        self.assertIn("draft queue", self.cli("check", "--strict", code=1))
        self.assertIn("draft queue", self.cli("build", "--strict", code=1))
        config.write_bytes(original)
        self.cli("build", "--strict")
        self.cli("verify-report")
        out = self.p/"out"
        page = out/"survey.html"
        rows = survey.read(out/"fulltext/requests.json")
        data, _ = json.JSONDecoder().raw_decode(page.read_text(encoding="utf-8").split("\nconst DATA=", 1)[1])
        self.assertEqual([r for r in data["requests"] if not r["open_url"]], rows)
        for path, token in [(page, "HTML.requests"), (out/"fulltext/requests.csv", "requests.csv"),
                            (out/"fulltext/requests.json", "requests.json"),
                            (out/"fulltext/sources.json", "sources.json"), (out/"geography.json", "geography.json")]:
            with self.subTest(path=path):
                before = path.read_bytes()
                if path == page:
                    poisoned = before.replace(rows[0]["question"].encode(), b"Different question")
                else:
                    poisoned = before + b" "
                self.assertNotEqual(before, poisoned)
                path.write_bytes(poisoned)
                self.assertIn(token, self.cli("verify-report", code=1))
                self.assertEqual(path.read_bytes(), poisoned)
                path.write_bytes(before)
        survey.save(config, [])
        self.assertIn("HTML.requests", self.cli("verify-report", code=1))
        self.cli("build", "--strict")
        self.cli("verify-report")
        for name in ("requests", "sources", "deferred"):
            self.assertEqual(survey.read(out/("fulltext/"+name+".json")), [])
        self.assertEqual(len((out/"fulltext/requests.csv").read_text(encoding="utf-8-sig").splitlines()), 1)

    def test_question_and_repeated_questions(self):
        config = self.p/"fulltext_requests.json"
        rows = survey.read(config)
        rows[0]["force_request"] = True
        rows[0]["question"] = rows[1]["question"]
        survey.save(config, rows)
        self.assertIn("duplicates", self.cli("check", "--strict", code=1))
        rows[0].pop("question")
        survey.save(config, rows)
        self.assertIn("specific question", self.cli("check", "--strict", code=1))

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

    def test_revision_rechecks_excluded_notice_without_overwriting_the_original(self):
        import csv
        from common import dedup_key
        source = dict(url="https://example.org/notice", checked="2026-01-01", note="Affiliation only")
        review = dict(resources={})
        for w in self.works:
            w.update(reading_depth="full_text", location=dict(basis="Fixture byline", **source))
            if w["verification"] == "preprint":
                w["version_check"] = source
            review["resources"][w["id"]] = dict(status="na", note="Fixture")
        survey.save(self.p/"works.json", self.works)
        survey.save(self.p/"review.json", review)
        notice = dict(title="Erratum: "+self.articles["co-scientist"]["title"], doi="10.1234/notice")
        records = self.works+[notice]
        survey.write_jsonl(self.p/"candidates.jsonl", records)
        with (self.p/"screening.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["key", "include", "reason"])
            for row in records:
                writer.writerow([dedup_key(row), int(row is not notice), "Notice" if row is notice else ""])
        self.cli("reconcile")
        change, = survey.read(self.p/"out/reconciliation.json")["changes"]
        decision = dict(source, effect="unchanged", fingerprint=change["fingerprint"])
        review["changes"] = {change["work"]: {change["key"]: decision}}
        survey.save(self.p/"review.json", review)
        self.cli("build", "--strict")
        self.cli("verify-report")
        flow = self.p/"out/flow.json"
        survey.save(flow, {"included": 0})
        self.assertIn("flow.json", self.cli("verify-report", code=1))
        self.cli("reconcile", "--strict")
        self.cli("verify-report")
        _, checked = self.receive_mock("co-scientist")
        self.assertIn("edition_reviews", self.cli("revise", "--review", checked, code=1))
        draft = survey.read(next(self.private.glob("notices-*.json")))
        revised, = draft["changes"]
        self.assertNotEqual(revised["fingerprint"], change["fingerprint"])
        decision["fingerprint"] = revised["fingerprint"]
        form = survey.read(checked)
        form["edition_reviews"] = review["changes"]
        survey.save(checked, form)
        self.cli("revise", "--review", checked)
        self.assertNotEqual(survey.read(self.p/"review.json"), review)
        latest = self.p/"out/revisions"/survey.read(self.private/"state.json")["latest"]
        self.assertEqual(survey.read(latest/"review.json"), review)
        self.assertEqual(survey.read(latest/"out/flow.json"), survey.read(flow))
        self.assertFalse((latest/"candidates.jsonl").exists())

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
        self.assertEqual({w["id"] for w in survey.read(latest/"works.json")
                          if w.get("reading_depth") == "excerpt"}, {"co-scientist", "crest"})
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
