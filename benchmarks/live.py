"""Run only with explicit --live. The queries are public benchmark topics, never private records."""

import argparse
import json
import os
from pathlib import Path
import sys
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads(Path(__file__).with_name("domains.json").read_text(encoding="utf-8"))


def exact(case, record):
    from common import norm_doi, norm_pmid

    return norm_doi(record.get("doi")) == norm_doi(case["doi"]) and (
        not case.get("pmid") or norm_pmid(record.get("pmid")) == str(case["pmid"])
    )


def run(base, dest, subset, focus, numbers):
    results = []
    os.environ.setdefault("SURVEY_HTTP_DEADLINE", "60")
    sys.path.insert(0, str(base))
    import survey
    from common import read_records

    for case in CASES:
        if subset != "all" and bool(case.get("biology")) != (subset == "biology"):
            continue
        project = dest / case["id"]
        if numbers and not any(s.isdigit() and len(s) >= 4 for s in case["named"].split()):
            continue
        if not (project / "plan.json").exists():
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    base / "survey.py",
                    "init",
                    project,
                    "--topic",
                    case["topic"],
                    "--mode",
                    "quick",
                ],
                check=True,
            )
        providers = (
            ["pubmed", "europepmc"]
            if case.get("biology")
            else list(dict.fromkeys(["crossref", case["source"]]))
        )
        queries = [
            dict(source=source, query=case[field], strategy=strategy, round=field, max=10)
            for source in providers
            for field, strategy in [("topic", "kw"), ("named", "name")]
        ]
        if focus or numbers:
            # Use the same descriptive terms, with no DOI or PMID. Scope is specified
            # explicitly here, never applied to general discovery by default.
            source = "pubmed" if case.get("biology") else "crossref"
            q = dict(
                source=source, query=case["named"], field="title", max=10, strategy="title", round="title"
            )
            if source == "crossref":
                q["work_type"] = "proceedings-article" if case["id"] == "language" else "journal-article"
            if numbers:
                q["number_variants"] = True
            queries = [q]
        plan = dict(topic=case["topic"], mode="quick", queries=queries)
        if survey.read(project / "plan.json").get("queries") != queries:
            survey.save(project / "plan.json", plan)
        code = survey.search(project, plan)
        rows = []
        for q in queries:
            pool, state = survey.paths(project, q, "quick")
            status = survey.read(state)["status"]
            found = read_records(pool) if status in ("success", "empty") else []
            match = next((i for i, r in enumerate(found, 1) if exact(case, r)), None)
            rows.append(
                dict(source=q["source"], strategy=q["strategy"], status=status, count=len(found), rank=match)
            )
        record = dict(id=case["id"], queries=rows, complete=code == 0)
        if code == 0:
            merged = survey.merge(survey.pools(project, plan))
            record["unique"] = len(merged)
            record["matched"] = sum(exact(case, w) for w in merged)
            record["resume"] = survey.search(project, plan) == 0
        results.append(record)
        survey.save(dest / "live.json", results)
        print(json.dumps(record), flush=True)
        time.sleep(0.5)
    return int(not all(r["complete"] for r in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--out", type=Path, required=True, help="dedicated scratch directory")
    parser.add_argument("--root", type=Path, default=ROOT, help="checkout containing survey.py")
    parser.add_argument("--subset", choices=["general", "biology", "all"], default="all")
    parser.add_argument("--focus", action="store_true")
    parser.add_argument("--numbers", action="store_true", help="diagnostic for numeric title terms")
    args = parser.parse_args()
    sys.exit(run(args.root.resolve(), args.out.resolve(), args.subset, args.focus, args.numbers))
