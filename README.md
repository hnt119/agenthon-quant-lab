# Agenthon Quant Lab

[GitHub · hnt119/agenthon-quant-lab](https://github.com/hnt119/agenthon-quant-lab) · [Portfolio walkthrough](https://hnt119.github.io/projects/quant-finance-agents/) · [Install the toolkit](#reproduce-the-four-btc-studies)

**Execution results did not establish a meaningful repair advantage on these short financial programs.** GPT-6 Luna delivered 35/36 correct programs with a failure notice and 36/36 with a failure notice plus execution results. The difference was one edit that could not be applied. Both repairs passed on all 35 mutually evaluable pairs. The registered meaningful-benefit criterion was not met. [Financial repair case study and offline reproduction](reports/authored-failure-feedback-v1/README.md)

**Which agent workflows help produce financially correct software under a limited budget?** At Agenthon 2026 Track 1, Team 166 built an agent that could generate every requested file and still get the accounting wrong. That experience led us to test what a program did, what evidence an agent could inspect, and whether it could use that evidence to repair the calculation. [Team attribution](docs/attribution.md)

**Once the calculations are correct, does the investment strategy remain useful after costs and comparison with a simple alternative?** A separate set of BTC studies uses verified Python accounting to ask that investment question. The debugging studies score programs. The investment studies measure financial outcomes.

<a id="check-the-calculation"></a>

## Agenthon development

**A completed program can still contain financial errors.** In one live trial a repaired program wrote all five required files but failed 13 of 35 financial checks. Later, candidate R29 passed 1,066 of 1,167 checks yet solved only 22 of 86 whole tasks. Checking the trade accounting independently caught mistakes that successful execution missed. [Execution and accounting evidence](docs/agenthon-architecture.md#three-decisions-from-the-archive)

**Did inspection and self-debugging make better use of the call budget?** The bounded ReAct agent could select an input to inspect before submitting a program. Two early ReAct trials exhausted their four-call budgets on tool-interface failures before executing generated code. These runs exposed integration problems; they did not establish whether inspection improved financial correctness. A subsequent live comparison allowed one diagnostic call before ordinary repair on four tasks. Both settings passed 2/4, but the diagnosis never activated, and an observer error affected every solve. The benefit of an activated diagnosis remains unknown. [What ran, the controls and the original receipt identities](research/process/agenthon-comparisons.md)

<a id="test-the-repair"></a>

## Controlled financial debugging

**Complete workflows.** Can inspection, testing and iterative editing improve financial code? We compared direct repair, ReAct, Self-Debugging and constrained official SWE-agent on twelve starting projects. Under the written final rule, Luna direct delivered 12/12 correct programs and constrained official SWE-agent 11/12, with one absent final. The methods differed in tools and call budgets. The original scores, corrected eligibility and separate standard-library diagnostic are preserved in the [workflow report](reports/financial-source-workflows-v3/README.md).

**Revision after an actual failure.** Twenty-three of 24 first proposals passed. For the remaining refund calculation, both revisions saw the failed source, contract, public examples, expected answers and a failure notice. Only one also saw the actual discrepancies. Both fixed the error. One pair could not establish a general advantage. [Failed-proposal pilot](reports/failed-proposal-feedback-v1/README.md)

**Execution feedback on known failures.** We held the model and revision opportunity fixed across 36 authored failures in twelve financial families. Giving the model the actual failing public outputs added one correct delivery. The notice-only edit on that task could not be applied, so there was no numerical verdict for it. This comparison isolates the added feedback within a single revision. [Comparison table, worked currency conversion and limitations](reports/authored-failure-feedback-v1/README.md)

<details>
<summary>Earlier controlled studies of financial traces, binary choices and matched tools</summary>

**Can a trace explain an error that a final balance cannot?** In the same twelve scripted settlement programs, 12/12 completed, 2/12 passed all financial checks initially, and fixed repair rules without and with numerical feedback finished at 5/12 and 7/12. The policies themselves differed. Consider one purchase: from $1,000, four units at $100.50 left $598 before fees. The $2 fee should have taken cash to $596, but the program still showed $598. Tracing the intermediate calculations located 8/8 visible errors, compared with 4/8 using final balances alone. Both repair rules still missed this fee. [Twelve-program matrix](reports/workflow-lab-v1/README.md) · [Worked cash trace](reports/workflow-lab-supplement-v1/README.md#follow-wf05-cash-without-mixing-units) · [Reproducible archive (ZIP)](https://github.com/hnt119/agenthon-quant-lab/releases/download/workflow-lab-v1.0.0/agenthon-workflow-lab-1.0.0.zip)

**We tested whether numerical feedback helped models choose the correct rule on a restricted set of financial programs.** Across three trials of ten defects, Luna repaired 28/30 without the verdict and 30/30 with it. Both extra repairs involved one dividend-entitlement case. Sol repaired 30/30 both ways. Every condition preserved all 30 correct assignments. A deterministic rule also repaired 10/10 and preserved 10/10 in one pass because a failed check identified the only alternative. [Live model comparison](reports/feedback-comparison-v2/README.md) · [Deterministic reference](reports/feedback-deterministic-reference-v1/README.md)

**Additional tool information did not establish a repair advantage.** Luna’s direct method repaired 22/24 defects and damaged 4/12 originally correct programs. Testing a proposed repair fixed 18/24 defects and damaged 0/12. Both finished with 30/36 correct, a descriptive total. In the registered primary comparison, inspection repaired 19/24 defects versus 22/24 directly, a difference of −12.5 percentage points (family-paired 95% interval −33.3 to +8.3). Sol repaired 24/24 and damaged 0/12 with each method. Its zero-width intervals reflect that ceiling on these tasks. They cannot establish equivalence on unseen problems. [Matched study and worked purchase](experiments/matched-financial-repair-v2/README.md) · [Public report and replay](reports/matched-financial-repair-v2/README.md)

</details>

<a id="what-survived-the-cost-of-trading"></a>
<a id="evaluate-the-investment-idea"></a>

## Investment research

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

[References and research archive](research/README.md) · [Follow a result through verification](research/process/README.md) · [Negative results](docs/negative-results.md). For source development, start with the [developer guide](docs/development.md) and [contribution guide](CONTRIBUTING.md). Software carries the Team 166 MIT notice. The two bundled BTC data products and their derivatives have separate terms. [Data notices](DATA-NOTICES.md) · [License](LICENSE)
