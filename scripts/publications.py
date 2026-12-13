"""Editorial checks shared by the standalone builder and survey workflow."""
import datetime
import re
import urllib.parse

from common import aliases, dedup_key, is_preprint_doi
from export_bibtex import citation_date

VERIFIED = {"accepted_verified", "published_verified"}
STATES = VERIFIED | {"preprint", "reported", "unverified", "retracted", "corrected"}


def valid_date(value, full=False):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}(-\d\d(-\d\d)?)?", value):
        return False
    if full and len(value) != 10:
        return False
    try:
        datetime.date.fromisoformat((value + "-01-01")[:10])
        return True
    except ValueError:
        return False


def web_url(url):
    try:
        p = urllib.parse.urlsplit(str(url or ""))
        return p.scheme in ("https", "http") and bool(p.hostname)
    except ValueError:
        return False


def work_id(w):
    return w.get("id") or dedup_key(w)


def check_publications(works, meta, err, warn, strict=False):
    issue = err if strict else warn
    seen = {}
    if not meta.get("title"):
        issue("meta.title is required")
    if not meta.get("check_date"):
        issue("meta.check_date is required")
    elif not valid_date(meta["check_date"], full=True):
        err("check_date requires a real calendar date YYYY-MM-DD")
    for i, w in enumerate(works):
        tag = f"works[{i}]"
        if "id" in w and (not isinstance(w["id"], str) or not w["id"]):
            err(f"{tag}: id must be a nonempty string")
        if "first_public_date" in w:
            if w.get("date") and w["date"] != w["first_public_date"]:
                err(f"{tag}: date and first_public_date disagree")
            w.setdefault("date", w["first_public_date"])
        for k in ("peer", "featured", "landmark"):
            if k in w and not isinstance(w[k], bool):
                err(f"{tag}: {k} must be boolean")
        for k in ("date", "preprint_date", "published_online", "publication_year", "checked", "checked_at"):
            val = w.get(k)
            if val and (not valid_date(str(val) if k == "publication_year" else val, k in ("checked", "checked_at"))
                        or (k == "publication_year" and len(str(val)) != 4)):
                err(f"{tag}: invalid {k} {val!r}")
        if w.get("checked_at"):
            w.setdefault("checked", w["checked_at"])
        if not web_url(w.get("url")):
            err(f"{tag}: invalid work URL")
        for key in aliases(w) | {"id:" + str(work_id(w))}:
            if key in seen:
                issue(f"{tag}: shares {key} with {seen[key]}")
            seen[key] = tag
        state = w.get("verification")
        if state is not None and state not in STATES:
            err(f"{tag}: unknown verification value")
        if state in VERIFIED and not w.get("peer"):
            err(f"{tag}: verified publication must set peer=true")
        if state in {"unverified", "reported", "preprint", "retracted"} and w.get("peer"):
            err(f"{tag}: {state} cannot count as peer reviewed")
        if state in VERIFIED | {"corrected", "retracted"}:
            if not web_url(w.get("verification_url")) or not w.get("checked"):
                err(f"{tag}: supply verification_url and checked for {state}")
        if w.get("peer"):
            if state not in VERIFIED | {"corrected"}:
                issue(f"{tag}: legacy peer label lacks explicit verification")
            if is_preprint_doi(w.get("doi")) or w.get("venue_type") == "preprint":
                issue(f"{tag}: peer label conflicts with preprint")
            if not citation_date(w):
                issue(f"{tag}: missing publication_year or published_online")
        if state == "unverified" or "TODO:" in str(w.get("note", "")):
            issue(f"{tag}: outstanding editorial review")
        if w.get("review_alerts") and not w.get("alert_resolution"):
            issue(f"{tag}: check correction/retraction signals")
        for k in ("title", "checked", "found_via", "contrib"):
            if not w.get(k):
                issue(f"{tag}: missing {k}")
        if strict and not state:
            err(f"{tag}: missing verification")
        if strict and not w.get("authors") and not w.get("corporate_author"):
            err(f"{tag}: missing authors")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _check_chart(chart, tag, err):
    """One source and one scale. The author checks scientific comparability."""
    if not isinstance(chart, dict) or not _text(chart.get("metric")):
        err(f"{tag}: supply a chart object with a metric")
        return
    if set(chart) - {"metric", "unit", "total", "rows", "highlight", "caution"}:
        err(f"{tag}: unknown chart fields")
    counts = "total" in chart
    total = chart.get("total")
    unit = chart.get("unit")
    if counts:
        if "unit" in chart or type(total) is not int or not 0 < total <= 2**53 - 1:
            err(f"{tag}: counts require one positive integer total and no unit")
            return
    elif not _text(unit) or unit != unit.strip() or unit == "％":
        err(f"{tag}: supply a shared unit (use % for percentages) or a total")
        return
    rows = chart.get("rows")
    minimum = 1 if counts or unit == "%" else 2
    if not isinstance(rows, list) or not minimum <= len(rows) <= 4:
        err(f"{tag}: expected {minimum}–4 rows")
        return
    labels = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != 2 or not _text(row[0]) or row[0] != row[0].strip():
            err(f"{tag}: each row must be [label, value]")
            continue
        label, value = row
        if label in labels:
            err(f"{tag}: duplicate row label {label}")
        labels.add(label)
        if (type(value) not in (int, float) or not 0 <= value <= 2**53 - 1
                or (counts and (type(value) is not int or value > total))
                or (unit == "%" and value > 100)):
            err(f"{tag}: invalid or out-of-range value for {label}")
    if "highlight" in chart and (not _text(chart["highlight"]) or chart["highlight"] not in labels):
        err(f"{tag}: highlight must match one row label")
    if "caution" in chart and (type(chart["caution"]) is not bool or "highlight" not in chart):
        err(f"{tag}: caution requires a boolean and a highlighted row")


