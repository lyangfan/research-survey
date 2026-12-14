"""Batch preparation for a bounded first pass. All editorial decisions come from the reviewer."""
import csv
import hashlib
import html
import io
import json

from common import dedup_key, norm_doi, read_records, today, is_preprint_doi
from integrity import has_signal, text
from publications import web_url, valid_date
from reconcile import scan


def pool(root):
    file = root/"candidates.jsonl"
    rows = read_records(file)
    return hashlib.sha256(file.read_bytes()).hexdigest()[:16], dict(enumerate(rows, 1))


def packet(root, ids=None):
    """Provide complete titles for screening and unabridged selected abstracts for reading."""
    signature, rows = pool(root)
    lines = [f"pool={signature}  candidates={len(rows)}"]
    if not ids and rows:
        years = sorted(y for r in rows.values() if len(y := str(r.get("date") or "")[:4]) == 4 and y.isdigit())
        span = f"{years[0]}–{years[-1]}" if years else "unknown"
        abstracts = sum(bool(r.get("abstract")) for r in rows.values())
        lines.append(f"Indexed abstracts={abstracts}/{len(rows)}  years observed={span}. "
                     "Check foundational, recent and contrary evidence before drafting. Disclose missing leads.")
    for i in ids or rows:
        if i not in rows:
            raise ValueError(f"Unknown record {i}")
        r = rows[i]
        flags = " ".join(k for k, v in (
            ("abstract", r.get("abstract")), ("preprint", r.get("is_preprint")),
            ("check-version", has_signal(r))) if v)
        lines.append(f'{i} | {r.get("date","")} | {r.get("title","")} | {flags}')
        if ids:
            keys = ("doi", "pmid", "pmcid", "url", "venue", "corporate_author", "affiliation", "country_guess",
                    "sources", "published", "possible_published", "review_alerts", "preprint_doi", "arxiv",
                    "is_preprint", "published_pmid", "is_preprint_of", "has_preprint", "publication_year")
            info = {k: r[k] for k in keys if r.get(k)}
            authors = r.get("authors") or []
            if len(authors) > 12 and isinstance(authors, list):
                info.update(author_count=len(authors), first=authors[0], last=authors[-1])
            elif authors:
                info["authors"] = authors
            lines.append(json.dumps(info, ensure_ascii=False))
            lines.append(r.get("abstract") or "[no abstract]")
            links = scan(r.get("abstract") or "")[0]
            if links:
                lines.append("Check links (register releases or explain exclusions) "+json.dumps(links))
    return "\n".join(lines)


def required(obj, field):
    val = obj.get(field)
    if not text(val):
        raise ValueError(f"brief.json needs nonempty {field}")
    return val.strip()


