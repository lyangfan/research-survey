# 从检索对象到方向导读

## 先列对象，再追查版本

在 `plan.json` 中保留 `queries`，另加下列字段。示例值只说明结构。对象可以是人名、理论、方法、试验注册号、项目、语料库、仪器或政策。领域综述逐方向列对象。单篇解读、封闭文集或无适用对象的任务可在 `review.json` 用 `no_targets_reason` 解释。

```json
{
  "targets": [
    {"name":"示例项目","aliases":["Example study"],"source":"europepmc","direction":"OBS","max":15},
    {"name":"示例档案","source":"local","direction":"HIST"}
  ]
}
```

- 每个对象的名称、别称各发一条查询。Europe PMC、PubMed、arXiv 查题名和摘要，OpenAlex、S2、Crossref 采用各自的检索语义。用小写源名。`local` 只在已导入的资料中核对。可附 `doi`、`arxiv`、`pmid` 等已核实标识。对照组另存，禁止用作种子。不要把手工添加或必收池计作自动命中。
- 同一层的 AND 和 OR 必须分组。如 `(A OR B) AND (C OR D)` 或 `(A AND B) OR (C AND D)`。带引号的词组按字面保留。先试查每组，检查噪声、截断和空结果。必要时更换数据源或用题名片段、作者、机构与不同语言单独补查。日期筛选只在用户要求时使用。
- 每个方向看近期综述、评论和最新正式版引用了谁，核对奠基工作、反例和独立评估。查作者站、学会、档案或项目的成果页，再从原文、参考文献、CITATION 和 README 反查 DOI。将新增对象另列补查，保留发现轮次，不能回写成预先知道。评论和新闻只作线索或背景。项目同名时核对作者、时间、数据与任务。正式版可能改题，保留版本证据、首发和期刊年份。
- 分别看原始池、合并候选、最终入选、导读与资源。`out/reconciliation.json` 的题名或 ID 匹配、摘要提及是候选线索，不能据此断言是同一研究。用 `out/named-search.json` 看各具名查询的原始返回量、ID 首次出现的排名和题名与摘要的提及数。ID 排名为空时，先看 `id_known` 判断是否有标识可用于匹配。用 `out/recall.md` 看原始池覆盖，用独立样本分别评估候选和成稿。预设清单全中也不能证明整体完整。

## 截断核查

1. 在所有学科和模式下先保留每批返回的标识与题名，再按相关性安排阅读。对去重后的每条候选作出初筛决定。仅有 ID 的记录进入补查，题名不足以排除的保留到摘要复筛。不能通过截短候选文件、挑选高分行或只读每个来源的第一页结束检索。
2. 运行 `python survey.py merge DATA` 和 `python survey.py reconcile DATA`。查看 `out/retrieval-limits.json` 的 `records`。按来源、批次与方向核对数据库命中数、取回数、缺题名记录和未进入候选池的记录。总数不明时 `before` 为 `null`。各库命中可能是估计值，查询间可能重叠，**不能相加为漏检论文数**。合并缺项须重查原始记录、版本关系及去重。
3. 优先翻页、按 ID 分批或改用能导出完整清单的来源。保留原查询。扩大同一查询的上限后将新一轮标为 `retrieval-recovery`。同源同条件再次取齐已知总数时，审计会记录对应补查批次。无法取齐的在 `review.json` 的 `retrieval_limit` 概括原因、补查结果及受影响的判断。再执行检索、合并、复筛及严格审计。补查和截断轮次均不能用作低新增轮次。
4. 外部数据库、手工导出和临时脚本的截断也要登记。逐次写入 `review.json` 的 `truncations`，保留原始来源记录。下面是单次导出的示例，`recovered` 只计另行补到的原缺失记录。未指定方向的缺口影响全部方向。

