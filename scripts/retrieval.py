"""Account for provider limits, missing titles and externally truncated inputs offline."""
import csv
import hashlib
import json
from pathlib import Path

from citation_index import coverage, has_title, recovery_queries
from common import aliases, clean_title, dedup_key, norm_doi, norm_title, read_records
from discovery import planned_queries

from pacing import MODES


def paths(root, query, mode):
    key = hashlib.sha256(json.dumps([query, mode], sort_keys=True).encode()).hexdigest()[:20]
    file = root/".survey"/"queries"/(key+".jsonl")
    return file, Path(str(file)+".state.json")


def legacy_counts(root):
    """Match pre-upgrade logs by pool filename, not by topic or similar query text."""
    result = {}
    path = root/"search_log.tsv"
    if path.is_file():
        with path.open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                if (r.get("retrieved") or "").isdigit() and r.get("out"):
                    key = Path(r["out"]).name
                    result[key] = dict(hits=int(r["hits"]) if (r.get("hits") or "").isdigit() else None,
                                       retrieved=int(r["retrieved"]))
    return result


def provider_gaps(query, mode, state, previous=None):
    """Return one gap per affected source/seed. Totals are not unique paper counts."""
    src = query["source"]
    if src == "local":
        return []
    graph = src in ("cites", "refs", "repo-cites", "page-ids")
    cap = query.get("max", None if graph else MODES[mode])
    if graph and state.get("format", 2) < 3:
        return [dict(source=src, before=None, after=state.get("count"), reason="legacy graph, rerun search")]
    counts = state.get("counts")
    if not counts and previous and previous["retrieved"] == state.get("count"):
        counts = [previous]
    gaps = []
    for row in counts or [dict(retrieved=state.get("count"))]:
        total, actual = row.get("hits"), row.get("retrieved")
        if actual is None:
            continue
        if total is not None:
            total = int(total)
        reached = cap is not None and actual >= int(cap)
        if total is not None and total > actual:
            reason = "query limit" if reached else "provider returned fewer records than reported"
        elif row.get("incomplete"):
            reason = "pagination incomplete"
            total = None
        elif total is None and reached:
            reason = "limit reached, total unknown"
        else:
            continue
        gap = dict(source=row.get("source", src), before=total, after=actual, reason=reason)
        if graph:
            gap["seed"] = row.get("query", "")
        gaps.append(gap)
    return gaps


def external_limits(review):
    rows = review.get("truncations", [])
    if not isinstance(rows, list):
        raise ValueError("review.truncations must be a list")
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip()
                                              for k in ("source", "stage", "reason", "recovery")):
            raise ValueError("Each truncation needs source, stage, reason and recovery")
        before, after, recovered = (row.get(k) for k in ("before", "after", "recovered"))
        if (type(after) is not int or type(recovered) is not int or min(after, recovered) < 0
                or "before" not in row or (before is not None and
                                           (type(before) is not int or before < after + recovered))):
            raise ValueError("Check truncation counts: before, after, recovered")
        if "direction" in row and not isinstance(row["direction"], str):
            raise ValueError("Use a single direction key per truncation")
        yield dict(row, remaining=None if before is None else before-after-recovered)


def missing_from_pool(path, known, titles, merged, rows=None):
    """Audit each raw pool separately. Preserve a pointer even for records with no ID."""
    if rows is None:
        rows = read_records(path)
    bare, skipped = [], []
    for number, row in enumerate(rows, 1):
        ids = aliases(row)
        if ids & known:
            continue
        if not has_title(row):
            bare.append(sorted(ids) or [f"row:{number}"])
        elif merged and (ids or norm_title(clean_title(row["title"])) not in titles):
            skipped.append(sorted(ids) or [f"row:{number}"])
    for stage, missing, reason in (("titles", bare, "missing title"), ("merge", skipped, "absent from candidates")):
        if missing:
            yield dict(stage=stage, before=len(rows), after=len(rows)-len(missing),
                       remaining=len(missing), missing=missing, reason=reason)


