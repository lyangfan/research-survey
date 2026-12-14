"""Repeatable offline workflow contracts, not a retrieval or scientific quality score.

Every project uses two known titles with real identifiers. Decisions, authors, public
links, claims and attachment availability are synthetic test inputs. Files are temporary.
"""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads(Path(__file__).with_name("domains.json").read_text(encoding="utf-8"))
MODES = ("express", "quick", "standard", "deep", "methods", "discovery", "update")
PURPOSES = ("overview", "methods", "discovery", "update")


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def exercise(root, p, case, other, mode):
    def cli(cmd, *args):
        proc = subprocess.run(
            [sys.executable, "-B", root / "survey.py", cmd, p, *args],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode:
            raise RuntimeError(f"{cmd}: {(proc.stdout+proc.stderr)[-420:]}")
        return proc.stdout

    goal = mode if mode in PURPOSES else PURPOSES[(CASES.index(case)+MODES.index(mode)) % len(PURPOSES)]
    cli("init", "--mode", mode, "--purpose", goal, "--topic", case["zh"])
    plan = read(p / "plan.json")
    plan.update(
        queries=[dict(source="local", file="library.json"), dict(source="local", file="extra.ris")],
        targets=[dict(name=case["named"], doi=case["doi"], source="local", direction="MAIN")],
        ranking_terms=[case["topic"]],
        ranking_focus="title" if mode == "methods" else "topic",
    )
    save(p / "plan.json", plan)
    # Distractor first: a zero-score tie must not masquerade as a useful ranking.
    save(
        p / "library.json",
        [
            {
                "title": w["title"],
                "author": [{"literal": "Test Atlas Consortium"}],
                "DOI": "https://doi.org/" + w["doi"],
                "issued": {"date-parts": [[w["year"]]]},
                "container-title": "Test record",
            }
            for w in (other, case)
        ],
    )
    ris = "TY  - JOUR\nTI  - " + case["title"] + "\nDO  - " + case["doi"].upper() + "\nER  - \n"
    (p / "extra.ris").write_text(ris, encoding="utf-8")
    cli("run", "--offline")
    merged = [json.loads(l) for l in (p / "candidates.jsonl").read_text(encoding="utf-8").splitlines()]
    rank = read(p / "out/ranking.json")
    key = "doi:" + case["doi"].lower()
    checks = dict(merge=len(merged) == 2, ranking=rank[0]["key"] == key and rank[0]["score"] > 0)
    with (p / "screening.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    with (p / "screening.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            row.update(include="1", dirs="MAIN")
            writer.writerow(row)
    cli("draft")
    works = read(p / "works_draft.json")
    checks["unverified"] = len(works) == 2 and all(not w["peer"] and not w["checked"] for w in works)
    for w in works:
        target = w["doi"] == case["doi"].lower()
        w.update(
            id="target" if target else "other",
            name="A" if target else "B",
            reading_depth="abstract", status="Test fixture",
            verification="published_verified",
            peer=True,
            venue_type="journal",
            verification_url=w["url"],
            checked="2026-12-01",
            publication_year=int(w["date"][:4]),
            # Synthetic locations exercise the same accounting in every field.
            inst="Fixture institution" if target else "",
            country="BR" if target else "",
            location=dict(basis="Fixture byline" if target else "No site in fixture",
                          url="https://example.org/byline", checked="2026-12-01"),
            contrib="Synthetic workflow test",
            note="",
        )
    save(p / "works.json", works)
    meta = read(p / "meta.json")
    meta["location_policy"] = "One documented institution per record (synthetic)"
    if mode in ("deep", "methods", "discovery"):
        save(p / "teams.json", [dict(name="Fixture team", country="KE", dirs=["MAIN"],
                                     type="Consortium", work_ids=["target"], progress=2,
                                     location=dict(basis="Fixture directory", checked="2026-12-01",
                                                   url="https://example.org/team"))])
    if mode != "quick":
        meta["directions"][0]["guide"] = dict(
            tab=case["label"], headline="Synthetic comparison",
            focus=[dict(id="target", lead="Observed", caveat="Limits", steps=["Data", "Result"])],
            path=[["target", "First", "Fixture"], ["other", "Second", "Fixture"]],
        )
    save(p / "meta.json", meta)
    save(p / "review.json", dict(
        targets={case["named"]: dict(work="target")},
        resources=dict(target=dict(status="partial", note="Synthetic record",
                                   links=[dict(url="https://example.org/archive", role="Archive")]),
                       other=dict(status="na", note="Synthetic record")),
        followup="Synthetic test, no claim of saturation",
    ))
    cli("audit", "--strict")
    cli("reconcile", "--strict")
    result = read(p / "out/reconciliation.json")
    geo = read(p / "out/geography.json")
    checks["geography"] = (
        geo["work"]["counts"] == {"BR": 1} and geo["work"]["unassigned"] == 1
        and geo["work"]["sourced"] == 1 and geo["regions_without_profiles"] == ["BR"]
        and geo["team"]["counts"] == ({"KE": 1} if mode in ("deep", "methods", "discovery") else {})
        and (p / "out/affiliations.csv").is_file()
    )
    checks["resources"] = (
        not result["issues"] and len(result["works"]) == 2 and
        result["targets"][0]["title_or_id_hits"] == 1 and
        (p / "out/resource-ledger.csv").is_file()
    )

    def evidence(k, stance):
        return dict(work=k, level="abstract", locator="Abstract", finding="Test input", stance=stance)

    item = dict(
        text="Example claim",
        summary="Test only",
        evidence=[
            evidence("target", "context" if mode == "quick" else "support"),
            evidence("other", "context"),
        ],
    )
    analysis = dict(claims=[item])
    if mode == "discovery":
        analysis["debates"] = [
            dict(
                text="Question",
                summary="Test only",
                evidence=[evidence("target", "challenge"), evidence("other", "support")],
            )
        ]
    # Synthetic display contracts. Leave quick mode on the legacy path.
    if mode != "quick":
        item.update(focus=dict(order=1, label=case["zh"], emphasis="Test"), limitations="Fixture only")
    if mode in ("standard", "deep", "methods"):
        chart = {
            "standard": dict(unit="%", rows=[["Group A", 0], ["Group B", 63.5]]),
            "deep": dict(total=10, rows=[["Site A", 4], ["Site B", 10]]),
            "methods": dict(unit="ms", rows=[["Method A", 110], ["Method B", 90]]),
        }[mode]
        item["evidence"][0]["chart"] = dict(metric="Synthetic scale test", **chart)
    if mode == "discovery":
        analysis["debates"][0]["focus"] = dict(order=2)
    save(p / "analysis.json", analysis)
    expected = {"target"}
    if mode == "quick":
        expected = set()  # a single background citation in a quick introduction
    if mode == "standard":
        save(p / "fulltext_requests.json", [dict(work="target", open_url="https://example.org/available")])
        expected = set()  # publicly retrievable, no user action
    if mode == "deep":
        (p / "available.txt").write_text("Local text for review", encoding="utf-8")
        save(p / "fulltext.json", {"other": "available.txt"})
    if mode == "discovery":
        expected.add("other")
    if mode == "update":
        save(p / "fulltext_requests.json", [])
        expected = set()
    cli("analyze", "--offline")
    review = read(p / "out/reading-list.json")
    checks["reading"] = len(review) == 2 and (
        mode != "deep" or all(w["priority"] == "full_text" for w in review)
    )
    cli("request", "--offline")
    requested = {r["work"] for r in read(p / "out/fulltext/requests.json")}
    checks["requests"] = requested == expected
    if not (p / "fulltext_requests.json").exists():
        save(p / "fulltext_requests.json", [
            dict(work=k, question="Which sites contributed to the sample?" if k == "target"
                 else "Which comparisons used the same reference group?") for k in sorted(requested)])
    cli("build", "--offline", "--strict", "--no-map")
    cli("verify-report", "--offline")
    out = p / "out"
    html = (out / "survey.html").read_text(encoding="utf-8")
    embedded, _ = json.JSONDecoder().raw_decode(html.split("\nconst DATA=", 1)[1])
    checks["depth"] = (embedded["survey"]["purpose"] == goal
                       and embedded["survey"]["depth"] == ("standard" if mode in PURPOSES else mode))
    checks["delivery"] = (
        embedded["analysis"]["flow"] == read(out / "flow.json")
        and [r for r in embedded["requests"] if not r["open_url"]] == read(out / "fulltext/requests.json")
    )
    checks["guide"] = "Synthetic comparison" in html if mode != "quick" else "g-content" in html
    bib = (out / "references.bib").read_text(encoding="utf-8")
    exported = (out / "references.ris").read_text(encoding="utf-8")
    checks["export"] = (
        "Test Atlas Consortium" in bib
        and "Test Atlas Consortium" in exported
        and case["doi"].lower() in exported.lower()
        and "Local text for review" not in html
    )
    save(p / "gold.json", [dict(doi=case["doi"], group="holdout", publication_year=case["year"])])
    cli("benchmark")
    report = read(out / "benchmark.json")
    checks["identifiers"] = all(report[k]["rate"] == 1 for k in ("holdout", "publication_year", "doi"))
    if mode == "update":
        before = (p / "works.json").read_bytes()
        cli("update", "--offline")
        update = read(next((out / "updates").glob("*/changes.json")))
        checks["update"] = (
            not update["added"]
            and not update["not_rediscovered"]
            and before == (p / "works.json").read_bytes()
        )
    return dict(checks=checks, purpose=goal, extra=sorted(requested - expected), missing=sorted(expected - requested))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--smoke", action="store_true", help="one example of each mode")
    args = parser.parse_args()
    results = []
    args.out.parent.mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(CASES):
        for m, mode in enumerate(MODES):
            if args.smoke and i != (4, 0, 1, 2, 8, 9, 10)[m]:
                continue
            row = dict(id=c["id"], mode=mode)
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    row.update(exercise(args.root.resolve(), Path(tmp), c, CASES[(i + 7) % len(CASES)], mode))
            except Exception as exc:
                row["error"] = str(exc)
            row["passed"] = bool(row.get("checks")) and all(row["checks"].values())
            results.append(row)
            save(args.out, results)
            if "error" in row:
                print(row, flush=True)
                if sum(bool(x.get("error")) for x in results) >= 3:
                    return 2
        print(c["id"], len(results), "tested", flush=True)
    print("Failed checks", Counter(k for r in results for k, v in r.get("checks", {}).items() if not v))
    return int(any(not row["passed"] for row in results))


if __name__ == "__main__":
    sys.exit(main())
