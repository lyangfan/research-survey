# 数据格式（Data schema）

每份综述使用独立的数据文件夹。以下说明适用于普通构建。严格构建另需代表作和证据，详见下文。`scripts/build.py <data_dir> -o survey.html` 读取以下文件；除 `meta.json` 外都可缺省（缺省的板块自动隐藏，章节编号与目录自动重排）。完整示例见 `examples/agent-science-mini/`。

```
<data_dir>/
  review.json        具名对象、逐篇资源及缺口，见 review.md
  meta.json          标题、时间范围（仅用户指定时）、方向（taxonomy）、阶段、颜色、地图设置……
  analysis.json      发现、争议、研究空白和证据来源
  works.json         代表性工作（论文/预印本/博客/产品）
  teams.json         团队/机构
  timeline.json      时间轴事件
  repos.json         开源仓库（手写字段 + github_repos.py 抓取字段；所有方向都 repo_expected=false 时可省略）
  portals.json       数据门户/数据库/在线工具（可选；check_urls.py 写入链接状态）
  narrative/
    summary.html     执行摘要（HTML 片段，可用 .kf-grid/.kf 卡片、<b id="s-works"></b> 自动填数字）
    scope.html       范围（时间范围：用户指定的范围或“未设时间限制”）、方法、计数口径
    challenges.html  开放挑战与趋势（可用 .two-col / ol.nice）
    caveats.html     注意事项与未核实项
```

日期一律 `YYYY`、`YYYY-MM` 或 `YYYY-MM-DD`；国家一律 **ISO 3166-1 alpha-2**（`US`、`CN`、`GB`…，中文名见 `scripts/countries.py`，可扩展）。

## meta.json

| 字段 | 必填 | 说明 |
|---|---|---|
| `title` | ✔ | 页面标题（`<title>`）|
| `title_html` | | 大标题 HTML，可用 `<span>` 渐变高亮 |
| `kicker` / `subtitle` | | 顶部小标签 / 副标题（HTML）。`kicker` 缺省时自动生成：有 `time_range` 显示 `RESEARCH SURVEY · 起 – 止`，没有则只显示 `RESEARCH SURVEY` |
| `lang` | | `zh-CN`（默认）或 `en`，决定界面文案；`labels` 可逐项覆盖（键见 `build.py` 的 `LABELS`）|
| `check_date` | ✔ | 资料核查日期，也是仓库活跃度的基准日 |
| `time_range` | | **仅当用户明确指定了时间范围时填写**，如 `{"start":"2024-01","end":"2026-10"}`（可只写 `start` 或 `end`）；决定柱状图横轴，`--check` 会提示落在范围外的条目。**没有默认值**：用户没指定就整个省略，表示未设时间限制，此时柱状图横轴按数据中最早到最晚年份自动确定，页面不显示时间段 |
| `period` | | `half` / `year` / `quarter`。省略时按数据跨度自动选：>6 年用 `year`，只有 1 年用 `quarter`，否则 `half` |
| `start_direction` | | 默认打开的方向键。各方向可设置 [guide](review.md) |
| `directions` | ✔ | `[{key,name,en,short,color,summary,challenges}]`；`key` 用短英文大写（`LIT`），`summary/challenges` 用纯文本。可选：`repo_expected`、`no_repo_reason`、`resources`（见下）|
| `phases` | | `[{key:"P1",title,desc}]` 时间轴阶段卡片 |
| `event_categories` | | `{类别名: 颜色}`；未列出的类别自动配色 |
| `progress_levels` | | 4 个进展等级文案（团队卡片）|
| `activity_thresholds` | | 默认 `[30,90,365]` 天 |
| `radar_countries` | | 雷达图对比的地区，默认取当前指标和方向下数量前三 |
| `repo_top_n` | | Stars 图条数，默认 30。旧版 tree_* 配置忽略 |
| `map` | | `{"resolution":"110m"|"50m","merge":{"TW":"CN"},"drop":["AQ"],"zoom":1.2,"center":[lon,lat],"geojson":"path"}` |
| `location_policy` | 有地区统计时 | 一句话说明作品归属规则与多地处理，适用于本次样本 |
| `require_location_review` | | `init` 默认开启。严格模式下开展地区统计须有口径、逐项依据和未知原因 |
| `country_names` | | 覆盖国家显示名 `{ "HK": "中国香港" }` |
| `extra_refs` | | `[{title,url,note}]` 额外参考资料（博客、新闻）|
| `footer` | | 页脚文字 |

