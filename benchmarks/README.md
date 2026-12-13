# 跨领域回归与联网抽查

## 离线流程

```bash
python benchmarks/matrix.py --out out/matrix.json
python -m unittest discover -s tests -v
```

`matrix.py` 将 [18 个主题](domains.json) 与 quick、standard、deep、methods、discovery、update 交叉，共 108 个临时项目。`--smoke` 运行其中六个，`--root` 可指向另一份代码用于比较。CI 仅跑离线测试。

每个项目用真实标题和 DOI，配合一条干扰记录、重复 RIS 和合成的作者、筛选决定、结论及访问状态。检查导入、去重、中英文排序、未核验状态、具名对象、档案资源、方向导读、阅读清单、严格构建、导出、标识符评分和补读范围。六种情形依次覆盖仅背景、已有公开入口、本地文本、核心方法、争议双方和明确关闭补读。构建样本分别覆盖旧格式、百分比、共同分母计数、同单位测量、争议排序和纯文字重点。更新模式另查原稿不变。浏览器交互、绘图比例与展开打印由 `tests/test_reader.py` 单独验证。结果不能衡量综述内容或估计未知论文的召回率。

## 可选的联网测试

以下命令会向公开学术数据库发送 `domains.json` 中的检索词。使用独立、可写的测试目录。重跑同一路径会复用成功的查询和分页。换新目录取得新快照。若查询失败，先重试并检查状态，避免用空结果替代。下列重放只读取通过哈希检查的完整检索池。

```bash
python benchmarks/live.py --live --subset general --out out/probes/live
python benchmarks/live.py --live --subset biology --out out/probes/biology
python benchmarks/live.py --live --focus --out out/probes/focused
python benchmarks/live.py --live --numbers --out out/probes/numbers
python benchmarks/replay.py out/probes --out out/probes/replay.json
python benchmarks/year.py --live --through 2026-12-13 --out out/probes/year
```

已知论文定位测试保留每条查询前 10 条。生物学用 PubMed 与 Europe PMC，其他方向用 Crossref，部分方向加 Europe PMC。具名检索会使用已知题名、项目、作者或刊名线索。标题补查使用相同提示词，Crossref 另外限定期刊或会议类型。直接比对规范化 DOI，生物学再要求 PMID 一致。测试过程中不把 DOI、PMID 当成检索式。水稻的千分位写法是在看到遗漏后追加的诊断，必须单列。

## 2026-12-13 的一次运行

[逐主题结果](results.csv) 中的 `kw`、`name`、`title`、`numeric_retry` 是各策略跨来源最佳命中位次，空白表示未命中或未运行。只有水稻运行了 `numeric_retry`。`raw`、`merged` 为该主题的原始与合并记录数。`mixed_exact_matches` 是全部记录混合去重后的精确匹配条数。`topic_score_rank` 和 `title_score_rank` 在同一候选池上使用相同的中英文主题与具名提示词，仅改变排序模式。`access_hint` 表示另行按 DOI 查询发现了待核实的公开入口。`workflow_passes` 是通过的离线模式数。

| 已知工作定位，按策略累计 | 生物学 | 其他 | 总计 |
|---|---:|---:|---:|
| 宽泛主题 | 1/10 | 0/8 | 1/18 |
| 增加具名检索 | 8/10 | 7/8 | 15/18 |
| 增加标题补查 | 9/10 | 8/8 | 17/18 |
| 针对水稻补查数字变体 | 10/10 | 8/8 | 18/18 |

- 85 条逻辑查询返回 700 条记录，混合合并为 643 条。最初两条超时，重试后完成。18 篇已知目标各匹配一条。仅用标题时会遗漏包含作者或刊名线索的案例。按具名词排序时，进入前五的目标从 15 增至 17，统计方法个案由第 5 降到第 9。保留默认主题模式。
- 年度抽查另用五个生命科学主题，每个库最多六条。2026 年窗口内共取回 60 条，其中 6 条记录的在线日期在 2025 年，印刷日期在 2026 年。另有一条 2026 年在线、标注 2027 年卷期的记录。未逐项核验相关性或正式引用年份。
- 独立的访问入口测试将 18 个公开 DOI 作为关键证据输入 `request --discover`。超时、503 后缩小批次，保留成功结果，重试失败项并离线复核版本。10 条有可进一步检查的入口，其中生物学 8 条。其余 8 条包含一个仅找到预印本的案例。缺少入口不能证明收费。Zotero 测试用模拟本地 API 和临时文件。
- 对比 `af34d15` 时，108 个用例未使用给定英文排序词，54 个多索取了全文，24 个 DOI 大小写评分失败。这些计数可重叠。更新后 108 个用例均通过。此处的测试输入与实现共同开发，不能充当独立留出集。

联网排序随数据库变化。查询次数不等于 HTTP 请求次数。仓库只保存方案与汇总，原始响应、文献全文、个人库和机器路径不提交。
