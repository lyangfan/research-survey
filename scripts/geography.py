"""Audit editorial location claims without inferring a site from a name or a team."""
import csv
import json
import re
from collections import Counter
from pathlib import Path

from countries import COUNTRIES
from publications import valid_date, web_url, work_id


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def geography(meta, works, teams):
    """One assignment per work. Profiles have their own denominator and sources."""
    required = meta.get("require_location_review", False)
    policy = meta.get("location_policy", "")
    names = meta.get("country_names", {})
    if not isinstance(required, bool) or not isinstance(policy, str):
        raise ValueError("require_location_review must be boolean and location_policy must be text")
    if not isinstance(names, dict) or any(not re.fullmatch("[A-Z]{2}", k) or not _text(v)
                                          for k, v in names.items()):
        raise ValueError("country_names must map two-letter codes to display names")
    ids = Counter(work_id(w) for w in works)
    rows, issues, warnings = [], [], []
    claims = policy.strip() or any(r.get("country") or r.get("location") for r in [*works, *teams])
    if claims and not policy.strip():
        (issues if required else warnings).append("Describe the assignment rule in meta.location_policy")
    for kind, items in (("work", works), ("team", teams)):
        for i, item in enumerate(items):
            tag = f"{kind}s[{i}] {item.get('name', '')}"
            country = item.get("country", "")
            if not isinstance(country, str) or (country and not re.fullmatch("[A-Z]{2}", country)):
                raise ValueError(f"{tag}: country must be a two-letter uppercase code or empty")
            if country and country not in COUNTRIES and country not in names:
                (issues if required else warnings).append(f"{tag}: check {country} and add meta.country_names")
            if kind == "work" and not isinstance(item.get("inst", ""), str):
                raise ValueError(f"{tag}: inst must be text")
            loc = item.get("location", {})
            if not isinstance(loc, dict):
                raise ValueError(f"{tag}: location must be an object")
            url, basis, date = (loc.get(key, "") for key in ("url", "basis", "checked"))
            if loc:
                if not _text(basis) or not valid_date(date, full=True):
                    raise ValueError(f"{tag}: location requires basis and checked (YYYY-MM-DD)")
                if not isinstance(url, str) or ((country or url) and (not web_url(url) or re.search(r"\s", url))):
                    raise ValueError(f"{tag}: location.url must be a public HTTP(S) source")
                if country and kind == "work" and not _text(item.get("inst")):
                    raise ValueError(f"{tag}: attributed work requires inst")
            elif required and claims:
                issues.append(f"{tag}: supply location evidence or record why the site is unknown")
            links = item.get("work_ids", []) if kind == "team" else []
            if (not isinstance(links, list) or any(not _text(k) or ids[k] != 1 for k in links)
                    or len(set(links)) != len(links)):
                raise ValueError(f"{tag}: work_ids must be distinct, unambiguous IDs of included works")
            rows.append(dict(kind=kind, id=work_id(item) if kind == "work" else "",
                             name=item.get("name", ""), title=item.get("title", ""),
                             inst=item.get("inst", ""), country=country,
                             status=("sourced" if loc else "reported") if country else "unassigned",
                             basis=basis, url=url, checked=date, work_ids=links))
    result = dict(policy=policy, issues=issues, warnings=warnings, rows=rows)
    for kind in ("work", "team"):
        group = [r for r in rows if r["kind"] == kind]
        counts = Counter(r["country"] for r in group if r["country"])
        statuses = Counter(r["status"] for r in group)
        result[kind] = dict(total=len(group), assigned=sum(counts.values()), regions=len(counts),
                            counts=dict(counts.most_common()), sourced=statuses["sourced"],
                            reported=statuses["reported"], unassigned=statuses["unassigned"])
        if statuses["reported"]:
            warnings.append(f'{statuses["reported"]} {kind} location(s) without evidence. See out/affiliations.csv')
    result["regions_without_profiles"] = sorted(set(result["work"]["counts"]) - set(result["team"]["counts"]))
    return result


def write_geography(root, report):
    out = Path(root)/"out"
    out.mkdir(exist_ok=True)
    summary = {k: v for k, v in report.items() if k != "rows"}
    (out/"geography.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    with (out/"affiliations.csv").open("w", encoding="utf-8-sig", newline="") as f:
        keys = ["kind", "id", "name", "title", "inst", "country", "status", "basis", "url", "checked", "work_ids"]
        writer = csv.writer(f)
        writer.writerow(keys)
        for row in report["rows"]:
            values = [" | ".join(row[k]) if k == "work_ids" else str(row[k]) for k in keys]
            writer.writerow(["'"+v if v.lstrip().startswith(("=", "+", "-", "@")) else v for v in values])
    w = report["work"]
    print(f"[geography] {w['assigned']}/{w['total']} works assigned across {w['regions']} regions, "
          f"{w['unassigned']} unknown, {w['reported']} without evidence. See out/affiliations.csv")