def inspect_retrieval(root, plan, review, candidates, resolve=None, observe=None):
    mode = plan.get("mode", "standard")
    legacy = legacy_counts(root)
    known = {key for row in candidates if has_title(row) for key in aliases(row)}
    titles = {norm_title(row["title"]) for row in candidates if has_title(row)}
    merged = (root/"candidates.jsonl").is_file()
    records = list(external_limits(review))
    tracked = {}
    batches = []
    raw_keys = set()

    def register(rows):
        for record in rows:
            if not record.get("doi") and "doi.org/" in str(record.get("url", "")):
                record = dict(record, doi=norm_doi(record["url"]))
            identifiers = aliases(record)
            raw_keys.update(identifiers)
            if not identifiers and record.get("title"):
                raw_keys.add(dedup_key(record))
            if observe:
                observe(record)

    seeds = root/"cand_must.jsonl"
    if seeds.is_file():
        register(read_records(seeds))
    complete = {}
    # Match only the same provider, scope, search expression and filters.
    for q in planned_queries(plan):
        path, state = resolve(q) if resolve else paths(root, q, mode)
        if path.name in tracked:
            continue
        batch = dict(pool=path.name, source=q["source"], status="missing", rows=0)
        batches.append(batch)
        if not state.is_file():
            continue
        meta = json.loads(state.read_text(encoding="utf-8"))
        batch["status"] = meta.get("status", "missing")
        if batch["status"] not in ("success", "empty"):
            continue
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != meta.get("hash"):
            batch["status"] = "unverified"
            if not path.is_file():
                continue
        rows = read_records(path)
        batch["rows"] = len(rows)
        batch["hash"] = meta.get("hash")
        register(rows)
        if meta.get("count", len(rows)) != len(rows):
            batch["status"] = "unverified"
        identity = json.dumps({k: v for k, v in q.items() if k not in ("max", "round")}, sort_keys=True)
        tracked[path.name] = identity
        gaps = provider_gaps(q, mode, meta, legacy.get(path.name))
        direction = q.get("direction") or "*"
        # A complete retry must cover the same seed on the same provider.
        # Never compare a deduplicated multi-seed total with a single seed's count.
        counts = meta.get("counts") or ([legacy[path.name]] if path.name in legacy else [])
        for count in counts:
            size = count.get("retrieved")
            if size is None or count.get("hits") != size or count.get("incomplete"):
                continue
            if q["source"] in ("cites", "refs"):
                key = (identity, count.get("source"), count.get("query"))
            else:
                key = (identity, q["source"], None)
            if size >= complete.get(key, (None, 0))[1]:
                complete[key] = (path.name, size)
        for gap in gaps:
            records.append(dict(gap, stage="search", direction=direction, pool=path.name,
                                remaining=None if gap["before"] is None else max(0, int(gap["before"])-gap["after"])))
        for gap in missing_from_pool(path, known, titles, merged, rows):
            records.append(dict(gap, direction=direction, source=q["source"], pool=path.name))
    index = root/"forward-index.json"
    citations = None
    if index.is_file():
        citations = coverage(json.loads(index.read_text(encoding="utf-8")), candidates)
        total, found = citations["indexed"], citations["total_with_title"]
        if total > found:
            records.append(dict(stage="titles", source="forward-index", direction="*", before=total,
                                after=found, remaining=total-found, reason="missing indexed titles",
                                recovery=review.get("citation_limit", "")))
    blocked, partial, missing = set(), set(), set()
    for gap in records:
        pool = gap.get("pool")
        if pool:
            partial.add(pool)
        if pool in tracked and gap["stage"] == "search" and gap["before"] is not None:
            key = (tracked[pool], gap["source"], gap.get("seed"))
            other, count = complete.get(key, (None, 0))
            if other and other != pool and count >= gap["before"]:
                gap.update(remaining=0, recovered=gap["remaining"], recovery="covered by "+other)
                partial.add(other)
                continue
        if gap.get("source") != "forward-index":
            gap.setdefault("recovery", review.get("retrieval_limit", ""))
        if gap["remaining"] != 0:
            blocked.add(gap.get("direction") or "*")
        if gap["stage"] == "titles":
            for ids in gap.get("missing", []):
                missing.update(ids)
    if citations:
        missing.difference_update(citations["missing"])
        missing.difference_update(citations["single_seed_missing"])
    untracked = sorted(dedup_key(row) for row in candidates
                       if batches and not (aliases(row) | {dedup_key(row)}) & raw_keys)
    earlier = []
    active = {row["pool"] for row in batches}
    for path in sorted((root/".survey"/"queries").glob("*.jsonl.state.json")):
        if path.name.removesuffix(".state.json") in active:
            continue
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if isinstance(prior, dict) and prior.get("status") in ("failed", "partial", "deferred"):
            earlier.append(dict(pool=path.name.removesuffix(".state.json"), status=prior["status"],
                                source=(prior.get("query") or {}).get("source", "unknown")))
    # The plan keeps the unavailable attempts even when branching without the old cache.
    prior_pools = {row["pool"] for row in earlier}
    for q in plan.get("deferred_queries", []):
        path, _ = paths(root, q, mode)
        if path.name not in active and path.name not in prior_pools:
            earlier.append(dict(pool=path.name, status="deferred", source=q["source"]))
    return dict(records=records, batches=batches, earlier_problems=earlier,
                untracked=untracked, blocked=sorted(blocked), partial_pools=sorted(partial),
                queries=recovery_queries(sorted(missing), "title:recovery")), citations


def write_limits(root, limits):
    dest = root/"out"/"retrieval-limits.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(limits, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
