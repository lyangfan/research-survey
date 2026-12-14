"""Offline checks linking planned names, papers and research outputs.

Local text is read only to propose links. No paper, resource or relationship
is added automatically. Candidates never become trusted HTML.
"""
import csv
import html
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from common import aliases, norm_doi, read_records
from retrieval import inspect_retrieval, write_limits
from discovery import target_queries, validate_boolean
from publications import web_url, work_id
from geography import geography, write_geography
from integrity import check_integrity, has_signal

STATUSES = {"public", "partial", "restricted", "unavailable", "unknown", "na"}
GITHUB = re.compile(r'(?i)\b(?:www\.)?github\.com/([\w.-]+/[\w.-]+)')
RELEASE = re.compile(r'(?i)\b(?:code|data|software|materials?|resource)(?: and (?:code|data|materials?))?'
                     r'\s+(?:availability|accessibility|access)\b|(?:代码|数据|材料|资源)可用性')
DOI = re.compile(r'(?i)\b10\.\d{4,9}/[-._;()/:a-z0-9]+')
LINK = re.compile(r'https?://[^\s<>"\]]+', re.I)


def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def label(s):
    return isinstance(s, str) and bool(s.strip())


def github(url):
    parts = urlsplit(url)
    if parts.hostname not in ("github.com", "www.github.com"):
        return ""
    match = GITHUB.match("github.com"+parts.path)
    return match[1].rstrip(".").removesuffix(".git").lower() if match else ""


def scan(text):
    """Find code/data references, including hrefs. Retain DOI leads outside release sections separately."""
    text = html.unescape(text)
    links = set()
    for match in GITHUB.finditer(text):
        repo = match[1].rstrip(".").removesuffix(".git")
        if repo.lower() not in {"arxiv/html_feedback", "brucemiller/latexml"}:
            links.add("https://github.com/"+repo)
    for m in RELEASE.finditer(text):
        chunk = re.split(r'(?i)\b(?:references|bibliography|acknowledgements|author contributions)\b',
                         text[m.end():m.end()+1500], maxsplit=1)[0]
        for url in LINK.findall(chunk):
            url = url.rstrip(".,);'。")
            if web_url(url) and not github(url) and not urlsplit(url).query:
                links.add(url)
    return sorted(links), sorted({norm_doi(x.rstrip(".,);")) for x in DOI.findall(text)} - {""})


def canonical(url):
    return github(url) or url.rstrip("/")


