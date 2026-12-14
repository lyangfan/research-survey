# -*- coding: utf-8 -*-
"""Shared helpers: polite HTTP GET with retry/backoff, simple ID normalisation, JSONL IO.

Only the Python standard library is used so the fetch helpers run anywhere.
"""
import json
import hashlib
from email.utils import parsedate_to_datetime
from pathlib import Path
import os
import re
import sys
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

UA = os.environ.get(
    "SURVEY_UA",
    "research-survey-html/1.0 (+https://github.com/lyangfan/research-survey; mailto:"
    + os.environ.get("SURVEY_MAILTO", "anonymous@example.com") + ")",
)


# 429 bodies that mean "quota used up for the day" -> retrying cannot help, fail fast
QUOTA_RE = re.compile(r"insufficient budget|quota (exceeded|exhausted)|daily (limit|quota)", re.I)


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def _notify_quota():
    """Tell the survey driver that retries for this provider are exhausted."""
    signal = os.environ.get("SURVEY_LIMIT_SIGNAL")
    if signal:
        Path(signal).touch()


def _retry_delay(header, fallback):
    if header and header.isdigit():
        return int(header)
    if header:
        try:
            return max(0, parsedate_to_datetime(header).timestamp() - time.time())
        except (TypeError, ValueError, OverflowError):
            pass
    return fallback


def http_get(url, params=None, headers=None, retries=4, backoff=3.0, timeout=40, data=None,
             max_wait=120, deadline=None):
    """GET (or POST when data is given) with exponential backoff on 429/5xx.

    Honours a Retry-After header when the server sends one, but never sleeps longer than
    `max_wait` seconds per retry, and gives up once `deadline` seconds (total, default from
    $SURVEY_HTTP_DEADLINE, else unlimited) have passed, so a quota-exhausted API cannot hang a
    run for many minutes. Returns the decoded body text. Raises the last error when every
    retry fails.
    """
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
    endpoint = url.split("?")[0][:90]
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    if deadline is None and os.environ.get("SURVEY_HTTP_DEADLINE"):
        deadline = float(os.environ["SURVEY_HTTP_DEADLINE"])
    # Private, per-query page cache. A failed run can resume without re-fetching earlier pages.
    cache_dir = os.environ.get("SURVEY_PAGE_CACHE")
    cache = None
    if cache_dir and not data and "Authorization" not in h:
        cache = Path(cache_dir) / (hashlib.sha256(url.encode()).hexdigest() + ".page")
        if cache.is_file():
            return cache.read_text(encoding="utf-8")
    t0 = time.time()
    last = None

    def _sleep_or_give_up(wait):
        wait = min(wait, max_wait)
        if deadline is not None and time.time() - t0 + wait > deadline:
            return False
        time.sleep(wait)
        return True

    for i in range(retries + 1):
        try:
            body = None
            if data is not None:
                body = json.dumps(data).encode() if not isinstance(data, (bytes, str)) else (data.encode() if isinstance(data, str) else data)
                h.setdefault("Content-Type", "application/json")
            req = urllib.request.Request(url, data=body, headers=h)
            if deadline is not None:
                remaining = deadline - (time.time() - t0)
                if remaining <= 0:
                    raise TimeoutError("HTTP deadline elapsed")
                timeout = min(timeout, remaining)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                result = r.read().decode("utf-8", "replace")
                if cache and result.strip():
                    cache.parent.mkdir(parents=True, exist_ok=True)
                    part = cache.with_suffix(".tmp")
                    part.write_text(result, encoding="utf-8")
                    part.replace(cache)
                return result
        except urllib.error.HTTPError as e:
            last = e
            try:
                e.body_text = e.read().decode("utf-8", "replace")[:500]
            except Exception:
                e.body_text = ""
            if e.code == 429 and QUOTA_RE.search(e.body_text):
                _notify_quota()
                log(f"[http] 429 quota/budget exhausted on {endpoint}… (not retrying)")
                raise
            if e.code in (429, 500, 502, 503, 504) and i < retries:
                ra = e.headers.get("Retry-After")
                wait = _retry_delay(ra, backoff * (2 ** i))
                if ra and wait > max_wait:
                    if e.code == 429:
                        _notify_quota()
                    log("[http] Retry-After exceeds wait budget, stopping this request")
                    raise
                log(f"[http] {e.code} on {endpoint}… retry in {min(wait, max_wait):.0f}s ({i + 1}/{retries})")
                if _sleep_or_give_up(wait):
                    continue
                log("[http] deadline reached, giving up")
            if e.code == 429:
                _notify_quota()
            raise
        except (urllib.error.URLError, TimeoutError, socket.timeout) as e:
            last = e
            if i < retries and _sleep_or_give_up(backoff * (2 ** i)):
                continue
            # On Python 3.9 socket.timeout is distinct from TimeoutError.
            if isinstance(e, socket.timeout):
                raise TimeoutError("HTTP read timeout") from e
            raise
    raise last


