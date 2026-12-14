"""Branch a local survey without turning an earlier limited query into a wider search."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

from common import dedup_key, read_records
from discovery import planned_queries
from fulltext import fingerprint, GROUPS
from pacing import configure, MODES, DEPTHS, depth_for, selection
from retrieval import paths, provider_gaps


def read(path, default=None):
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def copy_input(root, dest, rel, *, required=False):
    path = root/rel
    if Path(rel).is_absolute() or ".." in Path(rel).parts or root not in path.resolve().parents:
        raise ValueError(f"Keep local inputs inside the survey project: {rel}")
    if path.is_file():
        (dest/rel).parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(path, dest/rel)
    elif required:
        raise ValueError(f"Missing local input: {rel}")


def reviewed_revision(root, dest):
    """Inherit an approved revision and retain only IDs of receipts awaiting review."""
    state = read(root/".survey/fulltext/state.json", {})
    if not (state.get("latest") or state.get("received")):
        return {}
    baseline = [read(dest/"works.json", []), read(dest/"analysis.json", {})]
    if fingerprint(baseline) != state.get("baseline"):
        raise ValueError("Source changed after PDF receipt. Reconcile the original revision before expanding.")
    stamp = state.get("latest")
    if stamp:
        if not re.fullmatch(r"\d{8}-\d{6}-\d{6}", stamp):
            raise ValueError("Invalid revision identifier")
        revision = root/"out"/"revisions"/stamp
        if root not in revision.resolve().parents:
            raise ValueError("Revision is outside the project")
        for name in ("works.json", "analysis.json", "review.json", "fulltext_requests.json"):
            copy_input(revision, dest, name, required=name != "review.json")
        if fingerprint(read(dest/"analysis.json")) != state.get("analysis_hash"):
            raise ValueError("Missing or modified revision. Reconcile before expanding.")
    analysis = read(dest/"analysis.json", {})
    reviewed = {ev["work"] for group in GROUPS for item in analysis.get(group, [])
                for ev in item.get("evidence", []) if ev.get("review") and ev["level"] == "full_text"}
    received = set(state.get("received", {}))
    pending = sorted(received - reviewed)
    if pending:
        requests = read(dest/"fulltext_requests.json", [])
        write(dest/"fulltext_requests.json", [r for r in requests if r["work"] not in received])
        print("Pending PDF reviews in parent. Check continuation.pending_reviews before new requests.")
    return dict(revision=stamp, pending_reviews=pending)


def stage(root, dest, plan, settings, focus, screened):
    for name in ("meta.json", "works.json", "review.json", "teams.json", "repos.json", "timeline.json",
                 "analysis.json", "portals.json", "must_include.tsv", "must_verified.tsv", "cand_must.jsonl",
                 "fulltext_requests.json", "fulltext.json", "source_files.json", "forward-index.json",
                 "candidates.jsonl", "search_log.tsv", "verify_lookups.tsv", ".gitignore",
                 ".survey/fulltext/sources.json", ".survey/fulltext/deferred.json"):
        copy_input(root, dest, name)
    for name in ("summary", "scope", "challenges", "caveats"):
        copy_input(root, dest, "narrative/"+name+".html")
    if Path(screened).suffix.lower() != ".csv":
        raise ValueError("--screened requires a CSV file")
    if (root/screened).is_file():
        copy_input(root, dest, screened)
        if screened != "screening.csv":
            (dest/screened).replace(dest/"screening.csv")
    for name in ("source_files.json", "fulltext.json"):
        for entry in read(root/name, {}).values():
            for path in entry if isinstance(entry, list) else [entry]:
                copy_input(root, dest, path, required=True)
    # Do not duplicate uploaded PDFs, extracted pages, global config or previously published output.
    prior = reviewed_revision(root, dest)
    previous = plan.get("mode","standard")
    mode = settings["mode"]
    queries, reused, retry = [], [], []
    for original in planned_queries(plan):
        q = dict(original)
        if q["source"] == "local":
            copy_input(root, dest, q["file"], required=True)
        elif q["source"] not in ("refs","cites","repo-cites","page-ids") and mode != previous:
            q.setdefault("max", MODES[previous])  # freeze the actual budget, not the new default
        if q in queries:
            continue
        queries.append(q)
        old, receipt = paths(root, original, previous)
        info = read(receipt, {})
        if not old.is_file() or info.get("status") not in ("success","empty"):
            continue
        if info.get("hash") != hashlib.sha256(old.read_bytes()).hexdigest():
            raise ValueError(f"Changed query pool {old.name}. Refresh the parent or resolve the discrepancy.")
        if q["source"] == "local":
            if info.get("input_hash") != hashlib.sha256((dest/q["file"]).read_bytes()).hexdigest():
                continue
        new, record = paths(dest, q, mode)
        new.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(old, new)
        write(record, dict(info, query=q, mode=mode, reused_from=old.name))
        reused.append(dict(old=old.name, new=new.name, rows=info.get("count"), sha256=info["hash"]))
        if (not focus and "max" not in original and "max" in q and MODES[mode] > q["max"]
                and provider_gaps(original, previous, info)):
            retry.append(dict(q, max=MODES[mode], round="depth-recovery"))
    if not focus:
        for q in plan.get("deferred_queries", []):
            if q not in queries and q not in retry:
                retry.append(q)
    for q in retry:
        if q not in queries:
            queries.append(q)
    continuation = dict(previous=previous, focus=focus or "", reused=reused, recovery_queries=len(retry), **prior)
    updated = dict(plan, **settings, queries=queries, continuation=continuation)
    if not focus:
        updated.pop("deferred_queries", None)
    # Concept-generated requests are already materialized above. Keep their original definitions for editing.
    if "concepts" in updated:
        updated["previous_concepts"] = updated.pop("concepts")
    write(dest/"plan.json", updated)
    analysis = read(dest/"analysis.json", {})
    if "flow" in analysis:
        analysis.pop("flow")
        write(dest/"analysis.json", analysis)
    summary = {dedup_key(r):hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest()
               for r in read_records(root/"candidates.jsonl")} if (root/"candidates.jsonl").exists() else {}
    write(dest/".survey"/"previous.json", summary)
    return continuation


def expand(root, args):
    if not args.to:
        raise ValueError("Supply --to with a new sibling directory")
    target = args.to.resolve()
    if target.exists() or root in target.parents or target in root.parents:
        raise ValueError("Choose a new directory outside the original project")
    plan = read(root/"plan.json")
    if not plan or not (root/"works.json").is_file():
        raise ValueError("Missing original plan or works")
    mode = args.mode or (depth_for(args.minutes) if args.minutes else plan.get("mode","standard"))
    if args.mode and args.mode not in DEPTHS:
        raise ValueError("Choose a depth with --mode and a separate --purpose")
    purpose = args.purpose or plan.get("purpose") or (plan.get("mode") if plan.get("mode") not in DEPTHS else None)
    settings = configure(mode, purpose, args.minutes)
    print(selection(settings, args.lang), flush=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest = Path(tmp)/"project"
        dest.mkdir(mode=0o700)
        info = stage(root, dest, plan, settings, args.focus, args.screened)
        dest.rename(target)
    print(f"{target}: {len(info['reused'])} verified pools copied, {info['recovery_queries']} recovery queries planned.")
    print("Edit plan.json for the requested focus. Run, review out/continuation.json and screening.next.csv, then update evidence.")


def compare(root, candidates):
    previous = read(root/".survey"/"previous.json")
    if previous is None:
        return
    current = {dedup_key(r):hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest()
               for r in candidates}
    result = dict(added=sorted(current.keys()-previous.keys()), missing=sorted(previous.keys()-current.keys()),
                  changed=sorted(k for k in previous.keys() & current.keys() if previous[k]!=current[k]))
    write(root/"out"/"continuation.json", result)
    print("[continuation] "+" ".join(f"{k}={len(v)}" for k,v in result.items()))
