"""Measure coverage on raw query pools, before manual additions and draft editing."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import subprocess
import sys

from common import read_records, dedup_key


def audit(root, plan, resolve, screened):
    pools, rounds = defaultdict(list), defaultdict(list)
    for q in plan["queries"]:
        path, state = resolve(q)
        meta = json.loads(state.read_text(encoding="utf-8"))
        if meta.get("status") not in ("success", "empty"):
            raise ValueError(f"Incomplete query: {path}")
        default = {"local":"library", "refs":"snowball", "cites":"snowball", "page-ids":"page", "repo-cites":"repo-cite"}
        strategy = q.get("strategy", default.get(q["source"], "kw")).split(":")[0]
        if strategy in ("must", "manual"):
            continue
        pools[strategy].append(path.name)
        label = str(q.get("round", "initial"))
        if q.get("direction"):
            label += "@" + q["direction"]
        rounds[label].append(path.name)
    dest = root/"out"
    dest.mkdir(exist_ok=True)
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
        args = ["--relevant", str(root/screened)]
        for label, files in rounds.items():
            args += ["--round", label+"="+",".join(files)]
        report("saturation", args)
    if read_records(root/"works.json"):
        args = [str(root)]
        if pools.get("kw"):
            args += ["--kw-pool", ",".join(pools["kw"])]
        report("coverage", args)


def screening_flow(root, screened, files):
    """Return a flow only if decisions still refer to exactly the current pool."""
    path = root/screened
    if not path.is_file() or not (root/"candidates.jsonl").is_file():
        return None
    with path.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    candidates = read_records(root/"candidates.jsonl")
    if {r["key"] for r in rows} != {dedup_key(r) for r in candidates} or len(rows)!=len(candidates):
        return None
    included = sum(r.get("include") == "1" for r in rows)
    excluded = sum(r.get("include") == "0" for r in rows)
    return dict(retrieved=sum(len(read_records(f)) for f in files), unique=len(candidates),
                screened=included+excluded, excluded=excluded, included=included,
                pending=len(rows)-included-excluded,
                unexplained=sum(r.get("include")=="0" and not r.get("reason") for r in rows))