def get_json(url, **kw):
    return json.loads(http_get(url, **kw))


ARXIV_RE = re.compile(r"(?:arxiv[:/ ]|abs/|pdf/)?(\d{4}\.\d{4,5})(v\d+)?", re.I)
DOI_RE = re.compile(r"(10\.\d{4,9}/[^\s\"<>]+)", re.I)
# Preprint DOIs. bioRxiv/medRxiv: 10.1101/YYYY.MM.DD.NNNNNN (or old 6-digit 10.1101/NNNNNN) until
# 2025-11, openRxiv prefix 10.64898/YYYY.MM.DD.NNNNNN from 2025-12-01. NB: plain 10.1101/ is also
# used by CSHL journals (Genome Res "10.1101/gr.…", Genes Dev "10.1101/gad.…"), so only the
# numeric/date-shaped suffix counts. Only REAL preprint-server prefixes are listed (a journal DOI is
# never a preprint, whatever an index's flags say): Research Square, Preprints.org, ChemRxiv /
# Cambridge Open Engage, SSRN, Center for Open Science servers (OSF, PsyArXiv, SocArXiv, EarthArXiv,
# engrXiv, MetaArXiv … 10.31219-10.31237), EdArXiv, arXiv, Authorea / ESS Open Archive, Qeios,
# TechRxiv, JMIR Preprints, SciELO Preprints, PeerJ Preprints, ScienceOpen Preprints, EGUsphere.
PREPRINT_DOI_PREFIXES = [
    (r"10\.1101/(\d{4}\.\d{2}\.\d{2}\.)?\d{6,}", "bioRxiv"), (r"10\.64898/", "bioRxiv"),
    (r"10\.21203/rs\.", "Research Square"), (r"10\.20944/preprints", "Preprints.org"),
    (r"10\.26434/chemrxiv", "ChemRxiv"), (r"10\.33774/", "Cambridge Open Engage"), (r"10\.2139/ssrn", "SSRN"),
    (r"10\.31234/", "PsyArXiv"), (r"10\.31235/", "SocArXiv"), (r"10\.31223/", "EarthArXiv"),
    (r"10\.31224/", "engrXiv"), (r"10\.31222/", "MetaArXiv"), (r"10\.312(19|2\d|3[0-7])/", "OSF Preprints"),
    (r"10\.35542/", "EdArXiv"), (r"10\.48550/arxiv\.", "arXiv"), (r"10\.22541/essoar\.", "ESS Open Archive"),
    (r"10\.1002/essoar\.", "ESS Open Archive"), (r"10\.22541/", "Authorea"), (r"10\.32388/", "Qeios"),
    (r"10\.36227/techrxiv", "TechRxiv"), (r"10\.2196/preprints\.", "JMIR Preprints"),
    (r"10\.1590/scielopreprints", "SciELO Preprints"), (r"10\.7287/peerj\.preprints", "PeerJ Preprints"),
    (r"10\.14293/s2199-1006\.1\.sor-", "ScienceOpen Preprints"), (r"10\.5194/egusphere", "EGUsphere"),
]
PREPRINT_DOI_RE = re.compile("^(" + "|".join(p for p, _ in PREPRINT_DOI_PREFIXES) + ")", re.I)
RXIV_DOI_RE = re.compile(r"^(10\.1101/(\d{4}\.\d{2}\.\d{2}\.)?\d{6,}|10\.64898/)", re.I)
# venue / publisher strings that name a preprint server (used only when a record has no DOI, or
# a DOI with an unknown prefix that its own source flags as a preprint)
PREPRINT_SERVER_RE = re.compile(
    r"arxiv|biorxiv|medrxiv|ssrn|research ?square|preprints\.org|chemrxiv|authorea|qeios|techrxiv|psyarxiv|"
    r"socarxiv|eartharxiv|engrxiv|edarxiv|metaarxiv|osf preprints|scielo preprints|jmir preprints|peerj preprints|"
    r"essoar|ess open archive|egusphere|scienceopen preprints|^preprint$", re.I)
