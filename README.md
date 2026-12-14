# research-survey-html · 从文献检索到交互式综述

把一个研究问题整理成**能逐条查证的离线 HTML 报告**。既可以作为 Agent Skill 使用，也可以通过 Python 命令行分步执行。

![AI 智能体与自主科学发现，10 篇代表作示例](docs/preview.png)

## 这次调研要帮你做什么决定？

| 档位与预计用时 | 适合做的判断 | 时间花在哪里 | 仍可能漏掉什么 |
|---|---|---|---|
| **1 极速** · 5–10 分钟 | 是否值得深入 | 定向检索，以摘要为主，给出初步判断和优先阅读清单 | 经典论文和反例也可能漏掉。不能据此认定“没人做过” |
| **2 快速** · 15–30 分钟 | 哪几条路线值得比较 | 多补查一轮，核读关键原文，对比主流方案 | 小众路线、失败案例可能不全 |
| **3 标准** · 1–2 小时 | 综述或开题要覆盖哪些证据 | 跨库多轮追踪，逐篇读入选摘要，核读核心全文 | 其他论文的方法细节可能尚未核实 |
| **4 深度** · 2–5 小时 | 确定选题或方案前还有哪些风险 | 逐篇尝试获取全文，核对反例、适用范围与复现条件 | 付费全文和未公开数据仍可能限制判断 |

时间是估计，接口限流、选题范围或模型速度都可能导致超时。深入核查通常增加模型用量，按量计费时可能更贵。四档都交付含来源与覆盖缺口的离线 HTML，支持补读和增量扩展。任何一档都无法保证查全。

只给主题时先看菜单，回复编号或时长即可。拿不准时可以先选极速，读完再说“只把第二个方向查到深度”。新项目复用已核对的批次、筛选决定和已审定的补读结论，保留原报告。未要求深入时，完成当前档即停。

已指定档位或时长时，先说明本档的核查范围和限制，直接执行。命令行用 `python survey.py modes`，英文加 `--lang en`，其他宿主可用 `--json`。无交互新建项目时传 `--mode` 或 `--minutes`。

