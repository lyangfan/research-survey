#!/usr/bin/env python3
"""Start, resume, and update a survey. Each project owns its plan, inputs, logs and reports."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
import subprocess
import sys
import time
import tempfile

SCRIPTS = Path(__file__).resolve().parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
from common import aliases, dedup_key, norm_doi, read_records, today, write_jsonl
from library import import_records, passages, rank, ranking_query, suggestions
from audit import audit, screening_flow
from discovery import followup, link_edges, planned_queries, validate_boolean
from retrieval import paths, provider_gaps
from pacing import MODES, DEPTHS, PURPOSES, choices, menu, configure, progress, depth_for, selection
from comparisons import comparison_queries, related_names
from reconcile import reconcile, write_report
from merge_dedup import merge
from publications import work_id
from recall_check import Index, read_must

SOURCES = ("pubmed", "europepmc", "s2", "arxiv", "openalex", "crossref")


def read(path, default=None):
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    if default is None:
        raise ValueError(f"missing {path}")
    return default


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def defer_unavailable(p, plan):
    """Only a fresh short search may defer empty failures. Partial pools require review."""
    active, deferred = [], []
    for q in plan["queries"]:
        path, receipt = paths(p, q, plan["mode"])
        state = read(receipt, {})
        if state.get("status") in ("failed", "deferred") and not state.get("count") and not path.exists():
            deferred.append(q)
        elif (state.get("status") in ("success", "empty") and path.is_file()
                and digest(path.read_bytes()) == state.get("hash")):
            active.append(q)
        else:
            return False
    if not deferred or not any(read(paths(p,q,plan["mode"])[1]).get("count") for q in active):
        return False
    plan.update(queries=active, deferred_queries=deferred)
    save(p/"plan.json", plan)
    print("Incomplete coverage. Retry or disclose plan.deferred_queries:",
          ", ".join(q["source"] for q in deferred))
    return True


def init(p, args):
    if p.exists() and any(p.iterdir()):
        raise ValueError("init requires an empty project directory")
    topic = args.topic or p.name
    default = ["pubmed", "europepmc"] if args.domain == "life" else (
        ["arxiv", "s2"] if args.domain == "cs" else ["openalex", "crossref"])
    queries = [dict(source=src, query=topic, strategy="kw") for src in default]
    mode = args.mode
    if not mode and args.minutes is not None:
        mode = depth_for(args.minutes)
    if not mode and sys.stdin.isatty() and sys.stdout.isatty():
        print(menu(args.lang))
        try:
            answer = input("1–4 > ").strip()
        except EOFError:
            return 2
        if answer not in ("1","2","3","4"):
            raise ValueError("Choose 1–4 or pass --mode")
        mode = list(DEPTHS)[int(answer)-1]
    if not mode:
        print(menu(args.lang))
        print("Waiting for the user's choice. Supply --mode or --minutes." if args.lang == "en"
              else "请先选档位或给出可用时长，使用 --mode 或 --minutes。")
        return 2
    settings = configure(mode, args.purpose, args.minutes)
    if args.defer_failed and (not args.lookup or mode not in ("express","quick")):
        raise ValueError("--defer-failed requires init --lookup with express or quick depth")
    if args.lookup:
        queries = []
        for lookup in args.lookup:
            source, sep, term = lookup.partition("=")
            if not sep or source not in SOURCES or not term.strip() or args.offline:
                raise ValueError("Use --lookup SOURCE=QUERY with an online provider")
            q = dict(source=source, query=term.strip(), strategy="kw")
            query_args(q, mode)
            if q not in queries:
                queries.append(q)
    print(selection(settings, args.lang), flush=True)
    save(p/"plan.json", dict(**settings, topic=topic, domain=args.domain, queries=queries, targets=[]))
    save(p/"meta.json", dict(title=topic, lang="en" if args.lang=="en" else "zh-CN", check_date=today(), review_required=True,
                             require_location_review=True, location_policy="",
                             directions=[dict(key="MAIN", name=topic, short="Main")]))
    for stem in ("works", "teams", "repos", "timeline", "portals"):
        save(p/(stem+".json"), [])
    save(p/"analysis.json", dict(claims=[], debates=[], gaps=[]))
    save(p/"review.json", dict(targets={}, resources={}, followup=""))
    (p/"narrative").mkdir()
    for section in ("summary", "scope", "challenges", "caveats"):
        (p/"narrative"/(section+".html")).touch()
    (p/"must_include.tsv").write_text("name\tdoi\ttitle\tdir\tnote\n", encoding="utf-8")
    (p/".gitignore").write_text(".survey/\nout/\n", encoding="utf-8")
    if args.lookup:
        plan = read(p/"plan.json")
        code = search(p, plan)
        if code and not (args.defer_failed and defer_unavailable(p, plan)):
            print("Inspect query states before retrying. Retain and review all partial results.")
            return code
        combine(p, plan, False)
        analyze(p, plan, args)
        from brief import packet
        print(packet(p))
        progress(plan)
    else:
        print("Review plan.json and must_include.tsv before searching:", p)


def query_args(q, mode):
    src, term = q["source"], q.get("query", "")
    n = int(q.get("max", MODES[mode]))
    if n < 1:
        raise ValueError("max must be positive")
    if q.get("metadata_only") and src != "pubmed":
        raise ValueError("metadata_only is available only for PubMed")
    if q.get("sort") and src not in ("pubmed", "arxiv", "europepmc"):
        raise ValueError(f"sort unsupported for {src}")
    if src in ("refs", "cites", "repo-cites", "page-ids"):
        seeds = q["seeds"]
        if not isinstance(seeds, list) or not seeds or any(not isinstance(s, str) or s.startswith(("-", "@")) for s in seeds):
            raise ValueError("use an explicit list of seed IDs, repositories or URLs")
        args = ["snowball", src, *seeds]
        if "max" in q:
            args += ["--max", str(n)]
        if "min_seeds" in q:
            args += ["--min-seeds", str(q["min_seeds"])]
        return args
    if src not in SOURCES or not term or term.startswith("-"):
        raise ValueError(f"invalid source/query: {src}")
    if not q.get("field"):
        validate_boolean(src, term)
    args = ["search_" + src] + {"arxiv": ["--query"], "crossref": ["title"],
                                "pubmed": []}.get(src, ["search"])
    if q.get("field"):
        if q["field"] != "title" or src not in ("crossref", "pubmed", "europepmc"):
            raise ValueError(f"field=title requires Crossref, PubMed or Europe PMC: {src}")
        if src == "crossref":
            args += ["--field","title"]
        else:
            words = term.replace('"', '').split()
            def token(w):
                return f'"{w}"[ti]' if src=="pubmed" else f'TITLE:"{w}"'
            def word(w):
                if (q.get("number_variants") and w.isascii() and w.isdigit()
                        and 4<=len(w)<=9 and not w.startswith("0")):
                    return f'({token(w)} OR {token(format(int(w), ","))})'
                return token(w)
            term = " AND ".join(word(w) for w in words)
    if q.get("work_type"):
        if src != "crossref":
            raise ValueError("work_type requires Crossref")
        args += ["--work-type",q["work_type"]]
    args += [term, "--rows" if src == "crossref" else "--max", str(n)]
    if src == "s2":
        if q.get("year"):
            args += ["--year", q["year"]]
        if q.get("from") or q.get("to"):
            raise ValueError("use year for S2")
    else:
        for k in ("from", "to"):
            if q.get(k):
                if k == "to" and src == "crossref":
                    raise ValueError("Crossref title search has no --to, use a different source")
                args += ["--"+k, q[k].replace("-", "/") if src == "pubmed" else q[k]]
    if src == "openalex" and mode in ("express","quick"):
        args += ["--timeout", "20" if mode == "express" else "45"]
    if src == "europepmc" and q.get("preprints"):
        args += ["--preprints"]
    if q.get("metadata_only"):
        args.append("--no-abstracts")
    if q.get("sort"):
        args += ["--sort", q["sort"]]
    return args


def invoke(p, name, *args, env=None, check=True):
    return subprocess.run([sys.executable, str(SCRIPTS/(name+".py")), *map(str, args)], cwd=p,
                          env=env, check=check).returncode


def search(p, plan, refresh=False):
    """Only overlap independent providers. Run graph harvesting separately."""
    groups = defaultdict(list)
    for q in plan["queries"]:
        if q["source"] != "local":
            query_args(q, plan["mode"])  # fail before network requests or cache reuse
        if q not in groups[q["source"]]:
            groups[q["source"]].append(q)
    if not groups:
        raise ValueError("empty plan")
    log_path = p/"search_log.tsv"
    if not log_path.exists():
        log_path.write_text("time\tsource\tquery\thits\tretrieved\tout\textra\n",encoding="utf-8")
    # OpenAlex can fall back to Crossref. Do not overlap these two endpoints.
    providers = ["pubmed", "europepmc", "arxiv", "s2", "crossref"]
    if "crossref" not in groups:
        providers.append("openalex")
    first = [groups.pop(k) for k in providers if k in groups]
    def batch(queries):
        return search_batch(p, dict(plan, queries=queries), refresh)
    with ThreadPoolExecutor(max_workers=3) as pool:
        codes = list(pool.map(batch, first))
    codes.extend(batch(queries) for queries in groups.values())
    return max(codes)


def search_batch(p, plan, refresh=False):
    # A rate limit on one provider must not discard other providers' work.
    with tempfile.TemporaryDirectory(dir=p) as tmp:
        return _batch(p, plan, refresh, Path(tmp)/"rate-limited")


def _batch(p, plan, refresh, limit_signal):
    problems = 0
    for q in plan["queries"]:
        file, state = paths(p, q, plan["mode"])
        file.parent.mkdir(parents=True, exist_ok=True)
        old = read(state, {})
        # Old graph caches may have silently dropped single-seed and ID-only records.
        cache_format = 3 if q["source"] in ("cites", "refs", "repo-cites", "page-ids") else 2
        if not refresh and old.get("format") == cache_format and old.get("status") in ("success", "empty") and file.exists() and (
                q["source"] != "local" or digest((p/q["file"]).read_bytes()) == old.get("input_hash")
                ) and digest(file.read_bytes()) == old.get("hash"):
            print("resume", file.name)
            continue
        if limit_signal.exists():
            if not refresh or old.get("status") not in ("success","empty"):
                save(state, dict(query=q, format=cache_format, status="deferred", error="HTTP 429 earlier in batch",
                                 generation=old.get("generation", 0)))
            print(file.name, "deferred after HTTP 429 on", q["source"])
            problems += 1
            continue
        generation = old.get("generation", 0) + int(refresh)
        pages = p/".survey"/"pages"/file.stem/str(generation)
        env = dict(os.environ, SURVEY_LOG_OUTPUT=str(file), SURVEY_PAGE_CACHE=str(pages), SURVEY_QUERY_LOG=str(p/"search_log.tsv"),
                   SURVEY_LOOKUP_LOG=str(p/"verify_lookups.tsv"))
        if q["source"] in SOURCES:
            env["SURVEY_LIMIT_SIGNAL"] = str(limit_signal)
            if plan["mode"] in ("express","quick"):
                env.setdefault("SURVEY_HTTP_DEADLINE", "20" if plan["mode"]=="express" else "45")
        info = dict(query=q, mode=plan["mode"], format=cache_format, status="running", generation=generation,
                    started=dt.datetime.now().astimezone().isoformat())
        save(state, info)
        tmp = file.with_suffix(".part")
        if tmp.exists():
            tmp.unlink()
        start = time.monotonic()
        try:
            src = q["source"]
            if src == "local":
                source = p/q["file"]
                info["input_hash"] = digest(source.read_bytes())
                rows = list(import_records(source))
                code = 0
            else:
                args = query_args(q, plan["mode"])
                counts = limit_signal.parent/(file.stem+".counts")
                counts.write_text("", encoding="utf-8")
                env["SURVEY_QUERY_COUNTS"] = str(counts)
                code = invoke(p, *args, "--out", tmp, env=env, check=False)
                info["counts"] = read_records(counts)
                rows = read_records(tmp) if tmp.exists() else []
                if code == 0 and not tmp.is_file():
                    code = 1
                if src == "arxiv":
                    time.sleep(3.1)
            degraded = code != 0 or any(r.get("fallback_for") for r in rows)
            status = ("partial" if rows else "failed") if degraded else ("success" if rows else "empty")
            for r in rows:
                r.setdefault("found_via", [q.get("strategy") or "kw:" + src])
                if r["found_via"] == ["kw"]:
                    r["found_via"] = ["kw:" + src]
                r["query_ids"] = [file.stem]
            if status != "failed":
                write_jsonl(tmp, rows)
                tmp.replace(file)
                info["hash"] = digest(file.read_bytes())
            info.update(status=status, count=len(rows), elapsed=round(time.monotonic()-start, 3))
        except (OSError, KeyError, ValueError) as e:
            info.update(status="failed", error=str(e))
        if limit_signal.exists():
            info["error"] = "Provider rate limit (HTTP 429)"
            if info["status"] in ("success", "empty"):
                info["status"] = "partial" if info.get("count") else "failed"
        info["requests_cached"] = len(list(pages.glob("*.page")))
        save(state, info)
        print(file.name, info["status"], info.get("count", ""), info.get("error", ""))
        if info["status"] in ("success", "empty") and provider_gaps(q, plan["mode"], info):
            print(file.name, "incomplete coverage. Review retrieval-limits.json after merge and reconcile.")
        problems += info["status"] in ("failed", "partial")
    if problems:
        print("Incomplete queries. Retry search, or explicitly merge --allow-partial for exploration.")
    return 2 if problems else 0


def reviewed_seeds(p, screened):
    verified = p/"must_verified.tsv"
    approved = [r for r in read_must(verified) if r.get("status") in ("ok","resolved_by_title")] if verified.exists() else []
    excluded = []
    if (p/screened).is_file():
        with (p/screened).open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if row.get("include") in ("1","0"):
                    (approved if row["include"]=="1" else excluded).append(row)
    return approved, excluded


def pools(p, plan, partial=False):
    files = []
    for q in plan["queries"]:
        path, state = paths(p, q, plan["mode"])
        info = read(state, {})
        if info.get("status") not in ("success", "empty"):
            if not partial:
                raise ValueError(f"incomplete search: {state.name}")
            if info.get("status") != "partial":
                continue
        if not path.is_file() or digest(path.read_bytes()) != info.get("hash"):
            raise ValueError(f"missing or changed pool: {path}")
        files.append(str(path))
    if not files:
        raise ValueError("no search pools")
    return files


def combine(p, plan, partial):
    files = pools(p, plan, partial)
    if (p/"cand_must.jsonl").is_file():
        files.append(str(p/"cand_must.jsonl"))
    sheet = p/"screening.csv"
    target = p/"screening.next.csv" if sheet.exists() else sheet
    invoke(p, "merge_dedup", *files, "--csv", target, "--out", "candidates.jsonl")
    if target != sheet:
        with sheet.open(encoding="utf-8-sig") as f:
            decisions = {r["key"]: r for r in csv.DictReader(f)}
        with target.open(encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            cols = reader.fieldnames
        with target.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for r in rows:
                old = decisions.get(r["key"], {})
                for k in ("include", "featured", "dirs", "notes", "reason"):
                    if k in old and k in r:
                        r[k] = old[k]
                w.writerow(r)
        print("Prior decisions carried over by ID. Review screening.next.csv before replacing screening.csv.")


def year_review(candidates):
    """Retain year discrepancies as review items, never infer a citation year from a search filter."""
    rows = []
    for r in candidates:
        fields = {"first_public": r.get("first_public_date") or r.get("date"),
                  "online": r.get("published_online") or r.get("date_online") or r.get("date_epub"),
                  "print": r.get("date_print"), "citation": r.get("publication_year")}
        dates = {k: str(v) for k,v in fields.items() if v and str(v)[:4].isdigit()}
        if len({d[:4] for d in dates.values()}) > 1:
            rows.append(dict(key=dedup_key(r), title=r.get("title"), dates=dates))
    return rows


def analyze(p, plan, args):
    works = read(p/"works.json")
    candidates = read_records(p/"candidates.jsonl") if (p/"candidates.jsonl").exists() else works
    if plan["mode"] in ("express", "quick") and (p/"candidates.jsonl").exists():
        from brief import packet
        (p/"out").mkdir(exist_ok=True)
        (p/"out"/"packet.txt").write_text(packet(p)+"\n", encoding="utf-8")
    if plan.get("continuation"):
        from continuation import compare
        compare(p, candidates)
    idx = Index(candidates)
    years = year_review(candidates)
    save(p/"out"/"year-review.json", years)
    if years:
        print(len(years), "cross-year records. Check first public and citation years in out/year-review.json.")
    query = args.query or ranking_query(plan)
    vectors = read(args.vectors) if args.vectors else None
    focus = plan.get("ranking_focus", "topic")
    ranked = rank(candidates, query, vectors, focus=focus)
    model = "embedding" if vectors else "tfidf-title" if focus == "title" else "tfidf"
    save(p/"out"/"ranking.json", [dict(key=dedup_key(r), title=r.get("title"), score=round(score, 5),
                                      model=model) for score, r in ranked])
    suggestions_list = suggestions(candidates, plan["queries"])
    save(p/"out"/"suggestions.json", suggestions_list)
    files = pools(p, plan, partial=True) if plan["queries"] and (p/".survey"/"queries").exists() else []
    # Keep seed and direction paired. A merged work can occur in both forward
    # and backward snowballs with a different seed for each.
    observations = (row for path in files for row in read_records(path))
    save(p/"out"/"citation-proposals.json", link_edges(works, observations) if works else [])
    if (p/"cand_must.jsonl").is_file():
        files.append(p/"cand_must.jsonl")
    flow = screening_flow(p, args.screened, files)
    if flow:
        states = [read(paths(p, q, plan["mode"])[1], {}) for q in plan["queries"]]
        flow["incomplete"] = any(s.get("status") not in ("success", "empty") for s in states)
        save(p/"out"/"flow.json", flow)
    elif (p/"out"/"flow.json").is_file():
        (p/"out"/"flow.json").unlink()
    review = []
    analysis = read(p/"analysis.json", {})
    key_evidence = {e.get("work") for group in ("claims","debates","gaps") for c in analysis.get(group,[])
                    for e in c.get("evidence",[]) if e.get("stance","support") != "context"}
    for w in works:
        j, how = idx.find(w)
        candidate = candidates[j] if j is not None else {}
        review.append(dict(work=work_id(w), title=w.get("title"), priority="full_text" if (
            w.get("featured") or plan["mode"] == "deep" or work_id(w) in key_evidence) else "abstract", matched_by=how,
            abstract=candidate.get("abstract", ""), url=w.get("url"), alerts=candidate.get("review_alerts", [])))
    texts = read(p/"fulltext.json", {})
    for entry in review:
        filename = texts.get(entry["work"])
        if filename:
            source = (p/filename).resolve()
            if p not in source.parents or source.suffix.lower() not in (".txt",".md"):
                raise ValueError("fulltext files must be .txt/.md inside the project")
            entry["passages"] = passages(source.read_text(encoding="utf-8"),query)
            entry["local_source"] = filename
    save(p/"out"/"reading-list.json", review)
    write_report(p, reconcile(p, works, read(p/"repos.json", []), args.screened))
    print("Wrote ranking, suggested follow-up searches and reading list. Review evidence before drafting claims.")


def changes(before, after):
    idx = Index(before)
    new, changed, seen = [], [], set()
    for r in after:
        i, how = idx.find(r)
        if i is None:
            new.append(dedup_key(r))
            continue
        seen.add(i)
        old = before[i]
        delta = {k: [old.get(k), r[k]] for k in ("doi", "published", "title", "venue", "date", "review_alerts",
                  "citations", "publication_year", "verification") if r.get(k) is not None and old.get(k) != r[k]}
        if delta:
            changed.append(dict(work=work_id(old), matched_by=how, fields=delta))
    return dict(added=new, changed=changed, not_rediscovered=[work_id(w) for i, w in enumerate(before) if i not in seen])


def update(p, plan, args):
    before = read(p/"works.json")
    if not before:
        raise ValueError("update requires a reviewed works.json")
    if not args.offline and search(p, plan, refresh=True):
        raise ValueError("incomplete update, prior report untouched. Retry search and use update --offline")
    after = merge(pools(p, plan))
    report = changes(before, after)
    report["review_claims"] = [c["text"] for k in ("claims", "debates", "gaps")
        for c in read(p/"analysis.json", {}).get(k, []) if any(e["work"] in
        {x["work"] for x in report["changed"]} | set(report["not_rediscovered"]) for e in c["evidence"])]
    out = p/"out"/"updates"/dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    save(out/"changes.json", report)
    write_jsonl(out/"candidates.jsonl", after)
    for name in ("works.json", "meta.json", "analysis.json", "repos.json", "portals.json", "review.json", "plan.json"):
        if (p/name).exists():
            shutil.copy2(p/name, out/name)
    if args.resources and not args.offline:
        if read(out/"repos.json", []):
            invoke(out, "github_repos", "repos.json")
        if read(out/"portals.json", []):
            invoke(out, "check_urls", ".", "--only", "portals", "--write", "--no-fail")
        for name, key in (("repos", "repo"), ("portals", "url")):
            old = {r[key]: r for r in read(p/(name+".json"), [])}
            report[name] = [r for r in read(out/(name+".json"), []) if old.get(r[key]) != r]
        save(out/"changes.json", report)
    import html
    (out/"narrative").mkdir()
    links = {dedup_key(w):w.get("title","") for w in after}
    lines = ["<p>候选更新，需人工核实。原有统计和结论保留上一次审定的版本。</p>"]
    for title, items in (("新增候选", [links[k] for k in report["added"]]),
                         ("信息变化", [x["work"]+" · "+", ".join(x["fields"]) for x in report["changed"]]),
                         ("本轮未检出", report["not_rediscovered"]), ("待复核结论", report["review_claims"])):
        lines.append(f"<h3>{title} ({len(items)})</h3><ul>" + "".join(
            "<li>"+html.escape(str(x))+"</li>" for x in items) + "</ul>")
    (out/"narrative"/"summary.html").write_text("".join(lines), encoding="utf-8")
    invoke(out, "build", ".", "--no-map", "-o", "review.html")
    print("Review update proposals in", out, "Published inputs are unchanged.")


def comparisons(p, args):
    """Research leads only. This pool cannot alter the original screening denominator."""
    source = args.probe
    root = p/"out"/"comparisons"/source
    root.mkdir(parents=True,exist_ok=True)
    works = read(p/"works.json")
    queries = list(comparison_queries(works, read(p/"meta.json"), source, args.limit))
    plan = dict(mode="standard", queries=queries)
    save(root/"plan.json", plan)
    code = search(root, plan, args.refresh) if queries and not args.offline else 0
    known = {x for w in works for x in [w.get("name"), *(w.get("aliases") or [])] if x}
    evidence = []
    for q in queries:
        path, state = paths(root,q,plan["mode"])
        info = read(state,{})
        status = info.get("status", "not_run")
        records = []
        if status in ("success","empty","partial"):
            if not path.is_file() or digest(path.read_bytes()) != info.get("hash"):
                raise ValueError("Changed or missing comparison pool: "+str(path))
            records = read_records(path)
        evidence.append(dict(query=q, status=status, retrieved=len(records),
                             limits=provider_gaps(q, plan["mode"], info),
                             leads=related_names(q,records,known), pool=path.name))
    save(root/"leads.json", evidence)
    print(f"{len(queries)} comparisons, {sum(len(r['leads']) for r in evidence)} records with list matches. "
          f"Inspect {root/'leads.json'} and read the underlying comparisons. No automatic inclusions.")
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "search", "merge", "draft", "verify", "analyze", "check",
                                         "build", "verify-report", "update", "benchmark", "audit", "run", "reconcile", "comparisons",
                                         "request", "receive", "revise", "modes", "budget", "packet",
                                         "compose", "deliver", "expand"])
    parser.add_argument("project", type=Path, nargs="?")
    parser.add_argument("--lookup", action="append", help="init: execute explicit SOURCE=QUERY, repeat for other searches")
    parser.add_argument("--defer-failed", action="store_true",
                        help="init --lookup, short tiers: log unavailable sources if other sources returned records")
    parser.add_argument("--purpose", choices=PURPOSES)
    parser.add_argument("--lang", choices=("zh","en"), default="zh")
    parser.add_argument("--minutes", type=int, help="advisory wall-clock budget for init/expand")
    parser.add_argument("--json", action="store_true", help="modes: machine-readable choices")
    parser.add_argument("--ids", type=int, nargs="+", help="packet: show full indexed abstracts by number")
    parser.add_argument("--to", type=Path, help="expand: a new project directory")
    parser.add_argument("--focus", help="expand: question or direction to pursue")
    parser.add_argument("--probe", choices=SOURCES, default="openalex", help="comparisons: literature provider")
    parser.add_argument("--limit", type=int, choices=range(1,21), default=5, help="comparisons: number of pairs")
    parser.add_argument("--topic")
    parser.add_argument("--domain", choices=["life", "cs", "general"], default="general")
    parser.add_argument("--mode", choices=MODES, help="init/expand: express, quick, standard or deep")
    parser.add_argument("--query")
    parser.add_argument("--gold", type=Path)
    parser.add_argument("--dataset", choices=("works.json", "candidates.jsonl"), default="works.json")
    parser.add_argument("--vectors", type=Path)
    parser.add_argument("--rounds", type=int, choices=range(4), default=0,
                        help="extra discovery rounds for search/run (0-3, max five queries each)")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--resources", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--no-map", action="store_true")
    parser.add_argument("--world", type=Path)
    parser.add_argument("--screened", default="screening.csv")
    parser.add_argument("--discover", action="store_true", help="request: look up public DOI access hints in Europe PMC")
    parser.add_argument("--zotero", action="store_true", help="request: match local PDF attachments via Zotero Desktop")
    parser.add_argument("--files", nargs="+", type=Path, help="files or local folders of PDFs for receive")
    parser.add_argument("--work", help="manual work ID for a single verified PDF")
    parser.add_argument("--review", type=Path, help="completed private review form for revise")
    args = parser.parse_args()
    if (args.lookup or args.defer_failed) and args.action != "init":
        parser.error("--lookup is for init. Edit plan.json and use run to continue.")
    if args.action == "modes":
        print(json.dumps(choices(args.lang), ensure_ascii=False) if args.json else menu(args.lang))
        return
    if args.project is None:
        parser.error("supply the project directory")
    p, cmd = args.project.resolve(), args.action
    if cmd == "expand":
        from continuation import expand
        return expand(p, args)
    if cmd == "budget":
        from pacing import budget
        print(json.dumps(budget(read(p/"plan.json")), ensure_ascii=False))
        return
    if cmd == "packet":
        from brief import packet
        print(packet(p, args.ids))
        progress(read(p/"plan.json"))
        return
    if cmd == "compose":
        from brief import compose
        plan = read(p/"plan.json")
        compose(p, plan)
        result = reconcile(p, read(p/"works.json"), read(p/"repos.json", []))
        write_report(p, result)
        for problem in result["issues"]:
            print("[resolve]", problem)
        for change in result["changes"]:
            if "decision" not in change:
                print("[check original and notice]", json.dumps(change, ensure_ascii=False))
        progress(plan)
        print("Review outstanding issues before deliver. See references/review.md for notice and resource checks.")
        return
    if cmd == "deliver":
        opts = ["--screened", args.screened, "--strict"]
        if args.no_map:
            opts.append("--no-map")
        if args.offline:
            opts.append("--offline")
        if args.world:
            opts += ["--world", str(args.world.resolve())]
        for action in ("audit", "build", "verify-report"):
            subprocess.run([sys.executable, str(Path(__file__).resolve()), action, str(p), *opts], check=True)
        progress(read(p/"plan.json"))
        return
    if cmd in ("request", "receive", "revise"):
        from fulltext import run as review_fulltext
        return review_fulltext(p, args, invoke)
    if cmd == "init":
        return init(p, args)
    if cmd == "comparisons":
        return comparisons(p, args)
    if cmd == "reconcile":
        result = reconcile(p, read(p/"works.json"), read(p/"repos.json", []), args.screened)
        write_report(p, result)
        return int(bool(result["issues"]) and args.strict)
    if cmd == "benchmark":
        return invoke(p, "benchmark", ".", args.gold.resolve() if args.gold else "gold.json", args.dataset)
    if cmd in ("check", "build", "verify-report"):
        opts = ["--screened", str(args.screened)]
        if args.strict or cmd == "verify-report":
            opts.append("--strict")
        if cmd == "verify-report":
            opts.append("--verify-report")
        if args.offline:
            opts.append("--no-download")
        if args.no_map:
            opts.append("--no-map")
        if args.world:
            opts += ["--world", str(args.world.resolve())]
        invoke(p, "build", ".", *opts, *(["--check"] if cmd == "check" else ["-o", "out/survey.html"]))
        if cmd == "build":
            invoke(p, "export_bibtex", ".", "--out", "out/references")
        return
    if cmd == "draft":
        return invoke(p, "merge_dedup", "candidates.jsonl", "--screened", args.screened,
                      "--works-draft", "works_draft.json")
    if cmd == "verify":
        if args.offline:
            raise ValueError("verify uses live metadata providers")
        if not read_must(str(p/"must_include.tsv")):
            raise ValueError("fill must_include.tsv first")
        return invoke(p, "recall_check", "verify", "must_include.tsv", "--jsonl", "cand_must.jsonl",
                      "--lookup-log", "verify_lookups.tsv")
    plan = read(p/"plan.json", {} if cmd == "analyze" else None)
    plan.setdefault("topic", read(p/"meta.json").get("title") or p.name)
    plan.setdefault("mode", "standard")
    plan.setdefault("queries", [])
    authored_queries = list(plan["queries"])
    plan["queries"] = planned_queries(plan)
    if cmd == "audit":
        pools(p, plan)
        audit(p, plan, lambda q: paths(p, q, plan["mode"]), args.screened)
        if args.strict:
            flow = screening_flow(p, args.screened, pools(p, plan))
            if not flow or flow["pending"] or flow["unexplained"]:
                raise ValueError("Complete screening and exclusions for the current pool before strict audit")
        result = reconcile(p, read(p/"works.json"), read(p/"repos.json", []), args.screened)
        write_report(p, result)
        if args.strict:
            for problem in result["issues"]:
                print("[resolve]", problem)
        return int(bool(result["issues"]) and args.strict)
    if cmd in ("search", "run"):
        if args.offline and any(q["source"] != "local" for q in plan["queries"]):
            raise ValueError("offline search requires a local plan")
        code = search(p, plan, args.refresh)
        for number in range(args.rounds):
            if plan["mode"] in ("express", "quick") and progress(plan)["phase"] in ("synthesize", "finish", "over"):
                print("No additional automatic expansion. Review saved leads before upgrading.")
                break
            if code:
                break
            records = merge(pools(p, plan))
            extra = followup(plan, records, 5, *reviewed_seeds(p, args.screened))
            if not extra:
                print("No eligible new seeds. Review out/suggestions.json and add targeted queries.")
                break
            for q in extra:
                q["round"] = "expansion-" + str(len(plan["queries"]))
            # Failed exploratory rounds must not make the original plan impossible to resume.
            code = search(p, dict(plan, queries=extra))
            if code:
                stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                save(p/"out"/"failed-expansions"/(stamp+".json"), [
                    read(paths(p, q, plan["mode"])[1], dict(query=q, status="unknown")) for q in extra])
                print("Incomplete expansion saved in out/failed-expansions. Base plan unchanged. "
                      "Inspect and retry, or rerun without --rounds and disclose the gap.")
                break
            plan["queries"].extend(extra)
            authored_queries.extend(extra)
            save(p/"plan.json", dict(plan, queries=authored_queries))
            previous = {dedup_key(r) for r in records}
            if not any(dedup_key(r) not in previous for r in merge(pools(p,plan))):
                print("No new identities in this round. Stopping exploration, saturation not inferred.")
                break
        if cmd == "search" or code:
            return code
    if cmd in ("merge", "run"):
        combine(p, plan, args.allow_partial)
    if cmd in ("analyze", "run"):
        if cmd == "run" and (p/"screening.next.csv").exists():
            args.screened = "screening.next.csv"
        analyze(p, plan, args)
        if plan["mode"] in ("express", "quick"):
            print("Review every title in out/packet.txt. Use packet DATA --ids ... for abstracts.")
        progress(plan)
    if cmd == "update":
        return update(p, plan, args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
