# Agenthon Quant Lab

Agenthon Quant Lab is a local Python toolkit for checking financial programs and testing investment ideas. At Agenthon 2026 Track 1, Team 166’s coding agent could produce every requested file and still get the accounting wrong. Quant Lab makes those calculations inspectable, from the fee on one trade to the cost of five years of trading. [Portfolio walkthrough](https://hnt119.github.io/projects/quant-finance-agents/) · [Install and reproduce the BTC studies](#reproduce-the-four-btc-studies) · [Team attribution](docs/attribution.md)

## Check the calculation

**A program can finish and still be wrong.** Did twelve scripted settlement programs calculate every required result correctly? All **12/12** finished. Only **2/12** passed every financial check before repair. A successful run established that the code executed. Replaying the accounting showed whether to trust its output. [View evidence for the twelve programs](reports/workflow-lab-v1/README.md) · [Download the scripted study (ZIP)](https://github.com/hnt119/agenthon-quant-lab/releases/download/workflow-lab-v1.0.0/agenthon-workflow-lab-1.0.0.zip)

## Test the repair

**Following the cash identifies the missing fee.** Where did one purchase go wrong? The program and independent calculation both started at $1,000 and reached $598 after the purchase. The $2 fee should have taken cash to $596. The program still showed $598. That first difference locates the fault in this transaction. Other inputs still need checking. [View the aligned calculations](reports/workflow-lab-supplement-v1/README.md#follow-wf05-cash-without-mixing-units)

**A simple rule solved the binary choice.** A separate study had twenty starting programs and two possible rules per program. Keeping the rule when all checks passed and choosing the alternative when a check failed repaired **10/10 defects** and preserved **10/10 correct programs** in one pass, with no model calls. [View the deterministic reference](reports/feedback-deterministic-reference-v1/README.md)

**Numerical feedback helped Luna on one underlying problem.** In separate matched calls without and with feedback, GPT-6 Luna repaired **28/30** and **30/30** defective assignments. GPT-6.2 Sol repaired **30/30** in both conditions. Each total counts three responses to ten defective programs. Luna’s two extra repairs involved the same dividend-entitlement problem. Every condition preserved all correct programs. The check resolved the binary choice, so the study leaves debugging errors with several plausible causes open. The public checker reproduces aggregate results. Regrading individual responses requires the private programs and answers. [View the model comparison](reports/feedback-comparison-v2/README.md)

<a id="what-survived-the-cost-of-trading"></a>

## Evaluate the investment idea

**Trading costs reversed the ranking.** Did daily momentum finish ahead of a simple BTC/cash allocation? Each simulated account started at $10,000 on the same previously examined 2020–2024 Bitstamp BTC/USD history. Daily momentum held BTC when the closing price exceeded its level 20 sessions earlier and held cash otherwise, with trades at the next eligible price. The passive account set its BTC allocation annually using earlier signals.

| Assumption per fill | Daily momentum | Passive BTC/cash |
|---|---:|---:|
| Zero fees and slippage | $121,771 | $71,281 |
| Base costs (50 bp fee, 10 bp adverse slippage) | $39,414 | $70,715 |

These are ending account values using minute-candle prices as execution proxies. The intervals for the signal’s predictive effect and its net Sharpe difference versus passive both include zero. This sample leaves a repeatable advantage unproven. [View the financial study](reports/btc-financial-v1/README.md) · [Find the cost at which the ranking changed](reports/btc-cost-break-even-v1/README.md)

- **Weekly decisions reduced trading costs.** Fills fell from 188 to 80. At base costs the weekly account ended at $48,686, ahead of daily momentum and behind passive. Its maximum drawdown was slightly deeper (73.34% versus 71.82%). Timing and exposure changed alongside costs. [View the weekly comparison](reports/btc-weekly-cadence-v1/README.md)
- **Lower drawdown came with lower ending wealth.** Restoring a 50% BTC target on positive-signal Mondays produced a 45.02% maximum drawdown and $25,334.67 ending wealth. Putting half the starting capital into the weekly strategy and leaving $5,000 in cash produced a 64.45% drawdown and $29,342.96. The 19.43 percentage-point reduction has a conditional 95% interval of 0.66 to 23.82 points on this history. [View the allocation comparison](reports/btc-weekly-allocation-v1/README.md)
- **The additional FFT filter reduced returns.** The fixed frequency-based filter lowered the base-cost net return from +294.14% to +41.83%. Average BTC exposure fell from 57.69% to 34.26%, while maximum drawdown fell from 71.82% to 70.28%. The filter missed enough of the price gains to leave less wealth after costs. [View the filter comparison](reports/btc-financial-v1/README.md)

The four reports describe retrospective studies. The separate registered paper observation follows the allocation question on newly observed prices and records completed and missed decisions as they occur. [View the observation protocol and dated register](observations/README.md)

<details>
<summary>Frozen protocols for the BTC comparisons</summary>

[Daily momentum and the FFT filter](experiments/btc-financial-v1/protocol.json) · [Transaction costs](experiments/btc-cost-break-even-v1/protocol.json) · [Decision frequency](experiments/btc-weekly-cadence-v1/protocol.json) · [Weekly allocation](experiments/btc-weekly-allocation-v1/protocol.json)

</details>

## Reproduce the four BTC studies

In an activated Python 3.12+ virtual environment, run from any writable directory. The package contains the admitted data and reference records, so the four commands run offline after installation. Choose fresh output folders on each run.

```sh
python -m pip install agenthon-quant-lab==0.5.0
quant-lab doctor
quant-lab btc-study --out runs/momentum
quant-lab btc-cost-break-even --out runs/costs
quant-lab btc-weekly-cadence --out runs/weekly
quant-lab btc-weekly-allocation --out runs/allocation
```

Open `runs/momentum/report.md` for the original result and `dashboard.html` in the same folder for the daily decisions. Open `README.md` in each follow-up folder for its findings and figure. [Installation and output guide](docs/user-guide.md) · [v0.5.0 qualification](docs/releases/v0.5.0.md) · [PyPI package](https://pypi.org/project/agenthon-quant-lab/0.5.0/)

## What works today

| Workflow | Outputs | Independent checks |
|---|---|---|
| European options | Call/put prices, five Greeks, volatility scenarios | Discounted bounds, parity, payoff quadrature, finite-difference convergence |
| Historical daily portfolios | Gross/net period tables, equity and drawdown CSV/SVG, frozen inputs | Strict session dates and mappings, continuous cash and holdings, independent benchmark paths |
| Single-asset SMA strategy | Gross/net returns, drawdown, exposure, turnover, costs, cash/trade/P&L ledgers, buy-and-hold | Hand-reconciled fixture, accounting identities, next-session timing, future-data invariance |
| Research and experiments | Search 12 papers and 18 evidence records by topic, date, mechanism or outcome | Canonical sources, source hashes, explicit unknowns and evidence categories |

## Research programme

The [six-study catalogue](research/programme.json) links five completed comparisons to four retrospective experiments. Daily momentum and the FFT gate share the original run. The cost, weekly cadence and weekly allocation studies each have their own protocol and receipt. Cross-asset validation remains proposed.

## Agenthon origins

Team 166’s agent inspected task inputs, generated financial programs and used a bounded repair attempt. In one diagnostic trial the repaired program produced all five required files, yet failed 13 of 35 accounting checks. The R29 evaluation passed 1,066 of 1,167 checks across the public roster and completed only 22 of 86 tasks successfully. Quant Lab independently verifies cash, holdings and equity and keeps failed outcomes in the denominator. [Three engineering cases and their evidence](docs/agenthon-architecture.md#three-decisions-from-the-archive) · [Attribution](docs/attribution.md)

## Architecture and verification

```mermaid
flowchart LR
    CLI[Local CLI] --> E[Python calculations]
    Skill[Optional checkout-based Codex skill] --> CLI
    I[Protocol and hashed inputs] --> E
    E --> L[Ledger and metrics]
    L --> V[Independent financial replay]
    V --> R[Report, dashboard and receipt]
    V --> S[Verified static BTC projection]
    A[Curated archive and programme] --> P[Public projections]
    P --> W[Portfolio article]
    S --> W
```

The project article displays saved research results. Its European option calculator uses a bounded browser approximation checked against 64 Python reference cases. The toolkit runs the financial research locally. [Portfolio walkthrough](https://hnt119.github.io/projects/quant-finance-agents/) · [Implemented modules and verification](docs/financial-workbench.md)

## Explore the toolkit

```sh
quant-lab example options --out runs/first-option
quant-lab example historical --out runs/btc-q2
quant-lab archive experiments self-debugging --status failed
quant-lab reproduce runs/first-option --out runs/repeated
```

Check the option prices, Greeks and assumptions in `runs/first-option/report.md`. The separate Q2 2025 daily example compares SMA, buy-and-hold and cash. Each output path must be fresh. Local data and run bundles can include private inputs. [Models and supported inputs](docs/user-guide.md) · [Historical portfolio guide](docs/historical-workflow.md) · [Optional skill setup](docs/plugin-guide.md)

For the evidence trail, explore the [research walkthrough](research/process/README.md), [practical paper cases](research/process/paper-cases.md), [research index](research/README.md), [experiment register](experiments/README.md) and [negative results](docs/negative-results.md). For source development, start with the [developer guide](docs/development.md) and [contribution guide](CONTRIBUTING.md). Software carries the Team 166 MIT notice. The two bundled BTC data products and their derivatives have separate terms. [Data notices](DATA-NOTICES.md) · [License](LICENSE)
