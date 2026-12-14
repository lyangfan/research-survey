"""Cross-file checks for screening, publication changes and per-work review. Offline only."""
from collections import Counter, defaultdict
import csv
from difflib import SequenceMatcher
import hashlib
import json
import re

from audit import screening_flow
from common import aliases, dedup_key, norm_doi, norm_title, norm_pmid, read_records
from publications import valid_date, web_url, work_id


NOTICE = re.compile(
    r"^\s*(?:(?:author|publisher|editorial)\s+)?"
    r"(retraction(?: notice)?|withdrawal|expression of concern|correction|corrigendum|erratum|"
    r"撤稿(?:声明)?|撤回|更正(?:声明)?|勘误|订正|關注聲明|更正啟事)"
    r"(?:\s+(?:to|of|for|in)\b\s*[:：–—\-]?\s*|\s*[:：–—\-]\s*)", re.I)
LEVELS = {"metadata", "abstract", "excerpt", "full_text", "official"}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def has_signal(row):
    return bool(row.get("review_alerts") or NOTICE.match(row.get("title") or "") or any(
        row.get(k) for k in ("published", "is_preprint_of", "published_pmid", "preprint_doi", "has_preprint", "possible_published")))


def source(record):
    return (isinstance(record, dict) and web_url(record.get("url"))
            and valid_date(record.get("checked"), full=True) and text(record.get("note")))


def impact(analysis, work, signals):
    """Bind a human decision to the affected text and figures, not just the work ID."""
    affected = {}
    for group in ("claims", "debates", "gaps"):
        for i, item in enumerate(analysis.get(group, [])):
            if any(e.get("work") == work_id(work) for e in item.get("evidence", [])):
                affected[f"{group}/{i}"] = item
    snapshot = [work.get(k) for k in ("title", "doi", "date", "verification", "contrib", "limitations")]
    blob = json.dumps([snapshot, affected, signals], sort_keys=True, ensure_ascii=False)
    return list(affected), hashlib.sha256(blob.encode()).hexdigest()


def change_signals(works, candidates):
    """Identifiers take priority. A similar notice title only prompts human review."""
    index = defaultdict(set)
    titles = {}
    works_by_id = {work_id(w): w for w in works}
    for w in works:
        wid = work_id(w)
        for key in aliases(w) | {dedup_key(w)}:
            index[key].add(wid)
        titles[wid] = norm_title(w.get("title"))
    signals = defaultdict(set)
    for row in candidates + works:
        if not has_signal(row):
            continue
        key = dedup_key(row)
        ids = aliases(row) | {key}
        owners = set().union(*(index.get(k, ()) for k in ids))
        title = row.get("title") or ""
        prefix = NOTICE.match(title)
        alerts = row.get("review_alerts") or []
        for alert in alerts:
            if not isinstance(alert, dict):
                for wid in owners:
                    signals[wid, key].add("notice")
                continue
            # An index may flag the original, or point from a separate notice to it.
            refs = sorted(aliases(alert))
            related = set().union(*(index.get(k, ()) for k in refs))
            for wid in owners | related:
                signals[wid, key].add(" ".join([str(alert.get("type") or "notice"), *refs]))
        if prefix:
            target = norm_title(title[prefix.end():])
            for wid, official in titles.items():
                if not official or not target:
                    continue
                if target == official or (min(len(target), len(official)) >= 20 and
                        SequenceMatcher(None, target, official, autojunk=False).ratio() >= .88):
                    signals[wid, key].add(prefix[1])
        if not owners:
            continue
        published = {norm_doi(x) for x in [row.get("published"), row.get("possible_published"), *(row.get("is_preprint_of") or [])]}
        if row.get("preprint_doi") or row.get("has_preprint"):
            published.add(norm_doi(row.get("doi")))
        published.discard("")
        pmid = norm_pmid(row.get("published_pmid"))
        for wid in owners:
            w = works_by_id[wid]
            for doi in published - {norm_doi(w.get("doi"))}:
                signals[wid, key].add("publication doi:" + doi)
            if pmid and norm_pmid(w.get("pmid")) != pmid:
                signals[wid, key].add("publication pmid:" + pmid)
    return signals


