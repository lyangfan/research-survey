"""Portable survey depth choices and advisory wall-clock budgets."""
import datetime as dt

# A per-request budget is not a screening or publication limit.
DEPTHS = {
    "express": (5, 10, 20, "极速", "先判断值不值得深挖，优先近期与奠基证据。只做定向追查，可能漏掉长尾或反例。",
                "Get oriented with recent and foundational evidence. Targeted searches may miss less visible or contrary findings."),
    "quick": (15, 30, 50, "快速", "比较主要路线与代表团队，定向扩展一轮。只核读重点全文，细分方向可能不全。",
              "Compare major approaches and groups with one targeted expansion. Selected full texts only, limited niche coverage."),
    "standard": (60, 120, 200, "标准", "跨库、多轮追踪，逐篇读摘要，核查关键原文与资源。适合综述，部分细节仍待全文。",
                 "Map the field across sources and rounds. Check all included abstracts and key full texts. Some details may remain open."),
    "deep": (120, 300, 500, "深度", "尽量逐篇查全文、反例与复现条件。适合选题或重要判断，耗时最高，仍受访问权限限制。",
             "Examine full texts, counterevidence and reproducibility wherever possible. Slowest and subject to access limits."),
}
PURPOSES = {"overview": ("领域概览", "Overview"), "methods": ("方法比较", "Methods"),
            "discovery": ("研究空白", "Research gaps"), "update": ("更新调研", "Update")}
LEGACY = {"methods": 250, "discovery": 300, "update": 200}
MODES = {**{k: v[2] for k, v in DEPTHS.items()}, **LEGACY}


def choices(lang="zh"):
    en = lang == "en"
    return [dict(mode=k, name=k.title() if en else row[3], minutes=list(row[:2]),
                 tradeoff=row[5 if en else 4]) for k, row in DEPTHS.items()]


def menu(lang="zh"):
    lines = ["Choose a depth. Times are targets and may vary by topic, model and access."
             if lang == "en" else "请选择调研深度。耗时为目标，随选题、模型与来源可用性变化。"]
    for i, row in enumerate(choices(lang), 1):
        lo, hi = row["minutes"]
        unit = ("min" if lang == "en" else "分钟")
        if lo >= 60:
            lo, hi = lo//60, hi//60
            unit = "h" if lang == "en" else "小时"
        name = row["name"] if lang == "en" else f'{row["name"]} ({row["mode"]})'
        lines.append(f'{i}. {name}  {lo}–{hi} {unit}  '+row["tradeoff"])
    lines.append("All include evidence, limits and offline HTML. You can expand later."
                 if lang == "en" else "四档均含可追溯证据、覆盖缺口和离线 HTML，可在原有结果上继续深入。")
    return "\n".join(lines)


def depth_for(minutes):
    """At a shared boundary prefer the tier whose full target fits."""
    for k, row in DEPTHS.items():
        if row[0] <= minutes <= row[1]:
            return k
    return next((k for k in reversed(DEPTHS) if DEPTHS[k][0] <= minutes), "express")


def configure(mode, purpose=None, minutes=None):
    if mode in LEGACY and purpose and purpose != mode:
        raise ValueError("Choose a depth with --mode and a single goal with --purpose")
    depth = mode if mode in DEPTHS else "standard"
    if minutes is not None and minutes <= 0:
        raise ValueError("--minutes must be positive")
    return dict(mode=mode, purpose=purpose or (mode if mode in LEGACY else "overview"),
                budget_minutes=minutes or DEPTHS[depth][1], started_at=dt.datetime.now().astimezone().isoformat())


def profile(plan):
    mode = plan.get("mode", "standard")
    if mode not in MODES:
        raise ValueError(f"Unknown mode {mode}")
    depth = mode if mode in DEPTHS else "standard"
    purpose = plan.get("purpose") or (mode if mode in LEGACY else "overview")
    if purpose not in PURPOSES:
        raise ValueError("Unknown purpose")
    hi = plan.get("budget_minutes", DEPTHS[depth][1])
    if type(hi) is not int or hi < 1:
        raise ValueError("budget_minutes must be a positive integer")
    return dict(depth=depth, purpose=purpose, minutes=hi, goal=PURPOSES[purpose],
                name=[DEPTHS[depth][3], depth.title()], limits=list(DEPTHS[depth][4:]))


def budget(plan, now=None):
    row = profile(plan)
    start = plan.get("started_at")
    if not start:
        return dict(row, phase="unknown")
    elapsed = int(((now or dt.datetime.now().astimezone()) - dt.datetime.fromisoformat(start)).total_seconds())
    seconds = row["minutes"] * 60
    remaining = max(0, seconds - max(0, elapsed))
    return dict(row, elapsed_seconds=max(0, elapsed), remaining_seconds=remaining,
                phase="over" if not remaining else "finish" if remaining <= seconds*.25 else
                "synthesize" if remaining <= seconds*.55 else "search")


def progress(plan):
    b = budget(plan)
    if "remaining_seconds" in b:
        left = b["remaining_seconds"]
        print(f'[budget] {b["depth"]} · {left//60}m {left%60}s left · {b["phase"]}')
        if b["phase"] != "search":
            print("Save optional leads. Finish screening, verify evidence and disclose gaps.")
    return b
