# 示例：agent-science-mini

从一份真实中文综述（Agent 驱动的自主科学发现，用户指定的时间范围 2024-01 至 2026-10，核查日期 2026-10-01）中抽取的精简数据集：10 篇代表作、8 个团队、8 个时间轴事件、8 个开源仓库、7 个方向。全部为真实条目；论文元数据核对自 arXiv / Semantic Scholar / Crossref，GitHub 数据为 2026-10-01 快照。仅用于演示格式与渲染，不代表完整结论。

```bash
# 在仓库根目录，直接离线体验或验证
python survey.py build examples/agent-science-mini --strict --offline --no-map
python survey.py benchmark examples/agent-science-mini --gold benchmarks/ai-science.json

# 如需地图和完整截图，可在首次联网构建时运行
python scripts/build.py examples/agent-science-mini -o out/agent-science-mini.html
python scripts/screenshot.py out/agent-science-mini.html --outdir out/screens   # 自动使用 Playwright Chromium 或系统 Chrome（也可 --chrome PATH）
python scripts/export_bibtex.py examples/agent-science-mini --out out/references
```

`meta.json` 中的 `time_range` 和 `kicker` 里的时间段来自原综述用户的明确要求，并非技能默认值：技能本身不设默认时间范围，用户没指定时间范围就省略 `time_range`（页面不显示时间段，“范围与方法”写“未设时间限制”）。

`meta.json` 中 `map.resolution: "50m"`（显示新加坡），`map.merge` 把台湾、香港、澳门几何并入 `CN`，与“范围与方法”中的计数口径一致。

`works.json` 中有 3 条标了 `"featured": true`（The AI Scientist、AI co-scientist、CRESt）：它们是里程碑/旗舰工作，分类树图优先显示，代表作表可用“★ 仅里程碑”筛选。

示例保留原有调研的时间与 GitHub 快照。10 篇工作均标为人工选取，未保留原始逐轮检索日志，无法据此估算检索召回率、饱和度或筛选流程。`analysis.json` 提供三条发现、一项争议和一个研究问题，取代重复的摘要。可点击证据查看对应文献、定位与来源。`works.json` 分别记录首次公开与正式引用年份。评测命令仅核对三个已知样本。

首页“补充全文”提供两篇论文的演示清单。条目用于测试按篇回传和二次复核，不表示出版方收费。Co-Scientist 提供公开全文入口。`python survey.py request examples/agent-science-mini` 可生成聊天提示和 CSV。实际使用时先获取能公开访问的版本，只邀请用户补充尚未获得的关键资料。参见[复核步骤](../../references/fulltext.md)。
