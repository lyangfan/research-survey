"""Measure coverage on raw query pools, before manual additions and draft editing."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import subprocess
import sys

from common import aliases, read_records, dedup_key
from publications import work_id
from retrieval import inspect_retrieval, write_limits


def audit(root, plan, resolve, screened):
    pools, rounds = defaultdict(list), defaultdict(list)
    probes = []
    targets = {t["name"]: t for t in plan.get("targets", [])}
    works = {work_id(w): aliases(w) for w in read_records(root/"works.json")}
    review = json.loads((root/"review.json").read_text(encoding="utf-8")) if (root/"review.json").is_file() else {}
    decisions = review.get("targets", {})
    candidates = read_records(root/"candidates.jsonl") if (root/"candidates.jsonl").is_file() else []
    limits, _ = inspect_retrieval(root, plan, review, candidates, resolve)
    write_limits(root, limits)
    for q in plan["queries"]:
        path, state = resolve(q)
        meta = json.loads(state.read_text(encoding="utf-8"))
        if meta.get("status") not in ("success", "empty"):
            raise ValueError(f"Incomplete query: {path}")
        default = {"local":"library", "refs":"snowball", "cites":"snowball", "page-ids":"page", "repo-cites":"repo-cite"}
        strategy = q.get("strategy", default.get(q["source"], "kw")).split(":")[0]
        if strategy in ("must", "manual"):
            continue
        if q.get("target") in targets:
            # Evaluate the actual per-name query before seed injection or hand editing.
            name = q["target"]
            t = targets[name]
            key = decisions.get(name, {}).get("work")
            ids = works.get(key) or aliases(t)
            records = read_records(path)
            terms = [term.casefold() for term in [name, *t.get("aliases", [])]]
            positions = [i for i, r in enumerate(records, 1) if aliases(r) & ids]
            probes.append(dict(target=name, source=q["source"], query=q.get("query",""),
                               pool=path.name, work=key, retrieved=len(records),
                               id_rank=min(positions, default=None), id_known=bool(ids),
                               title_mentions=sum(any(v in (r.get("title") or "").casefold() for v in terms)
                                                  for r in records),
                               abstract_mentions=sum(any(v in (r.get("abstract") or "").casefold() for v in terms)
                                                     for r in records)))
        pools[strategy].append(path.name)
        label = str(q.get("round", "initial"))
        if q.get("direction"):
            label += "@" + q["direction"]
        rounds[label].append(path.name)
    dest = root/"out"
    dest.mkdir(exist_ok=True)
    (dest/"named-search.json").write_text(json.dumps(probes, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    if not pools:
        raise ValueError("no eligible search pools")
    def report(action, args):
        cmd = [sys.executable, str(Path(__file__).with_name("recall_check.py")), action, *args,
               "--log", str(root/"search_log.tsv")]
        result = subprocess.run(cmd, cwd=path.parent, check=True, text=True, capture_output=True)
        (dest/(action+".md")).write_text(result.stdout, encoding="utf-8")
        print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
    if (root/"must_verified.tsv").is_file():
        args = ["--must", str(root/"must_verified.tsv"), "--out", str(dest/"recall.tsv")]
        for strategy, files in pools.items():
            args += ["--pool", strategy+"="+",".join(files)]
        report("recall", args)
    if (root/screened).is_file():
        args = ["--relevant", str(root/screened), "--limits", str(dest/"retrieval-limits.json")]
        flow = screening_flow(root, screened, [])
        if not flow or flow["pending"] or flow["unexplained"]:
            args.append("--pending")
        for label, files in rounds.items():
            args += ["--round", label+"="+",".join(files)]
        report("saturation", args)
    if read_records(root/"works.json"):
        args = [str(root)]
        if pools.get("kw"):
            args += ["--kw-pool", ",".join(pools["kw"])]
        report("coverage", args)


def screening_flow(root, screened, files, *, rows=None, candidates=None, retrieved=None):
    """Return a flow only if decisions still refer to exactly the current pool."""
    path = root/screened
    if not path.is_file() or not (root/"candidates.jsonl").is_file():
        return None
    if rows is None:
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    if candidates is None:
        candidates = read_records(root/"candidates.jsonl")
    keys = {r.get("key") for r in rows}
    if (len(keys) != len(rows) or len(rows) != len(candidates)
            or keys != {dedup_key(r) for r in candidates}):
        return None
    included = sum(r.get("include") == "1" for r in rows)
    excluded = sum(r.get("include") == "0" for r in rows)
    if retrieved is None:
        retrieved = sum(len(read_records(f)) for f in files)
    return dict(retrieved=retrieved, unique=len(candidates),
                screened=included+excluded, excluded=excluded, included=included,
                pending=len(rows)-included-excluded,
                unexplained=sum(r.get("include")=="0" and not (r.get("reason") or "").strip() for r in rows))
