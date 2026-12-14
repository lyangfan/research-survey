# 可复现的调研流程

`survey.py` 负责保存和执行检索计划、筛选、核查、评测与构建。领域边界、纳入标准、研究争议和证据解释由阅读原文的 Agent 或研究者决定。工具不会凭摘要自动替人确认论文状态。

## 五分钟体验

```bash
python survey.py build examples/agent-science-mini --strict --offline --no-map
python survey.py benchmark examples/agent-science-mini --gold benchmarks/ai-science.json
```

打开 `examples/agent-science-mini/out/survey.html`。点击发现下的文献标记，查看证据层级、定位与核查来源。键入 `/` 搜索。勾选两篇以上文献进行对比。右上角可切换界面语言及明暗模式，正文保持原语言。收藏存储在浏览器本地，浏览器禁用本地存储时只在当前页面生效。导出使用全部匹配结果，即使表格只加载了前 120 条。

## 选择模式

先展示[四档选择菜单](../SKILL.md#先让用户选择)，等用户选择后再检索。按用户的语言和研究问题说明每档适合的判断、核查范围和剩余风险。提醒时间为估计，深入核查可能增加模型用量和费用。四档都有来源、覆盖缺口和离线 HTML，可按方向继续深入。档位不能保证查全或证实研究空白。

例如用户想找研究空白，又只愿花十分钟，可先说明“这次先从摘要找可能的空白，未检出不代表没人做过。决定是否立项前，建议针对候选方向补查其他叫法、相反结果和关键全文。”沿用已选档位，不擅自升级。交付时用实际检索和阅读记录解释哪些判断还需要补证。

普通对话可直接展示。也可运行 `python survey.py modes`，英文加 `--lang en`。加 `--json` 返回按编号排序的四个选项。支持分栏时展示 `best_for`、`coverage` 和 `risk`，只有一个说明栏时展示完整的 `tradeoff`。时间范围 `minutes` 的单位是分钟。按钮如有字数限制，先展示完整说明再给短按钮。交互终端支持输入编号。无交互时未指定档位或预算会显示菜单并返回退出码 2，不创建项目。

以下是实施时的查询预算，不作为选档时的论文数量承诺。

| 深度 | 目标耗时 | 每次主题查询默认预算 | 最适合 | 仍需留意 |
|---|---:|---:|---|---|
| 极速 express | 5–10 分钟 | 20 | 快速判断方向，先看近期、经典及反例证据 | 定向抽查，不能推断已覆盖所有路线 |
| 快速 quick | 15–30 分钟 | 50 | 比较主要路线和团队，定向追查一轮 | 只查重点原文，细分方向可能不全 |
| 标准 standard | 1–2 小时 | 200 | 多源多轮检索、逐篇读摘要，核读核心全文和资源 | 部分非核心细节可能仍缺依据 |
| 深度 deep | 2–5 小时 | 500 | 尽可能逐篇核读全文，查反例和复现条件 | 时间成本最高，仍受权限和数据开放性限制 |

`--purpose` 单独选 `overview`、`methods`、`discovery` 或 `update`。分别侧重领域脉络、测量与比较条件、争议和研究空白、版本及结论变化。例如 `--mode quick --purpose methods`。旧计划的 `mode: methods/discovery/update` 保留原检索预算与缓存，展示为标准深度加对应目的。目的不改变既有命令的含义，更新已有项目还要使用 `update` 或 `expand`。

时间是规划目标，取决于模型、来源、问题和全文可得性。传 `--minutes N` 可自定预算。没有给档位时用达到下界的最高档，恰好 120 分钟选标准，少于五分钟先告知限制。预算从初始化或扩展开始，包括中断和等待，`python survey.py budget DATA` 显示剩余秒数与建议阶段。限时档消耗约 45% 后不再启动新的自动扩展，最后 25% 留给核查和交付。不会强制终止在途请求、删除候选或把待审稿标成通过。见[限时流程](brief.md)。

## 增量扩展

用户可选择只深入某一方向、追查地区与团队、单独补资源或升级整份报告。以下例子复用原检索结果并在**新目录**里深入一个问题。

```bash
python survey.py expand DATA --to NEXT --mode standard --purpose methods --focus "补查测量条件"
# 在 NEXT/plan.json 中补充适用的检索式，按需核验新的具名对象
python survey.py run NEXT
# 审阅 out/continuation.json 和 screening.next.csv，更新工作、证据与报告
python survey.py deliver NEXT --screened screening.next.csv --offline --no-map
```

- `--to` 指向尚不存在的独立本地目录，原项目和已交付 HTML 保持不变。默认沿用已有目的和档位。 `--focus` 记录用户问题，由 Agent 编写适合来源的查询，避免把自然语言问题直接发给全部来源。
- 只复用文件摘要一致且完成的查询池。扩大档位时，旧批次保留原页量。无指定方向时，对达到旧默认预算且仍有缺口的主题查询追加更大预算的重试。自定义上限、引文池与已声明的具名查询仍需按需扩展。查看 `plan.continuation` 的复用凭证。概念组已展开为原查询，定义保留在 `previous_concepts`。
- 原候选、筛选、元数据、证据、审阅决定、叙述和项目内登记的本地输入随同复制。本地副本也要按私有项目保管。用户上传的 PDF、附件页文与旧版输出不复制。若有 PDF 修订，核对原稿与最新证据指纹后沿用已审定的修订版。已收但待核的文献 ID 记在 `plan.continuation.pending_reviews`，在原项目审阅并同步相关判断，不重复向用户索要附件。
- 重新合并后核对新增、变化、未重现的候选和按标识继承的旧决定。复核后将新表移为 `screening.csv` 或后续命令始终用同一 `--screened`。检查受影响的结论和图表、补读状态、时间与来源。沿用已有编审数据，不再用 `compose` 覆盖。

## 取回预算

表中数值用于主题检索的单次请求预算。引文追踪 `refs` 和 `cites` 默认按来源继续翻页。全部已知 ID 均要分批取题名，不能用预算限制候选资格。达到上限时按[截断核查](review.md#截断核查)继续补查。未指定时间范围时不加日期过滤。

## 从新主题开始

```bash
python survey.py init survey-data --topic "single-cell foundation models" --domain life --mode standard
# 编辑 plan.json、meta.json 和 must_include.tsv
python survey.py verify survey-data
python survey.py run survey-data --rounds 1
# 填写 screening.csv 的 include、dirs、featured 和排除理由 reason
python survey.py audit survey-data
python survey.py draft survey-data
# 审核 works_draft.json，将审定的数据整理为 works.json，补齐方向与来源
python survey.py analyze survey-data
# 填写 review.json，核对导读、analysis.json 和 narrative/*.html
python survey.py audit survey-data --strict
python survey.py reconcile survey-data --strict
python survey.py check survey-data --strict
python survey.py build survey-data --strict
python survey.py verify-report survey-data --offline
```

`run` 依次执行 `search`、`merge`、`analyze`。有某一步需要修改时可单独运行。`verify` 核对事先写好的必收清单，保留失败项，复查不匹配的 DOI。若暂未整理清单，可以先探索候选，但不能将事后编写的清单当成独立评测集。

`init` 只接受空目录。学科参数 `life`、`cs`、`general` 各提供一份起始计划。可按 [检索手册](literature-search.md) 调整各库语法。

```json
{
  "topic": "single-cell foundation models",
  "mode": "standard",
  "concepts": [["single-cell", "single cell"], ["foundation model", "pretrained model"]],
  "sources": ["pubmed", "europepmc"],
  "targets": [{"name":"scGPT","source":"europepmc","direction":"MODEL","max":25}],
  "queries": [
    {"source":"refs","seeds":["10.1038/s41592-024-02201-0"],"strategy":"snowball:refs","round":"reviews"},
    {"source":"repo-cites","seeds":["bowang-lab/scGPT"],"strategy":"repo-cite","round":"repositories"}
  ]
}
```

- 按[覆盖核查与导读](review.md)填写 `targets` 与 `review.json`。检索后 `audit` 另存 `out/named-search.json`，可以逐条核对名称检索的原始命中。补查后重新筛选并再次审计。
- 直接检索源耗尽 HTTP 429 重试或收到超出等待预算的限流要求时，当前批次暂缓该来源的后续请求，其他来源继续。`deferred` 表示没有执行。待限流解除后可直接续跑，或保留失败日志，明确登记替代来源和缺口。不能把失败或暂缓记为零命中。
- 中文选题可在计划中写 `"ranking_terms": ["single cell", "foundation model"]` 用于本地排序。概念词也参与排序。默认 `"ranking_focus":"topic"`，按标题和摘要整体评分。已知目标时可设 `"ranking_focus":"title"`，在同一词频统计下等权结合标题分和整体分。`--query` 覆盖本地排序词。两种模式均不自动翻译或发出查询。
- 普通检索漏掉已知工作时，追加标题词查询。示例为 `{"source":"pubmed","query":"3000 rice genomes project","field":"title","number_variants":true,"strategy":"title","round":"supplement"}`。PubMed 和 Europe PMC 按词取交集，`number_variants` 另试千分位写法，仅对这两种标题检索使用。作者、期刊和布尔表达式留给普通检索。Crossref 可指定 `"field":"title"` 及 `"work_type":"proceedings-article"` 等类型。保留原检索避免丢掉非题名线索。
- `analyze` 输出 `out/year-review.json` 供核对跨年记录。数据库的日期筛选可能同时命中在线日期、印刷日期或首次公开日期。逐条核实首发、在线和卷期。年度图可切换首发年和期刊年，文献表还可查引用年。
- `concepts` 可选。同一组为同义词，组间为不同概念。按 `sources` 生成多组查询。`queries` 也可直接指定 `pubmed / europepmc / s2 / arxiv / openalex / crossref` 的检索式，以及 `refs / cites / page-ids / repo-cites` 的种子。检索方式由 `strategy` 标记。使用 `round` 区分轮次，`direction` 标明单一目标方向。先按实际执行顺序排列查询。
- 对明确的时间范围，使用各库支持的 `from/to` 或 S2 的 `year`，同时填写 `meta.time_range`。具名检索与引文扩展可能返回窗口外记录，按首发日期筛选。严格构建拒绝范围外代表作。
- 对容易被相关性排序挤出的近期论文，保留原查询，另加一组按发表日期排序的查询。PubMed 可用 `"sort":"pub_date"`、Europe PMC 用 `"sort":"FIRST_PDATE_D desc"`、arXiv 用 `"sort":"submittedDate"`。排序不限制检索时间。先由引文索引筛取题录时，执行[后引覆盖检查](review.md#后引覆盖检查)。
- PubMed 的图书及报告条目标为 `pubmed_type: "book"`，章节题名与母书题名分开记录。按研究边界筛选，不能默认当成期刊论文。缺失整条 PMID 或摘要页结构异常仍报错。检查后使用 `--refresh` 重新取得损坏的缓存页。
- 同一来源串行，不同来源最多三个并行。`--rounds 0..3` 默认关闭自动扩展。每次额外轮次最多五项检索，优先使用已有池中通过必收清单核对、计划内标识匹配或筛选通过的记录，跳过已排除项。无匹配时要求题名包含完整主题或命中每个概念组。再从中挑选术语、引文种子和 PubMed 作者或机构。成功追加的查询保存在计划中。失败的扩展批次单独存入 `out/failed-expansions/`，命令返回非零。可重试或改用其他来源，不带 `--rounds` 重跑原计划，并在 `review.followup` 说明处理。重复调用可继续，单轮无新身份或发现请求失败时停止。运行后检查 `out/suggestions.json`，针对薄弱方向补检。自动扩展是探索，饱和度由审定的相关文献判定。
- `.survey/queries` 保存候选与逐条状态，`.survey/pages` 缓存已完成的 GET。`search` 跳过完整且内容指纹一致的输出，重试失败的查询。使用 `--refresh` 开新一轮，避免复用旧页面。`partial/failed` 返回 2，必须在报告中披露。`merge --allow-partial` 只供探索。审计拒绝不完整结果。`empty` 是已完成且零命中，未知来源的空文件不算有效轮次。
- `audit` 自动生成 `out/recall.md`、`recall.tsv`、`saturation.md` 和 `coverage.md`，各自需要已核实清单、筛选表、成稿。人工补入的候选不能计为独立检索命中。连续两轮有效检索各自新增比例低于 5% 且至少有 5 篇相关论文才标记饱和。重复文件、缺失文件和失败轮次中断连续计数。
- 再次合并会保留原表并把按 ID 继承决策的新表写入 `screening.next.csv`。核对后替换原表或传入 `--screened screening.next.csv`。`include` 填 1、0、空白分别表示纳入、排除、待审。检查 `out/flow.json` 的未审记录与缺少排除理由的记录，构建时自动写入页面。样本展示与全量检索分开说明。`audit`、`reconcile`、`check`、`build` 和 `verify-report` 应使用同一张筛选表。详见[筛选与版本复核](review.md#筛选与版本复核)。
- 限时档使用 `init --lookup` 时，可显式附加 `--defer-failed`。仅当有成功批次取得记录，且其余失败批次未取回任何记录时，才能先使用完整批次。暂缓项保存在 `plan.deferred_queries`，审计和报告标记来源缺口。重试时移回 `queries` 后运行 `run`。不指定方向的 `expand` 自动恢复这些查询。
- 每次网络调用使用底层脚本的限速、重试和日志。`SURVEY_HTTP_DEADLINE` 可设单次请求重试预算（秒）。不要提交缓存、全文或敏感项目内容。

## 本地资料、语义检索与阅读

Zotero、中文数据库和其他文献管理软件可导出 CSL JSON 或 RIS。在 `queries` 加入 `{"source":"local","file":"zotero.json"}` 或 `{"source":"local","file":"papers.ris"}`。也接受统一 JSONL 格式。只有本地导入的计划可通过 `run --offline` 完全离线执行。导回 Zotero 使用 `out/references.bib`、`out/references.ris` 或标识符列表。无需写入在线文献库。

`analyze` 默认按标题和摘要的 TF-IDF 余弦相似度排序，输出 `out/ranking.json`。如已在本地生成语义向量，使用 `--vectors vectors.json`。键 `query` 对应查询向量，其他键采用 `screening.csv` 的 key，所有向量须来自同一模型且维度一致。只有有向量的条目参与向量排序。

`out/reading-list.json` 标记全文阅读优先级。可在项目内的 `fulltext.json` 将工作 ID 映射至有权使用的本地 TXT/Markdown 文件，例如 `{"mle":"texts/mle.md"}`。`analyze --query "evaluation protocol"` 提供候选段落位置与短预览以便回查。证据记录仍需核对上下文、版本、样本和实验条件。全文、向量与阅读清单不会自动打入网页。

## 初版后补充 PDF

使用 `request` 输出 DOI、链接和问题清单，`receive` 接收用户有权分享的文件。阅读原文后用 `revise` 校验页码并生成修订版。详见[全文补充流程](fulltext.md)。

## 更新与评测

```bash
python survey.py update survey-data --resources
python survey.py benchmark survey-data --gold independent.json --dataset works.json
```

更新按当前计划重新检索，在 `out/updates/<时间>/` 写入候选、上次审定数据副本、`changes.json` 和 `review.html`。`--resources` 只刷新副本里的仓库和门户。`--offline` 使用已完整缓存的查询结果，不刷新外部资源。检查新工作、关联正式版、撤稿或勘误信号、元数据变化与受影响结论。某条上次的工作本轮未检出时，先调查检索差异。确认后调整项目文件再构建，更新不会直接覆盖正式版。

`benchmarks/` 下五个小样本用来检查已知标识符和引用年份。对真实评测，事先由领域专家独立准备 `gold.json`，每项至少含 DOI、PMID、arXiv 或稳定 ID 之一。`group` 分为 `landmark`、`holdout`、`negative`。可提供 `title`、`verification`、`publication_year` 作逐项核对。每项研究仅标一行。保留集不用于构造检索式或挑种子。检索评估使用独立的原始检索结果，避免包含手工添加或必收清单的候选。`out/benchmark.json` 的空分母显示 null。标签覆盖率、关联证据比例和潜在误合并仅作诊断，证据是否支持论断仍需复核。