### 没有代码仓库的方向（`directions[]` 可选字段）

湿实验/实验型方向（样本采集与组织库、动物或细胞实验、临床队列、测序数据生产等）通常不发布代码，不要为它们硬凑仓库。

| 字段 | 说明 |
|---|---|
| `repo_expected` | `false` = 该方向按惯例不发布代码仓库（默认 `true`）。别名：`"no_repo": true` 或 `"no_repo": "原因"` |
| `no_repo_reason` | 一句话原因，显示在开源板块和方向卡片上；缺省为“该方向以湿实验为主，通常不发布代码仓库。” |
| `resources` | 非代码资源 `[{name, url, kind, note}]`（`kind` 如 `数据集`、`实验方案`、`数据门户`、`生物样本库`；也可只写名称字符串）。`portals.json` 中 `dirs` 含该方向的门户会自动补进来；有 URL 的资源加入参考文献 |

效果：开源板块出现“各方向开源情况”（仓库带 `dirs` 时，每个方向显示仓库数，点击筛选表格）或“以实验为主、不发布代码仓库的方向”（仓库不带 `dirs` 时只列这些方向），无代码方向只显示说明 + 资源清单，不显示空的图表/表格条目；一个仓库都没有时板块只保留这些说明。`--check`：方向没有仓库**不报警**（无论是否标记）；`repo_expected` 不是布尔值、`resources` 缺 `name` 报 error，缺 `url` 提示；仓库的 `dirs` 指向标了 `repo_expected: false` 的方向会提示矛盾。

```json
{"key": "BIO", "name": "组织样本采集与生物样本库", "short": "样本库", "repo_expected": false,
 "no_repo_reason": "该方向以湿实验与样本采集为主，通常不发布代码仓库。",
 "resources": [{"name": "GTEx Tissue Harvesting SOP", "url": "https://…", "kind": "实验方案"},
               {"name": "dbGaP phs000424", "url": "https://…", "kind": "数据集", "note": "受控访问"}]}
```

## works.json（每条一项工作）

| 字段 | 必填 | 说明 |
|---|---|---|
| `name` | ✔ | 工作简称。别称、参与单位分别用 `aliases`、`affiliations` 字符串数组 |
| `title` | | 原文完整标题。代表作表「工作」列、国家面板里的工作列表、BibTeX 都显示它。非空时页面不显示 `name`。悬停在完整标题上时，若 `name` 与 `title` 不同，提示里带简称。`title` 为空才显示 `name` |
| `dirs` | ✔ | 方向键列表 `["IDEA","LIT"]`，**第一个为主方向**（柱状图、树图里程碑按主方向计）|
| `primary_dir` | | 可选，显式指定主方向（覆盖 `dirs` 第一个；不在 `dirs` 里时自动加入并提示）|
| `inst` | | 按统计规则确定的单位名称，未确认时留空。其他参与单位列入 `affiliations` |
| `country` | | 一个大写 ISO 两位代码。未知留空，单列且不计入已定位数量。内置名称表未收录时用 `meta.country_names` 扩展 |
| `location` | 有地区统计时 | 归属依据及核查日期，详见下方 |
| `date` | ✔ | **首次公开日期**：预印本 **v1** 日期优先（`search_biorxiv.py doi` 的 `date`），否则期刊**在线**日期（不是纸质刊期；可用 `search_crossref.py doi` 的 `date_online` 核对）|
| `status` | ✔ | 发表状态文字，如 `ICLR 2025`、`arXiv 预印本`、`Nature（2025-09-23）` |
| `peer` | ✔ | 是否同行评审（bool）|
| `venue_type` | | `journal|conference|preprint|blog|product|report`（导出 BibTeX/RIS 用）|
| `venue` | | 规范 venue 名 |
| `authors` | | **全部**作者（导出用），不要截断成 “et al.”。“Smith AB”（PubMed）、“Smith, Anna B.”、“Anna B. Smith” 均可；联盟作者写原名（如 `GTEx Consortium`），导出为单个机构作者 |
| `corporate_author` | | 字符串或列表：作为机构作者放在作者列表最前（如 `"FarmGTEx Consortium"`），已在 `authors` 中的不重复 |
| `featured` | | 主方向里程碑，导读与分类树完整保留，可单独筛选 |
| `doi` / `arxiv` | | 标识符（去重、导出、Zotero 魔棒）；已发表的工作写**正式版** DOI |
| `preprint_doi` / `preprint_url` / `preprint_date` | | 已发表工作对应的预印本（bioRxiv `10.1101/…` / `10.64898/…`、Research Square 等）及其 v1 日期；表格显示“[预印本]”链接，导出写进 note。`merge_dedup.py` 会自动填（另有 `preprint_server`、`preprint_dois`、`link_method`，可保留也可删）|
| `found_via` | 建议 | 这条工作是哪些检索策略找到的，列表：`kw:<source>`（关键词检索）、`name`（具名检索）、`snowball:refs` / `snowball:cites`、`repo-cite:<owner/repo>`、`page:<host>`、`must`（必收清单）、`manual`（手工补充）。`merge_dedup.py --works-draft` 自动带出；`build.py` 打印汇总，`recall_check.py coverage` 据此出各方向来源构成表 |
| `pmid` / `citations` | | PubMed ID / 被引数（带抓取日期写进 note）|
| `url` | ✔ | 可点击链接 |
| `contrib` | | 一句话核心贡献（中文）|
| `checked` | 建议 | 核查日期 |
| `note` / `volume` / `pages` | | 备注 / 卷 / 页码 |