PREPRINT_SERVER_NAMES = ("medRxiv", "bioRxiv", "ChemRxiv", "SSRN", "Research Square", "Preprints.org", "arXiv",
                         "Authorea", "Qeios", "TechRxiv", "PsyArXiv", "SocArXiv", "EarthArXiv", "engrXiv",
                         "EdArXiv", "MetaArXiv", "OSF Preprints", "SciELO Preprints", "JMIR Preprints",
                         "PeerJ Preprints", "ESS Open Archive", "EGUsphere")


def norm_arxiv(s):
    if not s:
        return ""
    value = str(s).strip()
    if not (re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?", value, re.I)
            or re.search(r"(?:arxiv[:./ ]|arxiv\.org/)", value, re.I)):
        return ""
    m = ARXIV_RE.search(value)
    return m.group(1) if m else ""


def norm_doi(s):
    if not s:
        return ""
    m = DOI_RE.search(str(s))
    doi = m.group(1).rstrip(".,;").lower() if m else ""
    while doi.endswith(")") and doi.count(")") > doi.count("("):
        doi = doi[:-1].rstrip(".,;")
    return doi


def is_preprint_doi(doi):
    """True for bioRxiv/medRxiv (10.1101 date-shaped, 10.64898) and other preprint-server DOIs."""
    return bool(PREPRINT_DOI_RE.match(norm_doi(doi)))


def is_rxiv_doi(doi):
    """True for bioRxiv/medRxiv DOIs (old 10.1101 and new openRxiv 10.64898 prefix)."""
    return bool(RXIV_DOI_RE.match(norm_doi(doi)))


def preprint_server(doi="", venue="", url=""):
    """Best-effort preprint server name from DOI / venue / URL ('' when not a preprint).

    A DOI with a known preprint prefix decides; a non-preprint (journal) DOI is never a preprint,
    whatever the venue text says (Semantic Scholar sometimes reports venue "bioRxiv" for the
    published article). Venue/URL text is only used when there is no DOI."""
    d, t = norm_doi(doi), f"{venue} {url}".lower()
    if d and not is_preprint_doi(d):
        return ""
    if is_rxiv_doi(d):
        return "medRxiv" if "medrxiv" in t else "bioRxiv"
    for pat, name in PREPRINT_DOI_PREFIXES:
        if d and re.match(pat, d, re.I):
            return name
    for name in PREPRINT_SERVER_NAMES:
        if name.lower() in t:
            return name
    if "research square" in t or "researchsquare" in t:
        return "Research Square"
    if norm_arxiv(url) and "arxiv" in t:
        return "arXiv"
    return ""


def clean_title(s):
    """Strip HTML tags, collapse whitespace and drop one trailing period (PubMed/Europe PMC style)."""
    s = re.sub(r"<[^>]+>", "", s or "")
    s = s.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:-1] if s.endswith(".") and not s.endswith("..") else s


