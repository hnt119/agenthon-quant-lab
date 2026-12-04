# Agenthon Quant Lab

[GitHub repository](https://github.com/hnt119/agenthon-quant-lab) · [Research walkthrough](https://hnt119.github.io/projects/quant-finance-agents/)

**How can we trust AI-generated financial software and the investment decisions derived from it?** Agenthon Quant Lab grew out of the work of Four Sigma (Team 166) in Agenthon 2026 Track 1, where a program could run successfully and still get the accounting wrong. The project combines independent financial checks, reproducible research records and controlled studies of program repair. [Contributions and attribution](https://github.com/hnt119/agenthon-quant-lab/blob/main/docs/attribution.md)

The two research tracks ask whether tools help an agent produce correct financial software, and whether a checked investment rule survives trading costs and comparison with a simple alternative. The published **0.5.0 Python package** provides the four BTC reproductions below, European option pricing, spot-portfolio examples and the curated archive. The later agent experiments have their own source-based reproduction paths.

## Install and reproduce

Use an activated Python 3.12+ virtual environment and a writable working directory. The CLI runs independently of Git, Codex and API credentials. Each study uses bundled inputs and writes to a fresh folder.

```sh
python -m pip install agenthon-quant-lab==0.5.0
quant-lab doctor
quant-lab btc-study --out runs/momentum
quant-lab btc-cost-break-even --out runs/costs
quant-lab btc-weekly-cadence --out runs/weekly
quant-lab btc-weekly-allocation --out runs/allocation
```

Open `runs/momentum/report.md` and its offline `dashboard.html` to explore the original daily decisions. The follow-ups write `README.md` and a figure in each output folder. Their `verification.json` and `run.json` record accounting checks and artifact hashes. [Output guide](https://github.com/hnt119/agenthon-quant-lab/blob/v0.5.0/docs/user-guide.md) · [Release qualification](https://github.com/hnt119/agenthon-quant-lab/blob/v0.5.0/docs/releases/v0.5.0.md)

## Four questions on the same BTC history

The evaluation covers five previously examined calendar years, 2020–2024, on Bitstamp BTC/USD spot. Each account starts with $10,000. Momentum holds BTC after a positive change over 20 completed daily sessions and cash otherwise. Its next eligible execution follows the signal. Passive BTC/cash sets its allocation annually from earlier signals. Its weight need not match momentum’s exposure in the evaluated year.

At base costs every fill incurs a 50 bp fee and 10 bp adverse slippage. Prices are delayed minute-candle proxies, with available size and actual latency unobserved. These four reports contain zero prospective observations.

1. **Did daily momentum beat passive BTC/cash?** A $10,000 daily momentum account finished at $39,414 after costs. The passive account finished at $70,715. Adding the fixed FFT filter reduced cumulative net return from +294.14% to +41.83%. The predictive-return and momentum-minus-passive Sharpe intervals both include zero. [Report](https://github.com/hnt119/agenthon-quant-lab/blob/v0.3.0/reports/btc-financial-v1/README.md) · [Protocol](https://github.com/hnt119/agenthon-quant-lab/blob/v0.3.0/experiments/btc-financial-v1/protocol.json)
2. **Where did costs reverse the comparison?** Increasing both fee and slippage along the declared cost path erased daily momentum’s net-Sharpe advantage over passive near 0.3071× base costs. Their ending wealth crossed near 0.4781×. These descriptive thresholds are conditional on that sample and cost ratio. [Report and figure](https://github.com/hnt119/agenthon-quant-lab/blob/364f042d0e056d73736f08dfb61cf3d9ff9b2bfd/reports/btc-cost-break-even-v1/README.md) · [Protocol](https://github.com/hnt119/agenthon-quant-lab/blob/78f7486cbee975600b9d7f581533595f507a64f6/experiments/btc-cost-break-even-v1/protocol.json)
3. **Did weekly decisions help?** Monday execution using the completed Sunday signal cut fills from 188 to 80. Weekly finished at $48,686, above daily and below passive. Weekly maximum drawdown reached 73.34%, compared with daily’s 71.82%. Both weekly Sharpe comparisons have paired intervals spanning zero. [Report and figure](https://github.com/hnt119/agenthon-quant-lab/blob/cc751a9aaf65fb0d6fbc210bc317b18ae1abd91f/reports/btc-weekly-cadence-v1/README.md) · [Protocol](https://github.com/hnt119/agenthon-quant-lab/blob/997f4f7d7f0ea2932a3f9caa3d8233c3983ccfc4/experiments/btc-weekly-cadence-v1/protocol.json)
4. **What did restoring a 50% BTC target change?** At base costs, restoring the target on positive-signal Mondays cut maximum drawdown to 45.02%, compared with 64.45% for $5,000 in weekly momentum plus $5,000 held in cash. The reduction was 19.43 percentage points (paired conditional 95% interval +0.66 to +23.82). The target ended with $25,334.67 versus $29,342.96. Its BTC weight could drift between decisions. The interval uses resampled returns from the same historical paths. [Report and figure](https://github.com/hnt119/agenthon-quant-lab/blob/v0.5.0/reports/btc-weekly-allocation-v1/README.md) · [Protocol](https://github.com/hnt119/agenthon-quant-lab/blob/v0.5.0/experiments/btc-weekly-allocation-v1/protocol.json)

The independent checks cover information timing, trades, fees, BTC holdings, cash and closing marks. The economic evidence remains retrospective and inconclusive. [Portfolio walkthrough](https://hnt119.github.io/projects/quant-finance-agents/)

## Reproduce the financial software research

The source archive compares direct repair, ReAct inspection, Self-Debugging with public tests and a constrained official SWE-agent workflow. Follow-up studies hold the model and revision opportunity fixed to investigate execution feedback. In the latest comparison, a failure notice yielded 35/36 correct deliveries and adding execution results yielded 36/36. One notice-only edit could not be applied. Both methods passed all 35 mutually evaluable pairs, and the registered meaningful-benefit criterion was unmet.

The reports provide the contracts, saved observations, independent calculations and limitations. Their commands require a source checkout and Python 3.12. Recalculating the grades and paired analysis uses saved evidence; replaying submitted source programs additionally uses the registered Docker grader. Both paths run without model calls. A new model experiment requires its own authorization and resource controls. [Complete workflow comparison](https://github.com/hnt119/agenthon-quant-lab/blob/61f4c31c78a3cfeed8b74025239fa33c74d75102/reports/financial-source-workflows-v3/README.md) · [Execution-feedback report and offline reproduction](https://github.com/hnt119/agenthon-quant-lab/blob/61f4c31c78a3cfeed8b74025239fa33c74d75102/reports/authored-failure-feedback-v1/README.md#evidence-and-offline-reproduction)

## Other commands

```sh
quant-lab example options --out option-example
quant-lab example historical --out historical-example
quant-lab archive papers FFT
quant-lab --help
```

CSV works with the base package. For Parquet input use `python -m pip install 'agenthon-quant-lab[parquet]==0.5.0'`. The optional Codex skill installs from its own tagged checkout. [Skill guide](https://github.com/hnt119/agenthon-quant-lab/blob/v0.5.0/docs/plugin-guide.md)

The installed archive contains twelve selected papers and eighteen curated historical experiment records. Later model studies are indexed in the source research programme. [Current research records](https://github.com/hnt119/agenthon-quant-lab/blob/main/research/process/README.md)

Software carries the Team 166 MIT notice. The 2017–2024 BTC study extract and financial derivatives use CC BY-SA 4.0. The separate Q2 2025 example uses CC BY 4.0. [Data sources, credits and licenses](https://github.com/hnt119/agenthon-quant-lab/blob/v0.5.0/DATA-NOTICES.md)
