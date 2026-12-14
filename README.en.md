# research-survey-html

Turn a research question into an **offline HTML review**. Follow each finding to its sources, see where the evidence comes from and check its limits.

[Offline demo](#offline-demo) · [Install in your assistant](docs/usage.md#安装) · [中文](README.md)

[![Sample report in Chinese on AI agents and scientific discovery, showing the overview, a key finding and its evidence chart](docs/preview.png)](docs/preview.png)

## Get started

With Python 3.9+ available, run this in your project directory.

```bash
git clone https://github.com/lyangfan/research-survey research-survey-html
```

Ask an assistant with access to the project and a shell to follow the skill.

> Use `research-survey-html/SKILL.md` to review how hybrid work affects employee retention. Write the report in English.

## Choose a depth

The assistant waits for your choice before searching. Reply with a number or give a time budget up front. For example, 20 minutes selects Quick.

| Tier and estimated time | Use it to | Remaining risks |
|---|---|---|
| **1 Express** · 5–10 min | Scan abstracts to decide whether to dig deeper | Landmark or contrary findings may be missed. An empty search cannot establish novelty. |
| **2 Quick** · 15–30 min | Shortlist approaches with one extra search round and selected full texts | Niche methods and failed attempts may be missed. |
| **3 Standard** · 1–2 h | Prepare a proposal using multiple sources and core full texts | Some methods may remain unverified. |
| **4 Deep** · 2–5 h | Seek every full text and check counterevidence and reproducibility | Paywalls and unavailable data can limit verification. |

[Runs can take longer](benchmarks/README.md#极速档实测). Deeper checks usually cost more. Keep the project to [expand one topic](references/workflow.md#增量扩展) or [revise findings with PDFs](references/fulltext.md).

## Offline demo

From the cloned directory, run the following commands and open `examples/agent-science-mini/out/survey.html`.

```bash
python survey.py build examples/agent-science-mini --strict --offline --no-map
python survey.py verify-report examples/agent-science-mini --offline --no-map
```

For a machine-readable menu, run `python survey.py modes --lang en --json`.

[CLI examples](docs/usage.md#命令行) · [Workflow](references/workflow.md) · [Changelog](CHANGELOG.md) · [MIT](LICENSE) · [Third-party notices](NOTICE)