# ---------------------------------------------------------------- author names
# Group / corporate authors ("GTEx Consortium", "eQTLGen Consortium", "FarmGTEx Consortium",
# "Human Cell Atlas Network") must stay ONE author; BibTeX needs them wrapped in braces.
CORP_RE = re.compile(
    r"\b(consortium|consortia|collaborat\w*|group|project|network|committee|initiative|investigators|"
    r"alliance|society|association|program(me)?|biobank|atlas|institute|laboratory|centre|center|"
    r"foundation|council|organi[sz]ation|study|team|working party|taskforce|task force|inc|ltd|llc|gmbh)\b", re.I)
ETAL_RE = re.compile(r"^(et\.? ?al\.?|others|等)$", re.I)
_SUFFIX = re.compile(r"^(jr|sr|ii|iii|iv|\d+(st|nd|rd|th))\.?$", re.I)
_PARTICLES = {"van", "von", "der", "den", "de", "del", "della", "da", "di", "du", "dos", "das", "le", "la", "ter", "ten", "bin", "al", "el"}


def parse_author(name):
    """Split an author string into {kind, last, first, suffix}.

    kind: "person" | "corporate" | "etal". Understands
      "Smith AB" / "van der Berg JH 2nd"   (PubMed / Europe PMC "Surname Initials")
      "Smith, Anna B."                     (already "Last, First")
      "Anna B. Smith" / "AB Smith"         (natural order)
      "GTEx Consortium", "{GTEx Consortium}" (group author -> corporate)
      "et al." / "others"                  (-> etal; exported as BibTeX "and others")
    """
    n = re.sub(r"\s*\((?:[^()]*)\)", "", str(name or "")).strip().strip(";")
    if not n:
        return None
    if ETAL_RE.match(n.strip()):
        return dict(kind="etal", last="", first="", suffix="", raw=n)
    if n.startswith("{") and n.endswith("}"):
        return dict(kind="corporate", last=n[1:-1].strip(), first="", suffix="", raw=n)
    if CORP_RE.search(n) or re.search(r"\d{3,}", n):
        return dict(kind="corporate", last=n, first="", suffix="", raw=n)
    if "," in n:
        last, first = [x.strip() for x in n.split(",", 1)]
        suffix = ""
        if "," in first and _SUFFIX.match(first.split(",")[0].strip()):
            suffix, first = [x.strip() for x in first.split(",", 1)]
        return dict(kind="person", last=last, first=first, suffix=suffix, raw=n)
    toks = n.split()
    suffix = ""
    if len(toks) > 2 and _SUFFIX.match(toks[-1]):
        suffix = toks.pop()
    if len(toks) == 1:
        return dict(kind="person", last=toks[0], first="", suffix=suffix, raw=n)
    # PubMed style: last token is 1-3 capital letters (initials), the rest is the surname
    ini_tok = toks[-1].replace("-", "")
    if (1 <= len(ini_tok) <= 3 and ini_tok.isalpha() and ini_tok.isupper() and re.fullmatch(r"[^\W\d_]{1,3}(-[^\W\d_])?", toks[-1])
            and any(c.islower() for c in " ".join(toks[:-1]))):
        ini = toks[-1].replace("-", "")
        return dict(kind="person", last=" ".join(toks[:-1]), first=" ".join(c + "." for c in ini), suffix=suffix, raw=n)
    # natural order; keep lowercase particles (van der, de, von) with the surname
    i = len(toks) - 1
    while i > 1 and toks[i - 1].lower() in _PARTICLES:
        i -= 1
    return dict(kind="person", last=" ".join(toks[i:]), first=" ".join(toks[:i]), suffix=suffix, raw=n)


