# Agent Workflow Lab 1.0.0 research artifact

This standalone ZIP accompanies the deterministic settlement study. It has a different version and distribution path from the Quant Lab Python package.

Twelve synthetic financial programs complete execution. Only two original programs pass the full set of accounting checks. A fixed repair procedure using numerical feedback finishes with seven correct programs, compared with five for a different rule without feedback. One failure is particularly instructive: the check detects a missing $2, but the repair rule chooses an already-correct price field. The study measures the scripted procedures on the declared examples. [Results and figure](https://github.com/hnt119/agenthon-quant-lab/blob/b9f56bce181592c26cd3ba478213b80044540652/reports/workflow-lab-v1/README.md)

| Archive identity | Qualified value |
|---|---|
| Filename | agenthon-workflow-lab-1.0.0.zip |
| Source and recorded results | b9f56bce181592c26cd3ba478213b80044540652 |
| Size | 813,964 bytes |
| SHA-256 | f9db6495acebaa6db237ad8c73921f20c24873c3a29612782ee64265ec594faa |

The ZIP includes the public fixtures, typed interpreter, scoring and independent checking code, recorded observations, original timing, tables, SVG figure, documentation, tests, license and content manifest. Two clean hosted extractions on Linux x86-64 with Python 3.12.16 and 3.13.18 each matched all 38 committed members, ran 36 focused tests, reproduced six deterministic outputs from fresh execution and all nine saved artifacts through replay. Both ZIPs downloaded from CI matched the original macOS-qualified SHA-256. CI artifacts have short retention. The [retained hosted receipt summary](https://github.com/hnt119/agenthon-quant-lab/blob/e83774892fc8e94192b77343a573cd334540f978/docs/research-artifacts/workflow-lab-1.0.0-hosted.json) and [hosted qualification run](https://github.com/hnt119/agenthon-quant-lab/actions/runs/46823102557) identify the checks.

Use the [clean Git build and rerun commands](https://github.com/hnt119/agenthon-quant-lab/blob/e83774892fc8e94192b77343a573cd334540f978/docs/research-artifacts/workflow-lab-1.0.0.md) or, after obtaining the ZIP, verify its SHA-256, extract into a new directory and follow the [extracted run and replay instructions](https://github.com/hnt119/agenthon-quant-lab/blob/b9f56bce181592c26cd3ba478213b80044540652/research/workflow-lab/artifact.md). The later [analytical supplement](https://github.com/hnt119/agenthon-quant-lab/blob/e1b73be6a3a378e6bcf229b2e128cb43889f81f9/reports/workflow-lab-supplement-v1/README.md) has its own source revision. Its analysis extends the research without changing the original ZIP.
