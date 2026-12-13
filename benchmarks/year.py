"""Check a specified publication window against returned metadata, without silently dropping discrepancies."""

import argparse
import datetime as dt
import os
from pathlib import Path
import sys
from live import CASES, ROOT

sys.path.insert(0, str(ROOT))
import survey


def run(dest, end):
    os.environ.setdefault("SURVEY_HTTP_DEADLINE", "50")
    rows = []
    for case in CASES:
        if case["id"] not in ("pig", "cattle", "single-cell", "human", "rice"):
            continue
        project = dest / case["id"]
        queries = [
            dict(
                source=s,
                query=case["topic"],
                strategy="kw",
                max=6,
                to=end.isoformat(),
                **{"from": f"{end.year}-01-01"},
            )
            for s in ("pubmed", "europepmc")
        ]
        plan = dict(mode="quick", topic=case["topic"], queries=queries)
        survey.save(project / "plan.json", plan)
        status = survey.search(project, plan)
        row = dict(id=case["id"], complete=not status, queries=[])
        for q in queries:
            pool, state = survey.paths(project, q, "quick")
            info = survey.read(state)
            row["queries"].append(dict(source=q["source"], status=info["status"], count=info.get("count", 0)))
        if not status:
            merged = survey.merge(survey.pools(project, plan))
            row["unique"] = len(merged)
            row["cross_year"] = len(survey.year_review(merged))
            row["other_year"] = sum(
                bool(w.get("date")) and str(w["date"])[:4] != str(end.year) for w in merged
            )
            row["missing"] = sum(not w.get("date") for w in merged)
            row["resume"] = survey.search(project, plan) == 0
        rows.append(row)
        survey.save(dest / "year.json", dict(end=end.isoformat(), rows=rows))
        print(row, flush=True)
    return int(any(not r["complete"] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--out", type=Path, required=True, help="dedicated scratch directory")
    parser.add_argument("--through", type=dt.date.fromisoformat, required=True)
    args = parser.parse_args()
    sys.exit(run(args.out.resolve(), args.through))
