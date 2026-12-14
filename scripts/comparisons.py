"""Find additional names via overview papers that discuss known works together."""
from itertools import combinations
import re

from common import aliases
from discovery import target_queries
from publications import work_id


def names_and_dirs(works, meta):
    featured = {card.get("id") for d in meta.get("directions", [])
                for card in d.get("guide", {}).get("focus", [])}
    for w in works:
        if not (w.get("featured") or w.get("landmark") or work_id(w) in featured):
            continue
        if w.get("venue_type") == "report" and not w.get("search_name"):
            continue  # internal record labels are not necessarily public
        name = w.get("search_name", w.get("name"))
        if not name or not isinstance(name, str) or len(name.strip()) < 2 or '"' in name:
            continue
        dirs = w.get("dirs") or []
        if isinstance(dirs, str):
            dirs = [k.strip() for k in dirs.split(";") if k.strip()]
        if dirs:
            yield name.strip(), set(dirs), w.get("primary_dir") or dirs[0]


def comparison_queries(works, meta, source, limit=5):
    """Offer one strong pair per direction before filling the remaining slots."""
    pairs = []
    seen = set()
    for a,b in combinations(names_and_dirs(works, meta), 2):
        common = a[1] & b[1]
        key = frozenset([a[0].casefold(), b[0].casefold()])
        if not common or len(key) < 2 or key in seen:
            continue
        seen.add(key)
        pairs.append((a,b,common))
    used = set()
    while pairs and limit > 0:
        a,b,shared = max(pairs, key=lambda p: (bool(p[2]-used), len(p[2]), p[0][2]!=p[1][2]))
        pairs.remove((a,b,shared))
        direction = min(shared-used or shared)
        used.update(shared)
        terms = [a[0],b[0]]
        if source in ("pubmed","europepmc","arxiv"):
            probes = target_queries(dict(targets=[dict(source=source, name=s) for s in terms]))
            query = " AND ".join(q["query"] for q in probes)
        else:
            query = " ".join(terms)
        yield dict(source=source, query=query, terms=terms, strategy="comparison",
                   direction=direction, round="comparison", max=20)
        limit -= 1


def _short_label(name, explicit):
    """Free prose needs a stronger name signal than a delimited list."""
    if not 1 < len(name) <= 75 or not any(c.isalpha() for c in name) or "://" in name:
        return False
    words = name.split()
    if len(words) > 7 or name.endswith("."):
        return False
    if explicit:
        return True
    if not any(c.isupper() or c.islower() for c in name):
        return len(name) <= 18
    return (any(c.isupper() for c in name) and
            sum(not any(c.isupper() for c in word) and len(word) > 3 for word in words) == 0)


def related_names(q, rows, known):
    """Only report leads that occur in a list containing BOTH search terms."""
    terms = {s.casefold() for s in q["terms"]}
    known = terms | {s.casefold() for s in known}
    leads = []
    for r in rows:
        found = set()
        for field in ("title","abstract"):
            s = r.get(field) or ""
            # Parentheses, standalone enumerations and labelled lists.
            groups = re.findall(r"[(（]([^()（）]{3,300})[)）]", s)
            explicit = set(groups)
            groups.extend(part.strip() for part in re.split(r"[:：。!?！？\n]|\.(?:\s|$)", s)
                          if len(part) <= 300 and not re.search(r"[()（）]", part))
            for group in groups:
                names = [re.sub(r"^(?:and|or)\s+", "", n.strip(), flags=re.I)
                         for n in re.split(r"[,，、;；]|\s+(?:and|or|et|und|y)\s+|[和与及]", group)]
                if terms <= {n.casefold() for n in names}:
                    found.update(n for n in names if n.casefold() not in known
                                 and _short_label(n, group in explicit))
        if found:
            leads.append(dict(names=sorted(found), source_ids=sorted(aliases(r)), title=r.get("title"),
                              url=r.get("url")))
    return leads
