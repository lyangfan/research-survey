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


def has_title(row):
    title = (row.get("title") or "").strip()
    return (bool(title) and row.get("status") != "not_found"
            and not (title.startswith("arXiv:") and "(title not fetched" in title))


def recovery_queries(keys, strategy="snowball:cites"):
    """50 is a transport batch size. Keep every batch, including the tail."""
    pmids = [key.split(":", 1)[1] for key in keys if key.startswith("pmid:")]
    queries = []
    for i in range(0, len(pmids), 50):
        batch = pmids[i:i+50]
        queries.append(dict(source="pubmed", strategy=strategy, round="citation-recovery",
                            query=" OR ".join(pid+"[pmid]" for pid in batch), max=len(batch),
                            metadata_only=True))
    return queries


def coverage(index, candidates):
    """Count distinct seeds, not duplicate links. An ID alone is not a retrieved title."""
    if not isinstance(index, dict):
        raise ValueError("forward-index.json must map citing IDs to lists of cited seed IDs")
    links = defaultdict(set)
    for key, sources in index.items():
        if not isinstance(sources, list) or not sources:
            raise ValueError("expected a nonempty list of cited seeds")
        links[identifier(key)].update(identifier(x) for x in sources)
    known = {key for row in candidates if has_title(row) for key in aliases(row)}
    shared = {k: v for k, v in links.items() if len(v) > 1}
    missing = {k: sorted(v) for k, v in shared.items() if k not in known}
    single = {k: sorted(v) for k, v in links.items() if len(v) == 1 and k not in known}
    # Keep the original shared-only fields comparable to earlier audits.
    # Order by priority, but recover every identifier, including single-seed hits.
    return dict(indexed=len(links), shared=len(shared), with_title=len(shared)-len(missing),
                missing=missing, single_seed_unmatched=len(single), single_seed_missing=single,
                total_with_title=len(links)-len(missing)-len(single),
                queries=recovery_queries(sorted(missing)) + recovery_queries(sorted(single)))
