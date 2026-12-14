# research-survey-html · 从文献检索到交互式综述

把一个研究问题整理成**可离线阅读、能逐条核查的 HTML 报告**。先看关键结论，再点开论文、证据位置和适用条件。可以在支持 `SKILL.md` 的工具里对话使用，也可以用 Python 分步执行。

[安装与对话](#安装与对话) · [离线示例](#打开第一份报告) · [命令行](#开始自己的调研) · [补充原文](#让用户补充关键原文) · [实测记录](benchmarks/README.md#极速档实测) · [English](#english)

## 这次调研要帮你做什么决定？

**只给主题时，Agent 会先列出四档，等你回复编号或时长再检索。** 已指定档位或时长时，会简要说明本次能核实什么、哪些判断还缺证据，然后直接开始。

| 档位 | 预计用时 | 适合做什么 | 会查到哪一步 | 仍需留意 |
|---|---|---|---|---|
| **1 极速** `express` | 5–10 分钟 | 判断是否值得深入 | 定向检索，以摘要为主，给出初步判断和优先阅读清单 | 可能漏掉经典论文和反例。**不能据此认定“没人做过”** |
| **2 快速** `quick` | 15–30 分钟 | 初选研究路线 | 多补查一轮，核读关键原文，比较主流方案 | 小众路线和失败案例可能遗漏 |
| **3 标准** `standard` | 1–2 小时 | 准备综述或开题 | 跨库多轮追踪，逐篇读入选摘要，核读核心全文 | 其他论文的方法细节可能尚未核实 |
| **4 深度** `deep` | 2–5 小时 | 确定选题或方案前核查风险 | 逐篇尝试获取全文，核对反例、适用范围和复现条件 | 付费全文和未公开数据仍可能限制判断 |

四档都提供来源、覆盖缺口、离线 HTML 和补读入口。**时间是估计值**，选题范围、模型速度和接口限流都可能导致超时。深入核查通常增加模型用量，按量计费时可能更贵。任何一档都无法保证查全。

> **不知道怎么选？** 先选极速看方向。如果结果要用于开题，建议从标准档开始。读完后可以只对一个方向继续深挖，原稿会保留。未经要求不会自动升级。

[四个领域的极速复测](benchmarks/README.md#极速档实测)用 OpenCode 和 DeepSeek Flash 完成。耗时中位数为 **8 分 43 秒**，其中一组超过 10 分钟，另一组漏掉了预先选定的经典论文。

## 安装与对话

选择一个目标目录，把完整技能放入 `research-survey-html/`，确保其下直接包含 [SKILL.md](SKILL.md)、`survey.py`、`scripts/` 和 `references/`。运行流程需要 Python 3.9+、可写的项目目录，在线检索还需要访问相应来源。

```bash
# 以下命令任选一条，安装默认分支
# OpenCode 当前项目
git clone https://github.com/lyangfan/research-survey .opencode/skills/research-survey-html
# Codex 全局
git clone https://github.com/lyangfan/research-survey ~/.agents/skills/research-survey-html
# Cursor 全局
git clone https://github.com/lyangfan/research-survey ~/.cursor/skills/research-survey-html
# Claude Code 全局
git clone https://github.com/lyangfan/research-survey ~/.claude/skills/research-survey-html
```

预览未合并的改动时，使用对应分支的 ZIP，解压后按上面的目录结构放置。宿主无法自动发现技能时，可以让 Agent 直接阅读该目录的 `SKILL.md`。选档支持纯文本，无需按钮或子代理。

**试试这三种问法**

- **先看选项**　“用 research-survey-html 调研城市绿地与鸟类多样性的关系。” 等菜单出现后回复 `1` 到 `4`。
- **限定预算**　“我有 20 分钟，帮我比较不同的城市热岛测量方法。” 这会选择快速档，保留 20 分钟预算。
- **接着查**　“基于上份报告，只把遥感测量这个方向查到深度，重点核对不同季节的结果是否可比。”

调研时长和论文发表年份分开设置。“2023 年以来”只限定论文范围。未指定年份时不加日期过滤。

## 打开第一份报告

在仓库根目录使用 Python 3.9+。以下命令只需要标准库，不联网。

```bash
python survey.py build examples/agent-science-mini --strict --offline --no-map
python survey.py verify-report examples/agent-science-mini --offline --no-map
```

打开 `examples/agent-science-mini/out/survey.html`。先读加粗判断和图表，点“查看证据”核对原文定位、反证和限制。打印时自动展开。按 `/` 搜索，勾选论文对比方法与局限，或导出当前筛选结果。右上角可切换中英文界面、深浅色或打印。正文保留作者使用的语言。首次构建如需地图，去掉 `--offline --no-map` 或用 `--offline --world 世界地图.geojson` 指定本地文件。

![离线报告示例，展示 10 项关于 AI 智能体与自主科学发现的工作](docs/preview.png)

## 方向导读和逐篇资源核查

按方向浏览核心结论，点简称回看证据，点题名打开原文。分类树保留全部里程碑，交叉工作单列。单篇无需对比，非论文材料可使用记录年。

在 `plan.json` 用 `targets` 逐名检索并标记别称。用 `review.json` 记录对象去向、每篇论文的资源、声明出处与限制。严格检查会列出未解释的资源链接。可用资源包括代码、数据、材料、协议和档案。详见[覆盖核查与方向导读](references/review.md)。

## 检索和年份核对

每档都逐条筛选已取回、去重后的候选。排名只影响阅读顺序。各档的单次查询预算会影响取回范围，报告会说明剩余缺口。前后向引文追踪默认继续翻页，保留只关联一篇种子论文的记录。合并后用 `reconcile` 检查全部已知标识的题名覆盖与检索截断。未解决的缺口会阻止相应方向被判为饱和。详见[截断核查](references/review.md#截断核查)。

中文主题可补充英文排序词。寻找指定论文时，可追加标题、数字变体和文献类型查询。HTML 的文献表可按首发、期刊卷期和引用年份分别筛选，分析时会列出跨年记录。详见[工作流](references/workflow.md)和[多领域测试方法与结果](benchmarks/README.md)。

## 让用户补充关键原文

当摘要无法支持关键判断时，Agent 在初版中列出需要查阅的论文，直接提供 DOI、原文入口和待核对的问题。用户可以分批把有权分享的 PDF 发回对话，或在支持本地文件的环境中提供路径。首页的“待补全文”可复制 DOI、查看关联结论、下载 CSV。公开入口与查询失败会分别列出，均不进入用户的下载清单。离线页面不会上传文件。

```bash
python survey.py request DATA
python survey.py receive DATA --files one.pdf two.pdf
# Agent 阅读原文并填写私有复核表
python survey.py revise DATA --review DATA/.survey/fulltext/checked.json --offline --no-map
```

允许外查时加 `request DATA --discover` 按 DOI 查公开入口。用户指定本地 Zotero 时，可用 `request DATA --zotero --offline` 只读检查附件。`receive --files` 支持文件夹。公开入口或预印本都需核实版本。

PDF 解析可选用 Poppler `pdftotext` 或 `python -m pip install pypdf`。核实后另存修订版，可在证据卡片展开“全文复核”查看变化与 PDF 页码。[完整交互和复核表说明](references/fulltext.md)

## 开始自己的调研

在技能根目录运行命令。**深度和目的可以自由组合**。用 `--mode` 选深度，或用 `--minutes` 给出实际时间预算。用 `--purpose` 选领域概览 `overview`、方法比较 `methods`、研究空白 `discovery` 或追踪进展 `update`。继续已有项目时还需用 `update` 或 `expand`。

```bash
python survey.py modes
python survey.py modes --lang en --json
```

终端中 `init` 未指定档位和预算时会提示输入编号。无交互时显示菜单并返回退出码 `2`，不创建项目。接入其他工具时，可分别展示 `best_for`、`coverage`、`risk`，或直接展示 `tradeoff`。[选档与时间预算](references/workflow.md#选择模式)

### 极速与快速

以下示例会联网。将 `--minutes 8` 改为 `--minutes 20` 即可按快速档开始。预算包含检索、阅读、写作和交付，耗尽后不会强制中断在途请求。`init --lookup` 会直接执行检索、去重并列出候选标题。若只想先建项目，去掉所有 `--lookup`，编辑 `plan.json` 后再执行 `run`。

```bash
python survey.py init green-space --topic "城市绿地与鸟类多样性" --minutes 8 --purpose overview \
  --lookup 'pubmed="urban green space"[tiab] AND bird*[tiab]' \
  --lookup 'europepmc=TITLE_ABS:"urban parks" AND TITLE_ABS:"bird diversity"'
python survey.py budget green-space
# 读完标题后按实际编号分批读摘要，下面的编号仅作示例
python survey.py packet green-space --ids 1 2
```

由研究者或 Agent 按[限时流程](references/brief.md)审阅全部候选，填写 `green-space/brief.json`，记录纳入依据、摘要原句、排除理由、结论和缺口。快速档再做一轮定向补查，在编写筛选决定前确认候选清单已更新。若有关键方法、项目或作者要逐名查找，在 `plan.json` 登记 `targets` 并检索，随后在 `brief.json` 标明结果。确实不适用时，在 `brief.json` 的 `no_targets_reason` 说明原因。

```bash
python survey.py compose green-space
# 查看 green-space/out/reconciliation.json，核查勘误、正式版本、配套资源及关键原文，处理未决项
python survey.py deliver green-space --offline --no-map
```

`deliver` 依次执行严格审计、报告构建、引用导出和回读。打开 `green-space/out/survey.html` 查看结果。若候选清单变化或摘要引文无法定位，需要先核对来源与筛选决定。[如何核查证据](references/review.md#筛选与版本复核)

### 标准与深度

```bash
python survey.py init my-survey --topic "single-cell foundation models" --domain life --mode standard --purpose overview
# 在 my-survey 内填写方向、检索式、种子和事先列好的 must_include.tsv
python survey.py verify my-survey
python survey.py run my-survey --rounds 1
# 在 screening.csv 逐条填写 include、dirs、featured 与排除理由
python survey.py draft my-survey
# 核查草稿的作者、日期、状态和贡献，整理为 works.json
python survey.py analyze my-survey
# 初稿标出代表作后，核查同时讨论两项工作的文献
python survey.py comparisons my-survey --probe pubmed
python survey.py audit my-survey
# 根据原文和审计结果填写 review.json、方向导读、analysis.json 与 narrative/
python survey.py deliver my-survey --offline --no-map
```

深度档将 `--mode standard` 换为 `--mode deep`，逐篇尝试核读全文，记录实际阅读层级。`--rounds 1` 只增加一轮自动扩展，仍须按覆盖缺口继续追查。

[通用调研说明](references/general.md) · [完整流程与检索计划](references/workflow.md) · [数据格式](references/data-schema.md) · [质量检查](references/quality-checklist.md) · [评测样本](benchmarks/)

- **从不同入口发现文献**。支持多库检索、概念扩展、引文追踪、仓库与门户线索、Zotero 导出的 CSL JSON 和 RIS。查询可断点续跑，异常或降级结果单独标记。标题与摘要可用 TF-IDF 或自备向量排序。
- **保留判断依据**。首发日期和正式引用年份分别记录。每条发现可关联多篇证据，争议同时列出支持与质疑。严格模式检查来源、定位、状态和引用关系。原文解读和纳入决定仍需核查。
- **核对交付物**。按[筛选与版本复核](references/review.md#筛选与版本复核)处理排除记录中的更正、撤稿和版本线索，逐篇记录阅读层级与核查来源。`verify-report` 离线回读报告数据、审计表和已确认的补读文件，发现差异时返回非零，保留原件。
- **复查结果**。`audit` 按来源和方向检查覆盖与连续检索轮次。`update` 将新候选、元数据变化和受影响的结论写入独立审阅页，保留已审定报告。`benchmark` 可使用独立标注集评测。

已有数据目录可以直接执行 `python survey.py analyze 目录` 或 `python survey.py build 目录`。参照[示例](examples/agent-science-mini/)补齐核查状态、引用年份和证据后再使用 `--strict`。如需重跑检索或更新，请根据当时的检索记录补建 `plan.json`。

### 只深入一个方向

在新目录中复用已核对的检索批次、筛选决定和已审定的补读结论，保留原报告。`--focus` 记录想追查的问题，研究者或 Agent 仍需补充相应的检索式。

```bash
python survey.py expand green-space --to green-space-review --mode standard --focus "季节差异"
# 在 green-space-review/plan.json 中追加查询，再执行检索
python survey.py run green-space-review
```

对照 `out/continuation.json` 与 `screening.next.csv`，逐条审阅新增或变化的候选，检查未重现的记录，再修订受影响的结论。仅有 HTML 时无法恢复原始检索批次，请保留本地项目目录。[增量扩展与交付](references/workflow.md#增量扩展)

## 目录结构

```
SKILL.md                  Agent Skill 主文件（中文流程）
survey.py                 计划、检索、筛选、审计、分析、更新、评测和构建的统一入口
benchmarks/               跨领域测试、离线矩阵与评测样本
tests/                    标准库单元测试与 Playwright 交互测试
references/               检索流程、数据格式、分类与地区、资源核查、构建和验证
scripts/
  pacing.py  brief.py  continuation.py  选档与预算、批量审阅、增量扩展
  build.py                数据目录 -> 单个自包含 HTML（内联 ECharts + 地图 + 数据）
  template.html           页面骨架与 ECharts 交互
  reader.css  reader.js  edition.js   视觉主题、证据详情、图谱、比较与筛选导出
  discovery.py  library.py  publications.py  audit.py  benchmark.py
  screenshot.py           Playwright 截图与渲染检查（自带/缓存/系统浏览器，找不到自动安装；截全部板块并分段）
  search_arxiv.py  search_s2.py  search_openalex.py  search_crossref.py
  search_biorxiv.py  search_pubmed.py  search_europepmc.py
  snowball.py             引文滚雪球（refs/cites，Europe PMC/Crossref 免 key → S2 → OpenAlex）+ 门户页/仓库 “cite us” 的 DOI 提取
  recall_check.py         必收清单核实、各策略召回率、分方向饱和度、来源构成表
  merge_dedup.py  export_bibtex.py  github_repos.py  check_urls.py
  common.py  countries.py
  vendor/echarts.min.js   Apache ECharts 5.6.0（Apache-2.0，附 LICENSE/NOTICE）
examples/agent-science-mini/   示例数据集（真实条目）
docs/preview.png
CHANGELOG.md
```

<details>
<summary>单独调用底层脚本（含检索、去重、引文追踪和构建示例）</summary>

```bash
git clone https://github.com/lyangfan/research-survey && cd research-survey
pip install -r requirements.txt && python -m playwright install chromium   # 仅截图需要

# 1) 构建示例
python scripts/build.py examples/agent-science-mini -o out/agent-science-mini.html
python scripts/screenshot.py out/agent-science-mini.html --outdir out/screens   # 自动使用 Playwright Chromium 或系统 Chrome（也可 --chrome PATH）
python scripts/export_bibtex.py examples/agent-science-mini --out out/references

# 2) 自己的主题：检索 -> 去重筛选 -> 填数据 -> 构建
#    日期参数（--from/--to、--year）都是可选的，不传就不做日期过滤；下面的日期只是“用户指定了 2023 年以来”时的写法
# 按需在环境中配置 SURVEY_MAILTO、S2_API_KEY、OPENALEX_API_KEY、GITHUB_TOKEN
export SURVEY_QUERY_LOG=search_log.tsv
python scripts/search_arxiv.py --query 'abs:"foundation model" AND abs:"single-cell"' --from 2023-01-01 --max 300 --out cand_arxiv.jsonl
python scripts/search_s2.py search "single-cell foundation model" --year 2023- --max 300 --out cand_s2.jsonl
python scripts/search_europepmc.py search '"single-cell" AND "foundation model"' --preprints --from 2023-01-01 --out cand_ppr.jsonl   # bioRxiv/medRxiv 关键词检索
#    生命科学主题：PubMed（按相关性分页 + 摘要 + 总命中数）与 Europe PMC
python scripts/search_pubmed.py '"single-cell"[tiab] AND "foundation model"[tiab]' --from 2023/01/01 --max 500 --out cand_pm.jsonl
#    不要只靠关键词：先写必收清单并核实，再做具名检索、滚雪球、仓库挖掘，最后量化召回率（references/literature-search.md §1b）
python scripts/recall_check.py verify must_include.tsv --out must_verified.tsv --jsonl cand_must.jsonl
python scripts/search_europepmc.py search 'TITLE:"scGPT"' --sort "CITED desc" --max 50 --out name_scgpt.jsonl
python scripts/snowball.py refs 10.1038/s41592-024-02201-0 --out sb_refs.jsonl          # 以里程碑/综述为种子做后向滚雪球
python scripts/snowball.py repo-cites bowang-lab/scGPT --out sb_repo.jsonl
python scripts/merge_dedup.py cand_*.jsonl name_*.jsonl sb_*.jsonl --found-via 'name_*=name' --out candidates.jsonl --csv screening.csv
python scripts/recall_check.py recall --must must_verified.tsv --pool keyword='cand_pm.jsonl,cand_ppr.jsonl' --pool names='name_*.jsonl' --pool snowball='sb_*.jsonl'
#   在 screening.csv 里填 include=1 和 dirs（第一个为主方向），然后初始化一个空项目
python survey.py init my-survey --topic "single-cell foundation models" --domain life --mode standard
python scripts/merge_dedup.py candidates.jsonl --screened screening.csv --works-draft my-survey/works_draft.json
#   参考 examples/agent-science-mini 核实草稿，补全 meta/works/analysis/teams/timeline/repos/narrative
python scripts/github_repos.py my-survey/repos.json                 # 追加单个仓库：--add owner/name --dirs KEY --what "…"
python scripts/check_urls.py my-survey --only portals --write        # 可选：数据门户链接存活检查
python scripts/build.py my-survey --check && python scripts/build.py my-survey -o out/my-survey.html
python scripts/screenshot.py out/my-survey.html --outdir out/screens
```

示例中的 `--max` 只控制单次查询量。根据来源总数检查截断，保留检索记录，逐条筛选已取回的候选。检索、去重、导出与构建脚本只依赖 **Python 3.9+ 标准库**。截图需要 `playwright`。

</details>

## 数据格式

[完整字段与约束](references/data-schema.md) · [批量审阅格式](references/brief.md)

| 文件 | 每条记录的关键字段 |
|---|---|
| `plan.json` | `topic`、`mode`、`purpose`、`budget_minutes`、`queries`、`targets` |
| `meta.json` | `title`、`check_date`、`time_range`（可选，仅用户指定时间范围时填写）、`directions[{key,name,en,short,color,summary,challenges,guide, repo_expected, no_repo_reason, resources}]`（湿实验等无代码方向设 `repo_expected: false`）、`phases`、`event_categories`、`map{resolution,merge}`、`extra_refs` |
| `works.json` | `name`（简称，不是标题切片）、`title`（表内显示的完整标题）、`dirs[]`（首个为主方向）、`primary_dir`（可选）、`featured`（主方向里程碑）、`found_via`（检索来源策略）、`inst`、`country`（ISO2）、`location`（归属依据）、`date`（首次公开日期）、`status`、`peer`、`venue_type`、`authors`（全部作者）、`corporate_author`、`doi`、`preprint_doi`/`preprint_date`、`arxiv`、`url`、`contrib`、`checked` |
| `analysis.json` | `claims`、`debates`、`gaps` 与对应的证据列表，选填 `flow`，用 [`focus` 和 `chart`](references/data-schema.md#怎样选重点与画图)选出重点并展示可比数据，使用 `works[].id` 引用每篇工作 |
| `teams.json` | `name`、`country`、`location`、`work_ids`、`region`、`type`、`dirs[]`、`works`、`progress`(1–4)、`ach` |
| `timeline.json` | `date`、`phase`、`cat`、`title`、`desc`、`url` |
| `repos.json` | 手写 `repo`、`cat`、`dirs`（可选）、`what`、`arch`、`run`、`deps`、`lim`、`license_note`、`stable`；抓取 `stars`、`forks`、`license`、`last_commit`、`release`、`archived` |
| `portals.json`（可选） | `name`、`url`、`kind`、`org`、`scope`、`access`；`check_urls.py --write` 写入 `url_status`、`url_checked` |
| `narrative/*.html` | `summary`、`scope`、`challenges`、`caveats` 四段 HTML |

地区分布按全部收录工作统计，未知项单列，团队案例独立展示。新项目按[地区与团队口径](references/taxonomy-and-teams.md)填写 `meta.location_policy` 和逐项依据。用 `out/geography.json` 核对总数，用 `out/affiliations.csv` 回查作品和团队来源。

## 文献检索数据源一览（详见 [references/literature-search.md](references/literature-search.md)）

先按学科选数据源：生命科学/医学用 PubMed + Europe PMC（含 bioRxiv/medRxiv 预印本）+ 联盟官网与数据门户；计算机/AI 用 arXiv + Semantic Scholar + DBLP/OpenReview；其他学科以 OpenAlex/Crossref 为主（详见参考文档 §0）。

| 数据源 | 用途 | 访问方式 / 限制（2026） |
|---|---|---|
| arXiv API | 预印本主力 | `export.arxiv.org/api/query`；≤1 次/3 秒、单连接；429 时退避并改用 S2/OpenAlex |
| Semantic Scholar Graph API | 跨学科检索、批量核对、引用/参考文献滚雪球 | `/paper/search`、`/search/bulk`、`/paper/batch`、`/citations`、`/references`；建议申请 key；429 时退避重试，仍失败则保存已取结果并以退出码 2 结束 |
| OpenAlex | 全学科目录、机构与国家、引用网络 | `/works?search=&filter=`；2026-02 起需免费 API key，单条 DOI 查询免费；无 key/额度耗尽时自动改用 Crossref 免 key 检索 |
| Crossref | DOI、期刊/会议信息、预印本↔正式版（`is-preprint-of`/`has-preprint`）、参考文献列表 | `/works/{doi}`、`query.bibliographic`；加 `mailto`；也是 OpenAlex 的免 key 回退和后向滚雪球来源 |
| bioRxiv / medRxiv | 生命科学/医学预印本 | `api.biorxiv.org/details/…`：`doi` 模式查版本（`date` = v1 首发日）、通讯单位与正式版（DOI 前缀 `10.1101` 与 2025-12 起的 `10.64898`）；无关键词搜索，关键词检索用 Europe PMC `SRC:PPR` |
| PubMed E-utilities | 生物医学 | `esearch`（retstart 分页、按相关性）+ `esummary` + `efetch`（摘要/单位/MeSH）；打印总命中数；3 次/秒（有 key 10 次/秒） |
| Europe PMC REST | 生命科学关键词检索 + 预印本 + 免 key 的参考文献/被引列表 | `ebi.ac.uk/europepmc/webservices/rest/search`；无需 key；单位、被引数、hitCount 日志；5xx 时保存已取结果并以退出码 2 结束 |
| DBLP | CS 会议/期刊是否正式发表（仅 CS） | `dblp.org/search/publ/api`；遇到反爬验证改为人工 |
| OpenReview | ICLR/NeurIPS/TMLR 录用状态（仅 CS） | `api2.openreview.net/notes…` |
| Hugging Face Papers | 有代码的热门论文（Papers with Code 已于 2025-07 停服并跳转至此） | `huggingface.co/api/papers/<arXiv ID>` |
| Google Scholar / 知网 | 补漏、前向引用 | **仅人工**，不抓取；Zotero Connector 保存 |
| 公司/实验室博客、新闻 | 产品与未发表成果 | 标注“未经同行评审 / 公司自报” |

导出：`export_bibtex.py` 生成 `.bib`、`.ris`（方向键作为 Zotero 标签）和 `zotero_identifiers.txt`（粘贴到 Zotero“魔棒”获取最完整元数据）。作者名支持 PubMed 格式（“Smith AB”），联盟作者（“GTEx Consortium”）导出为单个机构作者 `{GTEx Consortium}`。

## 运行测试

```bash
python -m unittest discover -s tests -v
python benchmarks/matrix.py --smoke --out out/matrix.json
python survey.py benchmark examples/agent-science-mini --gold benchmarks/ai-science.json
```

未安装 Playwright 时跳过浏览器交互测试。完整测试需要安装 `requirements.txt`、Chromium 及 `pypdf` 或 Poppler。CI 覆盖 Python 3.9、3.13 和离线示例构建。去掉 `--smoke` 可运行 [18 个主题的 126 个离线用例](benchmarks/README.md#离线流程)。这些用例检查工作流，无法估计真实检索的召回率。

更新记录见 [CHANGELOG.md](CHANGELOG.md)。

## 许可证与第三方组件

- 本仓库代码与文档：**MIT**（见 [LICENSE](LICENSE)）。
- `scripts/vendor/echarts.min.js`：Apache ECharts 5.6.0，**Apache-2.0**，含源自 d3.js 的代码（BSD-3-Clause）；见 `scripts/vendor/LICENSE-echarts.txt`、`NOTICE-echarts.txt`、`LICENSE-d3.txt` 与根目录 [NOTICE](NOTICE)。生成的 HTML 内联了该文件（保留其许可证头）。
- **世界地图数据不随仓库分发**：原始流程使用的 `world.json`（来自 ECharts 示例站点）许可证不明确，因此 `build.py` 改为在**构建时**下载 [Natural Earth](https://www.naturalearthdata.com/)（公有领域）国界数据并缓存到 `scripts/.cache/`（已 git-ignore）。也可用 `--world` 指定你自己的 GeoJSON。Natural Earth 边界按实际控制线绘制、不代表任何立场；在中国大陆正式出版请使用经审核的标准地图。
- 示例数据为真实论文/仓库的事实性元数据与自写摘要，附原始链接。

---

## English

**research-survey-html** turns a research question into a single offline HTML report. Follow a finding to its sources, compare studies and export references to Zotero. The skill works through plain text, with optional JSON for host applications.

### Choose how far to investigate

Give the agent a topic and it will wait for your choice. Reply with a number or a time budget. If you already specified either, the agent explains the scope and starts without asking again.

| Tier | Target time | Use it to | What gets checked | What can still be missed |
|---|---|---|---|---|
| **1 Express** | 5–10 min | Decide whether to dig deeper | Targeted searches, mainly abstracts, plus a reading list | Landmark studies and contrary findings. An empty search cannot establish novelty. |
| **2 Quick** | 15–30 min | Shortlist approaches | One extra search round and selected full texts | Niche approaches and failed attempts |
| **3 Standard** | 1–2 h | Prepare a review or proposal | Multiple sources and rounds, all included abstracts and core full texts | Method details in other papers |
| **4 Deep** | 2–5 h | Assess risks before committing | Seek each full text, check counterevidence, applicability and reproducibility | Paywalls and unavailable data may prevent verification |

These are estimates. Deeper checks typically use more model tokens and may cost more. Every tier reports sources and coverage gaps. No tier guarantees exhaustive retrieval. In [four Express retests](benchmarks/README.md#极速档实测), one run exceeded ten minutes and another missed a landmark paper.

### Get started

Install the complete folder as `research-survey-html` in your host's skill directory. For example, the project-local OpenCode layout is `.opencode/skills/research-survey-html/SKILL.md`. Ask the agent to follow that file directly if it does not discover the skill. For an offline demo, run these commands from the skill directory with Python 3.9+.

```bash
python survey.py modes --lang en
python survey.py build examples/agent-science-mini --strict --offline --no-map
python survey.py verify-report examples/agent-science-mini --offline --no-map
```

Open `examples/agent-science-mini/out/survey.html`. Switch the interface language in the header. The report text stays in its original language.

- **Choose a goal separately.** Combine any depth with `--purpose overview|methods|discovery|update`. For example, `--minutes 20 --purpose methods` selects Quick with a 20-minute budget. Publication dates are unrestricted unless requested.
- **Integrate with another host.** Run `python survey.py modes --lang en --json`. Display `best_for`, `coverage` and `risk` together, or show `tradeoff`. Non-interactive `init` needs `--mode` or `--minutes`. Without either, it prints the menu and exits with code 2 before creating a project.
- **Check the evidence.** [Short surveys](references/brief.md) use focused queries and batch review. [Longer surveys](references/general.md) add named searches, citation tracking and resource checks across relevant sources. Every returned candidate must be screened after deduplication. Ranking sets reading order. Researchers or agents make the inclusion decisions and assess the claims.
- **Continue from the evidence.** Keep the local project. [Expand it](references/workflow.md#增量扩展) in a new directory with `python survey.py expand DATA --to NEXT --mode standard`. [PDF follow-up](references/fulltext.md) records revised findings and page references separately. Screenshots require Playwright. PDF extraction uses Poppler or `pypdf`.
- **License.** [MIT](LICENSE) with bundled Apache ECharts 5.6.0 under Apache-2.0. See [NOTICE](NOTICE). Maps are optional and use Natural Earth or a supplied GeoJSON file.

[Workflow](references/workflow.md) · [Evidence checks](references/review.md) · [Benchmarks](benchmarks/README.md) · [Changelog](CHANGELOG.md)
