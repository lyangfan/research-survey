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


# Decision guidance is shown before work starts. Keep the shorter bilingual
# scope text in DEPTHS stable for verification of previously delivered reports.
GUIDANCE = {
    "express": (
        ("先看是否值得深入", "定向检索，以摘要为主，给出初步判断和优先阅读清单",
         "可能漏掉经典论文和反例，不能据此说“没人做过”"),
        ("Decide whether to dig deeper", "Targeted searches and abstracts give you a first answer and a reading list",
         "Landmark or contrary studies may be missed, so an empty result cannot establish novelty")),
    "quick": (
        ("初选研究路线", "多补查一轮，核读关键原文，比较主流方案",
         "小众路线和失败案例可能遗漏"),
        ("Shortlist approaches", "Add one focused search round and check key full texts to compare mainstream approaches",
         "Niche alternatives and unsuccessful attempts may be missed")),
    "standard": (
        ("准备综述或开题", "跨库多轮追踪，逐篇读入选摘要，核读核心全文",
         "其他论文的方法细节可能尚未核实"),
        ("Prepare a review or proposal", "Search across sources in several rounds and read all included abstracts and core full texts",
         "Method details in other papers may remain unchecked")),
    "deep": (
        ("确定选题或方案前核查风险", "逐篇尝试获取全文，查找反例，核对适用范围和复现条件",
         "付费全文和未公开数据仍可能限制判断"),
        ("Check risks before committing", "Seek every included full text and check contrary evidence, applicability and reproducibility",
         "Paywalls and unavailable data can still prevent verification")),
}


def choices(lang="zh"):
    en = lang == "en"
    stop = ". " if en else "。"
    result = []
    for mode, details in DEPTHS.items():
        lo, hi, _, name = details[:4]
        goal, coverage, risk = GUIDANCE[mode][int(en)]
        result.append(dict(mode=mode, name=mode.title() if en else name, minutes=[lo, hi],
                           best_for=goal, coverage=coverage, risk=risk,
                           tradeoff=stop.join((goal, coverage, risk)) + stop.rstrip()))
    return result


def option(row, lang):
    lo, hi = row["minutes"]
    unit = "min" if lang == "en" else "分钟"
    if lo >= 60:
        lo, hi = lo//60, hi//60
        unit = "h" if lang == "en" else "小时"
    name = row["name"] if lang == "en" else f'{row["name"]} ({row["mode"]})'
    return f'{name} · {lo}–{hi} {unit}  {row["tradeoff"]}'


def menu(lang="zh"):
    lines = ["Choose by the decision you need to make. Times are estimates. Deeper checks usually use more model tokens and may cost more."
             if lang == "en" else "按用途选一档。时间是估计，可能超时。深入核查通常会增加模型用量，按量计费时可能更贵。"]
    for i, row in enumerate(choices(lang), 1):
        lines.append(f'{i}. {option(row, lang)}')
    lines.append("All tiers include offline HTML with sources and gaps. You can start with Express and expand one area later."
                 if lang == "en" else "四档都交付含来源与缺口的离线 HTML。可以先选极速，再只深入一个方向。")
    return "\n".join(lines)


def selection(settings, lang):
    """Show the agreed scope even when the caller supplied a tier or time budget."""
    depth = settings["mode"] if settings["mode"] in DEPTHS else "standard"
    row = next(r for r in choices(lang) if r["mode"] == depth)
    minutes = settings["budget_minutes"]
    if lang == "en":
        label = f'{row["name"]} · {minutes} min budget'
        short = "Below the usual time range. Coverage may be limited. "
    else:
        label = f'{row["name"]} · 预算 {minutes} 分钟'
        short = "预算低于本档通常用时，覆盖可能受限。"
    return label + "  " + (short if minutes < row["minutes"][0] else "") + row["tradeoff"]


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
