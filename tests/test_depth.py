"""Cross-field depth choice, batch evidence assembly and non-destructive continuation."""
import contextlib
import csv
import io
from unittest import mock
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import survey
from brief import pool, prepare
from pacing import budget, configure, DEPTHS, PURPOSES, profile, depth_for

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Depth(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.p = self.root/"first"

    def cli(self, *args, code=0):
        proc = subprocess.run([sys.executable, "-B", ROOT/"survey.py", *args], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, code, (proc.stdout+proc.stderr)[-1800:])
        return proc.stdout+proc.stderr

    def test_menu_and_choice_gate(self):
        for lang in ("zh", "en"):
            rows = json.loads(self.cli("modes","--json","--lang",lang))
            self.assertEqual([r["mode"] for r in rows], ["express","quick","standard","deep"])
            self.assertTrue(all(r.get("tradeoff") for r in rows))
        msg = self.cli("init",self.p,"--topic","No preference",code=2)
        for mode in DEPTHS:
            self.assertIn(mode,msg)
        self.assertFalse(self.p.exists())
        self.cli("init",self.p,"--topic","Air quality","--minutes","8","--purpose","methods")
        info = json.loads(self.cli("budget",self.p))
        self.assertEqual((info["depth"],info["purpose"],info["minutes"]),("express","methods",8))

    def test_tradeoffs_are_visible_across_interfaces(self):
        skill = (ROOT/"SKILL.md").read_text(encoding="utf-8").replace("**","")
        for lang in ("zh", "en"):
            menu = self.cli("modes","--lang",lang)
            rows = json.loads(self.cli("modes","--lang",lang,"--json"))
            self.assertIn("计费" if lang == "zh" else "cost",menu)
            self.assertIn("HTML",menu)
            for option in rows:
                for key in ("best_for","coverage","risk"):
                    self.assertTrue(option[key])
                    self.assertIn(option[key],option["tradeoff"])
                self.assertIn(option["tradeoff"],menu)
                if lang == "zh":
                    self.assertIn(option["tradeoff"],skill)
            self.assertEqual(len({o["risk"] for o in rows}),4)
            direct = self.cli("init",self.root/lang,"--lang",lang,"--minutes","20")
            self.assertIn(rows[1]["tradeoff"],direct)
            self.assertNotIn(rows[0]["tradeoff"],direct)
            self.assertIn("20",direct)
        short = self.cli("init",self.p,"--minutes","3")
        self.assertIn("预算低于",short)
        changed = self.cli("expand",self.p,"--mode","deep","--lang","en","--to",self.root/"branch")
        self.assertIn("Paywalls",changed)

    def test_time_and_goals_are_orthogonal(self):
        self.assertEqual([depth_for(n) for n in [8,15,30,45,60,120,180,300]],
                         ["express","quick","quick","quick","standard","standard","deep","deep"])
        for mode in DEPTHS:
            for purpose in PURPOSES:
                p = configure(mode,purpose)
                self.assertEqual((profile(p)["depth"], profile(p)["purpose"]),(mode,purpose))
                start = dt.datetime.fromisoformat(p["started_at"])
                for fraction, phase in [(0,"search"),(.6,"synthesize"),(.9,"finish"),(1,"over")]:
                    self.assertEqual(budget(p,start+dt.timedelta(minutes=p["budget_minutes"]*fraction))["phase"],phase)
        self.assertEqual(profile(dict(mode="discovery"))["purpose"],"discovery")
        self.assertEqual(budget({})["phase"],"unknown")

    def test_abstract_markup_and_supplementary_identity(self):
        from search_crossref import norm
        a = norm({"DOI":"10.1000/part.s001", "abstract":
            "<jats:p>p &lt; 0.05</jats:p><jats:p>H<jats:sub>2</jats:sub>O &amp; salt.</jats:p>"})
        self.assertEqual(a["abstract"],"p < 0.05 H2O & salt.")
        self.assertEqual(a["doi"],"10.1000/part.s001")
        self.assertFalse(norm({})["abstract"])

    def test_defer_explicit_empty_failure_only(self):
        self.cli("init",self.p,"--mode","express","--defer-failed",code=1)
        self.assertFalse(self.p.exists())
        self.cli("init",self.p,"--mode","express")
        plan = survey.read(self.p/"plan.json")
        one, two = plan["queries"]
        path, first = survey.paths(self.p,one,"express")
        other, second = survey.paths(self.p,two,"express")
        survey.save(first,dict(status="failed",query=one))
        survey.save(second,dict(status="deferred",query=two))
        self.assertFalse(survey.defer_unavailable(self.p,plan))
        survey.write_jsonl(path,[dict(title="A work")])
        survey.save(first,dict(status="success",query=one,count=1,hash=survey.digest(path.read_bytes())))
        survey.save(second,dict(status="partial",query=two,count=2))
        self.assertFalse(survey.defer_unavailable(self.p,plan))
        survey.save(second,dict(status="failed",query=two))
        self.assertTrue(survey.defer_unavailable(self.p,plan))
        self.assertEqual(plan["queries"],[one])
        self.assertEqual(plan["deferred_queries"],[two])
        self.assertIn(two["source"],survey.reconcile(self.p,[],[])["followup"])
        copy = self.root/"again"
        self.cli("expand",self.p,"--mode","standard","--to",copy)
        self.assertIn(two,survey.read(copy/"plan.json")["queries"])

    def test_lookup_entry_and_provider_history(self):
        self.cli("init",self.p,"--mode","express","--lookup","unknown=q",code=1)
        self.assertFalse(self.p.exists())
        def fake(root, plan):
            self.assertEqual(len(plan["queries"]), 2)
            for n, q in enumerate(plan["queries"]):
                path, state = survey.paths(root, q, plan["mode"])
                path.parent.mkdir(parents=True, exist_ok=True)
                survey.write_jsonl(path,[dict(title="Paper "+str(n),doi="10.1000/test"+str(n),
                                authors=["Test Author"], abstract="Test sentence", date="2023")])
                survey.save(state,dict(query=q,hash=survey.digest(path.read_bytes()),count=1,status="success"))
            return 0
        out = io.StringIO()
        argv = ["survey.py","init",str(self.p),"--mode","express","--lookup","openalex=method",
                "--lookup","openalex=method","--lookup","pubmed=second"]
        with mock.patch.object(sys,"argv",argv), mock.patch.object(survey,"search",fake), contextlib.redirect_stdout(out):
            survey.main()
        self.assertIn("candidates=2",out.getvalue())
        self.assertIn("Test Author",self.cli("packet",self.p,"--ids","1"))
        q = dict(source="openalex",query="x")
        for mode, duration in [("express","20"), ("quick","45")]:
            self.assertEqual(survey.query_args(q,mode)[-2:],["--timeout",duration])
        self.assertNotIn("--timeout",survey.query_args(q,"deep"))
        _, state = survey.paths(self.p,q,"express")
        survey.save(state,dict(query=q,status="deferred"))
        result = survey.reconcile(self.p,[],[])
        self.assertIn("openalex",result["followup"])
        self.assertEqual(len(result["retrieval"]["earlier_problems"]),1)

    def create(self):
        self.cli("init", self.p, "--mode","express","--topic","Coastal habitat","--purpose","discovery")
        plan = survey.read(self.p/"plan.json")
        plan["queries"] = [dict(source="local",file="library.json")]
        survey.save(self.p/"plan.json", plan)
        self.lib = [dict(title=title, doi="10.1000/item"+str(i), date="2024", authors=["Test Author"],
                         abstract="Habitat observations were limited to one shore.")
                    for i,title in enumerate(["Marsh observations","Island survey","Port history"])]
        survey.save(self.p/"library.json", self.lib)
        self.cli("run",self.p,"--offline")
        self.assertIn("Port history",self.cli("packet",self.p))
        self.assertIn("limited to one shore",self.cli("packet",self.p,"--ids","1"))
        sig, rows = pool(self.p)
        keep = next(k for k,w in rows.items() if w["title"]=="Marsh observations")
        self.brief = dict(pool=sig,reviewed=True,summary="Within <one> site", next="Study more sites",
                          limits="Local collection only", keep=[dict(id=keep,anchor="limited to one shore",
                          featured=True, finding="A single site was studied")],
                          claims=[dict(text="Evidence is local", summary="One site", ids=[keep])],
                          exclude=[dict(ids=sorted(rows.keys()-{keep}),reason="Outside scope",
                                        criterion="Only marsh habitats",why="Not a marsh census")])
        survey.save(self.p/"brief.json",self.brief)
        self.cli("compose",self.p)

    def test_batch_evidence_and_guardrails(self):
        self.create()
        self.cli("compose",self.p)
        self.cli("deliver",self.p,"--offline","--no-map")
        text = (self.p/"out/survey.html").read_text(encoding="utf-8")
        self.assertIn("Within &lt;one&gt; site",text)
        self.assertNotIn("Habitat observations were limited",text)
        w, = survey.read(self.p/"works.json")
        self.assertEqual((w["verification"],w["peer"],w["reading_depth"]),("reported",False,"abstract"))
        before = (self.p/"screening.csv").read_bytes()
        for kw in [dict(reviewed=False),dict(pool="stale"),dict(exclude=[]),
                   dict(keep=[dict(self.brief["keep"][0],anchor="not in this paper")])]:
            with self.assertRaises(ValueError):
                prepare(self.p, survey.read(self.p/"plan.json"), survey.read(self.p/"meta.json"),dict(self.brief,**kw))
            self.assertEqual((self.p/"screening.csv").read_bytes(),before)
        survey.save(self.p/"works.json",[dict(w,contrib="Edited")])
        self.assertIn("changed manually",self.cli("compose",self.p,code=1))

    def test_delivery_rechecks_evidence_after_merge(self):
        self.create()
        path = self.p/"candidates.jsonl"
        original = path.read_bytes()
        rows = survey.read_records(path)
        rows[self.brief["keep"][0]["id"]-1].pop("abstract")
        survey.write_jsonl(path, rows)
        self.cli("deliver",self.p,"--offline","--no-map",code=1)
        issues = survey.read(self.p/"out/reconciliation.json")["issues"]
        self.assertTrue(any("Candidate pool changed" in i for i in issues))
        self.assertTrue(any("excerpt missing" in i for i in issues))
        self.assertFalse((self.p/"out/survey.html").exists())
        path.write_bytes(original)
        self.cli("deliver",self.p,"--offline","--no-map")

    def test_incremental_reuse(self):
        self.create()
        self.cli("deliver",self.p,"--offline","--no-map")
        original = (self.p/"out/survey.html").read_bytes()
        copy = self.root/"next"
        self.cli("expand",self.p,"--mode","standard","--to",copy,"--focus","Shore diversity")
        self.assertFalse((copy/"out/survey.html").exists())
        plan = survey.read(copy/"plan.json")
        self.assertEqual(plan["purpose"],"discovery")
        self.assertEqual(len(plan["continuation"]["reused"]),1)
        self.assertIn("resume",self.cli("run",copy,"--offline"))
        self.assertEqual(survey.read(copy/"out/continuation.json"),dict(added=[],changed=[],missing=[]))
        survey.save(copy/"library.json",self.lib+[dict(self.lib[0],title="New Study",doi="10.1000/new")])
        self.cli("run",copy,"--offline")
        self.assertEqual(survey.read(copy/"out/continuation.json")["added"],["doi:10.1000/new"])
        with (copy/"screening.next.csv").open(encoding="utf-8-sig") as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(sorted(r["include"] for r in rows),["","0","0","1"])
        self.cli("expand",self.p,"--mode","quick","--to",copy,code=1)
        self.assertEqual(original,(self.p/"out/survey.html").read_bytes())

    def test_upgrade_keeps_revision_and_omits_private_inputs(self):
        from fulltext import fingerprint
        self.create()
        works = survey.read(self.p/"works.json")
        analysis = survey.read(self.p/"analysis.json")
        baseline = fingerprint([works,analysis])
        stamp = "20251211-135903-213983"
        revision = self.p/"out"/"revisions"/stamp
        private = self.p/".survey"/"fulltext"
        analysis["claims"][0].update(text="A revised finding")
        for name, obj in [("analysis",analysis), ("works",works), ("fulltext_requests",[])]:
            survey.save(revision/(name+".json"), obj)
        survey.save(private/"state.json",dict(latest=stamp, baseline=baseline, analysis_hash=fingerprint(analysis),
                                             received={works[0]["id"]: {}}))
        survey.save(private/"pages.json",["private"])
        dest = self.root/"revision"
        self.cli("expand",self.p,"--mode","standard","--to",dest)
        self.assertFalse((dest/".survey/fulltext/pages.json").exists())
        self.assertEqual(survey.read(dest/"analysis.json"),analysis)
        self.assertEqual(survey.read(dest/"plan.json")["continuation"]["pending_reviews"], [works[0]["id"]])
        survey.save(revision/"analysis.json",{})
        self.cli("expand",self.p,"--mode","deep","--to",self.root/"invalid",code=1)
        self.assertFalse((self.root/"invalid").exists())

    def test_expansion_preserves_limited_queries(self):
        self.cli("init",self.p,"--mode","express")
        q=dict(source="pubmed",query="migration")
        survey.save(self.p/"plan.json",dict(mode="express",topic="movement",queries=[q]))
        file, state=survey.paths(self.p,q,"express")
        file.parent.mkdir(parents=True)
        survey.write_jsonl(file,[dict(title="A record",pmid="1234")])
        survey.save(state,dict(format=2,status="success",hash=survey.digest(file.read_bytes()),
                               count=1,counts=[dict(retrieved=1,hits=999)]))
        copy = self.root/"deeper"
        self.cli("expand",self.p,"--mode","deep","--to",copy)
        old, new=survey.read(copy/"plan.json")["queries"]
        self.assertEqual((old["max"],new["max"]),(20,500))
        self.assertTrue(survey.paths(copy,old,"deep")[0].exists())
        self.assertFalse(survey.paths(copy,new,"deep")[0].exists())
        file.write_text("changed",encoding="utf-8")
        other=self.root/"other"
        self.cli("expand",self.p,"--mode","deep","--to",other,code=1)
        self.assertFalse(other.exists())

    @unittest.skipUnless(sync_playwright, "Playwright is optional")
    def test_express_first_screen_and_navigation(self):
        self.create()
        self.cli("deliver", self.p,"--offline","--no-map")
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            for width in (390,1440):
                page=browser.new_page(viewport={"width":width,"height":880})
                page.set_default_timeout(4000)
                page.context.set_offline(True)
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto((self.p/"out/survey.html").as_uri())
                page.wait_for_function("window.__SURVEY_READY__")
                page.add_style_tag(content="html,*{scroll-behavior:auto!important}")
                self.assertFalse(page.locator("#wt").is_visible())
                self.assertIn("极速",page.locator(".depth-tag").inner_text())
                self.assertEqual(page.locator(".stats button b").all_text_contents(),["3","1","1","1"])
                self.assertIn("基于摘要",page.locator(".hero .sub").inner_text())
                page.locator(".stats button").first.click()
                self.assertTrue(page.locator("#scope-body").is_visible())
                page.locator(".brief-pick").first.click()
                self.assertTrue(page.locator("#drawer").is_visible())
                page.locator("#close").click()
                page.locator("#see-scope").click()
                self.assertTrue(page.locator("#scope-body").is_visible())
                page.locator("#jump").click()
                self.assertTrue(page.locator("#wt").is_visible())
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
                self.assertEqual(errors,[])
                page.close()
            browser.close()