def author_surname(name):
    """Surname for citation keys ("Smith AB" -> "Smith", "GTEx Consortium" -> "GTEx")."""
    a = parse_author(name)
    if not a or a["kind"] == "etal":
        return ""
    if a["kind"] == "corporate":
        words = [w for w in re.split(r"[\s/]+", a["last"]) if w.lower() not in ("the", "of", "and")]
        return words[0] if words else a["last"]
    return a["last"].split()[-1] if a["last"] else ""


def norm_title(s):
    return "".join(c for c in (s or "").casefold() if c.isalnum())


# In near-identical atlas titles a single species word can distinguish two studies.
# This only vetoes fuzzy links, never an explicit version or identifier link.
_TAXA = {
    "guinea pig": ("guinea pig", "guinea pigs", "cavia porcellus"),
    "pig": ("pig", "pigs", "porcine", "swine", "sus scrofa", "pigGTEx"),
    "cattle": ("cattle", "cow", "cows", "bovine", "bos taurus", "cattleGTEx"),
    "human": ("human", "humans", "homo sapiens"),
    "mouse": ("mouse", "mice", "murine", "mus musculus"),
    "rat": ("rat", "rats", "rattus norvegicus"),
    "rice": ("rice", "oryza sativa"), "maize": ("maize", "zea mays"),
    "chicken": ("chicken", "chickens", "gallus gallus"),
    "sheep": ("sheep", "ovine", "ovis aries"),
}
_TAXON_WORDS = {word.casefold(): taxon for taxon, words in _TAXA.items() for word in words}
_TAXON = re.compile(r"\b(?:" + "|".join(map(re.escape, _TAXON_WORDS)) + r")\b", re.I)


def distinct_taxa(left, right):
    a = {_TAXON_WORDS[x.casefold()] for x in _TAXON.findall(left or "")}
    b = {_TAXON_WORDS[x.casefold()] for x in _TAXON.findall(right or "")}
    return bool(a and b and a != b)


def surname_key(name):
    """Accent-free lower-case surname for fuzzy author matching ("Avsec Ž", "Avsec, Z.", "Žiga Avsec" -> "avsec")."""
    import unicodedata
    s = author_surname(name)
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s.casefold() if c.isalpha() and not unicodedata.combining(c))


def norm_pmid(value):
    m = re.fullmatch(r"(?:PMID:?\s*|https?://(?:pubmed\.ncbi\.nlm\.nih\.gov/|www\.ncbi\.nlm\.nih\.gov/pubmed/))?(\d+)/?",
                     str(value or "").strip(), re.I)
    return m[1] if m else ""


def aliases(rec):
    """Identifiers for a work, including explicitly linked versions."""
    keys = set()
    for value in [rec.get(k) for k in ("doi", "preprint_doi", "published")] + [
            d for k in ("preprint_dois", "is_preprint_of", "has_preprint") for d in rec.get(k) or []]:
        doi = norm_doi(value)
        if doi:
            keys.add("doi:" + doi)
            if doi.startswith("10.48550/arxiv."):
                keys.add("arxiv:" + doi.split("arxiv.")[-1])
    for field, normalizer in (("pmid", norm_pmid), ("arxiv", norm_arxiv)):
        v = normalizer(rec.get(field) or (rec.get("url") if field == "arxiv" else ""))
        if v:
            keys.add(field + ":" + v)
    for key in ("preprint_pmid", "published_pmid"):
        value = norm_pmid(rec.get(key))
        if value:
            keys.add("pmid:" + value)
    return keys


def conflicting_ids(a, b):
    """Keep different authoritative identifiers separate pending review."""
    aa, bb = aliases(a), aliases(b)
    for prefix in ("doi:", "arxiv:", "pmid:"):
        left = {k for k in aa if k.startswith(prefix)}
        right = {k for k in bb if k.startswith(prefix)}
        if left and right and left.isdisjoint(right):
            return True
    return False