```json
{"truncations":[{"source":"馆藏目录","stage":"export","direction":"HIST","before":213,"after":150,"reason":"单次导出受限","recovered":60,"recovery":"按馆藏号补取 60 条，3 条暂无法导出"}]}
```

记录限制能解释未完成的检索。仍有缺口时不标饱和。题名和筛选已完整也不代表数据库收录完整，未被当前查询发现的研究仍可能遗漏。

## 后引覆盖检查

各领域按可用数据库选择前引与后引来源。若先收到施引文献 ID 清单，再挑选题录，保留挑选前的完整映射。`forward-index.json` 放在数据目录，键为施引记录，值为它引用的不同种子。支持 DOI、PMID 和 arXiv 号，纯数字按 PMID 处理。用同一标识表示同一种子。其他编号先转换或单列来源和缺口。

```json
{"doi:10.1234/new":["doi:10.1234/old","arxiv:2301.12345"],"12345678":["pmid:123","pmid:456"]}
```

1. 合并后执行 `python survey.py reconcile DATA`。核对 `out/citation-gaps.json` 的 `total_with_title / indexed`。多种子及单种子的缺项分别列在 `missing` 和 `single_seed_missing`。单独的 `with_title / shared` 仅描述多种子子集。
2. 查看此文件和 `out/retrieval-limits.json` 的 `queries`。将缺失 PMID 的全部批次追加到修订副本的检索计划，执行 `search`、`merge`，审阅 `screening.next.csv` 后再次审计。每批至多 50 个精确 ID，最后一批不足 50 个也执行。`metadata_only` 只取题录。其他 ID 通过相应学科库或手工导入补查。无法取齐索引内题名时在 `review.json` 的 `citation_limit` 说明原因和补查结果。`citation-recovery` 轮次出现新增相关工作时重新计算该方向的连续轮次。
3. 同时核对近期发表和相关性排序结果。区分首发与正式发表，未指定时间范围时不设日期过滤。候选题名覆盖仅以保存的标识为分母。

## 从比较文献发现名单外对象

预设清单只能测已知对象。选完导读后，再找同时讨论两项代表作的综述、观点、比较研究或官方综述表。每个方向先看近期来源中一起出现、但初稿未收录的对象。这样可以发现名称改过、题名没有项目名或学科用词不同的研究。

```bash
python survey.py comparisons DATA --probe pubmed --offline
python survey.py comparisons DATA --probe pubmed --limit 5
```

- 第一步只生成计划或读取缓存，检查 `out/comparisons/pubmed/plan.json`。按学科换用 `europepmc`、`arxiv`、`crossref`、`openalex` 或 `s2`。PubMed、Europe PMC 和 arXiv分组查题名和摘要，其他来源使用组合文本。选取共享方向的代表作，优先跨方向交叉的组合。报告类材料默认跳过，显式指定检索名才会加入。用作品字段 `search_name` 指定适合数据库的官方名称，空字符串表示跳过，不能把内部资料或私有标识发送给外部服务。
- 第二步只用于公开对象。默认最多 5 对，各取至多 20 条。核对底层检索翻译与返回记录。`leads.json` 提取同时含两个名称的并列清单，仅为提示。没有提示时仍要检查原始摘要、综述表格和引文。无合适名称时换领域术语、试验编号、学派或登记号，用同义词组合补查。
- 补查池保存在独立子目录，不修改主计划、筛选表和初次评测分母。将确有价值的线索在修订副本中按别称和题名独立查证，分别核对正式版和预印本。记录补查来源、取舍、受影响的判断及剩余遗漏。只评价实际覆盖到的研究范围。

## 每篇论文交代可用资源

在项目中维护 `review.json`。以下为虚构结构示例。`targets` 的键与计划一致，`resources` 的键对应 `works.json` 的稳定 ID。除了计划对象，对所有纳入工作都要逐一登记。

