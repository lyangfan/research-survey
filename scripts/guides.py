"""Domain-neutral reading paths. Never invent a method, effect or claim."""
from publications import work_id


def text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}: nonempty text required")
    return value


def strings(value, label):
    if not isinstance(value, list):
        raise ValueError(f"{label}: expected a list")
    return [text(s, label) for s in value]


def make_guides(meta, works, lang):
    catalog = {}
    for w in works:
        for field in ("aliases", "affiliations"):
            if field in w:
                strings(w[field], field)
        w["journalYear"] = (str(w.get("publication_year") or "")
                            if w.get("peer") and w.get("venue_type") == "journal" else "")
    for d in meta["directions"]:
        k = d["key"]
        cfg = d.get("guide", {})
        if not isinstance(cfg, dict):
            raise ValueError(f"{k}: guide must be an object")
        related = {work_id(w): w for w in works if k in w["dirs"].split(";")}
        own = sorted((w for w in works if w["primary"] == k), key=lambda w: w["date"])
        picks, focus = {}, []
        for row in cfg.get("path", []):
            if not isinstance(row, list) or len(row) != 3:
                raise ValueError(f"{k}: guide.path requires [work, role, note]")
            ident, role, note = strings(row, "guide.path")
            if ident in picks or ident not in related or related[ident]["primary"] != k:
                raise ValueError(f"{k}: duplicate or non-primary path work {ident}")
            picks[ident] = row
        cards = cfg.get("focus", [])
        if not isinstance(cards, list) or len(cards) > 3:
            raise ValueError(f"{k}: guide.focus expects up to 3 items")
        for c in cards:
            ident = c.get("id") if isinstance(c, dict) else None
            if not isinstance(ident, str) or ident not in related or any(x["id"] == ident for x in focus):
                raise ValueError(f"{k}: duplicate or unrelated focus work {ident}")
            focus.append(dict(id=ident, steps=strings(c.get("steps", []), "steps"),
                              lead=text(c.get("lead"), "lead"), caveat=text(c.get("caveat"), "caveat")))
        featured = [w for w in own if w["featured"] or work_id(w) in picks]
        if not focus:
            pool = featured or own or list(related.values())
            for w in pool[-2:][::-1]:
                focus.append(dict(id=work_id(w), steps=[], lead=w.get("method") or "",
                                  caveat=w.get("contrib") or w.get("limitations") or ""))
        key_ids = {x["id"] for x in focus} if cards else set()
        path = []
        for w in own:
            ident = work_id(w)
            if w["featured"] or ident in picks or ident in key_ids:
                w["featured"] = True
                path.append(picks.get(ident, [ident, "代表作" if lang == "zh" else "Featured",
                                               w.get("contrib") or w.get("title") or w["name"]]))
        if len(related) == 1 and not picks:
            path = []
        catalog[k] = dict(tab=cfg.get("tab") or d.get("short") or d["name"],
                          headline=cfg.get("headline") or d.get("summary") or "",
                          focus=focus, path=path)
    if "start_direction" in meta and meta["start_direction"] not in catalog:
        raise ValueError("unknown start_direction")
    return catalog

def publication_events(meta, works, events, lang, check):
    """Show both dates for cross-year featured papers already on a survey timeline."""
    if not events or meta.get("publication_events") is False:
        return
    # Do not infer a phase for the second date, or reinterpret a non-paper source.
    present = {(e["url"], e["date"]) for e in events}
    for w in works:
        date = w.get("published_online")
        if (not date or not w["featured"] or not w["journalYear"] or date[:4] <= w["date"][:4]
                or date > check or (w["url"], date) in present):
            continue
        original = {w["url"], w.get("preprint_url")}
        if w.get("arxiv"):
            original.add("https://arxiv.org/abs/"+w["arxiv"])
        if not any((url, w["date"]) in present for url in original):
            continue
        events.append(dict(date=date, cat="期刊在线" if lang == "zh" else "Online publication",
                           title=w["name"]+" · "+(w.get("venue") or w.get("status","")),
                           desc=("首次公开于 " if lang == "zh" else "First public · ")+w["date"],
                           url=w["url"], dirs=w["dirs"]))
        present.add((w["url"],date))
