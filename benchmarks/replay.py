"""Score cached topic, name, title and numeric probes. No network or private data required."""

import argparse
import sys
from pathlib import Path

from live import CASES, ROOT, exact

sys.path.insert(0, str(ROOT))
import survey
from common import read_records
from library import rank, ranking_query


def score(case, paths):
    """Positions after merging use the same candidate pool and the same terms for both scoring variants."""
    merged = survey.merge(paths)

    def position(terms, focus="topic"):
        text = ranking_query(dict(topic=case["zh"], ranking_terms=terms))
        ranked = rank(merged, text, focus=focus)
        return next(
            (n for n, (similarity, row) in enumerate(ranked, 1) if exact(case, row) and similarity > 0), None
        )

    names = [case["topic"], case["named"]]
    return dict(
        merged=len(merged),
        exact=sum(exact(case, r) for r in merged),
        rank=position([case["topic"]]),
        original_rank=position(names),
        named_rank=position(names, "title"),
    )


def replay(cache, out):
    results = []
    all_files = []
    for case in CASES:
        key = case["id"]
        files, queries = [], []
        stages = ["biology" if case.get("biology") else "live", "focused"]
        if any(s.isdigit() and len(s) >= 4 for s in case["named"].split()):
            stages.append("numbers")
        for stage in stages:
            project = cache / stage / key
            plan = survey.read(project / "plan.json")
            pools = survey.pools(project, plan)
            files.extend(pools)
            for q, pool in zip(plan["queries"], pools):
                records = read_records(pool)
                hit = next((i for i, r in enumerate(records, 1) if exact(case, r)), None)
                queries.append(
                    dict(
                        source=q["source"],
                        stage="numbers" if stage == "numbers" else q["strategy"],
                        count=len(records),
                        rank=hit,
                    )
                )
        all_files.extend(files)
        results.append(dict(id=key, queries=queries, **score(case, files)))
    mixed = survey.merge(all_files)
    for case, result in zip(CASES, results):
        result["mixed_matches"] = sum(exact(case, r) for r in mixed)
    raw = sum(q["count"] for r in results for q in r["queries"])
    survey.save(out, dict(queries=len(all_files), records=raw, unique=len(mixed), results=results))
    print(f"{len(all_files)} queries, {raw} records, {len(mixed)} merged")
    print("Single exact matches in the combined pool", sum(r["mixed_matches"] == 1 for r in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    replay(args.cache, args.out)