def reconcile(root, works, repos, screened="screening.csv", search_root=None):
    root = Path(root)
    search = Path(search_root) if search_root else root
    meta = load(root/"meta.json", {})
    plan = load(root/"plan.json", {})
    review = load(root/"review.json", {})
    index = search/"forward-index.json"
    active = bool(meta.get("review_required") or plan.get("targets") or (root/"review.json").exists() or index.is_file())
    if not isinstance(review, dict):
        raise ValueError("review.json must be an object")
    ids = {work_id(w): w for w in works}
    targets = review.get("targets", {})
    resources = review.get("resources", {})
    sources = load(search/"source_files.json", {})
    texts = load(search/"fulltext.json", {})
    if not all(isinstance(d, dict) for d in (targets, resources, texts, sources)):
        raise ValueError("review targets/resources and source maps must be objects")
    result = dict(active=active, issues=[], warnings=[], targets=[], works=[], followup=review.get("followup", ""))
    geo = geography(meta, works, load(root/"teams.json", []))
    result["geography"] = geo
    result["issues"].extend(geo["issues"])
    result["warnings"].extend(geo["warnings"])
    issue = result["issues"].append
    warn = result["warnings"].append
    visible = {str(r[k]).lower() for r in repos if not r.get("exclude") and r.get("stars") is not None
               for k in ("repo", "canonical") if r.get(k)}
    redirects = {r["repo"].lower(): r["canonical"].lower() for r in repos
                 if r.get("repo") and r.get("canonical")}

    def resource_key(url):
        key = canonical(url)
        return redirects.get(key, key)

    for unknown in sorted((resources.keys() | sources.keys() | texts.keys()) - ids.keys()):
        issue("resource/source refers to unknown work "+unknown)
    probes = list(target_queries(plan))  # validate even before the first search
    if active:
        if not plan.get("targets") and any(q.get("source") != "local" for q in plan.get("queries", [])):
            if not label(review.get("no_targets_reason")):
                issue("Set plan.targets or explain why name searches do not apply in review.no_targets_reason")
        for q in plan.get("queries", []):
            if not q.get("field"):
                validate_boolean(q.get("source"), q.get("query", ""))
    candidate_file = search/"candidates.jsonl"
    candidates = read_records(candidate_file) if candidate_file.exists() else []
    raw_signals = []

    def observe(record):
        if has_signal(record):
            raw_signals.append(record)

    limits, report = inspect_retrieval(search, plan, review, candidates, observe=observe)
    result["retrieval"] = limits
    if report is not None:
        result["citation_index"] = report
        n = report["indexed"] - report["total_with_title"]
        if n:
            warn(f"{n}/{report['indexed']} citation IDs lack candidate titles. See out/citation-gaps.json")
    if limits.get("earlier_problems"):
        providers = ", ".join(sorted({str(r["source"]) for r in limits["earlier_problems"]}))
        warning = (f"早期方案中有失败、部分取回或暂缓的查询，所涉来源为 {providers}。"
                   if meta.get("lang", "zh").startswith("zh") else
                   f"Previous search attempts failed, were partial or were deferred for {providers}.")
        warn(warning)
        if active and not label(review.get("followup")):
            issue("Explain earlier incomplete searches and alternatives in review.followup")
        result["followup"] = " ".join(filter(None, [result["followup"], warning]))
    if limits["blocked"]:
        result["active"] = active = True
        scope = ", ".join(limits["blocked"])
        warn(f"Unresolved retrieval limits ({scope}). See out/retrieval-limits.json")
        notes = []
        for gap in limits["records"]:
            if gap["remaining"] == 0:
                continue
            if gap["stage"] == "merge":
                issue(f"{gap['pool']}: missing raw titles in candidates. Re-run merge and review deduplication")
                continue
            note = gap.get("recovery")
            if not label(note):
                field = "citation_limit" if gap["source"] == "forward-index" else "retrieval_limit"
                problem = f"Recover missing records or explain the reason and outcome in review.{field}"
                if problem not in result["issues"]:
                    issue(problem)
            elif note not in notes and note != review.get("followup"):
                notes.append(note)
        if meta.get("lang", "zh").startswith("zh"):
            warning = ("所有方向" if "*" in limits["blocked"] else scope) + "仍有检索缺口，无法确认已检索饱和。"
        else:
            warning = "Retrieval gaps prevent a saturation claim for " + ("all directions" if "*" in limits["blocked"] else scope) + "."
        result["followup"] = " ".join(dict.fromkeys(filter(None, [result["followup"], warning, *notes])))
    if works:
        from fulltext import request_issues
        analysis = load(root/"analysis.json", {})
        result["issues"].extend(request_issues(root, works, analysis))
        check_integrity(search, screened, meta, review, works, candidates, analysis, result, raw_signals)
        if result["changes"] or (search/screened).is_file() or plan.get("queries"):
            result["active"] = active = True
    known = {k for w in works + candidates for k in aliases(w)}
    abstracts = {}
    for row in candidates:
        if row.get("abstract") and "github.com/" in row["abstract"].lower():
            for key in aliases(row):
                abstracts.setdefault(key, set()).update(scan(row["abstract"])[0])
    for t in plan.get("targets", []):
        name = t["name"]
        selection = targets.get(name, {})
        if not isinstance(selection, dict):
            raise ValueError(f"invalid decision for {name}")
        wid = selection.get("work", "")
        note = selection.get("reason", "")
        status = selection.get("status", "included" if wid else "pending")
        terms = [name, *t.get("aliases", [])]
        if status == "included":
            if not isinstance(wid, str) or wid not in ids:
                issue(f"target {name}: supply a valid work ID")
            elif not label(note):
                work = ids[wid]
                matching_id = aliases(t) & aliases(work)
                named = " ".join(str(work.get(k, "")) for k in ("title","name","aliases","affiliations","inst"))
                if not matching_id and (aliases(t) or not any(v.casefold() in named.casefold() for v in terms)):
                    issue(f"target {name}: explain differing identifiers, names or versions in reason")
        elif status not in ("excluded", "pending") or wid or not label(note):
            issue(f"target {name}: unresolved, provide work or status and reason")
        if status == "pending":
            warn(f"target pending: {name}")
        hits = [r for r in candidates if (aliases(t) & aliases(r)) or
                any(v.casefold() in str(r.get("title", "")).casefold() for v in terms)]
        mentions = sum(any(v.casefold() in str(r.get("abstract", "")).casefold() for v in terms)
                       for r in candidates)
        result["targets"].append(dict(name=name, status=status, work=wid, reason=note,
                                      planned_probes=sum(q["target"] == name for q in probes),
                                      title_or_id_hits=len(hits), abstract_mentions=mentions))
    for name in targets.keys()-{t["name"] for t in plan.get("targets", [])}:
        issue("unplanned target: "+name)
    for ident, w in ids.items():
        entry = resources.get(ident, {})
        if not isinstance(entry, dict):
            raise ValueError(f"{ident}: resource entry must be an object")
        status, note = entry.get("status", ""), entry.get("note", "")
        links, ignored = entry.get("links", []), entry.get("ignored", {})
        if not isinstance(links, list) or not isinstance(ignored, dict):
            raise ValueError(f"{ident}: invalid links or ignored")
        if active and (status not in STATUSES or not label(note)):
            issue(f"{ident}: record resource status and source/limitation in note")
        if status == "unknown":
            warn(f"{ident}: resource availability unknown")
        if status in ("public", "partial") and not links:
            issue(f"{ident}: {status} needs a resource URL")
        reviewed = set()
        public = []
        for item in links:
            if not isinstance(item, dict) or not label(item.get("role")) or not web_url(item.get("url")):
                issue(f"{ident}: links need role and http(s) url")
                continue
            url = item["url"]
            reviewed.add(resource_key(url))
            repo = github(url)
            listed = bool(repo and repo in visible)
            if repo and not listed and not label(item.get("reason")):
                issue(f"{ident}: {repo} missing from repository table, add it or explain reason")
            public.append(dict(url=url, role=item["role"], listed=listed,
                               repository=resource_key(url) if repo else "", reason=item.get("reason", "")))
        for url, reason in ignored.items():
            if not label(reason) or not web_url(url):
                issue(f"{ident}: explain each excluded URL")
            else:
                reviewed.add(resource_key(url))
        detected, citations = set(), set()
        detected.update(scan(str(w.get("abstract", "")))[0])
        for key in aliases(w):
            detected.update(abstracts.get(key, set()))
        files = sources.get(ident, [])
        if isinstance(files, str):
            files = [files]
        if not isinstance(files, list):
            raise ValueError(f"{ident}: source_files expects paths")
        for fn in files + ([texts[ident]] if ident in texts else []):
            path = (search/fn).resolve()
            if search.resolve() not in path.parents or path.suffix.lower() not in (".txt", ".md", ".html", ".xml"):
                raise ValueError(f"{ident}: unsafe source file")
            if not path.is_file():
                issue(f"{ident}: missing source file")
                continue
            urls, dois = scan(path.read_text(encoding="utf-8", errors="replace"))
            detected.update(urls)
            citations.update(x for x in dois if "doi:"+x not in known)
        missing = sorted(x for x in detected if resource_key(x) not in reviewed)
        if missing:
            issue(f"{ident}: review {len(missing)} unaccounted resource links")
        result["works"].append(dict(work=ident, name=w.get("name", ""), status=status, note=note,
                                    reading_depth=w.get("reading_depth", ""), source=entry.get("url", ""),
                                    checked=entry.get("checked", ""),
                                    links=public, unreviewed=missing, scanned=len(files)+int(ident in texts),
                                    doi_leads=sorted(citations)))
    if any((search/"out"/"failed-expansions").glob("*.json")):
        warn("Past expansion failed. Review out/failed-expansions.")
        if active and not label(result["followup"]):
            issue("Explain the failed expansion and recovery in review.followup")
    saturation = search/"out"/"saturation.md"
    if saturation.is_file() and "NOT saturated" in saturation.read_text(encoding="utf-8"):
        warn("Unsaturated directions: see out/saturation.md")
        if active and not label(result["followup"]):
            issue("Record further searches and remaining limits in review.followup")
    return result