```json
{
  "targets":{
    "示例项目":{"work":"w1","reason":"正式版在致谢中注明项目原名"},
    "示例档案":{"status":"pending","reason":"馆藏号待核实"}
  },
  "resources":{
    "w1":{
      "status":"partial","note":"材料声明第 2 段公开标注表，原始访谈限授权使用。",
      "links":[{"url":"https://example.org/records/1","role":"标注表"}],
      "ignored":{"https://github.com/example/dependency":"引用的通用依赖"}
    }
  },
  "followup":"已追查各方向近期综述与档案索引。历史方向仍缺未数字化材料。"
}
```

1. 对象选 `work`，或 `status` 为 `pending` / `excluded` 并说明 `reason`。名称或标识不一致时要有对应依据。`public` 指所述研究产物公开，`partial` 指仅部分公开，`restricted` 指需申请，`unavailable` 需要明确未公开声明，`unknown` 指材料不足，`na` 要说明该工作无需独立资源。每条 `note` 写依据位置和限制。网页可见、许可证、完整系统、运行成功和独立复现分别核实。只读到摘要时不推断未公开。
2. 查看代码、软件、数据、材料声明和补充信息。将获得授权的文本按 `source_files.json` 登记，如 `{"w1":["local/paper.html","local/appendix.txt"]}`。路径限项目内 txt、md、html、xml。也会检查 `fulltext.json` 映射。使用 `python survey.py reconcile DATA` 查看 `unreviewed`、`scanned` 和 `doi_leads`。扫描只提供线索，未映射的网页、图片、PDF 或动态内容依靠人工。保留明确的本地对应关系，勿把原文、私人路径或受限链接带入公开报告。
3. 一个工作可以有多个仓库、数据存档、注册库或档案。`links` 逐条写 `url` 和 `role`，区分核心实现、分析脚本、数据、评测、服务与第三方复现。检查原作者、归属、版本和授权。GitHub 条目同步加入 `repos.json` 并核查元数据，HTML 中的论文关联仓库可以按论文、机构、仓库和用途搜索，不要求已有星标统计。仓库更名以核实的 `repo` 与 `canonical` 对应关系为准。无法进表时在链接的 `reason` 说明。无关依赖逐条进 `ignored`。其他领域按实际产物核查，不用代码数量衡量质量。
4. 每次补查后复核筛选表，执行 `python survey.py audit DATA --strict` 和 `python survey.py reconcile DATA --strict`。筛选未完成、未解释的漏项或漏登记链接均须处理。方向未饱和先补查，仍不足时在 `followup` 写明做了什么、哪些结论受限。严格检查允许有依据的未知，不能据此声称无遗漏。交付 `out/resource-ledger.csv` 和审计结果。旧项目添加 `review.json` 即可启用。

## 以研究问题组织阅读

在 `meta.directions[]` 对应项中加入 `guide`。`meta.start_direction` 可指定首先展示的方向，默认第一个。用于检索的其他名称与参与单位分别放在作品的 `aliases`、`affiliations` 字符串数组。主导单位的统计口径不变。

```json
{
  "guide":{
    "tab":"服务效果",
    "headline":"延长开放时间后，哪些人增加了到访？",
    "focus":[{"id":"w1","steps":["分馆记录","时段比较"],"lead":"晚间到访增加。","caveat":"未追踪独立读者，无法判断是否吸引了新人。"}],
    "path":[["w1","分时观察","比较不同开放时段的到访记录。"]]
  }
}
```

每个方向先回答一个问题，选 1–3 张卡写关键判断和最重要的限制。`steps` 可写材料、方法和观察，也可省略。历史研究可以并列不同史料，理论研究可以列假设与推论。单篇只展示适用内容。`focus` 可含交叉工作。`path` 只用主方向工作，按首发时间展示，包含所有 `featured`，不按篇数截断。未写导读时沿用已有字段，不生成额外结论。检查「查看全部」「仅主方向」与分类树数量一致。期刊年只统计已核实的期刊卷期 `publication_year`，会议与在线时间另列。
