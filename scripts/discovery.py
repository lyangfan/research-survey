"""Bounded follow-up plans. No queries are submitted by this module."""
from collections import defaultdict
from library import rank, ranking_query, suggestions
from common import norm_doi


def concept_queries(groups, sources):
    """Compile explicit synonym groups; no implicit date or language restriction."""
    if not groups or not all(isinstance(g, list) and g for g in groups):
        raise ValueError("concepts must be a list of nonempty synonym lists")
    for src in sources:
        def term(v):
            value = str(v).replace('"', "").strip()
            if not value:
                raise ValueError("empty concept")
            if src == "pubmed":
                return f'"{value}"[tiab]'
            if src == "arxiv":
                return f'abs:"{value}"'
            return f'"{value}"'
        if src in ("europepmc", "arxiv", "pubmed"):
            query = " AND ".join("("+" OR ".join(map(term, group))+")" for group in groups)
            yield dict(source=src, strategy="kw", query=query)
        elif src in ("s2", "crossref", "openalex"):
            for i in range(max(map(len, groups))):
                yield dict(source=src, strategy="kw", query=" ".join(group[i % len(group)] for group in groups))


def followup(plan, rows, budget):
    """Alternate named retrieval, seeded citation links and author/team searches."""
    sources = {q["source"] for q in plan["queries"]}
    if not sources - {"local"}:
        return []
    source = next((s for s in ("pubmed", "europepmc", "s2", "openalex", "crossref", "arxiv") if s in sources), None)
    used = {q.get("query") for q in plan["queries"]}
    seeded = {(q["source"], seed) for q in plan["queries"] for seed in q.get("seeds", [])}
    ranked = rank(rows, ranking_query(plan), focus=plan.get("ranking_focus","topic"))
    shortlisted = [r for sim,r in ranked[:50] if sim > 0]
    proposals = defaultdict(list)
    if source:
        for q in suggestions(shortlisted, [], limit=12):
            if q["strategy"] != "name" and source != "pubmed":
                continue
            if source != "pubmed":
                name = q["query"].split('"')[1]
                q["query"] = ('abs:"'+name+'"') if source == "arxiv" else name
            q["source"] = source
            if q["query"] not in used:
                proposals[q["strategy"]].append(q)
                used.add(q["query"])
    for r in shortlisted:
        key = norm_doi(r.get("doi")) or ("PMID:"+str(r["pmid"]) if r.get("pmid") else r.get("arxiv"))
        if not key:
            continue
        for kind in ("refs", "cites"):
            if (kind, key) not in seeded:
                proposals[kind].append(dict(source=kind, seeds=[key], strategy="snowball:"+kind))
                seeded.add((kind, key))
    result = []
    while len(result) < budget and any(proposals.values()):
        for kind in ("name", "refs", "cites", "author", "team"):
            if proposals[kind] and len(result)<budget:
                q = proposals[kind].pop(0)
                q["max"] = 25
                result.append(q)
    return result


def link_edges(works, candidates):
    """Propose only observed within-sample edges. Keep them out of the curated graph until checked."""
    from recall_check import Index
    from publications import work_id
    index = Index(works)
    edges = set()
    for r in candidates:
        labels = r.get("found_via") or []
        if isinstance(labels, str):
            labels = [labels]
        directions = set(labels) & {"snowball:refs", "snowball:cites"}
        if len(directions) != 1 or not r.get("seeds"):
            continue
        i, method = index.find({**r, "title": ""}, 1)
        if method != "id":
            continue
        for s in r.get("seeds") or []:
            j, matched = index.find({"doi":norm_doi(s), "pmid":s, "arxiv":s}, 1)
            if matched != "id" or i == j:
                continue
            a, b = (j, i) if "snowball:refs" in directions else (i, j)
            edges.add((work_id(works[a]), work_id(works[b])))
    return [dict(citing=a, cited=b) for a,b in sorted(edges)]