def write_report(root, result):
    out = Path(root)/"out"
    out.mkdir(exist_ok=True)
    (out/"reconciliation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    if "flow" in result:
        (out/"flow.json").write_text(json.dumps(result["flow"], indent=2)+"\n", encoding="utf-8")
    write_geography(root, result["geography"])
    write_limits(Path(root), result["retrieval"])
    if "citation_index" in result:
        report = result["citation_index"]
        (out/"citation-gaps.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        print(f"[citations] {report['total_with_title']}/{report['indexed']} IDs have candidate titles "
              f"({report['with_title']}/{report['shared']} multi-seed). See out/citation-gaps.json")
    with (out/"resource-ledger.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["work", "name", "status", "note", "role", "url", "in_repository_table", "reason",
                         "reading_depth", "resource_source", "checked"])
        for w in result["works"]:
            for r in w["links"] or [{}]:
                values = [w["work"], w["name"], w["status"], w["note"], r.get("role", ""), r.get("url", ""),
                          r.get("listed", ""), r.get("reason", ""), w["reading_depth"], w["source"], w["checked"]]
                writer.writerow(["'"+str(v) if str(v).lstrip().startswith(("=", "+", "-", "@")) else v for v in values])
    print(f"[review] {len(result['targets'])} names, {len(result['works'])} works, "
          f"{len(result['issues'])} unresolved checks. See out/reconciliation.json")