def check_changes(works, candidates, analysis, review, result):
    decisions = review.get("changes", {})
    if not isinstance(decisions, dict):
        raise ValueError("review.changes must be keyed by work ID and notice key")
    signals = change_signals(works, candidates)
    by_id = {work_id(w): w for w in works}
    for (wid, key), types in sorted(signals.items()):
        w = by_id[wid]
        affected, signature = impact(analysis, w, sorted(types))
        item = dict(work=wid, key=key, signals=sorted(types), affected=affected, fingerprint=signature)
        result["changes"].append(item)
        links = decisions.get(wid, {})
        decision = links.get(key) if isinstance(links, dict) else None
        problem = f"{wid}: review {key} ({', '.join(sorted(types))}) in review.changes"
        if not source(decision):
            result["issues"].append(problem)
            continue
        effect = decision.get("effect")
        if effect not in ("corrected", "retracted", "unchanged", "unrelated"):
            result["issues"].append(problem + " with a valid effect")
        elif effect in ("retracted", "corrected") and w.get("verification") != effect:
            result["issues"].append(problem + f" and set verification={effect}")
        elif any(t.startswith("publication ") for t in types) and effect != "unrelated":
            result["issues"].append(problem + " and reconcile the publication identifiers")
        elif (any(re.search("retract|withdraw|撤稿|撤回", t, re.I) for t in types)
              and effect not in ("retracted", "unrelated")):
            result["issues"].append(problem + " and resolve the retraction")
        elif decision.get("fingerprint") != signature:
            result["issues"].append(problem + " after checking current evidence and figures (fingerprint changed)")
        else:
            item["decision"] = {k: decision[k] for k in ("effect", "note", "url", "checked")}


def check_screening(root, screened, candidates, works, review, analysis, result):
    sheet = root/screened
    if not sheet.is_file():
        if (root/"candidates.jsonl").is_file() or result["retrieval"]["batches"]:
            result["issues"].append(f"Missing {screened} for current candidates")
        return
    with sheet.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    batches = result["retrieval"]["batches"]
    bad = [b for b in batches if b["status"] not in ("success", "empty")]
    if bad:
        result["issues"].append(f"{len(bad)} missing, failed or changed search batches. See retrieval-limits.json")
    untracked = result["retrieval"]["untracked"]
    if untracked:
        result["issues"].append(f"{len(untracked)} untracked candidates. Register local supplements and re-merge")
    seeds = root/"cand_must.jsonl"
    retrieved = sum(b["rows"] for b in batches) + (len(read_records(seeds)) if seeds.is_file() else 0)
    flow = screening_flow(root, screened, [], rows=rows, candidates=candidates,
                          retrieved=retrieved if batches else len(candidates))
    if flow is None:
        result["issues"].append(f"{screened}: duplicate or mismatched candidate keys. Re-merge and review decisions")
        return
    flow["incomplete"] = bool(bad or result["retrieval"]["blocked"] or result["retrieval"].get("earlier_problems"))
    result["flow"] = flow
    if flow["pending"] or flow["unexplained"]:
        result["issues"].append(f"{screened}: pending decisions or exclusions without reasons")
    if batches and retrieved < flow["unique"]:
        result["issues"].append("More candidates than inputs. Register supplemental sources and re-merge")
    if not batches:
        result["warnings"].append("Only the candidate list is available. Raw retrieval count is unknown")
        flow.pop("retrieved")
    supplied = analysis.get("flow") or {}
    if not isinstance(supplied, dict):
        raise ValueError("analysis.flow must be an object")
    for k, v in flow.items():
        if k in supplied and supplied[k] != v:
            result["issues"].append(f"analysis.flow.{k} disagrees with current screening ({v})")
    included = {r["key"] for r in rows if r.get("include") == "1"}
    index = defaultdict(set)
    for c in candidates:
        key = dedup_key(c)
        if key in included:
            for a in aliases(c) | {key}:
                index[a].add(key)
    matched = set()
    for w in works:
        matches = set().union(*(index.get(k, ()) for k in aliases(w) | {dedup_key(w)}))
        if len(matches) != 1 or matches & matched:
            result["issues"].append(f"{work_id(w)}: expected exactly one distinct included record, got {sorted(matches)}")
        else:
            matched.update(matches)
    result["unreported"] = sorted(included - matched)
    if result["unreported"] and not text(review.get("selection_note")):
        result["issues"].append("Included records missing from the report. Explain a curated subset in review.selection_note")
    result["selection_note"] = review.get("selection_note", "") if result["unreported"] else ""
    by_reason = defaultdict(list)
    for row in rows:
        if row.get("include") == "0":
            by_reason[(row.get("reason") or "").strip()].append(row)
    rules = review.get("exclusion_rules", {})
    if not isinstance(rules, dict):
        raise ValueError("review.exclusion_rules must be keyed by reason")
    for reason, group in sorted(by_reason.items(), key=lambda item: -len(item[1])):
        if len(group) == 1:
            continue
        keys = {r["key"] for r in group}
        rule = rules.get(reason, {})
        valid = (isinstance(rule, dict) and text(rule.get("criterion")) and rule["criterion"].strip() != reason
                 and text(rule.get("sample")) and rule.get("sample") in keys and text(rule.get("why")) and rule["why"].strip() != reason)
        notes = {(r.get("notes") or "").strip() for r in group} - {"", reason}
        if not valid and len(notes) != len(group):
            result["issues"].append(f"{len(group)} exclusions share {reason[:70]!r}. Supply a criterion and checked example in review.exclusion_rules or individual notes")
        result["exclusions"].append(dict(reason=reason, count=len(group), example=group[0]["key"],
                                         checked=rule.get("sample") if valid else None))