### 归属依据

工作和团队各自填写 `location`。以下为格式示意，正式报告换成实际来源和日期。

```json
{"country":"BR","inst":"示例研究中心","location":{"url":"https://example.org/record","basis":"责任页第 2 页列出发布机构及所在城市","checked":"2025-11-30"}}
```

```json
{"country":"","location":{"basis":"作者同时列出两地机构，无法唯一归属","checked":"2025-11-30"}}
```

- `basis` 为非空文字，`checked` 为实际日历日期。填报地区时须有 `url`（HTTP 或 HTTPS），作品须有 `inst`。未定位时也可附查过的来源。`work_ids` 只用于团队，填写唯一且存在的工作 ID 数组。
- 新项目开始填写口径、地区或归属依据后，`--strict` 会检查每项研究和团队的记录。整个项目无地区统计时可省略这些字段。旧项目缺少 `require_location_review` 时兼容原有标注，缺依据的地区会显式提示。迁移时补齐记录并开启核查，旧标签 `stat_teams`、`stat_countries` 改用 `stat_located`、`stat_regions`。
- `audit`、`reconcile`、`check` 和 `build` 输出 `out/geography.json` 和 `out/affiliations.csv`。`sourced` 表示已填写归属来源，`reported` 表示缺来源的旧标注，`unassigned` 为未定位。程序检查字段和关联，来源的内容及其是否支持归属要由调研者逐项核实。

## teams.json

| 字段 | 必填 | 说明 |
|---|---|---|
| `name` | ✔ | 团队名（实验室/公司/课题组）|
| `country` | | 团队实际工作地代码，未知可留空，独立于工作统计 |
| `location` | 有地区统计时 | 团队自身的归属依据或未定位说明 |
| `work_ids` | | 经核对的收录工作 ID 列表，用于打开原文详情 |
| `region` | | 显示用地区（如 `中国（香港）`），缺省用国家中文名 |
| `type` | ✔ | 高校 / 企业 / 企业研究院 / 创业公司 / 非营利研究机构 / 政府/国家实验室 … |
| `dirs` | ✔ | 方向键列表 |
| `works` | | 历史代表作文本（字符串或列表），仅作展示|
| `progress` | ✔ | 1–4 进展等级 |
| `ach` | | 主要进展（有来源的事实）|
| `url` | | 团队主页 |

## portals.json（可选：数据门户、数据库、在线工具）

与 `repos.json` 分开：门户不是代码仓库，没有 stars，但对数据驱动的领域（如 GTEx Portal、eQTL Catalogue、各物种 FarmGTEx 站点）是核心资源。存在且非空时页面显示“数据门户与资源”板块，并把门户加入参考文献。

| 字段 | 必填 | 说明 |
|---|---|---|
| `name` / `url` | ✔ | 名称 / 链接 |
| `kind` | | 类型，如 `数据门户`、`数据库`、`在线工具`、`浏览器`、`联盟网站`（用于筛选标签）|
| `org` | | 维护机构 |
| `scope` | | 覆盖范围/提供的数据（物种、组织、样本数、数据类型）|
| `access` | | 访问方式与许可（网页浏览、下载、需申请 dbGaP/AnVIL 等）|
| `dirs` / `launched` / `works` / `desc` / `note` | | 方向键 / 上线时间或版本 / 相关代表作 / 说明 / 备注 |
| `url_status` / `url_http` / `url_checked` | | 由 `check_urls.py <data_dir> --only portals --write` 写入：`ok` / `blocked`（拒绝脚本，需人工看）/ `dead`；页面显示为 ✓ / ? / ✗ |

