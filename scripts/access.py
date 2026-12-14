"""Source hints, never reading claims. Network lookups and Zotero are both opt-in."""

from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import url2pathname

from common import norm_doi, norm_arxiv, norm_title, log_lookup, preprint_server, is_preprint_doi
from publications import web_url


def europe_urls(record):
    links = (record.get("fullTextUrlList") or {}).get("fullTextUrl") or []
    return list(
        dict.fromkeys(
            link["url"]
            for link in links
            if link.get("availabilityCode") in ("OA", "F")
            and str(link.get("documentStyle", "")).lower() in ("pdf", "html")
            and web_url(link.get("url"))
        )
    )


def openalex_urls(record):
    locs = [record.get("best_oa_location")] + (record.get("locations") or [])
    return list(
        dict.fromkeys(
            url
            for loc in locs
            if loc and loc.get("is_oa") and loc.get("version") != "submittedVersion"
            for url in (loc.get("pdf_url"), loc.get("landing_page_url"))
            if web_url(url) and not norm_arxiv(url)
        )
    )


def other_edition(w, url):
    if not web_url(url) or is_preprint_doi(w.get("doi")):
        return False
    journal = w.get("peer") or (w.get("doi") and not norm_doi(w.get("doi")).startswith("10.48550/arxiv."))
    return bool(journal and (preprint_server(url=url) or is_preprint_doi(url)))


def known_source(w):
    # PMCID indicates an archive record. Embargo, version and availability still need checking.
    pmc = str(w.get("pmcid") or "").upper()
    if re.fullmatch("PMC[0-9]+", pmc):
        return "https://pmc.ncbi.nlm.nih.gov/articles/" + pmc + "/"
    for url in w.get("oa_urls") or []:
        if web_url(url) and not other_edition(w, url):
            return url
    if (
        not w.get("peer")
        and not (w.get("doi") and not norm_doi(w["doi"]).startswith("10.48550/arxiv."))
        and norm_arxiv(w.get("arxiv"))
    ):
        return "https://arxiv.org/abs/" + norm_arxiv(w["arxiv"])
    return ""


def discover(rows, log):
    """Only send public DOI identifiers. Prefer archive links; do not fetch arbitrary landing pages."""
    import search_europepmc as ep

    queue = {
        r["doi"]: r
        for r in rows
        if not r["open_url"]
        and not r.get("force_request")
        and re.fullmatch(r"10\.\d{4,9}/[a-z0-9._;()/:+-]+", r["doi"])
    }
    found, pending = {}, set()
    for start in range(0, len(queue), 3):
        batch = list(queue)[start : start + 3]
        query = " OR ".join(f'DOI:"{doi}"' for doi in batch)
        state = {}
        records, total, _ = ep.search(query, max_n=4 * len(batch), state=state)
        if total is not None and len(records) < total:
            state.setdefault("degraded", "partial result set")
        if state.get("degraded"):
            state["degraded"] = state["degraded"].split(" (", 1)[0]
            print("Full-text source lookup incomplete:", state["degraded"])
        for record in records:
            k = norm_doi(record.get("doi"))
            if k not in batch or record.get("review_alerts"):
                continue
            link = known_source(record)
            if link:
                found[k] = link
            else:
                pre = next((u for u in record.get("oa_urls", []) if other_edition(record, u)), None)
                if pre:
                    found.setdefault(k, {"preprint": pre})
        for doi in batch:
            has_source = isinstance(found.get(doi), str)
            if state.get("degraded") and not has_source:
                pending.add(doi)
            log_lookup(
                str(log),
                "europepmc-access",
                doi,
                None if doi in pending else int(has_source),
                degraded=state.get("degraded", ""),
            )
    return found, pending, set(queue)


def zotero_get(endpoint, raw=False):
    """Read just the local personal library. Do not use proxies, follow redirects or write."""
    conn = HTTPConnection("127.0.0.1", 23119, timeout=6)
    try:
        conn.request("GET", "/api/users/0/" + endpoint, headers={"Zotero-API-Version": "3"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"local Zotero HTTP {response.status}")
        payload = response.read(8_000_001)
        if len(payload) > 8_000_000:
            raise ValueError("Zotero response too large")
        return payload.decode("utf-8").strip() if raw else json.loads(payload)
    finally:
        conn.close()


def zotero_pdfs(rows):
    """Return only local PDF attachments of an exact, unique parent. No downloads."""
    found = {}
    for r in rows:
        query = r["doi"] or r["title"]
        if not query:
            continue
        try:
            items = zotero_get("items/top?" + urlencode(dict(q=query, qmode="everything", limit=25)))

            def matches(item):
                data = item.get("data", {})
                if r["doi"]:
                    return norm_doi(data.get("DOI")) == r["doi"]
                return norm_title(data.get("title")) == norm_title(r["title"])

            if len(items) >= 25:  # uniqueness cannot be established on a truncated page
                continue
            keys = [item["key"] for item in items if matches(item)]
            if len(keys) != 1 or not re.fullmatch("[A-Z0-9]{8}", keys[0]):
                continue
            children = zotero_get("items/" + keys[0] + "/children?limit=100")
            if len(children) >= 100:
                continue
            options = [
                i["key"]
                for i in children
                if i.get("data", {}).get("contentType") == "application/pdf"
                and i["data"].get("itemType") == "attachment"
                and re.fullmatch("[A-Z0-9]{8}", i["key"])
            ]
            if len(options) != 1:
                if options:
                    print(r["work"], "multiple PDFs in Zotero, check edition manually")
                continue
            uri = urlsplit(zotero_get("items/" + options[0] + "/file/view/url", raw=True))
            if uri.scheme != "file" or uri.netloc not in ("", "localhost") or uri.query or uri.fragment:
                continue
            path = Path(url2pathname(uri.path))
            if path.is_absolute() and path.suffix.lower() == ".pdf" and path.is_file():
                found[r["work"]] = path
        except (OSError, HTTPException, ValueError, KeyError, TypeError) as exc:
            print("Local Zotero unavailable or incomplete:", type(exc).__name__)
            break
    return found
