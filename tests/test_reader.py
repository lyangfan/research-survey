"""End-to-end local HTML checks, with all external requests disabled."""
from pathlib import Path
import sys
import tempfile
import unittest

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import build


@unittest.skipUnless(sync_playwright, "Playwright is optional")
class Reader(unittest.TestCase):
    def test_controls(self):
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            out = Path(tmp)/"sample.html"
            build.render(ROOT/"examples"/"agent-science-mini", str(out), no_download=True, strict=True, no_map=True)
            browser = pw.chromium.launch()
            p = browser.new_page(viewport={"width":1440,"height":950})
            p.set_default_timeout(5000)
            p.context.set_offline(True)
            errors = []
            p.on("pageerror", lambda e:errors.append(str(e)))
            p.goto(out.as_uri())
            p.wait_for_function("window.__SURVEY_READY__")
            p.add_style_tag(content="html{scroll-behavior:auto!important}")
            self.assertFalse(p.locator("#map").is_visible())
            self.assertEqual(p.locator('#toc a[href="#scope"]').inner_text().split()[-1],"范围与方法")
            scope = p.locator("#scope-details > summary")
            self.assertIn("收录 10 项",scope.inner_text())
            self.assertFalse(p.locator("#scope-body").is_visible())
            scope.press("Enter")
            self.assertTrue(p.locator("#scope-body").is_visible())
            scope.press("Space")
            self.assertFalse(p.locator("#scope-body").is_visible())
            self.assertEqual(p.locator(".fd-words p strong").first.inner_text(), "16.9%")
            self.assertIn("案例",p.locator(".fd-context").inner_text())
            self.assertAlmostEqual(p.locator(".fd-track").first.evaluate(
                "el=>el.firstChild.getBoundingClientRect().width / el.getBoundingClientRect().width"),.169,delta=.001)
            p.locator(".fd-source").first.click()
            self.assertIn("16.9%", p.locator("#drawer").inner_text())
            p.keyboard.press("Escape")
            trigger = p.locator(".fd-trigger").first
            trigger.press("Enter")
            self.assertEqual(trigger.get_attribute("aria-expanded"),"true")
            p.locator("#claims .cite").first.click()
            self.assertIn("16.9%", p.locator("#drawer").inner_text())
            p.keyboard.press("Escape")
            p.locator("#jump").click()
            p.locator("#wq").fill("10.1038/s41586-026-10644-y")
            self.assertEqual(p.locator("#wt tbody tr").count(),1)
            p.locator("#wyr").select_option("2025")
            self.assertEqual(p.locator("#wt tbody tr").count(),1)
            p.locator("#wyr").select_option("cite:2026")
            self.assertEqual(p.locator("#wt .wd").first.inner_text(),"2026")
            p.locator("#wyr").select_option("cite:2025")
            self.assertEqual(p.locator("#wt tbody tr").count(),0)
            p.locator("#wyr").select_option("")
            for ext in ("csv", "bib", "ris"):
                p.locator("#format").select_option(ext)
                with p.expect_download() as transfer:
                    p.locator("#download").click()
                raw = transfer.value.path().read_text(encoding="utf-8")
                self.assertIn("Co-Scientist", raw)
                self.assertIn("2026", raw)
                self.assertNotIn("MOOSE-Chem", raw)
            p.locator("#wq").fill("")
            p.locator("#wt [data-save]").first.click()
            p.locator("#favorites").click()
            self.assertEqual(p.locator("#wt tbody tr").count(),1)
            p.locator("#favorites").click()
            p.locator("#wt [data-compare]").nth(0).click()
            p.locator("#wt [data-compare]").nth(1).click()
            p.locator("#compare-now").click()
            self.assertEqual(p.locator("#matrix th").count(),3)
            p.keyboard.press("Escape")
            p.locator('#wdirs [data-d="IDEA"]').click()
            self.assertEqual(p.locator("#wt tbody tr").count(),2)
            self.assertEqual(p.locator("#rt tbody tr:not(.det)").count(),1)
            # A local selection must replace, not intersect, the inherited direction.
            p.locator('#oss-dirs [data-k="BENCH"]').click()
            cat = p.locator('#rcats [data-c="端到端AI科学家"]')
            self.assertIn("(1)",cat.inner_text())
            cat.click()
            self.assertEqual(p.locator("#rt .repo-row").count(),1)
            p.locator('#oss-dirs [data-k="LIT"]').click()
            self.assertFalse(cat.is_visible())
            self.assertEqual(p.locator("#rt .repo-row").count(),2)
            p.locator("#repo-query").fill("STORM")
            self.assertIn("(1)",p.locator('#rcats [data-c="文献/深度研究"]').inner_text())
            p.locator("#repo-query").fill("no-matching-project")
            self.assertTrue(p.locator("#repo-empty").is_visible())
            self.assertFalse(p.locator("#rt").is_visible())
            p.locator("#repo-reset").click()
            self.assertEqual(p.locator("#rt .repo-row").count(),8)
            self.assertEqual(p.locator("#wt tbody tr").count(),2)
            for chip in p.locator("#rcats button:visible").all():
                chip.click()
                count=int(chip.inner_text().rsplit("(",1)[1][:-1])
                self.assertEqual(count,p.locator("#rt .repo-row").count())
            p.locator('#wdirs [data-d=""]').click()
            for b in p.locator("#views button").all():
                b.click()
                self.assertTrue(p.locator("#network canvas").is_visible() or p.locator("#graph-legend table").is_visible())
            p.locator("#theme").click()
            self.assertIn("dark",p.locator("html").get_attribute("class"))
            for width in [1280,1024,800,768,390,360]:
                p.set_viewport_size({"width":width,"height":844})
                p.wait_for_timeout(120)
                self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"),width+2, str(width))
            p.locator("#locale").click()
            p.wait_for_url("**?ui=en*")
            p.wait_for_function("window.__SURVEY_READY__")
            self.assertIn("Findings",p.locator("#evidence h2").inner_text())
            self.assertIn("Scope & methods",p.locator("#scope h2").inner_text())
            self.assertEqual(errors,[])
            browser.close()

    def test_focus_and_legacy_reports(self):
        import json
        import shutil
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            folder = Path(tmp)
            sample = ROOT/"examples"/"agent-science-mini"
            for name in ("meta.json","works.json","repos.json","teams.json","timeline.json"):
                shutil.copyfile(sample/name, folder/name)
            data = json.loads((sample/"analysis.json").read_text(encoding="utf-8"))
            data["flow"] = dict(retrieved=18,unique=14,screened=14,excluded=4,included=10)
            first, second, third = data["claims"]
            first["evidence"][0]["chart"] = dict(metric="Count", total=50, rows=[["A",0],["B",49]])
            second["evidence"][0]["chart"] = dict(metric="Delay", unit="ms", rows=[["A",10],["B",20]])
            data["gaps"][0].update(focus=dict(order=3, label="<svg>"), summary="Needs <em>review</em>")
            data["debates"][0].pop("focus")
            browser = pw.chromium.launch()
            p = browser.new_page(viewport={"width":390,"height":844})
            p.set_default_timeout(5000)
            p.context.set_offline(True)
            errors = []
            p.on("pageerror", lambda e:errors.append(str(e)))
            for legacy in (False,True):
                if legacy:
                    for group in ("claims","debates","gaps"):
                        for item in data[group]:
                            item.pop("focus",None)
                            for ev in item["evidence"]:
                                ev.pop("chart",None)
                (folder/"analysis.json").write_text(json.dumps(data),encoding="utf-8")
                out = folder/("legacy.html" if legacy else "focus.html")
                build.render(folder, str(out), no_download=True, strict=True, no_map=True)
                p.goto(out.as_uri()+"?ui=en")
                p.wait_for_function("window.__SURVEY_READY__")
                p.add_style_tag(content="html{scroll-behavior:auto!important}")
                self.assertFalse(p.locator("#scope .flow").is_visible())
                p.locator("#scope-details > summary").click()
                self.assertEqual(p.locator("#scope .flow b:visible").all_inner_texts(),["18","14","14","4","10"])
                p.locator("#scope-details > summary").click()
                last = third if legacy else data["gaps"][0]
                self.assertEqual(p.locator(".fd-major h3 strong").all_inner_texts(),
                                 [first["text"],second["text"],last["text"]])
                self.assertEqual(p.locator(".fd-detail:visible").count(),0)
                self.assertEqual(p.locator(".fd-plot").count(),0 if legacy else 2)
                if not legacy:
                    self.assertEqual(p.locator(".fd-blocks").last.locator(".fd-fill").count(),49)
                    self.assertEqual(p.locator(".fd-row b").all_inner_texts(),["0/50","49/50","10 ms","20 ms"])
                    self.assertAlmostEqual(p.locator(".fd-track").first.evaluate(
                        "el=>el.firstChild.offsetWidth/el.offsetWidth"),.5,delta=.01)
                    self.assertIn("<svg>",p.locator(".fd-kicker").last.inner_text())
                    self.assertEqual(p.locator(".fd-words em").count(),0)
                p.locator("#fd-all").click()
                self.assertEqual(p.locator(".fd-detail:visible").count(),5)
                self.assertEqual(p.locator("#claims .cite:visible").count(),9)
                self.assertEqual(p.locator(".fd-refline a[href^='https:']").count(),9)
                self.assertIn("Challenge",p.locator("#claims").inner_text())
                self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"),391)
                p.locator("#fd-all").click()
                self.assertEqual(p.locator(".fd-detail:visible").count(),0)
                p.emulate_media(media="print")
                self.assertEqual(p.locator("#claims .cite:visible").count(),9)
                p.emulate_media(media="screen")
            self.assertEqual(errors,[])
            browser.close()

    def test_long_report(self):
        import json
        import shutil
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            root=Path(tmp)
            sample = ROOT/"examples"/"agent-science-mini"
            shutil.copyfile(sample/"meta.json", root/"meta.json")
            seed = json.loads((sample/"works.json").read_text(encoding="utf-8"))[0]
            seed.pop("arxiv")
            rows=[dict(seed, id=str(i), featured=False, title=f"Work {i} on a long research subject", name=f"Work {i}",
                       url=f"https://example.test/paper/{i}") for i in range(500)]
            (root/"works.json").write_text(json.dumps(rows),encoding="utf-8")
            out=root/"sample.html"
            build.render(root, str(out), no_download=True)
            browser=pw.chromium.launch()
            p=browser.new_page(viewport={"width":390,"height":844})
            p.set_default_timeout(5000)
            p.goto(out.as_uri())
            p.wait_for_function("window.__SURVEY_READY__")
            p.add_style_tag(content="html{scroll-behavior:auto!important}")
            self.assertEqual(p.locator("#wt tbody tr").count(),120)
            self.assertFalse(p.locator("#scope").is_visible())
            self.assertEqual(p.locator('#toc a[href="#scope"]').count(),0)
            p.locator("#more").click()
            self.assertEqual(p.locator("#wt tbody tr").count(),240)
            p.locator("#wq").fill("work 499")
            self.assertEqual(p.locator("#wt tbody tr").count(),1)
            browser.close()

    def test_fulltext_dialog_and_pdf(self):
        import importlib.util
        import json
        import shutil
        import subprocess
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            root=Path(tmp)
            for name in ("meta", "works", "analysis", "fulltext_requests", "teams", "repos", "timeline"):
                filename = name+".json"
                shutil.copyfile(ROOT/"examples"/"agent-science-mini"/filename,root/filename)
            out = root/"sample.html"
            build.render(root, str(out), no_download=True, strict=True, no_map=True)
            browser = pw.chromium.launch()
            p = browser.new_page(viewport={"width":390,"height":844})
            p.context.set_offline(True)
            p.set_default_timeout(6000)
            p.goto(out.as_uri())
            p.locator("#request-open").click()
            self.assertEqual(p.locator("#request-list article").count(),2)
            self.assertEqual(p.locator(".request-doi a").first.get_attribute("href"),
                             "https://doi.org/10.1038/s41586-026-10644-y")
            self.assertTrue(p.locator("#reading-request").evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
            # Avoid touching the system clipboard while checking the actual copy payload.
            p.evaluate("""Object.defineProperty(navigator, 'clipboard', {
                value: {writeText: async value=>{window.testCopiedDOI=value}}, configurable:true})""")
            p.locator("#request-list button[data-copy]").first.click()
            self.assertEqual(p.evaluate("window.testCopiedDOI"), "10.1038/s41586-026-10644-y")
            p.locator("#request-list summary").first.click()
            self.assertIn(p.locator(".fd-major h3 strong").nth(1).inner_text(),
                          p.locator("#request-list details").first.inner_text())
            with p.expect_download() as transfer:
                p.locator("#request-download").click()
            self.assertEqual(transfer.value.path().read_bytes(), (root/"fulltext/requests.csv").read_bytes())
            download = transfer.value.path().read_text(encoding="utf-8")
            self.assertIn("10.1038/s41586-025-09640-5",download)
            self.assertNotIn("10.1038/s41586-026-10644-y",download)
            self.assertIn("1",p.locator("#request-open").inner_text())
            p.locator("#request-later").click()
            self.assertFalse(p.locator("#reading-request").is_visible())
            if not shutil.which("pdftotext") and importlib.util.find_spec("pypdf") is None:
                browser.close()
                self.skipTest("Install pypdf or pdftotext for the live PDF parser")
            # A generated two-page test fixture. No scientific text or PDF is redistributed.
            entry = json.loads((root/"works.json").read_text())[1]
            p.set_content('<h1>'+entry["title"]+'</h1>DOI: '+entry["doi"]+
                          '<p style="break-before:page">Synthetic text for checking page-specific references. '
                          'Keep this private passage out of the report.</p>')
            source = root/"no-name.pdf"
            p.pdf(path=str(source))
            def cli(*args):
                return subprocess.run([sys.executable,"-B",ROOT/"survey.py",args[0],root,
                                       "--offline","--no-map",*args[1:]],check=True,capture_output=True,text=True)
            cli("receive","--files",root)
            self.assertIn("duplicate",cli("receive","--files",source).stdout)
            private = root/".survey"/"fulltext"
            form = json.loads(next(private.glob("review-*.json")).read_text())
            form["edits"][0].update(edition_checked=True,page=2,anchor="Synthetic text for checking",
                                    decision="qualify",summary="Revised summary",finding="Reviewed finding")
            review = private/"checked.json"
            review.write_text(json.dumps(form),encoding="utf-8")
            cli("revise","--review",review)
            revised = next((root/"out"/"revisions").glob("*/survey.html"))
            p.goto(revised.as_uri())
            reviewed = p.locator(".finding").filter(has=p.locator(".review-diff"))
            self.assertIn("Revised summary",reviewed.inner_text())
            reviewed.locator(".fd-trigger").click()
            p.locator(".review-diff summary").click()
            self.assertIn("PDF p. 2",p.locator(".review-diff").inner_text())
            self.assertIn("Reviewed finding",p.locator(".review-diff").inner_text())
            self.assertNotIn("private passage",p.content())
            self.assertEqual(p.locator("#request-list article").count(),1)
            browser.close()

    def test_reading_guide_and_resources(self):
        import json
        import shutil
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            root = Path(tmp)
            sample = ROOT/"examples"/"agent-science-mini"
            for name in ("repos.json","teams.json","timeline.json","analysis.json"):
                shutil.copyfile(sample/name, root/name)
            meta = json.loads((sample/"meta.json").read_text(encoding="utf-8"))
            works = json.loads((sample/"works.json").read_text(encoding="utf-8"))
            key = meta["start_direction"] = "IDEA"
            d = next(d for d in meta["directions"] if d["key"]==key)
            d["guide"] = dict(tab="长名称与方法", headline="可观察的结论",
                focus=[dict(id=i,steps=["Source","Evaluation"],lead="Evidence",caveat="Scope")
                       for i in ("co-scientist","moose")],
                path=[["moose","Other method","Test note"]])
            item = next(w for w in works if w["id"]=="co-scientist")
            item.update(aliases=["Artificial test name"], affiliations=["Secondary affiliation"],
                        reading_depth="excerpt", version_check=dict(url="https://example.org/entry",
                        checked="2026-01-02", note="Edition lookup <script>"))
            item["dirs"].append("LAB")
            review=dict(resources={w["id"]:dict(status="unknown",note="Abstract only") for w in works},
                        targets={"Example":dict(status="pending",reason="Check archive")})
            review["resources"][item["id"]]=dict(status="partial",note="Supplement only",
                links=[dict(role="Archive",url="https://example.org/data"),
                       dict(role="Companion",url="https://github.com/example/companion",reason="No metadata")])
            for name, data in dict(meta=meta,works=works,review=review,
                                   plan=dict(targets=[dict(name="Example",source="local")])).items():
                (root/(name+".json")).write_text(json.dumps(data),encoding="utf-8")
            out = root/"guide.html"
            build.render(root, str(out), no_download=True, strict=True, no_map=True)
            browser = pw.chromium.launch()
            p = browser.new_page(viewport={"width":1450,"height":900})
            p.set_default_timeout(4500)
            p.context.set_offline(True)
            errors = []
            p.on("pageerror",lambda e:errors.append(str(e)))
            p.goto(out.as_uri()+"#taxonomy")
            p.wait_for_function("window.__SURVEY_READY__")
            p.add_style_tag(content="html,*{scroll-behavior:auto!important;transition:none!important}")
            self.assertFalse(p.locator("#scope-body").is_visible())
            p.locator("#scope-details > summary").click()
            self.assertTrue(p.locator("#scope-body .res-summary").is_visible())
            p.locator("#scope-body .res-summary summary").click()
            self.assertIn("Check archive",p.locator("#scope").inner_text())
            self.assertEqual(p.locator(".g-page:visible").count(),1)
            self.assertEqual(p.locator(".is-current .g-card").count(),2)
            p.locator('[data-pair="IDEA"]').click()
            self.assertEqual(p.locator("#matrix th").count(),3)
            p.keyboard.press("Escape")
            p.locator('.is-current .g-card h4 button').first.click()
            self.assertIn("Supplement only",p.locator("#drawer").inner_text())
            self.assertIn("全文节选", p.locator("#drawer").inner_text())
            self.assertIn("Edition lookup <script>", p.locator("#drawer").inner_text())
            self.assertEqual(p.locator("#drawer .res-info a").first.get_attribute("href"),"https://example.org/data")
            p.keyboard.press("Escape")
            p.locator('[data-mode="tree"]').click()
            self.assertEqual(p.locator("[data-leaf]").count(),len(works))
            self.assertEqual(p.locator('[data-cross="co-scientist"]').count(),1)
            p.locator('#g-titles').check()
            self.assertIn(item["title"],p.locator('[data-leaf="co-scientist"]').inner_text())
            p.locator('[data-select="LAB"]').click()
            self.assertIn("2026",p.locator('.is-current .g-jump').inner_text())
            p.locator('.is-current .g-jump').click()
            self.assertEqual(p.locator("#wyr").input_value(),"pub:2026")
            self.assertEqual(p.locator("#wt tbody tr").count(),1)
            p.locator('[data-primary="LAB"]').click()
            self.assertEqual(p.locator("#wt tbody tr").count(),1)
            self.assertEqual(p.locator("#wyr").input_value(),"")
            p.locator("#wdirs [data-d='']").click()
            p.locator("#wq").fill("Artificial secondary")
            self.assertEqual(p.locator("#wt tbody tr").count(),1)
            p.locator("#heat-mode [data-basis='journalYear']").click()
            self.assertEqual(p.locator("#period-mode [data-basis='journalYear']").get_attribute("aria-pressed"),"true")
            self.assertIn("2",p.locator("#chart-note").inner_text())
            p.locator("#all-repositories input").fill("Secondary companion")
            self.assertEqual(p.locator("#all-repositories output").inner_text(),"1 / 1")
            p.locator("#all-repositories button").click()
            self.assertIn("Supplement only",p.locator("#drawer").inner_text())
            p.keyboard.press("Escape")
            p.locator("#all-repositories input").fill("nonexistent")
            self.assertEqual(p.locator("#all-repositories output").inner_text(),"0 / 1")
            p.locator("#all-repositories input").fill("")
            p.locator("#resource-review summary").click()
            self.assertEqual(p.locator("#resource-review .res-list button").count(),len(works))
            p.locator("#theme").click()
            for width in [1024,768,390,320]:
                p.set_viewport_size({"width":width,"height":844})
                for tab in p.locator('#g-tabs button').all():
                    tab.click()
                    self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"),width+2)
            p.emulate_media(media="print")
            self.assertEqual(p.locator(".g-page:visible").count(),len(meta["directions"]))
            self.assertEqual(errors,[])
            browser.close()