## timeline.json

`[{date, phase, cat, title, desc, url}]`，`phase` 对应 `meta.phases[].key`，`cat` 对应 `meta.event_categories`。

## repos.json

手写字段：`repo`（owner/name）、`cat`、`dirs`（可选，方向键列表；有了它开源板块按方向统计仓库数并可按方向筛选，未知方向报 error）、`what`（做什么）、`arch`（架构/组件）、`run`（如何运行）、`deps`（依赖）、`lim`（局限）、`license_note`（人工核对后的许可证说明，优先于抓取值）、`exclude`（true 则不展示）、`stable`（true = 功能完备、刻意低频更新的成熟工具：超过停滞阈值时表格显示“成熟稳定（低频更新）”而不是“停滞”）。

抓取字段（`github_repos.py` 写入，保留手写字段）：`canonical`、`stars`、`forks`、`license`、`pushed_at`、`last_commit`、`release:{tag,date}`、`archived`、`description`、`fetched_at`、`fetch_method`（`api` 或 `html+atom`）。

## 候选记录（JSONL，检索脚本的输出）

`{source,title,authors,date,venue,doi,arxiv,pmid,url,abstract,citations,checked,...}` —— 生命科学脚本另有 `affiliation`、`country_guess`（仅提示，需人工确认）、`mesh`、`date_print`/`date_epub`；`merge_dedup.py` 合并后再加 `sources`、`status_guess`、`venue_guess`、`found_via`，以及预印本合并字段 `preprint_doi`/`preprint_url`/`preprint_date`/`preprint_server`/`preprint_dois`/`link_method`（疑似未合并的在 `possible_published`）。Crossref 记录有 `is_preprint_of`/`has_preprint`，bioRxiv `doi` 模式有 `date_v1`/`date_latest`/`versions`/`published`，Europe PMC 有 `published_pmid`/`preprint_epmc_ids`，`snowball.py` 输出有 `seeds`/`seed_count`，OpenAlex 的 Crossref 回退记录有 `fallback_for`。

## 核查与引用字段

旧数据可按原格式普通构建。`survey.py check DATA --strict` 用于交付前检查。严格模式要求非空的代表作、来源记录、作者、贡献、核查日期、明确状态和至少一条有依据的发现。相关命令见[完整流程](workflow.md)。