def as_work(r, item, wid, day, en):
    """Copy indexed fields only. No metadata lookup alone confers peer review."""
    label = lambda zh, eng: eng if en else zh
    doi = norm_doi(r.get("doi"))
    url = r.get("url") or ("https://doi.org/"+doi if doi else "")
    if not web_url(url) or not r.get("authors") and not r.get("corporate_author") or not valid_date(r.get("date")):
        raise ValueError(f"{wid}: incomplete source, authors or date. Resolve metadata before inclusion.")
    anchor = " ".join(required(item, "anchor").split())
    abstract = " ".join((r.get("abstract") or "").split())
    if len(anchor) < 10 or anchor not in abstract:
        raise ValueError(f"{wid}: use an exact excerpt of at least 10 characters from the indexed abstract")
    w = {k: r[k] for k in ("title", "date", "venue", "authors", "corporate_author", "pmid", "pmcid",
         "arxiv", "preprint_doi", "preprint_date", "preprint_url", "preprint_pmid", "date_print",
         "found_via", "oa_urls", "review_alerts", "volume", "issue", "pages") if r.get(k)}
    w.update(id=wid, name=item.get("name") or r["title"], doi=doi, url=url,
             dirs=[item.get("direction", "MAIN")], checked=day, reading_depth="abstract",
             contrib=required(item,"finding"), peer=False, featured=bool(item.get("featured")),
             verification="reported", status=label("题录记录，评审状态未核实", "Indexed, review status unverified"))
    w.setdefault("found_via", ["db:"+src for src in r.get("sources", [])])
    if r.get("is_preprint") or is_preprint_doi(doi):
        w.update(verification="preprint", venue_type="preprint", version_check=item.get("version_check"),
                 status=label("预印本", "Preprint"))
    edition = item.get("edition", {})
    if edition:
        if edition.get("verification") not in ("published_verified", "accepted_verified", "retracted", "corrected"):
            raise ValueError(f"{wid}: check edition verification")
        for k in ("verification","verification_url","publication_year","published_online","peer","venue_type","status"):
            if k in edition:
                w[k] = edition[k]
        required(edition, "status")
    site = item.get("site", {})
    w.update(inst=site.get("inst",""), country=site.get("country",""))
    if site:
        w["location"] = dict(basis=required(site,"basis"), checked=day, url=site.get("url") or url)
    else:
        w["location"] = dict(basis=label("仅查阅题录与摘要，未确认机构归属", "Institution unresolved in this index and abstract review"),
                             checked=day, url=url)
    resources = item.get("resources") or dict(
        status="unknown", url=url, checked=day,
        note=label("只核对题录和摘要，尚未核实完整资源声明", "Index and abstract only. Resource statement not verified."))
    return w, resources