def dedup_key(rec):
    """Priority: DOI (non-arXiv) > arXiv ID > PMID > normalised title + first surname."""
    doi = norm_doi(rec.get("doi"))
    ax = norm_arxiv(rec.get("arxiv") or rec.get("url") or "")
    if doi and not doi.startswith("10.48550/arxiv."):
        return "doi:" + doi
    if ax:
        return "arxiv:" + ax
    if doi:
        return "arxiv:" + doi.split("arxiv.")[-1]
    pmid = norm_pmid(rec.get("pmid"))
    if pmid:
        return "pmid:" + pmid
    title = norm_title(rec.get("title") or rec.get("name"))
    authors = rec.get("authors") or []
    return "title:" + title + (":" + surname_key(authors[0]) if title and authors and authors[0] else "")


def write_jsonl(path, rows):
    out = sys.stdout if path in (None, "-") else open(path, "w", encoding="utf-8")
    for r in rows:
        out.write(json.dumps(r, ensure_ascii=False) + "\n")
    if out is not sys.stdout:
        out.close()
        log(f"wrote {len(rows)} records -> {path}")


def read_records(path):
    """Read .jsonl or .json (list) records."""
    with open(path, encoding="utf-8") as f:
        txt = f.read().strip()
    if not txt:
        return []
    if txt[0] == "[":
        return json.loads(txt)
    return [json.loads(l) for l in txt.splitlines() if l.strip()]


def today():
    return time.strftime("%Y-%m-%d")


def _write_log(path, source, query, hits, retrieved, out, extra):
    new = not os.path.exists(path)
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write("time\tsource\tquery\thits\tretrieved\tout\textra\n")
        ex = " ".join(f"{k}={v}" for k, v in extra.items() if v not in (None, ""))
        ex = re.sub(r"[\r\n\t]+", " ", ex)
        f.write("\t".join(str(x if x is not None else "") for x in (
            time.strftime("%Y-%m-%d %H:%M:%S%z"), source, str(query).replace("\t", " ").replace("\n", " "),
            hits, retrieved, out or "-", ex)) + "\n")


def log_query(path, source, query, hits=None, retrieved=None, out=None, **extra):
    """Append one line per executed SEARCH to a TSV search log (for the report's 'scope & method').

    path: explicit --log value, else $SURVEY_QUERY_LOG, else nothing is written.
    Columns: time (local, with UTC offset), source, query (verbatim), total hits, retrieved,
    output file, extra key=value pairs (filters etc.).
    Single-record verification lookups (DOI / ID / title checks) must NOT go here: use
    log_lookup(), which writes a separate file so the search log only lists real searches."""
    # Keep provider totals with this exact attempt, even when providers run in parallel.
    counts = os.environ.get("SURVEY_QUERY_COUNTS")
    if counts:
        with open(counts, "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(source=source, query=query, hits=hits, retrieved=retrieved,
                                    incomplete=bool(extra.get("incomplete")))) + "\n")
    path = path or os.environ.get("SURVEY_QUERY_LOG")
    if not path:
        return
    _write_log(path, source, query, hits, retrieved, os.environ.get("SURVEY_LOG_OUTPUT") or out, extra)
    log(f"[log] query appended to {path}")


def lookup_log_path(path=None):
    """Where verification lookups go: explicit path, else $SURVEY_LOOKUP_LOG, else
    'verify_lookups.tsv' next to $SURVEY_QUERY_LOG (None when neither is set)."""
    if path:
        return path
    if os.environ.get("SURVEY_LOOKUP_LOG"):
        return os.environ["SURVEY_LOOKUP_LOG"]
    q = os.environ.get("SURVEY_QUERY_LOG")
    return os.path.join(os.path.dirname(os.path.abspath(q)), "verify_lookups.tsv") if q else None


def log_lookup(path, source, query, found=None, out=None, **extra):
    """Append a single-record verification lookup (DOI / ID / title check) to the LOOKUP log,
    kept apart from the search log (see lookup_log_path)."""
    path = lookup_log_path(path)
    if not path:
        return
    _write_log(path, source, query, found, found, out, dict(extra, kind="lookup"))
