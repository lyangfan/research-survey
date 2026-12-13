"""Bounded follow-up plans. No queries are submitted by this module."""
from collections import defaultdict
from library import rank, ranking_query, suggestions
from common import aliases, dedup_key, norm_doi
import re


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


def expansion_candidates(plan, rows, approved=(), excluded=()):
    """Prioritize reviewed matches. Never expand from partial token overlap alone."""
    verified = {key for r in [*approved, *plan.get("targets", [])] for key in aliases(r)}
    verified.update(r["key"] for r in approved if r.get("key"))
    skipped = {key for r in excluded for key in aliases(r)}
    skipped.update(r["key"] for r in excluded if r.get("key"))
    ranked = rank(rows, ranking_query(plan), focus=plan.get("ranking_focus","topic"))
    high, possible = [], []

    def phrase(s):
        return " " + " ".join(re.findall(r"\w+", s.casefold().replace("_", " "))) + " "

    topic = phrase(plan["topic"])
    groups = [[phrase(t) for t in group if t.strip()] for group in plan.get("concepts", [])]
    for _, row in ranked:
        keys = aliases(row) | {dedup_key(row)}
        if keys & skipped:
            continue
        if keys & verified:
            high.append(row)
            continue
        title = phrase(row.get("title") or "")
        if ((topic.strip() and topic in title) or
                (groups and all(any(t in title for t in group) for group in groups))):
            possible.append(row)
    return high or possible


def followup(plan, rows, budget, approved=(), excluded=()):
    """Alternate named retrieval, seeded citation links and author/team searches."""
    sources = {q["source"] for q in plan["queries"]}
    if not sources - {"local"}:
        return []
    source = next((s for s in ("pubmed", "europepmc", "s2", "openalex", "crossref", "arxiv") if s in sources), None)
    used = {q.get("query") for q in plan["queries"]}
    seeded = {(q["source"], seed) for q in plan["queries"] for seed in q.get("seeds", [])}
    shortlisted = expansion_candidates(plan, rows, approved, excluded)
    proposals = defaultdict(list)
    if source:
        for q in suggestions(shortlisted, [], limit=12):
            if q["strategy"] != "name" and source != "pubmed":
                continue
            if source != "pubmed":
                name = q["query"].split('"')[1]
                q["query"] = next(target_queries({"targets": [dict(name=name,source=source)]}))["query"]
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
                if kind not in ("refs", "cites"):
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


def validate_boolean(source, term):
    """Reject ambiguous groups instead of guessing database-specific precedence."""
    if source not in ("pubmed", "europepmc", "arxiv"):
        return
    stack = [set()]
    for match in re.finditer(r'"(?:\\.|[^"\\])*"|"|\(|\)|\b(?:AND|OR)\b', term):
        token = match.group()
        if token == '"':
            raise ValueError(f"{source}: unmatched quote in {term}")
        if token == "(":
            stack.append(set())
        elif token == ")":
            if len(stack) == 1:
                raise ValueError(f"{source}: unmatched ')' in {term}")
            stack.pop()
        elif token in ("AND", "OR"):
            stack[-1].add(token)
            if len(stack[-1]) > 1:
                raise ValueError(f"{source}: group AND/OR explicitly with parentheses: {term}")
    if len(stack) != 1:
        raise ValueError(f"{source}: missing ')' in {term}")


def target_queries(plan):
    """Search each name independently. Keep these probes separate from held-out tests."""
    seen = set()
    for target in plan.get("targets", []):
        if not isinstance(target, dict):
            raise ValueError("targets must be objects with name, source and optional aliases")
        name = target.get("name")
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError(f"missing or duplicate target: {name}")
        seen.add(name)
        src = target.get("source")
        variants = target.get("aliases", [])
        if not isinstance(variants, list):
            raise ValueError(f"{name}: aliases must be an array")
        for term in [name, *variants]:
            if not isinstance(term, str) or not term.strip() or '"' in term:
                raise ValueError(f"invalid target term for {name}")
            if src == "local":
                continue
            terms = {"pubmed": f'"{term}"[tiab]', "europepmc": f'TITLE_ABS:"{term}"',
                     "arxiv": f'(ti:"{term}" OR abs:"{term}")',
                     "openalex": term, "s2": term, "crossref": term}
            if src not in terms:
                raise ValueError(f"{name}: choose a searchable source or local")
            opts = {k: target[k] for k in ("from", "to", "year", "direction") if target.get(k)}
            yield dict(source=src, query=terms[src], strategy="name", target=name,
                       round="named", max=target.get("max", 15), **opts)


def planned_queries(plan):
    """Resolve the same query set for search, offline audit and report builds."""
    queries = list(plan.get("queries", []))
    if plan.get("concepts"):
        for q in concept_queries(plan["concepts"], plan.get("sources", ["pubmed", "europepmc"])):
            if q not in queries:
                queries.append(q)
    for q in target_queries(plan):
        if q not in queries:
            queries.append(q)
    return queries