[限时调研](references/brief.md) · [继续深入](references/workflow.md#增量扩展) · [通用工作流](references/general.md)

## 打开第一份报告

在仓库根目录使用 Python 3.9+。以下命令只需要标准库，不联网。

```bash
python survey.py build examples/agent-science-mini --strict --offline --no-map
```

打开 `examples/agent-science-mini/out/survey.html`。先读加粗判断和图表，点“查看证据”核对原文定位、反证和限制。打印时自动展开。按 `/` 搜索，勾选论文对比方法与局限，或导出当前筛选结果。右上角可切换中英文界面、深浅色或打印。正文保留作者使用的语言。首次构建如需地图，去掉 `--offline --no-map` 或用 `--offline --world 世界地图.geojson` 指定本地文件。

## 方向导读和逐篇资源核查

按方向浏览核心结论，点简称回看证据，点题名打开原文。分类树保留全部里程碑，交叉工作单列。单篇无需对比，非论文材料可使用记录年。

在 `plan.json` 用 `targets` 逐名检索并标记别称。用 `review.json` 记录对象去向、每篇论文的资源、声明出处与限制。严格检查会列出未解释的资源链接。可用资源包括代码、数据、材料、协议和档案。详见[覆盖核查与方向导读](references/review.md)。

## 检索和年份核对

排名只影响阅读顺序。前后向引文追踪默认继续翻页，保留只关联一篇种子论文的记录。合并后用 `reconcile` 检查全部已知标识的题名覆盖与检索截断。未解决的缺口会阻止相应方向被判为饱和。详见[截断核查](references/review.md#截断核查)。

中文主题可补充英文排序词。寻找指定论文时，可追加标题、数字变体和文献类型查询。HTML 的文献表可按首发、期刊卷期和引用年份分别筛选，分析时会列出跨年记录。详见[工作流](references/workflow.md)和[多领域测试方法与结果](benchmarks/README.md)。

## 让用户补充关键原文

当摘要无法支持关键判断时，Agent 在初版中列出需要查阅的论文，直接提供 DOI、原文入口和待核对的问题。用户可以分批把有权分享的 PDF 发回对话，也可以稍后再补。首页的“待补全文”可复制 DOI、查看关联结论、下载 CSV。公开入口与查询失败会分别列出，均不进入用户的下载清单。离线页面不会上传文件。

```bash
python survey.py request DATA
python survey.py receive DATA --files one.pdf two.pdf
# Agent 阅读原文并填写私有复核表
python survey.py revise DATA --review DATA/.survey/fulltext/checked.json --offline --no-map
```

允许外查时加 `request DATA --discover` 按 DOI 查公开入口。用户指定本地 Zotero 时，可用 `request DATA --zotero --offline` 只读检查附件。`receive --files` 支持文件夹。公开入口或预印本都需核实版本。

PDF 解析可选用 Poppler `pdftotext` 或 `python -m pip install pypdf`。核实后另存修订版，可在证据卡片展开“全文复核”查看变化与 PDF 页码。[完整交互和复核表说明](references/fulltext.md)

## 开始自己的调研

```bash
python survey.py init my-survey --topic "single-cell foundation models" --domain life --mode standard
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
python survey.py audit my-survey --strict
python survey.py reconcile my-survey --strict
python survey.py build my-survey --strict
python survey.py verify-report my-survey --offline
```

[完整流程与检索计划](references/workflow.md) · [数据格式](references/data-schema.md) · [质量检查](references/quality-checklist.md) · [评测样本](benchmarks/)

- **目的和深度可组合**。用 `--purpose overview|methods|discovery|update` 选择领域概览、方法比较、研究空白或更新，例如 `--mode express --purpose methods`。未指定发表年份时不限时间范围。
- **从不同入口发现文献**。支持多库检索、概念扩展、引文追踪、仓库与门户线索、Zotero 导出的 CSL JSON 和 RIS。查询可断点续跑，异常或降级结果单独标记。标题与摘要可用 TF-IDF 或自备向量排序。
- **保留判断依据**。首发日期和正式引用年份分别记录。每条发现可关联多篇证据，争议同时列出支持与质疑。严格模式检查来源、定位、状态和引用关系。原文解读和纳入决定仍需核查。
- **核对交付物**。按[筛选与版本复核](references/review.md#筛选与版本复核)处理排除记录中的更正、撤稿和版本线索，逐篇记录阅读层级与核查来源。`verify-report` 离线回读报告数据、审计表和已确认的补读文件，发现差异时返回非零，保留原件。
- **复查结果**。`audit` 按来源和方向检查覆盖与连续检索轮次。`update` 将新候选、元数据变化和受影响的结论写入独立审阅页，保留已审定报告。`benchmark` 可使用独立标注集评测。

已有数据目录可以直接执行 `python survey.py analyze 目录` 或 `python survey.py build 目录`。参照[示例](examples/agent-science-mini/)补齐核查状态、引用年份和证据后再使用 `--strict`。如需重跑检索或更新，请根据当时的检索记录补建 `plan.json`。

## 目录结构

```
SKILL.md                  Agent Skill 主文件（中文流程）
survey.py                 计划、检索、筛选、审计、分析、更新、评测和构建的统一入口
benchmarks/               五组小型回归样本
tests/                    标准库单元测试与 Playwright 交互测试
references/               详细说明：查文献、数据格式、分类与国家口径、仓库核查、构建与截图、检查清单
scripts/
  build.py                数据目录 -> 单个自包含 HTML（内联 ECharts + 地图 + 数据）
  template.html           页面骨架与 ECharts 交互
  reader.css  reader.js   视觉主题、证据详情、图谱、比较与筛选导出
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

## 用法一：作为 Agent Skill（Cursor / Claude Code 等支持 SKILL.md 的工具）

技能文件夹名必须与 `SKILL.md` 中的 `name` 一致（`research-survey-html`）：

```bash
# Codex（全局）
git clone https://github.com/lyangfan/research-survey ~/.agents/skills/research-survey-html
# Cursor（全局）
git clone https://github.com/lyangfan/research-survey ~/.cursor/skills/research-survey-html
# Claude Code（全局）
git clone https://github.com/lyangfan/research-survey ~/.claude/skills/research-survey-html
# 只对某个项目生效：放到项目里的 .cursor/skills/ 或 .claude/skills/
git clone https://github.com/lyangfan/research-survey .cursor/skills/research-survey-html
```

然后直接对 Agent 说，例如：“帮我调研 2023 年以来单细胞基础模型的进展，做成交互式 HTML 报告，并导出 Zotero 可导入的参考文献”。Agent 会按 `SKILL.md` 先确认范围，再检索、核查、整理数据并构建、截图验证。技能**不设默认时间范围**：只有你明确说了时间范围（如上例的“2023 年以来”），检索和筛选才会按它限定；不说就不加任何时间限制。

## 单独调用底层脚本

```bash
git clone https://github.com/lyangfan/research-survey && cd research-survey
pip install -r requirements.txt && python -m playwright install chromium   # 仅截图需要

# 1) 构建示例
python scripts/build.py examples/agent-science-mini -o out/agent-science-mini.html
python scripts/screenshot.py out/agent-science-mini.html --outdir out/screens   # 自动使用 Playwright Chromium 或系统 Chrome（也可 --chrome PATH）
python scripts/export_bibtex.py examples/agent-science-mini --out out/references

# 2) 自己的主题：检索 -> 去重筛选 -> 填数据 -> 构建
#    日期参数（--from/--to、--year）都是可选的，不传就不做日期过滤；下面的日期只是“用户指定了 2023 年以来”时的写法
export SURVEY_MAILTO=you@example.org S2_API_KEY=... OPENALEX_API_KEY=... GITHUB_TOKEN=...   # 均可选，但强烈建议
export SURVEY_QUERY_LOG=search_log.tsv
python scripts/search_arxiv.py --query 'abs:"foundation model" AND abs:"single-cell"' --from 2023-01-01 --max 300 --out cand_arxiv.jsonl
python scripts/search_s2.py search "single-cell foundation model" --year 2023- --max 300 --out cand_s2.jsonl
python scripts/search_europepmc.py search '"single-cell" AND "foundation model"' --preprints --from 2023-01-01 --out cand_ppr.jsonl   # bioRxiv/medRxiv 关键词检索
#    生命科学主题：PubMed（按相关性分页 + 摘要 + 总命中数）与 Europe PMC
python scripts/search_pubmed.py '"single-cell"[tiab] AND "foundation model"[tiab]' --from 2023/01/01 --max 500 --out cand_pm.jsonl
#    不要只靠关键词：先写必收清单并核实，再做具名检索、滚雪球、仓库挖掘，最后量化召回率（references/literature-search.md §1b）
python scripts/recall_check.py verify must_include.tsv --out must_verified.tsv --jsonl cand_must.jsonl
python scripts/search_europepmc.py search 'TITLE:"scGPT"' --sort "CITED desc" --max 30 --out name_scgpt.jsonl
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

检索、去重、导出与构建脚本只依赖 **Python 3.9+ 标准库**；截图需要 `playwright`。

## 数据格式（简表，完整见 [references/data-schema.md](references/data-schema.md)）

| 文件 | 每条记录的关键字段 |
|---|---|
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
python survey.py benchmark examples/agent-science-mini --gold benchmarks/ai-science.json
```

未安装 Playwright 时跳过浏览器交互测试。完整测试需要安装 `requirements.txt`、Chromium 及 `pypdf` 或 Poppler。CI 覆盖 Python 3.9、3.13 和离线示例构建。随附样本仅用于回归检查，领域召回率需要独立留出集。

更新记录见 [CHANGELOG.md](CHANGELOG.md)。

## 许可证与第三方组件

- 本仓库代码与文档：**MIT**（见 [LICENSE](LICENSE)）。
- `scripts/vendor/echarts.min.js`：Apache ECharts 5.6.0，**Apache-2.0**，含源自 d3.js 的代码（BSD-3-Clause）；见 `scripts/vendor/LICENSE-echarts.txt`、`NOTICE-echarts.txt`、`LICENSE-d3.txt` 与根目录 [NOTICE](NOTICE)。生成的 HTML 内联了该文件（保留其许可证头）。
- **世界地图数据不随仓库分发**：原始流程使用的 `world.json`（来自 ECharts 示例站点）许可证不明确，因此 `build.py` 改为在**构建时**下载 [Natural Earth](https://www.naturalearthdata.com/)（公有领域）国界数据并缓存到 `scripts/.cache/`（已 git-ignore）。也可用 `--world` 指定你自己的 GeoJSON。Natural Earth 边界按实际控制线绘制、不代表任何立场；在中国大陆正式出版请使用经审核的标准地图。
- 示例数据为真实论文/仓库的事实性元数据与自写摘要，附原始链接。

---

## English

**research-survey-html** is a topic-agnostic agent skill (SKILL.md, Cursor / Claude Code style) plus a small Python pipeline for producing a comprehensive literature/field survey as a **single self-contained, offline, interactive HTML report** (sticky TOC, timeline, taxonomy tree, filterable works table, team cards, clickable world heatmap, GitHub repo charts, references). It also documents *how to search the literature*, with domain-aware source sets (life sciences: PubMed + Europe PMC + bioRxiv/medRxiv + consortium portals; CS/AI: arXiv + Semantic Scholar + DBLP/OpenReview; others: OpenAlex/Crossref): query design and keyword expansion; arXiv (1 req / 3 s, 429 fallback), Semantic Scholar (graceful 429 degradation), OpenAlex (API key since Feb 2026), Crossref, bioRxiv/medRxiv (10.1101 and 10.64898 DOIs), PubMed (paging, abstracts, hit counts), Europe PMC, DBLP, OpenReview, Hugging Face Papers; a reproducible query log (searches) plus a separate lookup log (DOI verification); a **mandatory multi-strategy retrieval procedure** so a survey never relies on keyword search alone — a must-include list written before searching and verified against Crossref/Europe PMC, tool/method/dataset-name queries per direction, backward/forward citation snowballing (`snowball.py`: Europe PMC and Crossref keyless, then S2/OpenAlex), harvesting DOIs from consortium publication pages and GitHub "cite us" sections, recall of each strategy against the must-include list, per-direction saturation and a `found_via` provenance field (`recall_check.py`); DOI/arXiv de-duplication with preprint→journal linking; peer-review status labelling; verification rules; and BibTeX/RIS export for Zotero.

- Choose depth before searching. Run `python survey.py modes --lang en` for the four time targets and trade-offs. Add `--json` for a host UI. Combine any depth with `--purpose overview|methods|discovery|update`. Use `expand DATA --to NEXT --mode standard` to continue in a new local project.
- Install as a skill: `git clone https://github.com/lyangfan/research-survey ~/.cursor/skills/research-survey-html` (or `~/.claude/skills/research-survey-html`; the folder name must equal the skill `name`).
- Offline preview with Python 3.9+ and no dependencies using `python survey.py build examples/agent-science-mini --strict --offline --no-map`. Open `examples/agent-science-mini/out/survey.html`. Evidence links, comparison, local bookmarks, filtered exports, print styles and theme switching work offline.
- See [workflow](references/workflow.md) for resumable plans, Zotero file import and optional read-only local attachment matching, screening, reading lists, evidence checks, update previews and evaluation. The sample is manually curated and cannot estimate search recall.
- No default time window: a time range is applied to searching/screening (and `meta.time_range`) only when the user explicitly asks for one; otherwise searches run without date filters and the report states that no time restriction was applied.
- The reading guide includes every primary landmark. Cross-listed papers and related resources are shown separately. See [review.md](references/review.md) for name probes, resource checks and publication dates.
- Core search and reporting use Python 3.9+ with the standard library. Screenshots need `playwright`. Optional [PDF follow-up](references/fulltext.md) uses Poppler or `pypdf` to prepare page checks for a separate revision. See [CHANGELOG.md](CHANGELOG.md).
- License: MIT. Bundles Apache ECharts 5.6.0 (Apache-2.0, NOTICE included). World map: Natural Earth (public domain), downloaded at build time, not committed.
