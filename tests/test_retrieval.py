"""Retrieval should never silently substitute a ranked sample for the screening pool."""
import argparse
import contextlib
import io
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import survey
import common
from citation_index import coverage
from recall_check import cmd_saturation
from retrieval import inspect_retrieval, provider_gaps, write_limits
import snowball


class Retrieval(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.q = dict(source="pubmed", query="public libraries", direction="H", max=2)
        self.plan = dict(mode="quick", queries=[self.q])

    def test_every_identifier_gets_a_batch_or_manual_entry(self):
        index = {str(i): ["1", "2"] if i <= 186 else ["1"] for i in range(1, 1880)}
        index.update({"arxiv:2501.12345": ["1"], "10.1234/library": ["1"]})
        candidates = [dict(pmid=i, title="Retrieved") for i in range(1, 31)]
        candidates.append(dict(arxiv="2501.12345", title="arXiv:2501.12345 (title not fetched — run search_arxiv.py --ids)"))
        result = coverage(index, candidates)
        self.assertEqual(result["total_with_title"], 30)
        self.assertIn("pmid:51", result["missing"])
        self.assertIn("arxiv:2501.12345", result["single_seed_missing"])
        self.assertIn("doi:10.1234/library", result["single_seed_missing"])
        terms = [v for q in result["queries"] for v in q["query"].split(" OR ")]
        self.assertEqual(sorted(terms), sorted(f"{i}[pmid]" for i in range(31, 1880)))
        self.assertTrue(all(0 < q["max"] <= 50 and q["metadata_only"] for q in result["queries"]))

    def test_citation_pages_ignore_mode_budget(self):
        for source in ["cites", "refs"]:
            q = dict(source=source, seeds=["PMID:56789"])
            self.assertNotIn("--max", survey.query_args(q, "quick"))
            self.assertIn("--max", survey.query_args(dict(q, max=12), "quick"))
        pages = [dict(hitCount=120, citationList=dict(citation=[
            dict(source="MED", id=str(n)) for n in range(start, start+60)])) for start in (1, 61)]
        for budget in [30, 120]:
            counts = {}
            with patch.object(snowball, "get_json", side_effect=pages):
                rows = snowball.epmc_link("PMID:56789", "cites", budget, counts)
            self.assertEqual(len(rows), budget)
            self.assertEqual(counts["hits"], 120)

    def test_legacy_priority_keeps_single_seed_and_bare_ids(self):
        out = self.p/"records.jsonl"
        argv = ["snowball", "cites", "PMID:12345", "PMID:12346", "--min-seeds", "2",
                "--out", str(out), "--no-enrich"]
        def page(url, **kwargs):
            extra = [dict(source="MED", id="99901")] if "12345" in url else []
            rows = [dict(source="MED", id="99902", title="Reading hours")] + extra
            return dict(hitCount=len(rows), citationList=dict(citation=rows))
        with patch.object(sys, "argv", argv), patch.object(common, "get_json", side_effect=page):
            runpy.run_path(str(ROOT/"scripts"/"snowball.py"), run_name="__main__")
        rows = common.read_records(out)
        self.assertEqual([r["pmid"] for r in rows], ["99902", "99901"])
        self.assertEqual([r["seed_priority"] for r in rows], [True, False])

    def test_repeated_page_keeps_prefix_and_flags_shortfall(self):
        data = dict(hitCount=5, citationList=dict(citation=[dict(source="MED", id="11311")]))
        for next_page in [data, TimeoutError()]:
            counts = {}
            with patch.object(snowball, "get_json", side_effect=[data, next_page]):
                rows = snowball.epmc_link("PMID:12345", "cites", 100, counts)
            self.assertEqual(len(rows), 1)
            self.assertEqual(counts, {"hits": 5, "incomplete": True})

    def test_other_graph_sources_expose_real_totals(self):
        import search_s2
        import search_openalex
        counts = {}
        data = dict(data=[dict(citingPaper=dict(title="Record one"))], next=1)
        with patch.object(search_s2, "_throttle"), patch.object(search_s2, "_call", return_value=data):
            self.assertEqual(len(search_s2.graph("X", "citations", 1, counts)), 1)
        self.assertTrue(counts["incomplete"])
        counts = {}
        paper = dict(id="https://openalex.org/W1", referenced_works=["W2", "W3"])
        with patch.object(search_openalex, "_get", side_effect=[paper, {"results": []}]):
            snowball.openalex_link("10.1234/id", "refs", 1, counts)
        self.assertEqual(counts["hits"], 2)

    def test_query_counts_survive_resume_and_block_until_recovery(self):
        def search(p, *args, env, **kwargs):
            n = int(args[args.index("--max")+1])
            rows = [dict(title="Book "+str(i), pmid=str(i+100)) for i in range(n)]
            with patch.dict(os.environ, env):
                common.log_query(None, "pubmed", "public libraries", 4, n)
                common.write_jsonl(args[-1], rows)
            return 0
        survey.save(self.p/"plan.json", self.plan)
        with patch.object(survey, "invoke", side_effect=search) as run:
            self.assertEqual(survey.search(self.p, self.plan), 0)
            self.assertEqual(survey.search(self.p, self.plan), 0)
            self.assertEqual(run.call_count, 1)
            survey.save(self.p/"review.json", dict(no_targets_reason="Collection export"))
            result = survey.reconcile(self.p, [], [])
            self.assertTrue(any("retrieval_limit" in x for x in result["issues"]))
            self.assertEqual(result["retrieval"]["blocked"], ["H"])
            gap = result["retrieval"]["records"][0]
            self.assertEqual((gap["before"], gap["after"], gap["remaining"]), (4,2,2))
            survey.save(self.p/"review.json", dict(retrieval_limit="Retry unavailable", no_targets_reason="Export"))
            result = survey.reconcile(self.p, [], [])
            self.assertFalse(result["issues"])
            self.assertIn("Retry unavailable", result["followup"])
            self.assertEqual(result["retrieval"]["blocked"], ["H"])
            self.plan["queries"].append(dict(self.q, max=4, round="retrieval-recovery"))
            self.assertEqual(survey.search(self.p, self.plan), 0)
            limits, _ = inspect_retrieval(self.p, self.plan, {}, [])
            self.assertFalse(limits["blocked"])
            self.assertEqual(len(limits["partial_pools"]), 2)
            self.assertEqual(limits["records"][0]["remaining"], 0)

    def test_unknown_total_and_exact_page(self):
        state = dict(count=2, counts=[dict(hits=2, retrieved=2)])
        self.assertEqual(provider_gaps(self.q, "quick", state), [])
        self.assertIsNone(provider_gaps(self.q, "quick", dict(count=2))[0]["before"])
        self.assertEqual(provider_gaps(self.q, "quick", dict(count=1)), [])
        q = dict(source="cites", seeds=["12345"], max=2)
        data = dict(format=3, count=4, counts=[dict(query="12345", hits=6, retrieved=2),
                                              dict(query="12346", hits=2, retrieved=2)])
        self.assertEqual([r["seed"] for r in provider_gaps(q, "quick", data)], ["12345"])

    def test_shortened_candidate_file_cannot_hide_last_title(self):
        q = dict(source="local", file="references.json", direction="ARCHIVE")
        rows = [dict(title="Record "+str(i), doi=f"10.1234/t{i}") for i in range(51)]
        path, state = survey.paths(self.p, q, "quick")
        survey.save(state, dict(status="success", count=len(rows)))
        common.write_jsonl(path, rows)
        common.write_jsonl(self.p/"candidates.jsonl", rows[:30])
        survey.save(self.p/"plan.json", dict(mode="quick", queries=[q]))
        survey.save(self.p/"review.json", dict(retrieval_limit="Budget"))
        result = survey.reconcile(self.p, [], [])
        gap = result["retrieval"]["records"][0]
        self.assertEqual((gap["stage"], gap["before"], gap["after"]), ("merge", 51, 30))
        self.assertIn(["doi:10.1234/t50"], gap["missing"])
        self.assertTrue(any("merge" in i for i in result["issues"]))
        common.write_jsonl(self.p/"candidates.jsonl", rows)
        self.assertEqual(survey.reconcile(self.p, [], [])["retrieval"]["blocked"], [])

    def test_another_seed_cannot_close_a_gap(self):
        q = dict(source="cites", max=1, seeds=["A", "B"], direction="DATA")
        retry = dict(q, max=9, round="retrieval-recovery")
        plan = dict(queries=[q, retry])
        for query, seed, n in [(q, "A", 1), (retry, "B", 9), (retry, "A", 9)]:
            path, state = survey.paths(self.p, query, "standard")
            survey.save(state, dict(format=3, status="success", count=n, counts=[
                dict(query=seed, source="snowball-cites:s2", hits=9, retrieved=n)]))
            common.write_jsonl(path, [dict(title=f"record {i}") for i in range(n)])
            limits, _ = inspect_retrieval(self.p, plan, {}, [])
            self.assertEqual(limits["blocked"], [] if seed == "A" and n == 9 else ["DATA"])

    def test_only_single_seed_gap_blocks_even_if_explained(self):
        survey.save(self.p/"forward-index.json", {"34891": ["79865"]})
        report = survey.reconcile(self.p, [], [])
        self.assertTrue(any("citation_limit" in i for i in report["issues"]))
        survey.save(self.p/"review.json", dict(citation_limit="Record unavailable"))
        report = survey.reconcile(self.p, [], [])
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["retrieval"]["blocked"], ["*"])
        self.assertIn("Record unavailable", report["followup"])
        common.write_jsonl(self.p/"candidates.jsonl", [dict(title="An atlas", pmid="34891")])
        self.assertEqual(survey.reconcile(self.p, [], [])["retrieval"]["blocked"], [])

    def test_titleless_pool_even_without_external_index(self):
        path, state = survey.paths(self.p, self.q, "quick")
        survey.save(state, dict(status="success", count=1))
        common.write_jsonl(path, [dict(pmid="87321")])
        before, _ = inspect_retrieval(self.p, self.plan, {}, [])
        self.assertEqual(before["queries"][0]["query"], "87321[pmid]")
        self.assertEqual(before["blocked"], ["H"])
        after, _ = inspect_retrieval(self.p, self.plan, {}, [dict(pmid="87321", title="Book")])
        self.assertFalse(after["blocked"])

    def test_scoped_limit_prevents_false_saturation(self):
        review = dict(truncations=[dict(source="archives", stage="export", direction="H", before=51,
                                        after=30, recovered=20, reason="export cap", recovery="page two")])
        rows = [dict(title="Study "+d, dirs=d, doi="10.1234/"+d) for d in ("H", "W")]
        survey.save(self.p/"works.json", rows)
        rounds = []
        for i in range(4):
            file = self.p/f"test{i}.jsonl"
            common.write_jsonl(file, rows)
            rounds.append(f"r{i}={file}")
        for n, expected in [(20, "W"), (21, "H, W")]:
            review["truncations"][0]["recovered"] = n
            limits, _ = inspect_retrieval(self.p, self.plan, review, rows)
            write_limits(self.p, limits)
            args = argparse.Namespace(round=rounds, relevant=str(self.p/"works.json"), fuzzy=.92, threshold=.05,
                                      min_works=1, log=None, limits=str(self.p/"out"/"retrieval-limits.json"))
            with contextlib.redirect_stdout(io.StringIO()) as log:
                cmd_saturation(args)
            self.assertIn("of them): "+expected+"\n", log.getvalue())
        review["truncations"][0]["recovered"] = 22
        with self.assertRaises(ValueError):
            inspect_retrieval(self.p, self.plan, review, [])

    def test_standalone_saturation_respects_earlier_truncation(self):
        rows = [dict(title="Study", dirs="H", doi="10.1234/history")]
        survey.save(self.p/"works.json", rows)
        rounds = []
        for i in range(4):
            f = self.p/f"archive{i}.jsonl"
            common.write_jsonl(f, rows)
            survey.save(Path(str(f)+".state.json"), dict(status="success", query=self.q,
                        counts=[dict(hits=40 if i == 0 else 1, retrieved=1)]))
            rounds.append(f"r{i}={f}")
        args = argparse.Namespace(round=rounds, relevant=str(self.p/"works.json"), fuzzy=.92,
                                  threshold=.05, min_works=1, log=None)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            cmd_saturation(args)
        self.assertNotIn("✓sat", log.getvalue())
        self.assertIn("of them): none", log.getvalue())
