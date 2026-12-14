"""Offline, opt-in requests for source documents. Never infer a paywall from missing data."""
import copy
import csv
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import quote

import access
from common import DOI_RE, norm_arxiv, norm_doi, norm_title
from publications import work_id, web_url

GROUPS = ("claims", "debates", "gaps")
DOCUMENTS = ("meta.json", "teams.json", "timeline.json", "repos.json", "portals.json", "works.json", "review.json", "plan.json")


def load(path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def targets(analysis):
    for group in GROUPS:
        for i, item in enumerate(analysis.get(group, [])):
            for j, ev in enumerate(item["evidence"]):
                if ev["level"] in ("abstract", "metadata"):
                    yield f"{group}/{i}/{j}", item, ev


def requested(works, analysis, config=None, hints=None, deferred=()):
    """An explicit shortlist overrides automatic ranking. Empty means no requests."""
    by_id = {work_id(w): w for w in works if w.get("verification") != "retracted"}
    related, primary, debated, leads = {}, set(), set(), {}
    for key, item, ev in targets(analysis):
        if ev["work"] in by_id:
            related.setdefault(ev["work"], []).append(item["text"])
            leads.setdefault(ev["work"], ev.get("finding") or item["text"])
            if ev.get("stance") != "context":
                primary.add(ev["work"])
                if key.startswith("debates/"):
                    debated.add(ev["work"])
    if config is None:
        order = sorted((k for k in related if k in primary or by_id[k].get("featured")),
                       key=lambda k: (k not in debated, not by_id[k].get("featured"), -len(related[k])))
        config = [dict(work=k) for k in order]
    if not isinstance(config, list):
        raise ValueError("fulltext_requests.json must be an array")
    rows, seen = [], set()
    for item in config:
        if not isinstance(item, dict) or not isinstance(item.get("work"), str):
            raise ValueError("Each request needs a work ID")
        k = item["work"]
        if k in seen or k not in by_id:
            raise ValueError(f"Duplicate, unknown or retracted work: {k}")
        seen.add(k)
        if k not in related:
            continue
        w = by_id[k]
        doi = norm_doi(w.get("doi"))
        resolver = "https://doi.org/" + quote(doi, safe="/:;()") if doi else ""
        url = w.get("url") if web_url(w.get("url")) else resolver
        ax = norm_arxiv(w.get("arxiv"))
        pre = item.get("preprint") or w.get("preprint_url") or ("https://arxiv.org/abs/" + ax if ax else "")
        if not url:
            raise ValueError(f"No source link for {k}")
        force = item.get("force_request", False)
        if not isinstance(force, bool):
            raise ValueError("force_request must be boolean")
        hint = (hints or {}).get(doi, "")
        if isinstance(hint, dict):
            pre = pre or hint.get("preprint", "")
            hint = ""
        pre = pre or next((u for u in w.get("oa_urls", []) if access.other_edition(w, u)), "")
        public = item.get("open_url") or access.known_source(w) or hint
        if access.other_edition(w, public):
            pre, public = pre or public, ""
        if public and (not isinstance(public, str) or not web_url(public)):
            raise ValueError(f"Invalid public URL for {k}")
        question = item.get("question") or f"请核对原文中的条件与依据是否支持「{leads[k][:100]}」"
        if not isinstance(question, str):
            raise ValueError("Expected a text question")
        rows.append(dict(work=k, title=w.get("title") or w["name"], doi=doi,
                         resolver=resolver, url=url, open_url=public, preprint=pre if web_url(pre) and pre != url else "",
                         question=question, force_request=force,
                         lookup_pending=doi in deferred and not public and not force,
                         affects=list(dict.fromkeys(related[k]))))
    return rows


def report_requests(root, works, analysis):
    return report_queue(root, works, analysis)[0]


def report_queue(root, works, analysis):
    """A published HTML only contains explicitly enabled public metadata."""
    path = Path(root)/"fulltext_requests.json"
    root = Path(root)
    config = load(path, [])
    if not isinstance(config, list):
        raise ValueError("fulltext_requests.json must be an array")
    rows = requested(works, analysis, config, load(root/".survey/fulltext/sources.json", {}),
                     load(root/".survey/fulltext/deferred.json", []))
    state = load(root/".survey/fulltext/state.json", {})
    if state.get("baseline") != fingerprint([works, analysis]):
        if state.get("received"):
            raise ValueError("source works or evidence changed since PDF receipt. Reconcile with the last revision")
        state = {"received": {}}
    pending = sum(r["work"] in state["received"] for r in rows)
    return remaining(rows, state, local_texts(root)), pending


def request_issues(root, works, analysis):
    """Never promote an automated suggestion to a public request without review."""
    path = root/"fulltext_requests.json"
    out = root/"out"/"fulltext"
    if not path.exists():
        csv_path = out/"requests.csv"
        if (any(load(out/name, []) for name in ("requests.json", "sources.json", "deferred.json"))
                or (csv_path.is_file() and len(csv_path.read_text(encoding="utf-8-sig").splitlines()) > 1)):
            yield "Review the draft queue. Set fulltext_requests.json to a reviewed list or [] before delivery"
        return
    config = load(path, [])
    rows = report_requests(root, works, analysis)
    questions = {r["work"]: r.get("question") for r in config}
    used = {}
    for row in rows:
        if row["lookup_pending"] or (row["open_url"] and not row["force_request"]):
            continue
        k = row["work"]
        question = " ".join((questions[k] or "").casefold().split())
        if not question or question == "核对原文的研究条件和结论边界":
            yield f"{k}: fulltext_requests.json needs a specific question"
        elif question in used:
            yield f"{k}: fulltext question duplicates {used[question]}. Specify which evidence to check"
        used[question] = k


def csv_cell(v):
    return "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v


def request_csv(rows):
    f = io.StringIO(newline="")
    writer = csv.writer(f)
    writer.writerow(["优先顺序", "文献 ID", "标题", "DOI", "DOI 链接", "原文", "公开全文", "预印本", "待核实问题", "涉及的结论"])
    for i, r in enumerate(rows, 1):
        writer.writerow([i]+[csv_cell(r[k]) for k in ("work","title","doi","resolver","url","open_url","preprint","question")]
                        + [csv_cell(" / ".join(r["affects"]))])
    return f.getvalue()


def uploads(rows):
    return [r for r in rows if not r["lookup_pending"] and (not r["open_url"] or r["force_request"])]


def list_requests(root, rows, pending, *, destination=None, quiet=False):
    out = destination if destination is not None else root/"out"/"fulltext"
    out.mkdir(parents=True, exist_ok=True)
    waiting = [r for r in rows if r.get("lookup_pending")]
    write(out/"deferred.json", waiting)
    rows = [r for r in rows if not r.get("lookup_pending")]
    sources = [r for r in rows if r["open_url"] and not r["force_request"]]
    rows = uploads(rows)
    write(out/"sources.json", sources)
    write(out/"requests.json", rows)
    (out/"requests.csv").write_bytes(request_csv(rows).encode("utf-8-sig"))
    lines = [f"待补全文 {len(rows)} 篇，已收到待核实 {pending} 篇。"]
    if waiting:
        lines.append(f"另有 {len(waiting)} 篇入口查询未完成，稍后重试，暂时无需上传。")
    if sources:
        lines.append(f"另有 {len(sources)} 篇可先检查公开入口，暂时无需上传。")
    if rows:
        lines += ["", "优先考虑以下论文。有权限获取的 PDF 可以直接发到当前对话，无需改名。"
                  "只传一篇也可以，或回复“稍后补充”保留初版。请勿提供账号或密码。", ""]
    for i, r in enumerate(rows[:3], 1):
        lines += [f"{i}. **{r['title']}**  ", f"   {r['question']}  "]
        links = [] if r["url"] == r["resolver"] else [f"[原文]({r['url']})"]
        if r["doi"]:
            links.insert(0, f"[DOI {r['doi']}]({r['resolver']})")
        if r["open_url"]:
            links.append(f"[公开入口]({r['open_url']})")
        if r["preprint"]:
            links.append(f"[预印本]({r['preprint']})")
        lines += ["   " + " · ".join(links), ""]
    (out/"message.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    if not quiet:
        print("\n".join(lines))


def extract(path):
    if path.suffix.lower() != ".pdf":
        raise ValueError("expected a PDF")
    if path.stat().st_size > 100*1024*1024:
        raise ValueError("PDF exceeds 100 MB")
    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise ValueError("invalid PDF header")
    if shutil.which("pdftotext"):
        proc = subprocess.run(["pdftotext", "-enc", "UTF-8", "-", "-"], input=data,
                              capture_output=True, timeout=90)
        if proc.returncode:
            raise ValueError("cannot read PDF (damaged or encrypted)")
        pages = proc.stdout.decode("utf-8", errors="replace").split("\f")
        if pages and not pages[-1].strip():
            pages.pop()
    else:
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ValueError("Install pypdf or Poppler pdftotext for PDF intake")
        try:
            pdf = PdfReader(io.BytesIO(data))
            if pdf.is_encrypted:
                raise ValueError("locked")
            pages = [page.extract_text() or "" for page in pdf.pages]
        except Exception as exc:
            raise ValueError("cannot read PDF (damaged or encrypted)") from exc
    if not pages or sum(len(p.strip()) for p in pages) < 120:
        raise ValueError("too little extractable text, inspect scan or use OCR")
    return hashlib.sha256(data).hexdigest(), pages


def first_page_ids(front):
    # PDF parsers may emit the DOI in a side column after the main article text.
    header = re.split(r"(?im)^\s*(?:references|bibliography|参考文献)\s*$", front)[0]
    dois = {norm_doi(m[0]) for m in DOI_RE.finditer(header)}
    arxiv = set(re.findall(r"(?i)arxiv(?:\s*:\s*|\.org/(?:abs|pdf)/)(\d{4}\.\d{4,5})", header))
    return header, dois, arxiv


def identify(front, works):
    """Conservative proposal: require a title and a corresponding identifier on page one."""
    header, dois, arxiv = first_page_ids(front)
    title_area = norm_title(header[:1800])
    matches = []
    for w in works:
        title = norm_title(w.get("title"))
        if len(title) < 12 or title not in title_area:
            continue
        # Never use a preprint to close a request for a journal edition.
        if w.get("doi"):
            if norm_doi(w["doi"]) in dois and len(dois) == 1 and not arxiv:
                matches.append(work_id(w))
        elif not w.get("peer") and norm_arxiv(w.get("arxiv")) in arxiv and len(arxiv) == 1:
            matches.append(work_id(w))
    if len(matches) != 1:
        raise ValueError("manual check required: ambiguous title, missing ID or different edition")
    return matches[0]


def remaining(rows, state, local):
    return [r for r in rows if r["work"] not in state["received"] and r["work"] not in local]


def receive(files, works, rows, state, private, manual):
    if not files or (manual and len(files) != 1):
        raise ValueError("pass --files PDF... (one PDF for a manual --work match)")
    allowed = {r["work"] for r in rows}
    failed = False
    for path in files:
        try:
            digest, pages = extract(path)
            if digest in {r["sha"] for r in state["received"].values()}:
                print(path.name, "duplicate, ignored")
                continue
            if manual:
                k = manual
                work = next((w for w in works if work_id(w) == k), {})
                title = norm_title(work.get("title"))
                if len(title) < 12 or title not in norm_title(" ".join(pages[:2])):
                    raise ValueError("manual title check failed")
                _, ids, preprints = first_page_ids(pages[0])
                if ((work.get("doi") and ids and norm_doi(work["doi"]) not in ids)
                        or (work.get("peer") and preprints)
                        or (preprints and norm_arxiv(work.get("arxiv")) not in preprints)):
                    raise ValueError("manual edition check failed: conflicting identifiers")
            else:
                k = identify(pages[0], works)
            if k not in allowed:
                raise ValueError("work is outside the outstanding requests")
            if k in state["received"]:
                raise ValueError("a different file already exists for this work, check version")
            entry = dict(sha=digest, text_hash=fingerprint(pages), pages=len(pages),
                         matched_by="manual" if manual else "title+id")
            write(private/(digest+".json"), pages)
            state["received"][k] = entry
            print(path.name, "=>", k, len(pages), "pages, awaiting review")
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            failed = True
            print(path.name, "skipped:", exc)
    write(private/"state.json", state)
    return 2 if failed else 0


def review_form(private, analysis, state, rows):
    by_id = {r["work"]: r for r in rows}
    template = []
    for ref, item, ev in targets(analysis):
        k = ev["work"]
        doc = state["received"].get(k)
        if doc and k in by_id:
            template.append(dict(target=ref, work=k, sha=doc["sha"], title=by_id[k]["title"],
                                 question=by_id[k]["question"], claim=item["text"],
                                 previous=ev["finding"], edition_checked=False,
                                 page=None, anchor="", finding="", decision="", summary="",
                                 stance=ev.get("stance", "support")))
    if template:
        name = private/("review-"+fingerprint(analysis)[:10]+"-"+fingerprint(template)[:10]+".json")
        if not name.exists():
            write(name, dict(baseline=fingerprint(analysis), edits=template))
        print("Private review form:", name)
        print("Read pages in the adjacent <sha>.json files, then verify against the PDFs.")
    return len({item["work"] for item in template})


def apply_review(analysis, form, state, private):
    if not isinstance(form, dict) or form.get("baseline") != fingerprint(analysis):
        raise ValueError("stale review: regenerate the review form for the latest revision")
    result = copy.deepcopy(analysis)
    weak = {ref: (item, ev) for ref, item, ev in targets(result)}
    changed, summaries = [], {}
    if not isinstance(form.get("edits"), list):
        raise ValueError("expected a list of evidence edits")
    for edit in form["edits"]:
        if not isinstance(edit, dict):
            raise ValueError("invalid evidence edit")
        if not edit.get("decision"):
            continue   # allow a subset of the batch to be reviewed now
        ref = edit["target"]
        if ref not in weak:
            raise ValueError("duplicate or unknown evidence target")
        item, ev = weak.pop(ref)
        doc = state["received"].get(ev["work"], {})
        if (edit["work"] != ev["work"] or not doc or edit["sha"] != doc["sha"] or
                not re.fullmatch("[0-9a-f]{64}", doc["sha"])):
            raise ValueError("source mismatch")
        if edit.get("edition_checked") is not True:
            raise ValueError("verify paper identity, edition and page against the original PDF")
        pages = load(private/(doc["sha"]+".json"), [])
        if fingerprint(pages) != doc["text_hash"]:
            raise ValueError("missing or altered page text")
        page = edit.get("page")
        if any(not isinstance(edit.get(key, ""), str) for key in ("anchor","finding","summary","text")):
            raise ValueError("review fields must be text")
        anchor = " ".join(edit.get("anchor","").split())
        if (type(page) is not int or not 1 <= page <= len(pages) or len(anchor) < 12 or
                anchor not in " ".join(pages[page-1].split())):
            raise ValueError("check 1-based PDF page and supporting text (minimum 12 characters)")
        decision = edit["decision"]
        if decision not in ("confirm","qualify","correct","insufficient"):
            raise ValueError("unknown review decision")
        finding = edit.get("finding","").strip()
        summary = edit.get("summary","").strip()
        if not finding or not summary:
            raise ValueError("supply a reviewed finding and updated summary")
        group = ref.rsplit("/", 1)[0]
        if group in summaries and summaries[group] != summary:
            raise ValueError("use a consistent summary for evidence affecting the same claim")
        summaries[group] = summary
        stance = edit.get("stance", "support")
        if stance not in ("context","support","challenge") or (decision == "insufficient" and stance == "support"):
            raise ValueError("check stance for reviewed evidence")
        changed.append(dict(work=ev["work"], target=ref, decision=decision, page=page,
                            previous=ev["finding"], finding=finding, summary=summary))
        ev["review"] = dict(decision=decision, previous=ev["finding"], date=dt.date.today().isoformat())
        ev.update(level="full_text", locator=f"PDF p. {page}", finding=finding, stance=stance)
        ev.pop("url", None)  # old abstract link would mislabel the new page locator
        item["summary"] = summary
        # A new assessment can change the comparison even when another paper supplied the chart.
        if "focus" in item:
            item["focus"] = {"order": item["focus"]["order"]}
            for source in item["evidence"]:
                source.pop("chart", None)
        if edit.get("text"):
            item["text"] = edit["text"].strip()
    if not changed:
        raise ValueError("supply at least one reviewed decision")
    return result, changed


def publish(root, result, changes, rows, args, invoke, state, form):
    """Build entirely in a new directory. Never overwrite the source or previous reports."""
    parent = root/"out"/"revisions"
    parent.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        tmp = Path(tmp)
        for name in DOCUMENTS:
            if (root/name).is_file():
                shutil.copy2(root/name, tmp/name)
        for section in ("summary","scope","challenges","caveats"):
            src = root/"narrative"/(section+".html")
            if src.is_file():
                (tmp/"narrative").mkdir(exist_ok=True)
                shutil.copy2(src, tmp/"narrative"/src.name)
        review = load(tmp/"review.json", {})
        if state.get("latest"):
            prior = load(parent/state["latest"]/"review.json", {})
            if prior.get("changes"):
                review["changes"] = prior["changes"]
        for wid, decisions in form.get("edition_reviews", {}).items():
            review.setdefault("changes", {}).setdefault(wid, {}).update(decisions)
        if review:
            write(tmp/"review.json", review)
        revised = load(tmp/"works.json", [])
        checked = {e["work"] for group in GROUPS for item in result.get(group, [])
                   for e in item.get("evidence", []) if e.get("review") and e["level"] == "full_text"}
        for work in revised:
            if work_id(work) in checked and work.get("reading_depth") != "full_text":
                work["reading_depth"] = "excerpt"
        write(tmp/"works.json", revised)
        write(tmp/"analysis.json", result)
        write(tmp/"fulltext_requests.json", [dict(work=r["work"], question=r["question"], open_url=r["open_url"],
                                                    force_request=r["force_request"], preprint=r["preprint"]) for r in rows])
        deferred = [r["doi"] for r in rows if r.get("lookup_pending")]
        if deferred:
            write(tmp/".survey/fulltext/deferred.json", deferred)
        write(tmp/"changes.json", changes)
        opts = ["--no-download"] if args.offline else []
        if args.no_map:
            opts.append("--no-map")
        if args.world:
            opts += ["--world", str(args.world.resolve())]
        # Recheck the original search pools without copying private input into a revision.
        opts += ["--search-root", str(root.resolve()), "--screened", args.screened]
        try:
            invoke(tmp, "build", ".", "--strict", *opts, "-o", "survey.html")
        except subprocess.CalledProcessError:
            report = load(tmp/"out/reconciliation.json", {})
            missing = [row for row in report.get("changes", []) if "decision" not in row]
            if missing:
                path = root/".survey"/"fulltext"/("notices-"+fingerprint(result)[:12]+".json")
                write(path, dict(changes=missing, analysis=result))
                print("Recheck notices against revised evidence, then add edition_reviews to the review form:", path)
            raise
        invoke(tmp, "build", ".", "--verify-report", *opts, "-o", "survey.html")
        invoke(tmp, "export_bibtex", ".", "--out", "references")
        tmp.rename(parent/stamp)
    print("New report:", parent/stamp/"survey.html")
    return stamp


def local_texts(root):
    local = {}
    for k, name in load(root/"fulltext.json", {}).items():
        path = (root/name).resolve()
        if root.resolve() in path.parents and path.suffix.lower() in (".txt", ".md") and path.is_file() and path.stat().st_size:
            local[k] = name
    return local


def expand_files(paths):
    files = []
    for path in paths or []:
        if path.is_dir():
            files.extend(p for p in sorted(path.iterdir()) if p.suffix.lower()==".pdf"
                         and not p.is_symlink() and p.is_file())
        else:
            files.append(path)
    return files


def run(root, args, invoke):
    if (args.discover or args.zotero) and args.action != "request":
        raise ValueError("--discover and --zotero apply only to request")
    if args.discover and args.offline:
        raise ValueError("--discover requires online access")
    private = root/".survey"/"fulltext"
    works = load(root/"works.json", [])
    original = load(root/"analysis.json", {})
    if not works or not original:
        raise ValueError("full-text review needs a first report with works and analysis")
    baseline = fingerprint([works, original])
    state = load(private/"state.json", dict(baseline=baseline, received={}))
    if state["baseline"] != baseline:
        raise ValueError("source works or evidence changed; reconcile with the last revision before continuing")
    analysis = original
    if "latest" in state:
        if not re.fullmatch(r"\d{8}-\d{6}-\d{6}", state["latest"]):
            raise ValueError("invalid revision identifier")
        analysis = load(root/"out"/"revisions"/state["latest"]/"analysis.json", {})
        if fingerprint(analysis) != state["analysis_hash"]:
            raise ValueError("missing or modified revision, keep earlier revisions intact")
    config = load(root/"fulltext_requests.json", None)
    hints = load(private/"sources.json", {})
    deferred = set(load(private/"deferred.json", []))
    rows = requested(works, analysis, config, hints, deferred)
    local = local_texts(root)
    code = 0
    if args.zotero:
        matches = access.zotero_pdfs(remaining(rows, state, local))
        for key, path in matches.items():
            # Require independent agreement with the PDF itself, even for a unique attachment.
            allowed = [r for r in rows if r["work"] == key]
            code = max(code, receive([path], works, allowed, state, private, None))
    if args.discover:
        private.mkdir(parents=True, exist_ok=True)
        found, failed, attempted = access.discover(remaining(rows, state, local), private/"lookups.tsv")
        hints.update(found)
        deferred = (deferred - attempted) | failed
        if failed:
            code = 2
        write(private/"deferred.json", sorted(deferred))
        write(private/"sources.json", hints)
        rows = requested(works, analysis, config, hints, deferred)
    if args.action == "receive":
        code = receive(expand_files(args.files), works, rows, state, private, args.work)
    if args.action == "revise":
        if not args.review:
            raise ValueError("pass --review path/to/completed-form.json")
        form = load(args.review, {})
        analysis, changes = apply_review(analysis, form, state, private)
        editions = form.get("edition_reviews", {})
        if not isinstance(editions, dict) or not all(isinstance(v, dict) for v in editions.values()):
            raise ValueError("edition_reviews must be keyed by work ID and notice key")
        rows = requested(works, analysis, config, hints, deferred)
        state["latest"] = publish(root, analysis, changes, remaining(rows, state, local), args, invoke, state, form)
        state["analysis_hash"] = fingerprint(analysis)
        write(private/"state.json", state)
    pending = review_form(private, analysis, state, rows)
    list_requests(root, remaining(rows, state, local), pending)
    return code
