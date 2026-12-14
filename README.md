# research-survey-html

把研究问题整理成一份**离线 HTML 综述**。先看结论，再点开对应论文、证据位置和局限。

[离线示例](docs/usage.md#离线示例) · [其他安装方式](docs/usage.md#安装) · [English](README.en.md)

[![《AI 智能体与自主科学发现》示例报告，展示研究概览、关键发现及对应的证据图表](docs/preview.png)](docs/preview.png)

## 开始调研

需要 Python 3.9+ 和能读写项目、运行命令的 AI 助手。在项目目录克隆仓库。

```bash
git clone https://github.com/lyangfan/research-survey research-survey-html
```

把下面这句话发给助手，换成你关心的问题即可。

> 请按 `research-survey-html/SKILL.md` 调研混合办公对员工留任的影响，生成中文报告。

## 这次调研要帮你做什么决定？

只给主题时，助手会等你选档再检索。可回复编号或时长，比如「20 分钟」对应快速档。

| 档位与预计用时 | 适合做什么 | 局限 |
|---|---|---|
| **1 极速** · 5–10 分钟 | 看摘要，判断是否值得深入 | 易漏经典论文和反例，无法证明研究空白 |
| **2 快速** · 15–30 分钟 | 补查一轮，读关键原文，初选路线 | 可能漏掉小众方法和失败案例 |
| **3 标准** · 1–2 小时 | 跨库追踪，核读核心全文，准备开题 | 部分方法细节未经全文核实 |
| **4 深度** · 2–5 小时 | 逐篇找全文，核查反例和复现条件 | 付费全文和未公开数据可能限制判断 |

时间为估计值，[实测有超时和漏检](benchmarks/README.md#极速档实测)。查得越深，模型用量和费用通常越高。读完后可以[只深入一个方向](references/workflow.md#增量扩展)，也可以[补交 PDF 更新结论](references/fulltext.md)。

[使用指南](docs/usage.md) · [命令行](docs/usage.md#命令行) · [检索与核查](references/workflow.md) · [更新记录](CHANGELOG.md) · [MIT](LICENSE) · [第三方声明](NOTICE)