- `id` 建议为稳定的字符串。未提供时使用去重键，补录 DOI 时键可能改变。`cites` 和 `builds_on` 分别是引用和方法继承的目标 ID 列表，`datasets` 是数据集名列表。核对 `out/citation-proposals.json` 后才写入成稿。比较视图可填写 `method`、`requirements`、`strengths`、`limitations`、`use_case` 和 `conditions`。
- 未公开的调研材料可使用 `venue_type: "report"`，以 `date` 记录材料落款日，省略 `first_public_date`，说明材料来源、访问限制与日期口径。不得把未公开材料标为已发表。
- 公开文献的 `date` 与 `first_public_date` 同义，同时存在时须一致。`preprint_date` 取 v1，`published_online` 取正式版在线日期。`publication_year` 使用所引用版本的年份，例如预印本 2024 年首发、会议 2025 年收录，时间轴用 2024 年，引用会议版用 2025 年。`retrieved_at` 记录获取时间。`checked` 或 `checked_at` 是复核日期，精确到日。草稿中的待办提示应在实际核查后处理。
- `verification` 可以是 `published_verified`、`accepted_verified`、`preprint`、`reported`、`unverified`、`corrected` 或 `retracted`。正式发表或录用需 `peer: true` 并提供 `verification_url`。勘误、撤稿也要附核实链接。撤稿不得支持结论。`review_alerts` 提示勘误等风险。复核结果按[筛选与版本复核](review.md#筛选与版本复核)记入 `review.json` 的 `changes`。旧的 `alert_resolution` 文字可保留作说明，不能代替逐条复核。
- 新项目每条工作填 `reading_depth`，取 `metadata`、`abstract`、`excerpt`（读了全文中的部分章节）、`full_text` 或 `official`（官方材料）。预印本另填 `version_check`，含 `url`、`checked` 和 `note`。记录已核实的正式版时保留原版本标识。

## analysis.json

```json
{
  "claims": [{
    "text": "该基准考察竞赛任务的完成情况",
    "summary": "解释任务范围与结果适用条件。",
    "evidence": [{
      "work": "mle",
      "finding": "基准采用 Kaggle 竞赛任务。",
      "locator": "Abstract",
      "level": "abstract",
      "stance": "support"
    }]
  }],
  "debates": [],
  "gaps": []
}
```

`work` 引用 `works.json` 中的工作。`level` 取 `metadata`、`abstract`、`full_text`、`official`，`locator` 记录摘要、段落、图表或页码。`url` 可直接定位原文，缺省时使用文献链接。`stance` 取 `support`、`challenge` 或 `context`。争议与空白使用相同结构，争议须有支持和质疑两种证据。可补充 `conditions`、`risk`、`resources`、`limitations`、`next_step`。详见[示例](../examples/agent-science-mini/analysis.json)。

有筛选表时，构建会自动计算 `flow`，无需手填。若已填写，须与当前筛选一致。复核 `out/flow.json` 中的 `retrieved`、`unique`、`screened`、`excluded`、`included`、`pending`、`unexplained` 和 `incomplete`。来源未完成、筛选未决或缺排除理由时先补查。无法恢复历史检索记录时省略该对象并说明局限。

### 怎样选重点与画图

从 `claims`、`debates`、`gaps` 合选 1–3 条能改变读者判断的重点。优先回答用户最关心的问题、最容易误读的差异、仍影响决策的未知。每条只传达一个信息，保留会改变解读的前提。按阅读顺序排，避免与摘要逐句重复。没有明确排序的旧项目按原顺序展示前三条，不自动推断重要性。其余条目默认折叠，标题仍要让读者知道点开能看到什么。

- `text` 是加粗的短标题，`summary` 用一两句给出关键证据及边界。重点条目添加 `focus`，其中 `order` 取 1、2、3，跨组唯一。可选 `label` 标示阅读角度，`emphasis` 是 `summary` 中要加粗的原文片段。全部填纯文本。
- 只有一条文字判断也可以作为重点。此时省略图，在 `conditions`、`limitations` 中各写一句最关键的条件或限制。定性访谈可以并列研究情境与相反案例，历史研究可以写适用时期与史料缺口。没有共同尺度的结果不按文献数、支持票数或主观置信度画条形图。
- 数值图直接写在重点条目中提供数字的那条 `evidence` 里。每个重点最多一张图，保留原文定位、版本和阅读层级。先确认各行来自同一来源，研究对象、分母、时间窗、测量和评估口径可比。若有关键差异，在章首明说。差异使比较失效时改用文字。涉及负数、区间估计、不同基线或必须同时展示误差时，用文字保留方向和不确定性。
- 例如生物学优先核对物种、群体与终点，算法比较核对数据划分和预算，工程测量核对单位与工况，社会科学区分相关和因果。不能隐藏反证，不能从摘要补猜缺失数值。

下例仅演示字段，假设 `demo` 在同一任务、同一设备下报告两组耗时。数字为示意值。

```json
{
  "text": "小批量任务中，方案乙耗时更短",
  "summary": "同一设备上耗时从 120 ms 降至 85 ms。尚未评估大批量任务。",
  "focus": {"order": 1, "label": "运行耗时", "emphasis": "85 ms"},
  "evidence": [{
    "work": "demo", "level": "full_text", "locator": "Table 2",
    "finding": "批量为 8 时，甲和乙的中位耗时分别为 120 ms 和 85 ms。",
    "chart": {
      "metric": "中位耗时", "unit": "ms",
      "rows": [["方案甲", 120], ["方案乙", 85]], "highlight": "方案乙"
    }
  }]
}
```

| 图中数值 | 填写规则 | 比例尺 |
|---|---|---|
| 百分比 | `"unit": "%"`，数值 0–100，例如 8.5 表示 8.5% | 固定 0–100% |
| 共同分母的计数 | 填 `"total": 50`，不填 `unit`，各行取 0 到分母之间的整数 | 显示分子和分母，分母不超过 50 时一格代表一个计数 |
| 同单位的非负测量值 | `unit` 填原始单位，例如 `ms`，至少两行，零点应有实际意义 | 从零到图中最大值，标明单位 |

每张图最多 4 行，标签不能重复。可选 `highlight` 指定需强调的行名，若要提示风险可加 `"caution": true`。颜色不代表显著性。脚本只校验结构和取值，作者仍需逐项核对原文与可比性。PDF 复核会保留受影响条目的排序，撤下其图表、标签和局部加粗，按[全文补充流程](fulltext.md)核对后再编排。
