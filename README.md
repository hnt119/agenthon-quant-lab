# Agenthon Quant Lab

I built Quant Lab to answer two questions that grew out of Agenthon 2026. When a financial program produces an answer, how can we check the calculation? When the calculation is sound, does the investment idea still work after trading costs? [GitHub repository](https://github.com/hnt119/agenthon-quant-lab) · [Interactive research article](https://hnt119.github.io/projects/quant-finance-agents/) · [Install the toolkit](#quickstart)

<a id="agenthon-development"></a>

**Four Sigma (Team 166) — Top 5 final score (distinct scores) · Top 10 development score (team-reported).**

Our team built an agent that wrote financial programs. I’m Yixuan Huang. I contributed the Docker baseline with tested repair and output isolation, plus diagnostics for model responses. One repaired program produced all five required files but failed 13 of 35 financial checks. I developed Quant Lab independently after the competition. [Attribution and standings](docs/attribution.md) · [Archived trial](docs/agenthon-architecture.md#three-decisions-from-the-archive)

[Can we trust the calculation?](#check-the-calculation) · [Does the investment idea survive implementation?](#investment-research)

<a id="two-findings-to-start-with"></a>
<a id="financial-software-locate-the-accounting-error-then-test-the-repair"></a>
<a id="check-the-calculation"></a>

## The cash ledger showed where the $2 went missing

One scripted program bought four units at $100.50 from $1,000 cash. The purchase left **$598**. The program reported that balance as final, even though a **$2 fee** was due. The correct final cash was **$596**.

    Purchase    $1,000 − (4 × $100.50) = $598
    After fee     $598 − $2            = $596

Across eight transactions with a visible error, checking successive balances identified the first wrong step in **8/8**, versus **4/8** from final balances alone. Neither scripted repair fixed this purchase. [Inspect the transaction and independent calculation](reports/workflow-lab-supplement-v1/README.md#follow-wf05-cash-without-mixing-units)

<a id="controlled-financial-debugging"></a>
<a id="test-the-repair"></a>

### What counted as a usable repair?

In a separate model experiment, **direct repair** offered one edit. **ReAct** let the model choose what to inspect, change or test. **Self-Debugging** tested its first proposal and offered another try on failure. **SWE-agent** used its upstream editing and submission loop with restricted tools. Each workflow faced the same six defective and six correct starting programs per model. Luna’s direct method repaired all six defects and preserved all six correct programs. All 24 Self-Debugging first proposals across both models passed, leaving the revision step unmeasured. [Workflow comparison and corrected scores](reports/financial-source-workflows-v3/README.md)

When 23 of 24 model proposals passed on the first try, just one failure qualified for a paired revision. Both revisions fixed it. A follow-up gave Luna 36 authored failures across twelve families. Both conditions received the source, contract, public inputs, expected answers and a failure notice. Adding the actual failing outputs yielded **36/36 correct deliveries versus 35/36**. One edit could not be applied. All 35 pairs with two runnable edits passed in both conditions. The study did not establish a meaningful advantage on these short programs. [Actual failed proposal](reports/failed-proposal-feedback-v1/README.md) · [Paired results and editing failure](reports/authored-failure-feedback-v1/README.md)

<a id="investment-research"></a>
<a id="investment-research-how-much-of-the-return-survived-trading"></a>
<a id="what-survived-the-cost-of-trading"></a>
<a id="evaluate-the-investment-idea"></a>

## Trading costs reversed momentum’s lead

On 2020–2024 Bitstamp BTC/USD history, daily momentum held BTC after a positive 20-session price change and cash otherwise. The passive account set its BTC weight once a year from the fraction of earlier signals that were positive, then let it drift. Each started with $10,000.

| Ending wealth | Daily momentum | Passive BTC/cash |
| --- | ---: | ---: |
| Before fees and slippage | $121,771 | $71,281 |
| With a 0.50% fee and 0.10% adverse slippage per fill | $39,414 | $70,715 |

Momentum made **188 trades** and passive made **five**. Costs changed the cash available for the next trade and compounded over time. Buy-and-hold, which maintained full BTC exposure, finished at $129,705 after one entry. The daily signal’s estimated predictive effect and its base-cost risk-adjusted advantage over passive both had intervals that included zero. All four studies reuse this history and simulated minute-candle fills. [Original study, benchmarks and uncertainty](reports/btc-financial-v1/README.md)

| Question | Finding on this history |
| --- | --- |
| How much friction changed the ranking? | Momentum lost its risk-adjusted lead near 0.3071× base costs and its dollar lead near 0.4781×. [Read the two crossings](research/process/reading-the-results.md#one-cost-setting-two-rankings) |
| Did acting only on Mondays help? | Fills fell to 80 and wealth rose to $48,686, still below passive. Drawdown was slightly deeper than for daily momentum. [Weekly decisions](reports/btc-weekly-cadence-v1/README.md) |
| What did rebalancing add beyond half-sizing? | Restoring a 50% BTC target on positive Mondays reduced drawdown to 45.02% versus 64.45% with a fixed cash reserve, but ended with less wealth. [Allocation and drawdown](reports/btc-weekly-allocation-v1/README.md) |
| Did a frequency filter improve the signal? | Requiring a positive signal to pass a filter on the preceding 64 returns reduced BTC exposure and the base-cost return, from +294.14% to +41.83%. [FFT comparison](reports/btc-financial-v1/README.md#costs-delay-and-the-negative-fft-result) |

[Read the methods and check a number](research/process/reading-the-results.md) · [Separate prospective observation register](observations/README.md)

<a id="reproduce-the-four-btc-studies"></a>

## Quickstart

In an activated Python 3.12+ virtual environment, run from any writable directory. The published package bundles the BTC inputs and references. Use a fresh output folder for each reproduction.

```sh
python -m pip install agenthon-quant-lab==0.5.0
quant-lab doctor
quant-lab btc-study --out runs/momentum
```

Open `runs/momentum/report.md` for the results and `runs/momentum/dashboard.html` for daily signals, trades and holdings. [Setup and output guide](docs/user-guide.md) · [Published package](https://pypi.org/project/agenthon-quant-lab/0.5.0/)

<a id="explore-the-toolkit"></a>

## Reproduce a finding

**From the installed package**, reproduce the three follow-ups offline. Open `README.md` in each output folder for the figure, comparison and verification record.

```sh
quant-lab btc-cost-break-even --out runs/costs
quant-lab btc-weekly-cadence --out runs/weekly
quant-lab btc-weekly-allocation --out runs/allocation
```

**For the agent studies**, get the source at the revision containing all three completed comparisons. Run the linked Python 3.12 commands from the repository root.

```sh
git clone https://github.com/hnt119/agenthon-quant-lab.git
cd agenthon-quant-lab
git switch --detach 61f4c31c78a3cfeed8b74025239fa33c74d75102
```
Recalculating expected cash flows from inputs tests the financial arithmetic. Scoring recorded submissions reconstructs the comparison. Executing disclosed programs again uses the pinned, network-disabled Docker grader. These paths use the saved evidence and need no model credentials. A new model call would produce a new observation.

- [Locate an incorrect settlement step](reports/workflow-lab-supplement-v1/README.md) · [Download the original scripted settlement study](https://github.com/hnt119/agenthon-quant-lab/releases/download/workflow-lab-v1.0.0/agenthon-workflow-lab-1.0.0.zip)
- [Recompute corrected workflow scores and bounds](reports/financial-source-workflows-v3/README.md#reproduce-the-corrected-result)
- [Recalculate the failed-proposal pilot](reports/failed-proposal-feedback-v1/README.md#reproduce-the-result-offline) · [Check the 36 paired repairs or replay the programs](reports/authored-failure-feedback-v1/README.md#evidence-and-offline-reproduction)

<a id="architecture-and-verification"></a>
<a id="what-works-today"></a>

## Architecture and repository map

| Where to look | What it contains |
| --- | --- |
| [Financial models and CLI](src/agenthon_quant/) | European options and Greeks, spot trading, spectral features, historical examples and the installed entry point. |
| [BTC research engine](src/agenthon_financial/) · [independent ledger verifier](src/agenthon_financial/verify.py) | Features drive dated decisions, fills and valuations. Separate calculations reconstruct cash, quantities and portfolio metrics. |
| [Agent study implementations](studies/) · [scripted settlements](workflow_lab/) | Task contracts, controllers, accepted editing operations, withheld-input grading and public replay. |
| [Frozen experiments](experiments/) · [research reports](reports/) | Protocols, saved inputs and outputs, comparison tables, figures and verification receipts. |

<a id="research-programme"></a>

## Documentation and references

[User guide](docs/user-guide.md) · [Optional Codex skill](docs/plugin-guide.md) · [Developer guide](docs/development.md) · [Contribution guide](CONTRIBUTING.md)

[Agent research and paper mappings](research/process/README.md) · [Investment study catalogue](research/programme.json) · [Historical experiment archive](experiments/experiments.json) · [Negative results](docs/negative-results.md)

The software carries the Team 166 MIT notice. The five-year BTC study data and derivatives use CC BY-SA 4.0. The separate Q2 2025 BTC example uses CC BY 4.0. [Credits and data notices](DATA-NOTICES.md) · [Software license](LICENSE)
