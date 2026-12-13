"""Score local, manually labelled cases. Missing labels stay unknown."""
from collections import defaultdict
import json
from pathlib import Path
import time
import sys

from common import aliases, norm_doi, read_records
from publications import work_id
from export_bibtex import citation_date


def ratio(n, d):
    return dict(n=n, total=d, rate=round(n/d, 4) if d else None)


def score(gold, works, analysis):
    start = time.monotonic()
    by_key = defaultdict(set)
    for i, w in enumerate(works):
        for key in aliases(w) | {"id:"+work_id(w)}:
            by_key[key].add(i)
    counts = defaultdict(int)
    matched = defaultdict(list)
    for row in gold:
        keys = aliases(row)
        if row.get("id"):
            keys.add("id:" + row["id"])
        hits = set().union(*(by_key[k] for k in keys))
        if not keys or row.get("group") not in ("landmark", "holdout", "negative"):
            raise ValueError("Each reference needs an ID and a valid group")
        group = row["group"]
        counts[group] += 1
        counts[group+"_hits"] += bool(hits)
        for i in hits:
            matched[i].append(row)
        if len(hits) == 1 and group != "negative":
            w = works[next(iter(hits))]
            for key in ("verification", "publication_year", "title", "doi"):
                if row.get(key) is not None:
                    val = citation_date(w)[:4] if key == "publication_year" else w.get(key)
                    counts[key] += 1
                    if key == "doi":
                        counts[key+"_hits"] += bool(norm_doi(val)) and norm_doi(row[key]) == norm_doi(val)
                    else:
                        counts[key+"_hits"] += str(row[key]) == str(val)
    result = {key: ratio(counts[key+"_hits"], counts[key]) for key in
              ("landmark", "holdout", "negative", "verification", "publication_year", "title", "doi")}
    result["relevance_among_labelled"] = ratio(sum(all(r["group"] != "negative" for r in rs)
                                                        for rs in matched.values()), len(matched))
    result["potential_false_merges"] = ratio(sum(len(rs)>1 for rs in matched.values()), len(matched))
    result["unlabelled"] = len(works)-len(matched)
    ids = {work_id(w) for w in works}
    claims = analysis.get("claims", [])
    result["linked_claims"] = ratio(sum(bool(c.get("evidence")) and
        all(e.get("work") in ids and e.get("locator") and e.get("finding") for e in c["evidence"]) for c in claims), len(claims))
    result["scoring_seconds"] = round(time.monotonic()-start, 5)
    return result


def evaluate(root, gold_file=None, dataset="works.json"):
    gold = read_records(gold_file or root/"gold.json")
    works = read_records(root/dataset)
    analysis = json.loads((root/"analysis.json").read_text(encoding="utf-8")) if (root/"analysis.json").exists() else {}
    results = score(gold, works, analysis)
    states = [json.loads(p.read_text(encoding="utf-8")) for p in (root/".survey"/"queries").glob("*.state.json")]
    if states:
        results["queries"] = dict(total=len(states), incomplete=sum(s["status"] not in ("success", "empty") for s in states),
                                  seconds=sum(s.get("elapsed", 0) for s in states),
                                  cached_pages=sum(s.get("requests_cached", 0) for s in states))
    return results


if __name__ == "__main__":
    root = Path(sys.argv[1])
    data = evaluate(root, Path(sys.argv[2]) if len(sys.argv)>2 else None,
                    sys.argv[3] if len(sys.argv)>3 else "works.json")
    (root/"out").mkdir(exist_ok=True)
    text = json.dumps(data, indent=2)
    (root/"out"/"benchmark.json").write_text(text+"\n", encoding="utf-8")
    print(text)
