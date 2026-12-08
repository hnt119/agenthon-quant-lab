# Agenthon Quant Lab

**How can we trust AI-generated financial software and the investment decisions derived from it?**

[GitHub repository](https://github.com/hnt119/agenthon-quant-lab) · [Interactive portfolio walkthrough](https://hnt119.github.io/projects/quant-finance-agents/) · [Install the Python toolkit](#quickstart)

<a id="agenthon-development"></a>
<a id="check-the-calculation"></a>

**Agenthon 2026 · Four Sigma (Team 166)**<br>
Top 5 final score (distinct scores) · Top 10 development score (team-reported)

Our team built a coding agent for quantitative finance. In one local trial its repaired program produced all five requested files, yet failed 13 of 35 financial checks on trade accounting.

I’m Yixuan Huang. I contributed the Docker agent baseline with tested repair and output isolation, and diagnostics for model responses. After the competition I built Quant Lab to reconstruct the accounting independently, compare repair methods on the same programs, and test investment rules with the cost of implementing them included. [Competition scores and individual contributions](docs/attribution.md) · [Competition evidence](docs/agenthon-architecture.md#three-decisions-from-the-archive)

## Two findings to start with

**Financial software.** Does seeing the failing output help an agent make a repair? On 36 short programs, a failure notice with the expected answers yielded 35 correct deliveries. Adding the actual failing outputs yielded 36. Both repairs passed on every pair where both edits could be applied. [Repair comparison](reports/authored-failure-feedback-v1/README.md)

**Investment research.** Does daily momentum justify trading BTC? From $10,000, it finished at $39,414 after simulated costs. An annually adjusted passive BTC/cash account finished at $70,715. Both the predictive and risk-adjusted comparisons remained inconclusive. [Investment study](reports/btc-financial-v1/README.md)

**Research follow-up.** Two model replies repaired the same ledger and disagreed about the Sharpe winner. A separate 59-session Bitstamp transfer shows how the same accounting error can leave the ranking intact. [Independent checks, later market results and offline reproduction](reports/independent-research-v1/README.md)

<a id="controlled-financial-debugging"></a>
<a id="test-the-repair"></a>

## Financial software: locate the accounting error, then test the repair

Consider a purchase of four units at $100.50 with $1,000 cash. The account should have $598 after buying the units and $596 after paying the $2 fee. The program finished at $598. Inspecting intermediate balances located the missing deduction. Across eight visibly faulty scripted transactions, intermediate states identified the first wrong step in eight, versus four from final balances alone. Locating the step still left the repair to be made. [Worked transaction and independent arithmetic](reports/workflow-lab-supplement-v1/README.md#follow-wf05-cash-without-mixing-units)

**Which complete workflow delivered correct Python?** Direct repair offered one edit. Our ReAct adaptation let the model choose what to inspect, edit or test. Self-Debugging automatically tested a proposal and offered a revision after failure. Constrained official SWE-agent used its upstream editor and submission loop. Each faced the same six defective and six correct starting programs, including currency valuation, coupon accrual and risk calculations. Scoring both groups catches a method that repairs a defect but breaks a working program.

| Luna workflow | Repaired / 6 defects | Preserved / 6 correct |
| --- | ---: | ---: |
| Direct repair | 6 | 6 |
| ReAct | 5 | 4 |
| Self-Debugging | 6 | 6 |
| SWE-agent | 6 | 5 |

SWE-agent delivered no eligible final on one of its twelve starts. All 24 Self-Debugging first proposals across Luna and Sol passed, so its revision step never ran. The workflows had different call allowances. The report retains the original scores, the eligibility correction and a separate numerical diagnostic for four interface rejections. [Methods, original and corrected results](reports/financial-source-workflows-v3/README.md)

**What did execution feedback add?** When we waited for models’ own proposals to fail, 23 of 24 passed on the first try. Both revisions fixed the remaining refund error. We then gave Luna 36 *authored* failures across twelve families. Each condition received the same source, contract, public inputs, expected answers and failure notice. Only one also saw the observed outputs and mismatched fields. The notice-only merchant-fee edit asked to replace text that did not match the file, so it produced no final program. Both repairs passed on all 35 mutually evaluable pairs. Added feedback did not meet the registered criterion for a meaningful benefit. One model attempt per condition on these small, specified tasks leaves its value on unfamiliar programs open. [Refund pilot](reports/failed-proposal-feedback-v1/README.md) · [Paired study and worked currency conversion](reports/authored-failure-feedback-v1/README.md)

<a id="investment-research"></a>
<a id="what-survived-the-cost-of-trading"></a>
<a id="evaluate-the-investment-idea"></a>

## Investment research: how much of the return survived trading?

We tested whether a positive 20-session price change predicted the next tradable BTC/USD return. The signal, `close[t] / close[t−20] − 1`, needs 21 completed UTC closes. The daily rule held BTC on a positive signal and cash otherwise. At each year’s start, the passive comparator allocated to BTC using the fraction of earlier signals that had been positive, then let its weight drift. Buy-and-hold provided the full BTC exposure comparison.

We used 2017–2019 for development and five chronological evaluation years, 2020–2024, on Bitstamp spot data. Accounts carried their balances across years and earned zero interest on cash. Fills used the first trade-bearing minute open at or after 00:05 UTC following the signal. Base costs were a 0.50% fee and 0.10% adverse slippage per fill. These minute prices are proxies. The archive does not establish executable size or spreads. [Data and protocol](experiments/btc-financial-v1/README.md)

**Did the signal predict returns and beat a passive allocation?** After positive signals the next return averaged 20.7 basis points more than after nonpositive signals. The paired 95% interval (−9.6 to +49.5) included zero. At base costs, daily momentum traded 188 times, passive BTC/cash five times and the buy-and-hold account once. BTC appreciated over the five years. The fully invested account earned the most and suffered the deepest decline of these three. [Returns, exposure and risk](reports/btc-financial-v1/README.md)

| Portfolio at base costs | Ending USD | Max. drawdown |
| --- | ---: | ---: |
| Daily momentum | 39,414 | 71.82% |
| Passive BTC/cash | 70,715 | 53.52% |
| Buy-and-hold | 129,705 | 76.66% |

**Where did costs reverse the ranking?** Scaling the fee and slippage together, daily momentum lost its advantage over passive at **0.3071×** base costs for net Sharpe (return relative to variability) and **0.4781×** for ending wealth. Those thresholds depend on the fee/slippage ratio and history. [Cost curves](reports/btc-cost-break-even-v1/README.md)

**Did trading less often help?** Acting only on Mondays cut fills from **188 to 80** and raised ending wealth to **$48,686**, still below passive. Timing and exposure changed too. Weekly drawdown was slightly deeper than daily’s, and both weekly Sharpe comparison intervals included zero. [Cadence comparison](reports/btc-weekly-cadence-v1/README.md)

**Did a smaller allocation reduce risk?** Restoring a 50% BTC target on positive-signal Mondays cut peak-to-trough loss from **64.45% to 45.02%** versus running the weekly strategy with half the starting capital and holding $5,000 in cash. The target also finished with less wealth, **$25,335 versus $29,343**. The paired drawdown interval is conditional on the observed paths. [Allocation and drawdown](reports/btc-weekly-allocation-v1/README.md)

**Could filtering noisy signals avoid bad trades?** The fast Fourier transform (FFT) filter kept a positive signal only when a larger share of the variation in the last 64 returns was concentrated in fewer frequencies. Its cutoff was fixed on the development years. It reduced average BTC exposure from 57.69% to 34.26% and cumulative base-cost return from +294.14% to +41.83%. All four reports reuse historical prices. A separate registered observation follows two paper accounts on newly arriving prices and dates each completed or missed decision. [FFT results](reports/btc-financial-v1/README.md#costs-delay-and-the-negative-fft-result) · [Prospective register and schedule](observations/README.md)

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

**Independent research.** One missing $25.40 sale fee left too much cash to reinvest. Across 94 sales the error overstated terminal wealth by $16,057.83 at the worked cost setting. Inspect the first incorrect entry, see where it changes the strategy ranking, and reproduce the result offline. [Financial study and reviewer walkthrough](reports/sale-fee-sensitivity-v1/README.md) · [Dated-feedback agent pilot](https://github.com/hnt119/agenthon-quant-lab/blob/a9280ec050d72dd5a3fa72dfb186b62188e61e99/reports/dated-discrepancy-v1/README.md)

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
