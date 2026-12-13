"""Cross-domain regressions using local fixtures only."""

from pathlib import Path
import json
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import access
import common
import export_bibtex
import fulltext
import library
import merge_dedup
import recall_check
import search_europepmc
import search_pubmed
import survey


class DomainChecks(unittest.TestCase):
    def test_cross_species(self):
        title = "Tissue specific effects of the same regulatory gene across thirty organs in adult {}"
        pre = dict(
            title=title.format("pig"),
            authors=["Wang X"],
            is_preprint=True,
            venue="bioRxiv",
            pmcid="PMC111",
            oa_urls=["https://example.org/preprint"],
        )
        journal = dict(title=title.format("cow"), authors=["Wang X"], doi="10.1234/example")
        with patch("merge_dedup.read_records", return_value=[pre, journal]):
            items = merge_dedup.merge(["example"])
        self.assertEqual(len(items), 2)
        self.assertTrue(any(i.get("possible_published") for i in items))
        self.assertIsNone(recall_check.Index([journal]).find(pre)[0])
        for a, b in [
            ("porcine", "Bos taurus"),
            ("pig", "guinea pig"),
            ("maize", "rice"),
            ("rat", "murine"),
            ("PigGTEx", "CattleGTEx"),
            ("human and mouse", "human"),
        ]:
            self.assertTrue(common.distinct_taxa(a, b), (a, b))
        self.assertFalse(common.distinct_taxa("Sus scrofa", "porcine"))
        self.assertFalse(common.distinct_taxa("rice", "price"))
        with patch("merge_dedup.read_records", return_value=[dict(pre, published=journal["doi"])]):
            stub = merge_dedup.merge(["example"])[0]
        self.assertFalse(access.known_source(stub))

    def test_group_credit(self):
        consortium = "Northern Hemisphere Atlas"
        rec = search_europepmc.norm({"authorList": {"author": [{"collectiveName": consortium}]}})
        self.assertEqual(rec["authors"], [consortium])
        self.assertEqual([a["kind"] for a in export_bibtex.author_list(rec)], ["corporate"])
        self.assertEqual(common.surname_key("张"), "张")
        self.assertNotEqual(common.surname_key("张"), common.surname_key("李"))

    def test_inconsistent_identifiers(self):
        record = dict(doi="10.1234/AB(7)", pmid="https://pubmed.ncbi.nlm.nih.gov/123/")
        idx = recall_check.Index([record])
        self.assertEqual(idx.find(dict(doi="(https://doi.org/10.1234/ab(7))."))[0], 0)
        self.assertIsNone(idx.find(dict(record, pmid="456"))[0])
        self.assertIsNone(idx.find(dict(record, doi="10.1234/def"))[0])
        other = dict(record, doi="10.1234/def")
        self.assertIsNone(recall_check.Index([record, other]).find(dict(pmid=123))[0])
        with patch(
            "merge_dedup.read_records",
            return_value=[dict(record, title="First"), dict(record, pmid=456, title="First")],
        ):
            rec = merge_dedup.merge(["example"])[0]
        self.assertEqual(rec["review_alerts"][0]["type"], "Conflicting PMIDs")

    def test_title_fields(self):
        q = dict(source="pubmed", query="3000 rice genomes", field="title", number_variants=True)
        self.assertIn(
            '("3000"[ti] OR "3,000"[ti]) AND "rice"[ti] AND "genomes"[ti]', survey.query_args(q, "standard")
        )
        self.assertIn(
            'TITLE:"3000" AND TITLE:"rice" AND TITLE:"genomes"',
            survey.query_args(dict(q, source="europepmc", number_variants=False), "deep"),
        )
        self.assertIn(q["query"], survey.query_args(dict(q, field=None, number_variants=False), "quick"))
        args = survey.query_args(
            dict(source="crossref", query="example", field="title", work_type="proceedings-article"), "quick"
        )
        self.assertIn("--work-type", args)
        self.assertNotIn("--from", args)

    def test_local_ranking(self):
        plan = dict(topic="水稻", ranking_terms=["rice"], concepts=[["Oryza sativa"]])
        self.assertEqual(library.ranking_query(plan), "水稻 rice Oryza sativa")
        with self.assertRaises(ValueError):
            library.ranking_query(dict(plan, ranking_terms="rice"))

    def test_title_focus(self):
        records = [
            dict(title="A study of rice", abstract="rice genomes"),
            dict(title="3,000 rice genomes", abstract="test " * 2000),
        ]
        self.assertIs(library.rank(records, "3000 rice genomes", focus="title")[0][1], records[1])
        with self.assertRaises(ValueError):
            library.rank(records, "rice", focus="unknown")

    def test_cross_year_data(self):
        paper = dict(doi="10.1234/ab", date="2025-12", date_epub="2025-12", date_print="2026-03")
        rows = survey.year_review([paper, dict(date="2026", date_print="2026-03")])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["dates"]["first_public"], "2025-12")
        self.assertNotIn("citation", rows[0]["dates"])

    def test_provider_errors(self):
        with patch("urllib.request.urlopen", side_effect=socket.timeout()):
            with self.assertRaises(TimeoutError):
                common.http_get("https://example.org", retries=0)
        for result in ({"error": "failed"}, {"count": "3", "idlist": []}, {}):
            with patch("search_pubmed.get_json", return_value={"esearchresult": result}):
                with self.assertRaises(ValueError):
                    search_pubmed.esearch("test")
        state = {}
        with patch("search_europepmc.get_json", return_value={"error": "failed"}):
            search_europepmc.search("test", state=state)
        self.assertTrue(state["degraded"])
        with patch("search_pubmed.esearch", return_value=(["123"], 1, "")), patch(
            "search_pubmed.esummary", return_value={}
        ):
            with self.assertRaises(ValueError):
                search_pubmed.search("test", abstracts=False)
        with patch("search_pubmed.get_json", return_value={"esearchresult": {"count": "0", "idlist": []}}):
            self.assertEqual(search_pubmed.esearch("test")[1], 0)


class SourceChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.work = dict(id="a", title="Tissue specific gene expression atlas", doi="10.1234/test", peer=True)
        self.analysis = dict(
            claims=[
                dict(
                    text="Question",
                    evidence=[dict(work="a", level="abstract", finding="Unverified", stance="support")],
                )
            ]
        )
        survey.save(self.root / "works.json", [self.work])
        survey.save(self.root / "analysis.json", self.analysis)
        survey.save(self.root / "fulltext_requests.json", [{"work": "a"}])

    def run_request(self, **kwargs):
        from argparse import Namespace

        opts = dict(action="request", discover=False, offline=False, zotero=False)
        return fulltext.run(self.root, Namespace(**{**opts, **kwargs}), None)

    def test_public_hints(self):
        loc = dict(is_oa=True, pdf_url="https://example.org/paper.pdf")
        self.assertEqual(access.openalex_urls(dict(locations=[loc])), [loc["pdf_url"]])
        self.assertFalse(access.openalex_urls(dict(locations=[dict(loc, version="submittedVersion")])))
        self.assertFalse(access.known_source(dict(self.work, arxiv="2501.12345")))
        link = dict(availabilityCode="F", documentStyle="html", url="https://example.org/article")
        record = dict(
            fullTextUrlList=dict(
                fullTextUrl=[link, dict(link, availabilityCode="S"), dict(link, url="file:///tmp/private")]
            )
        )
        self.assertEqual(search_europepmc.norm(record)["oa_urls"], [link["url"]])
        for flag, count in [(False, 0), (True, 1)]:
            config = [dict(work="a", open_url=link["url"], force_request=flag)]
            survey.save(self.root / "fulltext_requests.json", config)
            self.run_request()
            self.assertEqual(len(survey.read(self.root / "out/fulltext/requests.json")), count)

    def test_preprint_under_journal_doi(self):
        preprint = "https://www.biorxiv.org/content/early/2023/07/02/example.full.pdf"
        for edition in ({"oa_urls": [preprint]}, {}):
            work = dict(self.work, **edition)
            row = fulltext.requested([work], self.analysis, hints={work["doi"]: preprint})[0]
            self.assertFalse(row["open_url"])
            self.assertEqual(row["preprint"], preprint)
        with patch("search_europepmc.search", return_value=([dict(self.work, oa_urls=[preprint])], 1, "")):
            self.run_request(discover=True)
        out = self.root / "out/fulltext"
        self.assertEqual(survey.read(out / "sources.json"), [])
        self.assertEqual(survey.read(out / "requests.json")[0]["preprint"], preprint)

    def test_degraded_lookup_retry_and_cache(self):
        def interrupted(query, max_n, state):
            self.assertNotIn(self.work["title"], query)
            state["degraded"] = "HTTP 503 (not available)"
            return [], None, query

        with patch("search_europepmc.search", side_effect=interrupted) as lookup:
            with self.assertRaises(ValueError):
                self.run_request(discover=True, offline=True)
            lookup.assert_not_called()
            self.assertEqual(self.run_request(discover=True), 2)
            self.run_request(offline=True)
            self.assertEqual(lookup.call_count, 1)
        output = self.root / "out/fulltext"
        self.assertEqual(survey.read(output / "requests.json"), [])
        self.assertEqual(len(survey.read(output / "deferred.json")), 1)
        self.assertTrue(fulltext.report_requests(self.root, [self.work], self.analysis)[0]["lookup_pending"])
        with patch(
            "search_europepmc.search", return_value=([dict(doi="10.1234/TEST", pmcid="PMC123")], 1, "")
        ):
            self.assertEqual(self.run_request(discover=True), 0)
        self.run_request(offline=True)
        self.assertEqual(survey.read(output / "deferred.json"), [])
        self.assertIn("PMC123", survey.read(output / "sources.json")[0]["open_url"])
        self.assertEqual(survey.read(self.root / "analysis.json"), self.analysis)

    def test_zotero_offline_attachment(self):
        path = self.root / "文献 01.PDF"
        path.write_bytes(b"test only")
        (self.root / "unrelated.txt").write_text("ignored")
        self.assertEqual(fulltext.expand_files([self.root]), [path])
        parent = dict(key="PARENT01", data=dict(DOI="https://doi.org/10.1234/TEST"))
        attachment = dict(key="CHILD001", data=dict(itemType="attachment", contentType="application/pdf"))
        rows = fulltext.requested([self.work], self.analysis)
        for replies in (
            [[parent, parent]],
            [[parent], [attachment, attachment]],
            [[parent], [attachment], "https://example.org/not-local.pdf"],
        ):
            with patch("access.zotero_get", side_effect=replies):
                self.assertFalse(access.zotero_pdfs(rows))
        responses = [[parent], [attachment], path.as_uri()]
        for matches in (False, True):
            header = self.work["title"] + "\n" + (self.work["doi"] if matches else "10.1234/wrong")
            with patch("access.zotero_get", side_effect=responses), patch(
                "fulltext.extract", return_value=("a" * 64, [header])
            ):
                self.assertEqual(self.run_request(offline=True, zotero=True), 0 if matches else 2)
            state = survey.read(self.root / ".survey/fulltext/state.json")
            self.assertEqual("a" in state["received"], matches)
        self.assertEqual(survey.read(self.root / "analysis.json"), self.analysis)
        self.assertEqual(survey.read(self.root / "out/fulltext/requests.json"), [])
        self.assertFalse(fulltext.report_requests(self.root, [self.work], self.analysis))
