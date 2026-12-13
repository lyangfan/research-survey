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
            p.locator(".cite").first.click()
            self.assertIn("16.9%", p.locator("#drawer").inner_text())
            p.keyboard.press("Escape")
            p.locator("#jump").click()
            p.locator("#wq").fill("10.1038/s41586-026-10644-y")
            self.assertEqual(p.locator("#wt tbody tr").count(),1)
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
            p.locator("#more").click()
            self.assertEqual(p.locator("#wt tbody tr").count(),240)
            p.locator("#wq").fill("work 499")
            self.assertEqual(p.locator("#wt tbody tr").count(),1)
            browser.close()