def _check_focus(item, orders, ids, tag, err):
    charts = [e for e in item["evidence"] if "chart" in e]
    if "focus" not in item and not charts:
        return
    focus = item.get("focus")
    if not isinstance(focus, dict) or set(focus) - {"order", "label", "emphasis"}:
        err(f"{tag}: use focus with order, optional label and emphasis. Attach chart to its evidence")
        return
    order = focus.get("order")
    if type(order) is not int or order not in (1, 2, 3) or order in orders:
        err(f"{tag}: focus.order must be unique across groups, from 1 to 3")
    else:
        orders.add(order)
    summary = item.get("summary")
    if not _text(summary) or not _text(item.get("text")):
        err(f"{tag}: focus requires a headline (text) and summary")
    if "label" in focus and not _text(focus["label"]):
        err(f"{tag}: focus.label must be nonempty text")
    if "emphasis" in focus and (not _text(focus["emphasis"]) or not _text(summary)
                                or focus["emphasis"] not in summary):
        err(f"{tag}: focus.emphasis must be a literal excerpt from summary")
    if len(charts) > 1:
        err(f"{tag}: choose one evidence source for the focus chart")
    for source in charts:
        work = ids.get(source["work"]) if _text(source.get("work")) else None
        if (source.get("level") == "metadata" or not work
                or work.get("verification") in ("retracted", "unverified")):
            err(f"{tag}: chart needs an identified, non-retracted source beyond metadata")
        _check_chart(source["chart"], f"{tag}.chart", err)


def check_analysis(analysis, works, err, warn, strict=False):
    ids = {str(work_id(w)): w for w in works}
    if not isinstance(analysis, dict):
        err("analysis.json must be an object")
        return
    if analysis.get("flow") is not None:
        flow = analysis["flow"]
        metrics = ("retrieved", "unique", "screened", "excluded", "included")
        if not isinstance(flow, dict) or any(type(flow.get(k)) is not int or flow[k]<0 for k in metrics):
            err("flow must supply nonnegative integer counts")
        elif flow["screened"] != flow["included"] + flow["excluded"] or not (
                flow["retrieved"] >= flow["unique"] >= flow["screened"]):
            err("inconsistent screening flow counts")
        elif strict and (flow.get("pending") or flow.get("incomplete") or flow.get("unexplained")):
            err("incomplete screening flow")
    orders = set()
    for kind in ("claims", "debates", "gaps"):
        if not isinstance(analysis.get(kind, []), list):
            err(f"{kind}: expected a list")
            continue
        for i, item in enumerate(analysis.get(kind, [])):
            tag = f"{kind}[{i}]"
            if not isinstance(item, dict) or not isinstance(item.get("evidence"),list) or not all(
                    isinstance(e, dict) for e in item["evidence"]):
                err(f"{tag}: expected an evidence list")
                continue
            if "chart" in item:
                err(f"{tag}: attach chart to its supporting evidence record")
            if not item.get("text") or not item.get("evidence"):
                err(f"{tag}: supply text and evidence")
            _check_focus(item, orders, ids, tag, err)
            for e in item.get("evidence", []):
                w = ids.get(e["work"]) if _text(e.get("work")) else None
                if not w:
                    err(f"{tag}: unknown evidence work {e.get('work')}")
                elif w.get("verification") == "retracted" and e.get("stance", "support") == "support":
                    err(f"{tag}: retracted work cannot support a claim")
                if e.get("level") not in ("metadata", "abstract", "full_text", "official"):
                    err(f"{tag}: missing or invalid evidence level")
                if not e.get("locator") or not e.get("finding"):
                    err(f"{tag}: supply evidence locator and finding")
                if e.get("stance", "support") not in ("support", "challenge", "context"):
                    err(f"{tag}: unknown evidence stance")
                if e.get("url") and not web_url(e["url"]):
                    err(f"{tag}: invalid evidence URL")
            if kind == "debates" and not {"support", "challenge"} <= {
                    e.get("stance", "support") for e in item.get("evidence", [])}:
                (err if strict else warn)(f"{tag}: debate lacks evidence from both sides")
    for w in works:
        for field in ("cites", "builds_on", "datasets", "authors"):
            if field in w and (not isinstance(w[field], list) or not all(isinstance(x,str) for x in w[field])):
                err(f"{field}: expected an array of strings")
                continue
            if field in ("datasets","authors"):
                continue
            for ref in w.get(field, []):
                if ref not in ids or ref == work_id(w):
                    err(f"{work_id(w)}: invalid {field} link to {ref}")
    if strict and works and not analysis.get("claims"):
        err("supply at least one evidence-backed claim in analysis.json")
