# 使用指南

[返回首页](../README.md) · [安装](#安装) · [离线示例](#离线示例) · [命令行](#命令行) · [继续调研](#只深入一个方向) · [补充原文](#补充原文) · [开发与测试](#开发与测试)

## 安装

使用 Python 3.9+，确保助手能在项目中读写文件和运行命令。在线检索还需要访问所选数据库。已经按首页克隆仓库的用户可以直接让助手阅读 [SKILL.md](../SKILL.md)。如需自动发现技能，选择下面一个位置安装。

```bash
# OpenCode 当前项目
git clone https://github.com/lyangfan/research-survey .opencode/skills/research-survey-html
# Codex 全局
git clone https://github.com/lyangfan/research-survey ~/.agents/skills/research-survey-html
# Cursor 全局
git clone https://github.com/lyangfan/research-survey ~/.cursor/skills/research-survey-html
# Claude Code 全局
git clone https://github.com/lyangfan/research-survey ~/.claude/skills/research-survey-html
```

### 对话示例

- **先看选项**　“用 research-survey-html 调研城市绿地与鸟类多样性的关系。” 等菜单出现后回复 `1` 到 `4`。
- **限定预算**　“我有 20 分钟，帮我比较不同的城市热岛测量方法。” 这会选择快速档，保留 20 分钟预算。
- **接着查**　“基于上份报告，只把遥感测量这个方向查到深度，重点核对不同季节的结果是否可比。”

[四档调研](../README.md#这次调研要帮你做什么决定)都支持补充原文，完成所选档位后不会自动升级。调研时长和论文发表年份分开设置。“2023 年以来”只限定论文范围。未指定年份时不加日期过滤。

## 离线示例

进入克隆的仓库根目录。以下命令只需要标准库，不联网。

```bash
python survey.py build examples/agent-science-mini --strict --offline --no-map
python survey.py verify-report examples/agent-science-mini --offline --no-map
```

打开 `examples/agent-science-mini/out/survey.html`。先读加粗判断和图表，点“查看证据”核对原文定位、反证和限制。打印时自动展开。按 `/` 搜索，勾选论文对比方法与局限，或导出当前筛选结果。右上角可切换中英文界面、深浅色或打印。正文保留作者使用的语言。首次构建如需地图，去掉 `--offline --no-map` 或用 `--offline --world 世界地图.geojson` 指定本地文件。

![离线报告示例，展示 10 项关于 AI 智能体与自主科学发现的工作](preview.png)

## 命令行

所有命令在技能根目录执行。运行到注释处时，按提示完成审阅和填写，再执行下一步。**深度和目的可以自由组合**。用 `--mode` 选 `express`、`quick`、`standard` 或 `deep`，或用 `--minutes` 给出实际时间预算。用 `--purpose` 选领域概览 `overview`、方法比较 `methods`、研究空白 `discovery` 或追踪进展 `update`。继续已有项目时还需用 `update` 或 `expand`。

```bash
python survey.py modes
python survey.py modes --lang en --json
```

终端中 `init` 未指定档位和预算时会提示输入编号。无交互时显示菜单并返回退出码 `2`，不创建项目。接入其他工具时，可分别展示 `best_for`、`coverage`、`risk`，或直接展示 `tradeoff`。[选档与时间预算](../references/workflow.md#选择模式)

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

由研究者或 Agent 按[限时流程](../references/brief.md)审阅全部候选，填写 `green-space/brief.json`，记录纳入依据、摘要原句、排除理由、结论和缺口。快速档再做一轮定向补查，在编写筛选决定前确认候选清单已更新。若有关键方法、项目或作者要逐名查找，在 `plan.json` 登记 `targets` 并检索，随后在 `brief.json` 标明结果。确实不适用时，在 `brief.json` 的 `no_targets_reason` 说明原因。

```bash
python survey.py compose green-space
# 查看 green-space/out/reconciliation.json，核查勘误、正式版本、配套资源及关键原文，处理未决项
python survey.py deliver green-space --offline --no-map
```

`deliver` 依次执行严格审计、报告构建、引用导出和回读。打开 `green-space/out/survey.html` 查看结果。若候选清单变化或摘要引文无法定位，需要先核对来源与筛选决定。[如何核查证据](../references/review.md#筛选与版本复核)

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

### 只深入一个方向

在新目录中复用已核对的检索批次、筛选决定和已审定的补读结论，保留原报告。`--focus` 记录想追查的问题，研究者或 Agent 仍需补充相应的检索式。

```bash
python survey.py expand green-space --to green-space-review --mode standard --focus "季节差异"
# 在 green-space-review/plan.json 中追加查询，再执行检索
python survey.py run green-space-review
```

对照 `out/continuation.json` 与 `screening.next.csv`，逐条审阅新增或变化的候选，检查未重现的记录，再修订受影响的结论。仅有 HTML 时无法恢复原始检索批次，请保留本地项目目录。[增量扩展与交付](../references/workflow.md#增量扩展)

## 补充原文

当摘要无法支持关键判断时，Agent 在初版中列出需要查阅的论文，直接提供 DOI、原文入口和待核对的问题。用户可以分批把有权分享的 PDF 发回对话，或在支持本地文件的环境中提供路径。首页的“待补全文”可复制 DOI、查看关联结论、下载 CSV。公开入口与查询失败会分别列出，均不进入用户的下载清单。离线页面不会上传文件。

将 `DATA` 换成项目路径。

```bash
python survey.py request DATA
python survey.py receive DATA --files one.pdf two.pdf
# Agent 阅读原文并填写私有复核表
python survey.py revise DATA --review DATA/.survey/fulltext/checked.json --offline --no-map
```

允许外查时加 `request DATA --discover` 按 DOI 查公开入口。用户指定本地 Zotero 时，可用 `request DATA --zotero --offline` 只读检查附件。`receive --files` 支持文件夹。公开入口或预印本都需核实版本。

PDF 解析可选用 Poppler `pdftotext` 或 `python -m pip install pypdf`。核实后另存修订版，可在证据卡片展开“全文复核”查看变化与 PDF 页码。[完整交互和复核表说明](../references/fulltext.md)

## 检索与核查

每档都逐条筛选已取回并去重的候选，排名只影响阅读顺序。查询预算会影响取回范围。核查时要区分未检索、检索失败、结果截断与确实未命中。

| 需要做的事 | 对应文档 |
|---|---|
| 选择数据库、编写检索式、追踪引文、导出到 Zotero | [检索手册](../references/literature-search.md) |
| 确认范围、记录证据与争议、检查交付物 | [调研流程](../references/general.md) · [质量检查](../references/quality-checklist.md) |
| 核对具名对象、撤稿与版本、检索截断、代码与数据 | [覆盖核查](../references/review.md) · [仓库核查](../references/repo-inspection.md) |
| 填写工作、结论、地区与团队，区分首发年和引用年 | [数据格式](../references/data-schema.md) · [地区与团队](../references/taxonomy-and-teams.md) |
| 导入本地资料、保留审定稿并评估后续更新 | [检索计划与更新](../references/workflow.md) |
| 调整报告布局、核对图表和输出文件 | [构建与验证](../references/html-build-and-verify.md) |

## 开发与测试

```bash
python -m unittest discover -s tests -v
python benchmarks/matrix.py --smoke --out out/matrix.json
python survey.py benchmark examples/agent-science-mini --gold benchmarks/ai-science.json
```

未安装 Playwright 时跳过浏览器交互测试。完整测试需要安装 `requirements.txt` 中的依赖、Chromium 及 `pypdf` 或 Poppler。CI 覆盖 Python 3.9、3.13 和离线示例构建。去掉 `--smoke` 可运行 [18 个主题的 126 个离线用例](../benchmarks/README.md#离线流程)。这些用例检查工作流，无法估计真实检索的召回率。

<details>
<summary>单独调用底层脚本（含检索、去重、引文追踪和构建示例）</summary>

```bash
python -m pip install -r requirements.txt && python -m playwright install chromium   # 仅截图需要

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
