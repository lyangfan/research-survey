"""Compare a saved citing-record index with candidate titles, before inclusion decisions."""
from collections import defaultdict

from common import aliases, norm_doi, norm_pmid, norm_arxiv


def identifier(raw):
    if not isinstance(raw, (str, int)):
        raise ValueError("citation index expects string identifiers")
    for kind, normalize in (("pmid", norm_pmid), ("doi", norm_doi), ("arxiv", norm_arxiv)):
        value = normalize(raw)
        if value:
            return kind + ":" + value
    raise ValueError(f"invalid citation identifier: {raw!r}")


def coverage(index, candidates):
    """Count distinct seeds, not duplicate links. An ID alone is not a retrieved title."""
    if not isinstance(index, dict):
        raise ValueError("forward-index.json must map citing IDs to lists of cited seed IDs")
    links = defaultdict(set)
    for key, sources in index.items():
        if not isinstance(sources, list) or not sources:
            raise ValueError("expected a nonempty list of cited seeds")
        links[identifier(key)].update(identifier(x) for x in sources)
    known = {key for row in candidates if (row.get("title") or "").strip()
             for key in aliases(row)}
    shared = {k: v for k, v in links.items() if len(v) > 1}
    missing = {k: sorted(v) for k, v in shared.items() if k not in known}
    # Return a proposed plan only. Never fetch, change the main pool or infer eligibility here.
    pmids = [key.split(":", 1)[1] for key in sorted(missing) if key.startswith("pmid:")]
    queries = []
    for i in range(0, len(pmids), 50):
        batch = pmids[i:i+50]
        queries.append(dict(source="pubmed", strategy="snowball:cites", round="citation-recovery",
                            query=" OR ".join(pid+"[pmid]" for pid in batch), max=len(batch),
                            metadata_only=True))
    return dict(indexed=len(links), shared=len(shared), with_title=len(shared)-len(missing),
                missing=missing, single_seed_unmatched=len(links.keys()-shared.keys()-known),
                queries=queries)