def check_works(works, review, analysis, result, location_required):
    levels = defaultdict(set)
    supporting = set()
    for group in ("claims", "debates", "gaps"):
        for c in analysis.get(group, []):
            for e in c.get("evidence", []):
                levels[e.get("work")].add(e.get("level"))
                if e.get("stance", "support") == "support" or e.get("chart"):
                    supporting.add(e.get("work"))
    for w in works:
        wid = work_id(w)
        if wid in supporting and w.get("verification") == "retracted":
            result["issues"].append(f"{wid}: retracted work used as supporting evidence or in a chart")
        depth = w.get("reading_depth")
        if not isinstance(depth, str) or depth not in LEVELS:
            result["issues"].append(f"{wid}: supply reading_depth ({', '.join(sorted(LEVELS))})")
        elif ("full_text" in levels[wid] and depth not in ("full_text", "excerpt")
              or depth == "metadata" and levels[wid] - {"metadata"}):
            result["issues"].append(f"{wid}: evidence exceeds recorded reading_depth")
        if w.get("verification") == "preprint" and not source(w.get("version_check")):
            result["issues"].append(f"{wid}: preprint needs version_check with url, checked and note")
        entry = review.get("resources", {}).get(wid, {})
        if isinstance(entry, dict) and entry.get("status") == "unknown" and not source(entry):
            result["issues"].append(f"{wid}: unknown resource availability needs checked source url, checked and note")
        loc = w.get("location") or {}
        if (location_required or w.get("inst") or w.get("country")) and not (
                text(loc.get("basis")) and valid_date(loc.get("checked"), full=True)
                and (web_url(loc.get("url")) or
                     (not w.get("inst") and not w.get("country") and loc.get("status") == "na"))):
            result["issues"].append(f"{wid}: document institution check with location.url, basis and checked, "
                                    "or explain why location is inapplicable")
    result["reading"] = dict(Counter(str(w.get("reading_depth") or "missing") for w in works))


def check_brief(root, candidates, issues):
    """Recheck the reviewed packet at delivery, including after a manual merge or revision."""
    if not (root/".survey"/"brief-files.json").is_file():
        return
    path, pool = root/"brief.json", root/"candidates.jsonl"
    if not path.is_file() or not pool.is_file():
        issues.append("Missing batch review or candidates. Restore brief.json and its reviewed packet.")
        return
    brief = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(brief, dict) or brief.get("reviewed") is not True or not brief.get("keep"):
        issues.append("Restore the reviewed brief and verify its selected records.")
        return
    if hashlib.sha256(pool.read_bytes()).hexdigest()[:16] != brief.get("pool"):
        issues.append("Candidate pool changed after review. Re-read packet, check decisions and restore evidence.")
    for item in brief["keep"]:
        i = item.get("id") if isinstance(item, dict) else None
        if type(i) is not int or i < 1 or i > len(candidates):
            issues.append("Invalid record number in brief.keep. Check the current packet.")
            continue
        anchor = " ".join(str(item.get("anchor") or "").split())
        abstract = " ".join((candidates[i-1].get("abstract") or "").split())
        if len(anchor) < 10 or anchor not in abstract:
            issues.append(f"Record {i}: reviewed excerpt missing from the current abstract. Recheck the source.")


def check_integrity(root, screened, meta, review, works, candidates, analysis, result, raw_signals):
    result.update(changes=[], exclusions=[])
    check_brief(root, candidates, result["issues"])
    check_changes(works, candidates + raw_signals, analysis, review, result)
    has_search = result["retrieval"]["batches"] and (
        (root/".survey"/"queries").is_dir() or (root/"candidates.jsonl").is_file())
    if (root/screened).is_file() or meta.get("review_required") or has_search:
        check_screening(root, screened, candidates, works, review, analysis, result)
        check_works(works, review, analysis, result, meta.get("require_location_review"))
