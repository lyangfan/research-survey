"""Cross-field checks for name probes, evidence links, dates and reading paths."""
import csv
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import survey
from discovery import target_queries, validate_boolean
from guides import make_guides
from reconcile import reconcile, scan, write_report


class Coverage(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.work = dict(id="a", name="Public hours", title="A longer evening",
                         doi="10.1020/new", preprint_doi="10.1011/previous", dirs="H", primary="H",
                         peer=True, venue_type="journal", date="2002", publication_year=2004, featured=True)
        self.plan = dict(targets=[dict(name="Survey register", doi="10.1011/previous", source="local")])
        self.review = dict(targets={"Survey register": dict(work="a")},
                           resources={"a": dict(status="unknown", note="Only abstract available")})

    def report(self, repos=None):
        survey.save(self.root/"plan.json", self.plan)
        survey.save(self.root/"review.json", self.review)
        return reconcile(self.root, [self.work], repos or [])

    def test_shared_citations_are_checked_before_synthesis(self):
        from citation_index import coverage
        # Normalized seeds, duplicate links, and a version represented under another ID.
        survey.save(self.root/"forward-index.json", {
            "PMID:50": ["100", "PMID:100"], "51": ["100", "101"],
            "doi:10.1011/previous": ["10.1020/other", "arxiv:2001.01111"]})
        survey.write_jsonl(self.root/"candidates.jsonl",[self.work, {"pmid":"51","title":""}])
        report=self.report()
        write_report(self.root,report)
        result=survey.read(self.root/"out/citation-gaps.json")
        self.assertEqual((result["shared"],result["with_title"],result["single_seed_unmatched"]),(2,1,1))
        self.assertEqual(result["missing"],{"pmid:51":["pmid:100","pmid:101"]})
        self.assertTrue(any("citation_limit" in i for i in report["issues"]))
        self.assertIn("--no-abstracts",survey.query_args(result["queries"][0],"standard"))
        self.review["citation_limit"]="Provider unavailable. One title remains unchecked."
        self.assertFalse(self.report()["issues"])
        survey.write_jsonl(self.root/"candidates.jsonl",[self.work, {"pmid":"51","title":"A new record"}])
        self.assertEqual(self.report()["citation_index"]["missing"],{})
        many=coverage({str(k):["301","302"] for k in range(1,127)},[])
        self.assertEqual([q["max"] for q in many["queries"]],[50,50,26])
        with self.assertRaises(ValueError):
            coverage({"123":"456"},[])

    def test_date_order_and_precision(self):
        from unittest.mock import patch
        import search_pubmed as pm
        args=survey.query_args(dict(source="pubmed",query="literature",sort="pub_date"),"standard")
        self.assertEqual(args[-2:],["--sort","pub_date"])
        with self.assertRaises(ValueError):
            survey.query_args(dict(source="crossref",query="literature",sort="pub_date"),"standard")
        result=dict(uids=["42"])
        result["42"]=dict(title="A new record",epubdate="2020 Nov 4",pubdate="2020 Nov",
                          sortpubdate="2020/11/01 00:00")
        with patch.object(pm,"_pause"), patch.object(pm,"get_json",return_value=dict(result=result)):
            self.assertEqual(pm.esummary(["42"])["42"]["date"],"2020-11-04")

    def test_preflight(self):
        for expr in ['A OR B AND C', '(A OR B AND C)', '(A AND (B OR C)', 'A)', 'A AND "D']:
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                survey.query_args(dict(source="europepmc", query=expr), "standard")
        for expr in ['(A AND B) OR C', 'A AND (B OR C)', 'TITLE:"A OR B" AND C']:
            validate_boolean("europepmc", expr)
        validate_boolean("openalex", "Oral history of AND OR")
        with self.assertRaises(ValueError):
            survey.search(self.root, dict(queries=[dict(source="pubmed",query="A"),
                                                   dict(source="arxiv",query="B OR C AND D")], mode="standard"))
        self.assertFalse((self.root/".survey").exists())

    def test_probes(self):
        for src, term in [("europepmc",'TITLE_ABS:"Bell"'), ("pubmed",'"Bell"[tiab]'),
                          ("arxiv",'(ti:"Bell" OR abs:"Bell")'), ("openalex","Bell")]:
            t = dict(name="Bell", source=src, aliases=["Bells"], direction="H")
            qs = list(target_queries(dict(targets=[t])))
            self.assertEqual(len(qs), 2)
            self.assertEqual(qs[0]["query"], term)
            self.assertTrue(all(q["target"]=="Bell" and q["direction"]=="H" for q in qs))
            for q in qs:
                survey.query_args(q,"standard")
        self.assertFalse(list(target_queries(self.plan)))
        for targets in [[t,t], [dict(t, source="other")], [dict(t, aliases="name")]]:
            with self.assertRaises(ValueError):
                list(target_queries(dict(targets=targets)))

    def test_version_and_mentions(self):
        survey.write_jsonl(self.root/"candidates.jsonl", [
            dict(title="Archives", doi="10.1011/previous"),
            dict(title="Methods", abstract="Records from Survey Register"),
        ])
        result = self.report()
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["targets"][0]["abstract_mentions"], 1)
        self.assertEqual(result["targets"][0]["title_or_id_hits"], 1)
        self.assertTrue(result["warnings"])
        self.plan["targets"][0]["doi"]="10.1011/other"
        self.assertTrue(self.report()["issues"])
        self.review["targets"]["Survey register"]=dict(status="pending")
        self.assertTrue(self.report()["issues"])
        self.review["targets"]["Survey register"]["reason"]="unclear versions"
        self.assertFalse(self.report()["issues"])
        self.review["targets"]["ghost"]=dict(work="a")
        self.assertTrue(self.report()["issues"])

    def test_new_and_legacy(self):
        self.assertFalse(reconcile(self.root,[self.work],[])["active"])
        self.plan=dict(queries=[dict(source="pubmed",query="archive")])
        self.review["targets"]={}
        self.assertTrue(self.report()["issues"])
        self.review.update(no_targets_reason="Study of records without names")
        self.assertFalse(self.report()["issues"])
        self.review["resources"].clear()
        self.assertTrue(self.report()["issues"])

    def test_ledger_and_evidence(self):
        survey.save(self.root/"source_files.json", dict(a=["appendix.html"]))
        (self.root/"appendix.html").write_text(
            '<a href="https://github.com/ABC/Core/tree/main">Code</a> github.com/ABC/Tests.git. '
            'github.com/ABC/third. Data availability https://data.example.org/set. '
            'References 10.1020/new 10.1011/other', encoding="utf-8")
        result = self.report()
        row = result["works"][0]
        self.assertEqual(len(row["unreviewed"]), 4)
        self.assertEqual(row["doi_leads"], ["10.1011/other"])
        entry=self.review["resources"]["a"]
        entry.update(status="partial", links=[dict(url="https://github.com/abc/core", role="Core"),
            dict(url="https://github.com/abc/tests", role="Tests"),
            dict(url="https://data.example.org/set", role="=Data")],
            ignored={"https://github.com/ABC/third":"Generic dependency"})
        repos=[dict(repo="old/repo", canonical="ABC/Core", stars=0), dict(repo="abc/tests",stars=None)]
        self.assertTrue(any("abc/tests" in msg for msg in self.report(repos)["issues"]))
        entry["links"][1]["reason"]="Statistics unavailable"
        result = self.report(repos)
        self.assertFalse(result["issues"])
        write_report(self.root, result)
        with (self.root/"out/resource-ledger.csv").open(encoding="utf-8-sig") as f:
            links=list(csv.DictReader(f))
        self.assertEqual([row["in_repository_table"] for row in links], ["True","False","False"])
        self.assertEqual(links[-1]["role"], "'=Data")
        self.assertNotIn("Generic dependency", str(result["works"]))
        self.assertTrue(self.report([dict(repo="ABC/Core", stars=12, exclude=True)])["issues"])

    def test_partial_and_non_code(self):
        entry=self.review["resources"]["a"]
        entry["status"]="public"
        self.assertTrue(self.report()["issues"])
        entry.update(status="restricted", note="Archive requires permission",
                     links=[dict(url="https://archive.example.org", role="Request access")])
        self.assertFalse(self.report()["issues"])
        entry["links"][0]["url"]="javascript:void(0)"
        self.assertTrue(self.report()["issues"])
        entry.update(status="na", note="Editorial", links=[])
        self.assertFalse(self.report()["issues"])
        (self.root/"out").mkdir()
        (self.root/"out/saturation.md").write_text("NOT saturated",encoding="utf-8")
        self.assertTrue(self.report()["issues"])
        self.review["followup"]="Archive catalogue exhausted, unpublished correspondence not covered"
        self.assertFalse(self.report()["issues"])

    def test_local_only(self):
        survey.save(self.root/"source_files.json",dict(a=["../outside.txt"]))
        with self.assertRaises(ValueError):
            self.report()
        urls, _ = scan("材料可用性 https://example.org/materials。")
        self.assertEqual(urls,["https://example.org/materials"])

    def test_guide_dates_and_cross_links(self):
        works=[dict(self.work,id=str(i)) for i in range(6)]
        works.append(dict(self.work,id="else",primary="J",dirs="J;H",venue_type="conference"))
        works.append(dict(self.work,id="draft",peer=False,venue_type="preprint"))
        works.append(dict(self.work,id="online",publication_year=None,citationYear="2004"))
        focus=[dict(id="else",lead="Measure",caveat="Scope")]
        cfg=dict(focus=focus,path=[["1","Definition","Source"]])
        meta=dict(directions=[dict(key="H",name="History",guide=cfg),dict(key="J",name="Theory")])
        guides=make_guides(meta,works,"en")
        self.assertEqual(len(guides["H"]["path"]),8)
        self.assertEqual(guides["H"]["focus"][0]["id"],"else")
        self.assertEqual([w["journalYear"] for w in works], ["2004"]*6+[""]*3)
        cfg["path"]=[["else","Error","Other primary"]]
        with self.assertRaises(ValueError):
            make_guides(meta,works,"en")
        cfg.update(path=[],focus=focus*2)
        with self.assertRaises(ValueError):
            make_guides(meta,works,"en")
        cfg.update(focus=[dict(id="not-found",lead="Observation",caveat="Scope")])
        with self.assertRaises(ValueError):
            make_guides(meta,works,"en")

    def test_one_record(self):
        meta=dict(directions=[dict(key="H",name="Archival research")])
        g=make_guides(meta,[self.work],"zh")["H"]
        self.assertEqual(len(g["focus"]),1)
        self.assertFalse(g["path"])
        meta["start_direction"]="unknown"
        with self.assertRaises(ValueError):
            make_guides(meta,[self.work],"zh")

    def test_rate_limit_defers_one_source_and_resumes(self):
        import io
        import os
        from unittest.mock import patch
        from urllib.error import HTTPError
        import common

        plan = dict(mode="standard", queries=[
            dict(source="arxiv", query="first"), dict(source="arxiv", query="second"),
            dict(source="crossref",query="independent")])
        attempted = []

        def run(folder, command, *args, env, check):
            attempted.append(command)
            if command=="search_arxiv" and attempted.count(command)==1:
                error=HTTPError("https://example.org",429,"Busy",{"Retry-After":"300"},io.BytesIO())
                with patch.dict(os.environ, env), patch("urllib.request.urlopen",side_effect=error) as get:
                    with self.assertRaises(HTTPError):
                        common.http_get("https://example.org",max_wait=1)
                    self.assertEqual(get.call_count,1)
                return 2
            Path(args[-1]).touch()
            return 0

        def status(i):
            return survey.read(survey.paths(self.root,plan["queries"][i],"standard")[1])["status"]

        with patch.object(survey,"invoke",side_effect=run), patch.object(survey.time,"sleep"):
            self.assertEqual(survey.search(self.root,plan),2)
            self.assertEqual([status(i) for i in range(3)],["failed","deferred","empty"])
            self.assertEqual(attempted.count("search_arxiv"),1)
            self.assertEqual(survey.search(self.root,plan),0)
            self.assertEqual([status(i) for i in range(3)],["empty"]*3)
            self.assertEqual(attempted.count("search_crossref"),1)

    def test_renamed_repository_and_abstract(self):
        survey.write_jsonl(self.root/"candidates.jsonl", [
            dict(doi=self.work["doi"], abstract="https://github.com/abc/old_name")])
        self.review["resources"]["a"]=dict(status="public",note="Maintainer confirmed rename",
            links=[dict(role="Repository",url="https://github.com/abc/old-name")])
        self.assertTrue(self.report([dict(repo="abc/old-name",stars=1)])["issues"])
        self.assertFalse(self.report([dict(repo="abc/old_name",canonical="abc/old-name",stars=1)])["issues"])

    def test_named_pool_excludes_manual_additions(self):
        from audit import audit
        q = dict(source="pubmed",target="Survey register",query='"Survey register"[tiab]',strategy="name")
        self.plan["queries"]=[q]
        survey.save(self.root/"review.json",self.review)
        path = self.root/"raw.jsonl"
        state = self.root/"state.json"
        survey.save(state, dict(status="success"))
        survey.write_jsonl(path, [dict(title="A study mentions Survey register",doi="10.1234/other")])
        survey.write_jsonl(self.root/"cand_must.jsonl",[self.work])
        survey.write_jsonl(self.root/"candidates.jsonl",[self.work])
        (self.root/"works.json").write_text("[]", encoding="utf-8")
        audit(self.root,self.plan,lambda q:(path,state),"screening.csv")
        record=survey.read(self.root/"out/named-search.json")[0]
        self.assertIsNone(record["id_rank"])
        self.assertEqual(record["title_mentions"],1)
        survey.write_jsonl(path, [dict(title="Other"),dict(title="Former title",doi="10.1011/previous")])
        audit(self.root,self.plan,lambda q:(path,state),"screening.csv")
        self.assertEqual(survey.read(self.root/"out/named-search.json")[0]["id_rank"],2)

    def test_two_dates_one_paper(self):
        from guides import publication_events
        paper=dict(self.work, published_online="2003-08-05",journalYear="2004",url="https://example.org/pub",
                   preprint_url="https://example.org/preprint")
        events=[dict(url=paper["preprint_url"],date=paper["date"])]
        publication_events(dict(publication_events=False),[paper],events,"en","2005")
        self.assertEqual(len(events),1)
        for _ in range(2):
            publication_events({},[paper],events,"en","2005")
        self.assertEqual(len(events),2)
        self.assertEqual(events[-1]["date"],"2003-08-05")
        self.assertEqual(events[-1]["url"],paper["url"])

    def test_partial_overlap_is_not_a_seed(self):
        from discovery import expansion_candidates
        plan=dict(topic="档案数字化研究", ranking_terms=["digital archive"])
        unrelated=dict(title="工业数字化控制研究",doi="10.1234/no")
        exact=dict(title="档案数字化研究", doi="10.1234/title")
        verified=dict(title="Long-term access to fragile documents",doi="10.1234/verified")
        self.assertFalse(expansion_candidates(plan,[unrelated]))
        self.assertEqual(expansion_candidates(plan,[unrelated,exact]), [exact])
        rows=[unrelated,exact,verified]
        self.assertEqual(expansion_candidates(plan,rows,[dict(doi=verified["doi"])]),[verified])
        self.assertFalse(expansion_candidates(plan,rows,[verified],[exact,verified]))

    def test_failed_expansion_preserves_base(self):
        from unittest.mock import patch
        plan = dict(mode="standard",topic="topic", queries=[dict(source="pubmed",query="topic")])
        survey.save(self.root/"plan.json",plan)
        survey.save(self.root/"meta.json",dict(title="Topic"))
        args=["survey.py","search",str(self.root),"--rounds","1"]
        with patch.object(sys,"argv",args), patch.object(survey,"search",side_effect=[0,2]), \
             patch.object(survey,"pools",return_value=[]), \
             patch.object(survey,"merge",return_value=[dict(title="Topic",doi="10.1234/abc")]):
            self.assertEqual(survey.main(),2)
        self.assertEqual(survey.read(self.root/"plan.json"),plan)
        attempts=list((self.root/"out/failed-expansions").glob("*.json"))
        self.assertEqual(len(attempts),1)
        self.assertEqual(len(survey.read(attempts[0])),2)
        self.assertTrue(any("expansion" in msg for msg in self.report()["issues"]))

    def test_pubmed_articles_and_books(self):
        from unittest.mock import patch
        import search_pubmed as pm
        ids=["1","2","3"]
        docs="""<PubmedArticleSet>
          <PubmedArticle><MedlineCitation><PMID>1</PMID><Article>
            <Abstract><AbstractText>Study</AbstractText></Abstract>
          </Article></MedlineCitation></PubmedArticle>
          <PubmedBookArticle><BookDocument><PMID>2</PMID><Book>
            <BookTitle>Annual <i>Review</i></BookTitle><Publisher><PublisherName>Agency</PublisherName></Publisher>
            <AuthorList><Author><CollectiveName>Working Group</CollectiveName></Author></AuthorList></Book>
            <Abstract><AbstractText>Report</AbstractText></Abstract>
          </BookDocument></PubmedBookArticle>
          <PubmedBookArticle><BookDocument><PMID>3</PMID><Book>
            <BookTitle>Index</BookTitle><AuthorList><Author><CollectiveName>Editors</CollectiveName></Author></AuthorList>
          </Book><ArticleTitle>Chapter <i>one</i></ArticleTitle></BookDocument></PubmedBookArticle>
        </PubmedArticleSet>"""
        data={"result":dict(uids=ids)}
        data["result"].update({i:dict(doctype="book" if i!="1" else "citation",
            title="Study title" if i=="1" else "",booktitle="Index" if i=="3" else "") for i in ids})
        with patch.object(pm,"esearch",return_value=(ids,3,"")), patch.object(pm,"_pause"), \
             patch.object(pm,"http_get",return_value=docs),patch.object(pm,"get_json",return_value=data):
            article,report,chapter=pm.search("Query")[0]
            self.assertEqual(article["abstract"],"Study")
            self.assertEqual((report["title"],report["abstract"],report["venue"]),("Annual Review","Report","Agency"))
            self.assertEqual(report["corporate_author"],["Working Group"])
            self.assertEqual((chapter["title"],chapter["venue"]),("Chapter one","Index"))
            self.assertNotIn("Editors",chapter["authors"])
            self.assertEqual(pm.search("Query",abstracts=False)[0][2]["title"],"Index")
            with patch.object(pm,"http_get",return_value=docs.replace("<PMID>2</PMID>","")):
                with self.assertRaisesRegex(ValueError,"incomplete PubMed"):
                    pm.search("Query")

    def test_comparison_names(self):
        from comparisons import comparison_queries, related_names
        works = [dict(id="a",name="Model One",dirs=["A","B"],featured=True),
                 dict(id="b",name="Archive",dirs=["B","A"],featured=True),
                 dict(id="c",name="Other",dirs=["A"],featured=True),
                 dict(id="d",name="No query",dirs=["C"],featured=True,search_name="")]
        probes=list(comparison_queries(works,{},"pubmed",2))
        self.assertEqual(len(probes),2)
        self.assertEqual(probes[0]["query"],'"Model One"[tiab] AND "Archive"[tiab]')
        docs=[dict(doi="10.1234/xyz",title="Crosswalk",
                   abstract="Three resources (Model One, Archive, and Counterexample) were reviewed."),
              dict(title="Model One (Other, Unrelated)")]
        res=related_names(probes[0],docs,[])
        self.assertEqual(res[0]["names"],["Counterexample"])
        text = "In this dataset, Model One, Archive, and related methods were tested."
        self.assertFalse(related_names(probes[0],[dict(abstract=text)],[]))
        self.assertEqual(res[0]["source_ids"],["doi:10.1234/xyz"])
        self.assertFalse(related_names(probes[0],docs,["counterexample"]))
        self.assertFalse(list(comparison_queries(works[:1],{},"pubmed")))
        self.assertFalse(list(comparison_queries(works[2:],{},"pubmed")))

    def test_comparisons_never_edit_primary_dataset(self):
        import argparse
        from unittest.mock import patch
        survey.save(self.root/"works.json",[dict(self.work,search_name="分时开放"),
                                            dict(self.work,id="b",search_name="预约服务")])
        survey.save(self.root/"meta.json",dict())
        frozen=(self.root/"works.json").read_bytes()
        args=argparse.Namespace(probe="openalex",limit=1,offline=True,refresh=False)
        with patch.object(survey,"search",side_effect=AssertionError("offline")):
            self.assertEqual(survey.comparisons(self.root,args),0)
        folder=self.root/"out/comparisons/openalex"
        row=survey.read(folder/"leads.json")[0]
        self.assertEqual(row["status"],"not_run")
        self.assertEqual(row["query"]["terms"],["分时开放","预约服务"])
        from comparisons import related_names, comparison_queries
        results = related_names(row["query"],[dict(abstract="比较对象：分时开放、预约服务和流动服务。")],[])
        self.assertEqual(results[0]["names"],["流动服务"])
        self.assertFalse(list(comparison_queries([self.work,dict(self.work,name="Private",venue_type="report")],
                                                 {}, "openalex")))
        self.assertEqual((self.root/"works.json").read_bytes(),frozen)
        self.assertFalse((self.root/"plan.json").exists())
