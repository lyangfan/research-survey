"""Local reference imports, semantic ranking, and provenance-preserving discovery."""
from collections import Counter
import json
import math
from pathlib import Path
import re

from common import norm_doi, norm_arxiv, read_records, dedup_key


def ris_entries(text):
    fields = {}
    last = ""
    for line in text.splitlines():
        m = re.match(r"^([A-Z0-9]{2})\s+-\s?(.*)", line)
        if not m:
            if last and line.strip():
                fields[last][-1] += " " + line.strip()
            continue
        last, value = m.groups()
        if last == "ER":
            def first(*keys):
                return next((fields[k][0] for k in keys if k in fields), "")
            yield dict(title=first("TI", "T1"), venue=first("JO", "JF", "T2", "JA"),
                       doi=first("DO"), url=first("UR"), date=first("PY", "Y1", "DA")[:4],
                       authors=fields.get("AU", fields.get("A1", [])), abstract=first("AB", "N2"),
                       volume=first("VL"), issue=first("IS"), pages=first("SP"))
            fields, last = {}, ""
        else:
            fields.setdefault(last, []).append(value)
    if fields:
        raise ValueError("incomplete RIS entry (missing ER)")


def import_records(path):
    path = Path(path)
    if path.suffix.lower() == ".ris":
        records = list(ris_entries(path.read_text(encoding="utf-8-sig")))
    else:
        records = read_records(path)
    for r in records:
        if "issued" in r or "DOI" in r or "author" in r:
            parts = (r.get("issued") or {}).get("date-parts") or [[]]
            r = dict(title=r.get("title"), corporate_author=[a["literal"] for a in r.get("author", []) if a.get("literal")],
                     authors=[a.get("literal") or ", ".join(
                v for v in (a.get("family"), a.get("given")) if v) for a in r.get("author", [])],
                date="-".join(str(n).zfill(2) for n in parts[0]),
                venue=r.get("container-title", ""), url=r.get("URL", ""), doi=r.get("DOI", ""),
                abstract=r.get("abstract", ""), volume=r.get("volume"), issue=r.get("issue"), pages=r.get("page"))
        if not r.get("title"):
            raise ValueError("import requires a title")
        r["doi"] = norm_doi(r.get("doi"))
        r["arxiv"] = norm_arxiv(r.get("arxiv") or r.get("url"))
        if not r.get("url") and r["doi"]:
            r["url"] = "https://doi.org/" + r["doi"]
        r.setdefault("source", "library")
        r.setdefault("found_via", ["library"])
        yield r


def cosine(a, b):
    if len(a) != len(b) or not a or not all(math.isfinite(x) for x in a + b):
        raise ValueError("expected non-empty, finite embeddings of the same dimension")
    den = math.hypot(*a) * math.hypot(*b)
    return sum(x*y for x, y in zip(a, b)) / den if den else 0.0


def ranking_query(plan):
    """Use explicit local synonyms without sending the extra text to any provider."""
    terms = plan.get("ranking_terms", [])
    if not isinstance(terms, list) or any(not isinstance(t, str) for t in terms):
        raise ValueError("ranking_terms must be an array of strings")
    concepts = [t for group in plan.get("concepts", []) for t in group if isinstance(t, str)]
    return " ".join(dict.fromkeys([plan["topic"], *terms, *concepts]))


def rank(records, text, vectors=None, focus="topic"):
    """Optional user-supplied embeddings keyed by dedup_key. Never send titles to third parties."""
    if focus not in ("topic", "title"):
        raise ValueError("ranking_focus must be topic or title")
    if vectors:
        return sorted(((cosine(vectors["query"], vectors[dedup_key(r)]), r)
                       for r in records if dedup_key(r) in vectors), key=lambda x: -x[0])
    def tokens(s):
        s = s.casefold()
        if focus == "title":
            s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s).replace("-", " ")
        words = re.findall(r"[a-z0-9][a-z0-9-]{1,}|[\u4e00-\u9fff]+", s)
        return Counter(t for w in words for t in ([w] if w.isascii() else
                       [w[i:i+2] for i in range(len(w)-1)]))
    titles = [tokens(r.get("title") or "") for r in records]
    docs = [title + tokens(r.get("abstract") or "") for title,r in zip(titles,records)]
    df = Counter(k for doc in docs for k in doc)
    def weight(d):
        return {k: (1 + math.log(v)) * (1 + math.log((len(docs)+1)/(df[k]+1))) for k, v in d.items()}
    q = weight(tokens(text))
    def similarity(doc):
        w = weight(doc)
        den = math.hypot(*q.values()) * math.hypot(*w.values())
        return sum(q[k]*w.get(k, 0) for k in q) / den if den else 0
    if focus == "topic":
        return sorted(((similarity(d), r) for d,r in zip(docs,records)), key=lambda x: -x[0])
    # Use the same IDF for both views. Long abstracts should not erase a strong title match.
    scores = (((similarity(t) + similarity(d)) / 2, r) for t,d,r in zip(titles,docs,records))
    return sorted(scores, key=lambda x: -x[0])


def suggestions(records, existing, limit=12):
    terms, authors, teams = Counter(), Counter(), Counter()
    for r in records:
        terms.update(set(re.findall(r"\b(?:[a-zA-Z]*[A-Z][a-z]+[A-Z][\w-]*|[A-Z]{3,}[\w-]*)\b",
                                    (r.get("title") or "") + " " + (r.get("abstract") or ""))))
        au = r.get("authors") or []
        if au:
            authors.update({a for a in (au[0], au[-1]) if a})
        teams.update(set(r.get("institutions") or []))
    known = {str(q.get("query", "")).casefold() for q in existing}
    out = []
    for strategy, counts in (("name", terms), ("author", authors), ("team", teams)):
        for value, n in sorted(counts.items(), key=lambda x: (-x[1], x[0]))[:limit]:
            name = value.replace('"', "")
            field = {"author": "[au]", "team": "[ad]"}.get(strategy, "[tiab]")
            query = f'"{name}"{field}'
            if query.casefold() not in known:
                out.append(dict(strategy=strategy, source="pubmed", query=query, frequency=n))
    return out


def passages(text, query, n=5):
    """Local reading aid. Always refer back to the full source before writing evidence."""
    parts = [s.strip() for s in re.split(r"\n\s*\n", text) if s.strip()]
    ranked = rank([dict(title=s, paragraph=i+1) for i,s in enumerate(parts)], query)
    return [dict(paragraph=r["paragraph"], text=r["title"][:600], score=round(score, 4))
            for score, r in ranked[:n] if score > 0]