def prepare(root, plan, meta, brief):
    if not isinstance(brief, dict):
        raise ValueError("brief.json must contain a single object")
    signature, records = pool(root)
    if brief.get("pool") != signature:
        raise ValueError("Stale brief. Re-read the current packet before assigning decisions")
    if brief.get("reviewed") is not True:
        raise ValueError("Review every decision, selected abstract, byline and resource lead before setting reviewed=true")
    en = meta.get("lang", "zh").startswith("en")
    day = today()
    works, resources, rules, decisions, by_num, claims = [], {}, {}, {}, {}, []
    sections = brief.get("directions") or {"MAIN": meta["title"]}
    if not isinstance(sections, dict) or not all(text(k) and text(v) for k,v in sections.items()):
        raise ValueError("directions must map keys to labels")
    def decide(i, include, reason="", dirs="", featured=False):
        if type(i) is not int or i not in records or i in decisions:
            raise ValueError(f"Unknown or repeated decision {i}")
        decisions[i] = dict(key=dedup_key(records[i]), title=records[i]["title"], include=int(include),
                            reason=reason, dirs=dirs, featured=int(featured), notes="")
    for item in brief.get("keep", []):
        if not isinstance(item, dict) or item.get("direction", "MAIN") not in sections:
            raise ValueError("Each selected record needs a valid direction key")
        i = item["id"]
        decide(i, True, dirs=item.get("direction","MAIN"), featured=item.get("featured",False))
        wid = "w-"+hashlib.sha256(dedup_key(records[i]).encode()).hexdigest()[:14]
        w, resources[wid] = as_work(records[i], item, wid, day, en)
        by_num[i] = w
        works.append(w)
    if not works:
        raise ValueError("No selected abstracts. Refine the search or use the general workflow.")
    for group in brief.get("exclude", []):
        reason = required(group, "reason")
        ids = group["ids"]
        if not ids or reason in rules:
            raise ValueError("Use one nonempty group per exclusion reason")
        for i in ids:
            decide(i, False, reason)
        sample = group.get("sample", ids[0])
        if sample not in ids:
            raise ValueError("Exclusion example must belong to this group")
        if len(ids) > 1:
            rules[reason] = dict(sample=decisions[sample]["key"], criterion=required(group,"criterion"),
                                 why=required(group,"why"))
    if records.keys()-decisions.keys():
        raise ValueError(f"Missing decisions for {sorted(records.keys()-decisions.keys())}")
    for n, c in enumerate(brief.get("claims", []), 1):
        if not c.get("ids"):
            raise ValueError(f"Claim {n} needs evidence")
        evidence = []
        for i in c["ids"]:
            if i not in by_num:
                raise ValueError(f"Claim {n} cites a non-selected paper {i}")
            evidence.append(dict(work=by_num[i]["id"], level="abstract", locator="Abstract" if en else "摘要",
                                 finding=by_num[i]["contrib"], stance="support"))
        claim = dict(text=required(c,"text"), summary=required(c,"summary"), evidence=evidence)
        if n <= 3:
            claim["focus"] = dict(order=n)
        claims.append(claim)
    if not claims:
        raise ValueError("Supply evidence-backed claims")
    review = dict(resources=resources, exclusion_rules=rules, followup=required(brief,"limits"),
                  retrieval_limit=brief["limits"], no_targets_reason=brief.get("no_targets_reason",""),
                  changes=brief.get("changes",{}), targets={})
    for name, target in brief.get("targets", {}).items():
        review["targets"][name] = dict(work=by_num[target]["id"]) if type(target) is int else target
    meta = dict(meta, directions=[dict(key=k, name=v, short=v) for k,v in sections.items()],
                check_date=day, location_policy=brief.get("location_policy") or (
                    "Only explicitly documented institutions are assigned." if en else "仅按有依据的署名机构归属，其余未定位。"))
    table = io.StringIO(newline="")
    writer = csv.DictWriter(table, fieldnames=list(decisions[1]))
    writer.writeheader()
    writer.writerows(decisions[i] for i in records)
    requests = [dict(work=by_num[q["id"]]["id"], question=required(q,"question")) for q in brief.get("requests",[])]
    results = {"works.json":works, "analysis.json":dict(claims=claims, debates=[], gaps=[]),
               "review.json":review, "meta.json":meta, "fulltext_requests.json":requests}
    files = {fn:(json.dumps(obj, indent=2, ensure_ascii=False)+"\n").encode() for fn,obj in results.items()}
    files["screening.csv"] = table.getvalue().encode("utf-8-sig")
    # Limits already appear once in the scope's audited follow-up section.
    files["narrative/scope.html"] = b""
    for field, name in (("summary","summary"), ("next","challenges")):
        files[f"narrative/{name}.html"] = ("<p>"+html.escape(required(brief,field))+"</p>\n").encode()
    return files


def compose(root, plan):
    """Only replace scaffold files or unchanged previous compiler output."""
    def read(name):
        return json.loads((root/name).read_text(encoding="utf-8"))
    if plan["mode"] not in ("express","quick") or plan.get("continuation"):
        raise ValueError("Batch authoring is for fresh express or quick projects only")
    files = prepare(root, plan, read("meta.json"), read("brief.json"))
    marker = root/".survey"/"brief-files.json"
    previous = read(marker.relative_to(root)) if marker.is_file() else {}
    if not previous:
        if (read("works.json") or any(read("analysis.json").values()) or any(read("review.json").values())
                or (root/"fulltext_requests.json").exists()
                or any((root/k).is_file() and (root/k).read_bytes() for k in files if k.startswith("narrative/"))):
            raise ValueError("Project contains edited data. Compose only into a fresh project.")
        with (root/"screening.csv").open(encoding="utf-8-sig",newline="") as f:
            if any(row.get("include") or row.get("notes") or row.get("reason") for row in csv.DictReader(f)):
                raise ValueError("Screening decisions already exist. Continue the general workflow")
    for name, digest in previous.items():
        if name not in files or hashlib.sha256((root/name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"{name} changed manually. Continue the general workflow")
    for name, data in files.items():
        path = root/name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    marker.parent.mkdir(exist_ok=True)
    marker.write_text(json.dumps({k:hashlib.sha256(v).hexdigest() for k,v in files.items()}), encoding="utf-8")
