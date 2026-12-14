"""Location accounting is independent of discipline, map availability and team selection."""
import csv
import json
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
import check_urls
from geography import geography
from reconcile import reconcile, write_report


def evidence(key):
    return dict(basis=f"Byline & record <{key}>", url=f"https://example.org/source/{key}",
                checked="2025-11-30")


def work(key, country, *dirs):
    return dict(id=key, title=f"Record {key}", name=key, date="2025", authors=["Archive Consortium"],
                inst="Unit "+key if country else "", country=country, dirs=list(dirs),
                location=evidence(key) if country else dict(basis="No site specified", checked="2025-11-30"),
                peer=False, status="Report", verification="reported", venue_type="report",
                url=f"https://example.org/{key}", checked="2025-11-30", found_via=["manual"],
                contrib="Example record")


class Geography(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.meta = dict(title="Records", check_date="2025-12-01", require_location_review=True,
                         location_policy="Use the issuing unit listed on the document",
                         directions=[dict(key=k, name=k, short=k) for k in ("Law", "Botany", "Arts")])
        self.works = [work("coast", "BR", "Law", "Botany"), work("forest", "BR", "Botany"),
                      work("court", "SE", "Law"), work("manuscript", "", "Arts")]
        self.works[-1].update(country_guess="BR", affiliations=["Brazil archive"])
        self.teams = [dict(name="Cross-border group", country="KE", type="Group", dirs=["Law"],
                           location=evidence("group"), work_ids=["coast", "court"], progress=2),
                      dict(name="Editorial board", type="Archive", dirs=["Arts"], progress=1,
                           location=dict(basis="Several offices", checked="2025-11-30"))]

    def save(self):
        evidence_row = dict(work="coast", level="abstract", locator="Abstract", finding="Example record")
        analysis = dict(claims=[dict(text="Fixture", evidence=[evidence_row])])
        for k, data in (("analysis", analysis), ("works", self.works), ("teams", self.teams), ("meta", self.meta)):
            (self.p/f"{k}.json").write_text(json.dumps(data), encoding="utf-8")

    def test_separate_counts_and_safe_ledger(self):
        self.works[0]["inst"] = " =formula"
        self.save()
        result = reconcile(self.p, self.works, [])
        write_report(self.p, result)
        geo = json.loads((self.p/"out/geography.json").read_text(encoding="utf-8"))
        self.assertEqual(geo["issues"], [])
        self.assertEqual(geo["work"], dict(total=4, assigned=3, regions=2, sourced=3, reported=0,
                                            unassigned=1, counts={"BR": 2, "SE": 1}))
        self.assertEqual(geo["regions_without_profiles"], ["BR", "SE"])
        self.assertEqual(geo["team"]["counts"], {"KE": 1})
        with (self.p/"out/affiliations.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(rows[0]["inst"].startswith("'"))
        self.assertEqual(rows[3]["status"], "unassigned")
        self.assertEqual(rows[4]["work_ids"], "coast | court")
        self.assertIn(evidence("group")["url"], dict(check_urls.collect(self.p, "teams")))
        self.assertIn(evidence("forest")["url"], dict(check_urls.collect(self.p, "works")))

    def test_strict_and_legacy_data(self):
        self.works[1].pop("location")
        self.meta.pop("location_policy")
        self.save()
        with self.assertRaises(SystemExit):
            build.render(self.p, None, strict=True)
        report = reconcile(self.p, self.works, [])
        self.assertTrue(any("location_policy" in s for s in report["issues"]))
        self.assertTrue(any("forest" in s for s in report["issues"]))
        self.meta.pop("require_location_review")
        self.save()
        build.render(self.p, None, strict=True)
        geo = geography(self.meta, self.works, [])
        self.assertEqual(geo["work"]["reported"], 1)
        self.assertTrue(geo["warnings"])
        self.assertFalse(geo["issues"])

    def test_reject_malformed_or_ambiguous_records(self):
        loc = evidence("test")
        for patch in [dict(country="x"), dict(country=["SE"]), dict(inst=" "),
                      dict(location=dict(loc, checked="2025-02-29")),
                      dict(location=dict(loc, url="javascript:alert(0)")),
                      dict(location=dict(loc, basis="")), dict(location="SE")]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                geography(self.meta, [dict(self.works[0], **patch)], [])
        for ids in [["missing"], ["coast", "coast"], "coast", [None]]:
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                geography(self.meta, self.works, [dict(self.teams[0], work_ids=ids)])
        with self.assertRaises(ValueError):
            geography(self.meta, self.works+self.works[:1], self.teams)

    def test_no_location_inference_and_custom_name(self):
        geo = geography(self.meta, [self.works[-1]], [])
        self.assertEqual(geo["work"]["counts"], {})
        self.assertEqual(geo["work"]["unassigned"], 1)
        self.assertFalse(geo["issues"])
        geo = geography(dict(self.meta, country_names={"UY": "Uruguay"}), [work("x", "UY", "Law")], [])
        self.assertEqual(geo["work"]["counts"], {"UY": 1})
        self.assertFalse(geo["issues"])

    @unittest.skipUnless(sync_playwright, "Playwright is optional")
    def test_cards_map_and_directions_share_the_same_works(self):
        # Minimal artificial polygons, no external map download.
        features = []
        for i, c in enumerate(["BR", "KE", "SE"]):
            x = 3*i
            coords = [[x, 0], [x+2, 0], [x+2, 2], [x, 2], [x, 0]]
            features.append(dict(type="Feature", properties=dict(iso2=c),
                                 geometry=dict(type="Polygon", coordinates=[coords])))
        world = self.p/"map.json"
        world.write_text(json.dumps(dict(type="FeatureCollection", features=features)), encoding="utf-8")
        errors = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for profiles, lang, width in [(True, "zh", 1280), (False, "en", 390)]:
                if not profiles:
                    self.teams = []
                self.save()
                path = self.p/f"{lang}.html"
                build.render(self.p, str(path), world_arg=str(world), strict=True, no_download=True)
                p = browser.new_page(viewport={"width": width, "height": 900})
                p.set_default_timeout(5000)
                p.context.set_offline(True)
                p.on("pageerror", lambda e: errors.append(str(e)))
                p.goto(path.as_uri()+"?ui="+lang+"&region=BR#teams")
                p.wait_for_function("window.__SURVEY_READY__")
                p.add_style_tag(content="*{scroll-behavior:auto!important;transition:none!important}")
                el = p.locator
                self.assertEqual(el("#st-c").inner_text(), "2")
                self.assertEqual(el("#st-t").inner_text(), "3")
                self.assertEqual(el("#geo-results article").count(), 2)
                self.assertEqual(el("#geo-results article").first.evaluate("e=>getComputedStyle(e).display"), "flex")
                self.assertEqual(el("#linked-teams").is_visible(), profiles)
                self.assertEqual(p.evaluate("metric"), "work")
                self.assertEqual(p.evaluate("mapData().map(x=>x.name)"), ["BR", "SE"])
                self.assertEqual(el("#mpanel a").count(), 2)
                self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"), width+1)
                el("#geo-query").fill("forest")
                self.assertEqual(el("[data-study]").count(), 1)
                el("#geo-results .geo-name").click()
                self.assertIn("Byline & record <forest>", el("#drawer").inner_text())
                self.assertEqual(el("#drawer a[href$='/source/forest']").count(), 1)
                p.keyboard.press("Escape")
                el("#geo-query").fill("absent")
                self.assertTrue(el(".geo-none").is_visible())
                for c, n in [("", 1), ("BR", 2), ("SE", 1)]:
                    chip = el(f'#tregion [data-r="{c}"]')
                    self.assertEqual(chip.locator("b").inner_text(), str(n))
                    chip.click()
                    self.assertEqual(el("[data-study]").count(), n)
                el("#st-c").click()
                self.assertEqual(el("[data-study]").count(), 4)
                for query in ["Brazil", "巴西", "region:br"]:
                    el("#wq").fill(query)
                    self.assertEqual(el("#wt .w-short").count(), 2)
                el("#format").select_option("csv")
                with p.expect_download() as download:
                    el("#download").click()
                with download.value.path().open(encoding="utf-8-sig", newline="") as csv_file:
                    exported = list(csv.DictReader(csv_file))
                self.assertEqual(len(exported), 2)
                self.assertEqual({row["country"] for row in exported}, {"BR"})
                self.assertEqual({row["location.url"] for row in exported},
                                 {evidence(k)["url"] for k in ("coast", "forest")})
                el("#wq").fill("")
                if profiles:
                    el("#linked-teams summary").click()
                    el('#team-regions [data-value="KE"]').click()
                    self.assertEqual(el("#tgrid .team").count(), 1)
                    self.assertEqual(el("#tgrid [data-work]").count(), 2)
                    el('[data-m="team"]').click()
                    self.assertEqual(p.evaluate("mapData().map(x=>x.name)"), ["KE"])
                    el('[data-m="work"]').click()
                for primary, n in [(False, 2), (True, 1)]:
                    p.evaluate("only=>filterDir('Botany',only)", primary)
                    self.assertEqual(el("[data-study]").count(), n)
                    self.assertEqual(el("#mpanel a").count(), n)
                    self.assertEqual(p.evaluate("DATA.cntWork"), {"BR": n})
                p.evaluate("filterDir('Arts')")
                self.assertEqual(p.evaluate("mapData()"), [])
                self.assertEqual(el("[data-study=manuscript]").count(), 1)
                self.assertEqual(el("#mpanel a").count(), 0)
                p.close()
            browser.close()
        self.assertEqual(errors, [])
