"""Offline tests for publication metadata, search integrity, round trips and incremental review."""
import argparse
import contextlib
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"scripts")]
import benchmark
import build
import common
import export_bibtex
import library
import merge_dedup
import publications
import recall_check
import search_europepmc
import search_openalex
import survey

SAMPLE = ROOT/"examples"/"agent-science-mini"
WORKS = survey.read(SAMPLE/"works.json")


class Metadata(unittest.TestCase):
    def test_example_years(self):
        expected = {"co-scientist": "2026", "mle": "2025", "moose": "2025", "storm": "2024",
                    "crest": "2025", "researcher": "2025"}
        for w in WORKS:
            if w["peer"]:
                year = expected[w["id"]]
                self.assertIn("year = {" + year + "}", export_bibtex.to_bib(w, "a"))
                self.assertIn("PY  - " + year, export_bibtex.to_ris(w))
                self.assertIn(year, export_bibtex.key_for(w, set()))
        self.assertEqual(WORKS[1]["date"], "2025-02")

    def test_unknown_year_and_non_arxiv_url(self):
        unknown = dict(WORKS[8])
        unknown.pop("publication_year")
        self.assertNotIn("PY  - ", export_bibtex.to_ris(unknown))
        self.assertEqual(common.norm_arxiv("https://doi.org/10.1234/2024.11111"), "")
        self.assertEqual(common.norm_arxiv("https://arxiv.org/abs/2501.12345v2"), "2501.12345")

    def test_date_and_state(self):
        for bad in ("2024-17", "2023-02-29", "2023-00-10", 2024):
            self.assertFalse(publications.valid_date(bad))
        self.assertTrue(publications.valid_date("2024-02-29"))
        for kw in (dict(peer="false"), dict(verification="unverified"),dict(verification_url="")):
            issues = []
            publications.check_publications([dict(WORKS[8], **kw)], survey.read(SAMPLE/"meta.json"),
                                            issues.append, print, strict=True)
            self.assertTrue(issues)

    def test_analysis_dangling_and_retraction(self):
        for key in ("unknown", WORKS[1]["id"]):
            issues = []
            publications.check_analysis(dict(claims=[dict(text="A", evidence=[dict(work=key,
                level="abstract", locator="p1", finding="x")])]), [dict(WORKS[1], verification="retracted")],
                issues.append, print, True)
            self.assertTrue(issues)

    def test_evidence_chart_contract(self):
        def errors(chart, focus=None, level="abstract", second=False):
            ev = dict(work="mle", level=level, locator="table", finding="Synthetic data", chart=chart)
            item = dict(text="Outcome", summary="Two sites", evidence=[ev])
            if focus is not None:
                item["focus"] = focus
            if second:
                item["evidence"].append(dict(ev))
            issues = []
            publications.check_analysis({"claims":[item]}, WORKS, issues.append, print, True)
            return issues

        focus = dict(order=1, emphasis="sites")
        count = dict(metric="Cases", total=5, rows=[["A", 0], ["B", 5]])
        rate = dict(metric="Coverage", unit="%", rows=[["A", 9.6]], highlight="A")
        unit = dict(metric="Latency", unit="ms", rows=[["A", 0.5], ["B", 0]])
        for chart in (count, rate, unit):
            self.assertFalse(errors(chart, focus))
        self.assertTrue(errors(rate))
        self.assertTrue(errors(rate, focus, "metadata"))
        self.assertTrue(errors(count, focus, second=True))
        for bad in ({}, {"order":4}, {"order":True}, dict(focus, emphasis="missing"), dict(focus, chart=rate)):
            self.assertTrue(errors(rate, bad))
        for bad in (None, dict(rate, rows=[]), dict(rate, highlight="B"), dict(rate, unit=""),
                    dict(rate, rows=[["A",100.1]]), dict(rate, rows=[["A",5],["A",1]]),
                    dict(count, total=0), dict(count, total=4), dict(count, unit="kg"),
                    dict(count, rows=[["A", 1.5]]), dict(unit, rows=[["A",2]]),
                    dict(unit, rows=[["A",2]]*5), dict(unit, rows=[["A"],[]])):
            self.assertTrue(errors(bad, focus), bad)
        for number in (-1, True, "4", None, float("nan"), float("inf"), 2**54):
            self.assertTrue(errors(dict(unit, rows=[["A",number],["B",4]]), focus), number)

    def test_focus_across_sections(self):
        data = survey.read(SAMPLE/"analysis.json")
        data["gaps"][0]["focus"] = dict(order=1)
        issues = []
        publications.check_analysis(data, WORKS, issues.append, print, True)
        self.assertTrue(any("order" in s for s in issues))
        data["gaps"][0].pop("focus")
        data["claims"][0]["evidence"][0]["stance"] = "context"
        works = [dict(w,verification="retracted") if w["id"]=="mle" else w for w in WORKS]
        issues = []
        publications.check_analysis(data, works, issues.append, print)
        self.assertTrue(any("chart" in s for s in issues))

    def test_index(self):
        title = "Long title for an example with different identifiers"
        idx = recall_check.Index([dict(doi="10.8888/ab", pmid="https://pubmed.ncbi.nlm.nih.gov/123/",
                                 preprint_doi="10.1101/123456", title=title)])
        self.assertIsNone(idx.find(dict(title=title, doi="10.8888/cd"))[0])
        self.assertEqual(idx.find(dict(pmid=123))[0], 0)
        self.assertEqual(idx.find(dict(doi="10.1101/123456"))[0], 0)

    def test_known_preprint_link_and_conflict(self):
        pre = dict(doi="10.1101/123456", published="10.4321/ab", title="Title a", date="2023-01",
                   found_via=["name"], query_ids=["1"])
        jour = dict(doi="10.4321/ab", title="Title b", date="2024-02", venue="Journal",
                    found_via=["kw"], query_ids=["2"])
        with patch("merge_dedup.read_records", return_value=[pre, jour]):
            result = merge_dedup.merge(["x"])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["date"], "2023-01")
        self.assertEqual(result[0]["preprint_doi"], pre["doi"])
        self.assertEqual(result[0]["query_ids"], ["1", "2"])
        self.assertEqual(result[0]["found_via"], ["kw","name"])

    def test_reverse_link_after_title_change(self):
        pre = dict(doi="10.1101/123456", pmid="321", title="Working paper", date="2020-03-02")
        article = dict(doi="10.8888/final", preprint_doi=pre["doi"], date="2021-01-02",
                       title="Final publication", venue="Journal")
        with patch("merge_dedup.read_records",return_value=[dict(pre),dict(article)]):
            merged = merge_dedup.merge(["x"])
        self.assertEqual(len(merged),1)
        self.assertEqual(merged[0]["preprint_pmid"],"321")
        with patch("merge_dedup.read_records",return_value=[dict(pre),dict(article),dict(article,doi="10.8888/other")]):
            separate = merge_dedup.merge(["x"])
        self.assertEqual(len(separate),3)

    def test_duplicate_titles(self):
        title = "Identical long title and identical surname"
        recs = [dict(title=title, doi=f"10.9876/{i}", authors=["J Smith"]) for i in range(2)]
        with patch("merge_dedup.read_records", return_value=recs):
            self.assertEqual(len(merge_dedup.merge(["x"])), 2)

    def test_benchmark(self):
        scores = benchmark.score([dict(id="mle", group="landmark", publication_year=2025),
                                  dict(id="other", group="holdout")], WORKS, survey.read(SAMPLE/"analysis.json"))
        self.assertEqual(scores["holdout"]["rate"], 0)
        self.assertEqual(scores["landmark"]["rate"], 1)
        self.assertEqual(scores["linked_claims"]["rate"], 1)
        self.assertIsNone(scores["negative"]["rate"])

    def test_paging(self):
        reply = [{"hitCount":2, "nextCursorMark":"two", "resultList":{"result":[{"title":"one"}]}},
                 {"hitCount":2, "nextCursorMark":"two", "resultList":{"result":[{"title":"two"}]}}]
        with patch.object(search_europepmc, "get_json", side_effect=reply):
            rows,hits,_ = search_europepmc.search("query")
        self.assertEqual([w["title"] for w in rows], ["one","two"])
        self.assertEqual(hits, 2)
        self.assertTrue(search_openalex.norm({"is_retracted":True})["review_alerts"])

    def test_rank(self):
        a,b = dict(title="genetic selection"),dict(title="financial markets")
        self.assertIs(library.rank([a,b], "markets")[0][1], b)
        self.assertIs(library.rank([a,b], "", {"query":[1,2], "title:geneticselection":[1,2],
                      "title:financialmarkets":[2,1]})[0][1], a)

    def test_adapter_arguments(self):
        for src in survey.SOURCES:
            cmd = survey.query_args(dict(source=src,query="sample"),"quick")
            self.assertNotIn("--year",cmd)
            self.assertNotIn("--from",cmd)
        with self.assertRaises(ValueError):
            survey.query_args(dict(source="shell",query="bad"),"standard")


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)

    def run_cli(self, action, *args):
        return subprocess.run([sys.executable, "-B", ROOT/"survey.py", action, self.p, *args],
                              capture_output=True, text=True, check=True)

    def test_analyze_legacy_project(self):
        survey.save(self.p/"meta.json", dict(title="research"))
        survey.save(self.p/"works.json", WORKS[:2])
        self.run_cli("analyze", "--offline")
        self.assertEqual(len(survey.read(self.p/"out"/"reading-list.json")), 2)

    def test_citation_proposals_keep_direction_per_seed(self):
        p = self.p
        self.run_cli("init", "--topic", "example", "--mode", "standard")
        works = [dict(id=k, doi="10.8888/"+k, title="Article "+k) for k in "abc"]
        survey.save(p/"works.json", works)
        plan = survey.read(p/"plan.json")
        plan["queries"] = []
        for kind, seed in (("refs", "a"), ("cites", "c")):
            row = dict(works[1], found_via=["snowball:"+kind], seeds=["10.8888/"+seed])
            common.write_jsonl(p/(kind+".jsonl"), [row])
            plan["queries"].append(dict(source="local", file=kind+".jsonl"))
        survey.save(p/"plan.json", plan)
        self.run_cli("run", "--offline")
        self.assertEqual(survey.read(p/"out"/"citation-proposals.json"),
                         [dict(citing="a", cited="b"), dict(citing="b", cited="c")])

    def test_local_pipeline(self):
        p = self.p
        self.run_cli("init","--topic","示例","--mode","standard")
        plan = survey.read(p/"plan.json")
        plan["queries"] = [dict(source="local",file="library.json")]
        survey.save(p/"plan.json",plan)
        data = [{"title":"Paper A", "DOI":"10.8765/first", "issued":{"date-parts":[[2024,2]]},
                 "author":[{"family":"Smith","given":"J"}]}]
        survey.save(p/"library.json", data)
        self.run_cli("run","--offline")
        self.assertIn("resume",self.run_cli("search","--offline").stdout)
        with (p/"screening.csv").open(encoding="utf-8-sig") as f:
            rows=list(csv.DictReader(f))
        rows[0].update(include="1",dirs="MAIN")
        with (p/"screening.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w=csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        self.run_cli("draft")
        draft=survey.read(p/"works_draft.json")[0]
        self.assertFalse(draft["peer"])
        self.assertFalse(draft["checked"])
        survey.save(p/"works.json", [draft])
        self.run_cli("build","--offline")
        self.assertIn("Paper A",(p/"out"/"survey.html").read_text(encoding="utf-8"))
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_cli("check","--strict")
        survey.save(p/"library.json", data+[{"title":"Paper B", "DOI":"10.8765/b"}])
        self.run_cli("run","--offline")
        self.assertIn(",1,", (p/"screening.next.csv").read_text(encoding="utf-8"))
        self.run_cli("update","--offline")
        change=survey.read(next((p/"out"/"updates").glob("*/changes.json")))
        self.assertEqual(change["added"],["doi:10.8765/b"])
        self.assertEqual([draft], survey.read(p/"works.json"))

    def test_failed_queries_and_recovery(self):
        plan = dict(mode="quick",queries=[dict(source="local",file="missing.json")])
        self.assertEqual(survey.search(self.p, plan), 2)
        with self.assertRaises(ValueError):
            survey.pools(self.p, plan)
        survey.save(self.p/"missing.json", [])
        self.assertEqual(survey.search(self.p, plan), 0)
        self.assertEqual(len(survey.pools(self.p,plan)),1)

    def test_page_cache(self):
        with patch.dict("os.environ", {"SURVEY_PAGE_CACHE":str(self.p)}), patch("urllib.request.urlopen") as req:
            req.return_value.__enter__.return_value.read.return_value = b'{"value":1}'
            for _ in range(2):
                self.assertEqual(common.get_json("https://example.test/"), {"value":1})
            self.assertEqual(req.call_count,1)

    def test_ris(self):
        path = self.p/"docs.ris"
        path.write_text(export_bibtex.to_ris(WORKS[1]), encoding="utf-8")
        row=list(library.import_records(path))[0]
        self.assertEqual(row["date"],"2026")
        self.assertEqual(row["doi"],WORKS[1]["doi"])

    def test_short_titles_need_an_exact_screening_record(self):
        record = dict(title="分馆访谈纪要", authors=["读者组"], url="https://example.org/library-b", date="2026-02-20")
        row = dict(key=common.dedup_key(record), first_author="读者组", title=record["title"], include="1",
                   url=record["url"], date=record["date"])
        path = self.p/"screening.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
            writer.writerow(dict(row,title="不同标题"))
        exact, edited = recall_check.relevant_set(str(path))
        index = recall_check.Index([record])
        self.assertEqual(index.find(exact)[0],0)
        self.assertEqual(index.find(record)[0],0)
        for other in (edited, dict(title=record["title"],authors=record["authors"]), dict(title=record["title"]), dict(exact, url="https://example.org/other"),
                      dict(exact,date="2025"),dict(exact,doi="10.9999/mismatch")):
            self.assertIsNone(index.find(other)[0])
        self.assertIsNone(recall_check.Index([record,record]).find(exact)[0])
        self.assertIsNone(recall_check.Index([dict(record,authors=["另一组"])]).find(exact)[0])

    def test_saturation(self):
        self.assertFalse(recall_check.saturated([("1",20,20), ("2",0,20)]))
        self.assertTrue(recall_check.saturated([("1",20,20), ("2",0,20), ("3",0,20)]))
        rel=self.p/"rel.json"
        survey.save(rel, WORKS)
        rounds=[]
        for i in range(3):
            path=self.p/f"pool{i}.jsonl"
            common.write_jsonl(path, WORKS)
            rounds.append(f"r{i}={path}")
        for last in ("missing=bad*.jsonl",rounds[-1]):
            args=argparse.Namespace(round=rounds+[last],relevant=str(rel),fuzzy=.92,threshold=.05,min_works=1,log=None)
            with contextlib.redirect_stdout(io.StringIO()) as log:
                recall_check.cmd_saturation(args)
            self.assertIn("NOT saturated",log.getvalue())
        # Fetching titles for an existing ID list cannot be a new low-yield round.
        args.round=rounds[:2]+[rounds[2].replace("r2=","citation-recovery=")]
        with contextlib.redirect_stdout(io.StringIO()) as log:
            recall_check.cmd_saturation(args)
        self.assertIn("NOT saturated",log.getvalue())

    def test_no_code_report_keeps_record_dates_and_neutral_labels(self):
        meta = survey.read(SAMPLE/"meta.json")
        for direction in meta["directions"]:
            direction.update(repo_expected=False, no_repo_reason="Provided documents")
        survey.save(self.p/"meta.json",meta)
        row = dict(WORKS[0], venue_type="report", verification="reported", peer=False)
        row.pop("first_public_date", None)
        row.pop("cites", None)
        row.pop("builds_on", None)
        survey.save(self.p/"works.json", [row])
        target = self.p/"report.html"
        build.render(self.p, str(target), no_download=True, no_map=True)
        html = target.read_text(encoding="utf-8")
        self.assertIn('"documentDates": true',html)
        self.assertIn('Research resources',html)
        self.assertNotIn('directions covered are mainly experimental',html)
        self.assertEqual(build.LABELS["en"]["sec_oss"], "Open-source projects")

    def test_no_map(self):
        with patch.object(build, "fetch_world", side_effect=AssertionError("offline")):
            build.render(SAMPLE, str(self.p/"report.html"), no_download=True, no_map=True, strict=True)
        self.assertIn('"mapEnabled": false',(self.p/"report.html").read_text(encoding="utf-8"))



class ResearchPlan(unittest.TestCase):
    def test_discovery_budget(self):
        from discovery import followup,concept_queries
        plan = dict(topic="sample study",queries=[dict(source="pubmed",query="sample")])
        rows = [dict(title="Sample study of TokenABC", doi="10.9999/demo", authors=["Lee J"], institutions=["Example"])]
        new = followup(plan,rows,5)
        self.assertEqual({q["strategy"] for q in new}, {"name","author","team","snowball:refs","snowball:cites"})
        plan["queries"].extend(new)
        self.assertFalse(followup(plan,rows,5))
        queries = list(concept_queries([["cell","cells"],["embedding"]], ["arxiv","pubmed"]))
        self.assertIn('abs:"cell"', queries[0]["query"])
        self.assertIn(" OR ", queries[1]["query"])

    def test_pmed_versions(self):
        import search_pubmed as pm
        xml = """<PubmedArticle><MedlineCitation><PMID>123</PMID><Article/>
          <CommentsCorrectionsList><CommentsCorrections RefType="UpdateIn">
          <RefSource>Journal. doi: 10.8888/example.</RefSource><PMID>345</PMID>
          </CommentsCorrections></CommentsCorrectionsList></MedlineCitation></PubmedArticle>"""
        with patch.object(pm,"esearch",return_value=(["123"],1,"")), patch.object(pm,"_pause"), \
             patch.object(pm,"http_get",return_value=xml),patch.object(pm,"esummary",return_value={
                "123":dict(types=["Preprint"], title="A",pmid="123",date="2024",authors=[],venue="ArXiv")}):
            pre = pm.search("A")[0][0]
        self.assertEqual(pre["published_pmid"],"345")
        with patch("merge_dedup.read_records",return_value=[pre,dict(title="B",doi="10.8888/example",pmid="345")]):
            rows = merge_dedup.merge(["test"])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["preprint_pmid"],"123")

    def test_no_self_evidence(self):
        issues = []
        publications.check_analysis(dict(flow=dict(screened=3,included=2,excluded=2,retrieved=12,unique=10)),
                                    WORKS, issues.append, print)
        self.assertTrue(issues)

    def test_cli_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def cli(action,*args):
                return subprocess.run([sys.executable,"-B",ROOT/"survey.py",action,root,"--offline",*args],
                                      capture_output=True,text=True,check=True)
            cli("init", "--mode", "standard")
            survey.save(root/"plan.json",dict(mode="quick",queries=[dict(source="local",file="input.json")]))
            survey.save(root/"input.json",WORKS)
            survey.save(root/"works.json",WORKS)
            (root/"must_verified.tsv").write_text("name\tdoi\tstatus\tdir\nCo\t10.1038/s41586-026-10644-y\tok\tIDEA\n")
            cli("run")
            cli("audit")
            self.assertIn("100%", (root/"out"/"recall.md").read_text())
            self.assertTrue((root/"out"/"coverage.md").is_file())

    def test_passages(self):
        from library import passages
        docs=passages("Intro.\n\nThe benchmark measured engineering performance.", "engineering")
        self.assertEqual(docs[0]["paragraph"],2)
        self.assertIn("engineering",docs[0]["text"])
