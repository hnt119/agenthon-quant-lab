# When do backtest errors change an investment conclusion?

**At 00:05 UTC on 3 January 2020, a backtest bought 1.436943 BTC using a closing price that would only become available the next midnight.** The valid account still held its $10,000 in cash. Repeating that timing error across five years made momentum appear to beat passive BTC/cash by **1.8691 net Sharpe units**. With information available at each decision, momentum actually trailed by **0.0459**. Both books recorded 188 fills and spent exactly the same fraction of days invested.

A much quieter error also reversed the ranking. Omitting sell-side fees left the correct trading dates intact and turned a small Sharpe deficit into a small lead. A third error lost track of BTC at year-end and changed neither ranking. This experiment follows all three from the first incorrect entry.

## One comparison, two definitions of “ahead”

Each account started with $10,000. Daily momentum held BTC when the last completed UTC close exceeded its close 20 sessions earlier, and cash otherwise. The passive account reset its BTC weight each January to the fraction of positive eligible momentum signals observed before that year and let the allocation drift between resets. The clean accounts paid a 20 bp fee and 4 bp of adverse slippage per fill at the first eligible trade-bearing minute open at or after 00:05 UTC. Cash earned zero interest.

The table gives the momentum book for each case. Differences are **momentum minus passive**. Net Sharpe is the primary measure, computed from daily changes in total wealth using the sample standard deviation and 365-day annualization. Ending wealth is the secondary measure. The passive book had a Sharpe of **1.1687**, ended at **$71,054**, and had a **53.50%** maximum daily-close drawdown in all four cases.

| Momentum book | Net Sharpe | Sharpe difference | Ending wealth | Wealth difference | Max drawdown | Sharpe ranking vs clean |
|---|---:|---:|---:|---:|---:|---|
| Clean control | 1.1228 | −0.0459 | $77,551 | +$6,497 | 62.61% | Passive leads |
| Same-day closing signal | 3.0378 | +1.8691 | $5,495,492 | +$5,424,438 | 24.22% | Reversed |
| Sale fee omitted | 1.2057 | +0.0371 | $93,609 | +$22,555 | 60.54% | Reversed |
| Year-end wealth carried as cash | 1.1215 | −0.0471 | $77,322 | +$6,268 | 62.60% | Unchanged |

Only the clean control satisfied the financial contract. In every case momentum finished wealthier. The clean result reproduces the published example in which more dollars and a higher risk-adjusted return point to different accounts. [Full case table, including exposure, fills and fees](cases.csv) · [Original cost study](../btc-cost-break-even-v1/README.md)

![Two separate signed axes compare momentum with passive BTC/cash. The future close and the omitted fee reverse the clean Sharpe ranking. All four wealth differences are positive.](comparison.svg)

## The first wrong entry

- **Timing.** On 1 January the defective book first consulted that day’s closing signal. Both signals still called for cash. On 3 January the faulty decision used the 3 January close at a $6,942.55 morning quote, paid a $19.96 fee, and ended the day at $10,545.60. The correct decision used the 2 January close and made no trade. The faulty book changed *which* days earned BTC returns while retaining the clean book’s 57.69% average closing exposure.
- **Sale fee.** On 26 February 2020 both books sold 1.360432 BTC at the same $9,334.054884 modeled fill. The correct proceeds were $12,672.95 after the $25.40 fee. The defective book credited $12,698.35. Subsequent purchases could deploy the excess cash. Across the sample this raised ending wealth by $16,057.83 relative to clean. Every archived decision and execution timestamp still matched.
- **Carry.** On 1 January 2021 the correct book carried 1.388478 BTC and $0 cash into a positive signal and held. The faulty book silently turned those units into $40,255.86 of cash at the prior close, then bought 1.383765 BTC and paid an $80.35 fee. At that day’s close it was already $138.57 behind. It finished $229.59 behind clean. The aggregate fill count and average closing exposure concealed the broken inventory history.

The clean book had no divergent entry across 1,827 evaluation dates. The first-event ledger pairs the correct and faulty account at the same observation, including cash and BTC before and after execution. [First-event ledgers and timestamps](first-events.json)

## What verification added

All four books finished and produced finite summaries. The published cost workflow also compares its decision records to the archived book and independently replays the finances. The decision check identified the future signal on 1 January 2020 and the unexpected year-boundary trade on 1 January 2021. It accepted the missing-fee case. The existing financial replay caught that case at the first incorrect fee and accepted the clean control.

For this study a separate 40-digit Decimal calculation read the admitted CSV, rebuilt signals and annual weights, solved fills, and checked both portfolios from opening balances to annual and pooled metrics. It identified each error on the same first date. For the year boundary it located the lost opening inventory before the extra trade. A second pass with each declared fault deliberately reproduced its incorrect book, verifying the size of the measurement. [Verification receipt](verification.json) · [Independent calculation](../../studies/backtest_errors/independent.py)

## Scope and the next test

The three faults were authored and frozen before measuring their effects. The previously examined Bitstamp BTC/USD history uses 2017–2019 for initial calibration and 2020–2024 for evaluation. Fills are minute-candle proxies, fees and slippage illustrative. These rankings describe one observed path and one cost setting. They provide no estimate of the frequency of coding-agent errors or the probability of an investment advantage on new returns. The study calculated no sampling interval.

Quant Lab grew out of Four Sigma’s Agenthon 2026 Track 1 work. A private offline regrade of four preserved outputs from the team’s R29 Black–Scholes task reproduced its original **local** score of 1.0, with all 39 checks passing. Here, the question moves from whether the same outputs receive the same grade to whether a completed financial calculation supports the conclusion a reader would draw. [Team attribution](../../docs/attribution.md)

**Proposed matched repair test.** Reserve fresh programs, independent financial problem families, and clean controls. Use separate development tasks to demonstrate room for improvement. Give paired agents the same starting program, contract, ordinary checks, public inputs, one revision, and the same model, tool and token ceilings. Randomize condition order. Only the feedback condition receives the first independently observed discrepancy and its date, without a patch. Freeze the corpus, withheld tests and paired family-aware analysis before the first scored revision.

Count a **correct repair** when the final program satisfies all withheld timing and accounting checks and preserves previously correct behavior. Count an **incorrect investment conclusion** when its primary net-Sharpe rank differs from the independently computed rank under the declared tie and undefined rules. Record secondary wealth disagreements separately. Count **damage** when a previously valid clean program fails a withheld check after revision. Record an explicit decision to decline a repair as **abstention** and retain missing, invalid and unscorable submissions as distinct outcomes in the assigned denominators. Compare paired exact repair rates and report clean damage alongside them. No agents were evaluated in the present study.

## Reproduce offline

From this source revision with the toolkit’s Python 3.12+ numerical dependencies installed, run:

```sh
python scripts/backtest_errors.py --out runs/backtest-errors --check reports/backtest-error-conclusions-v1/cases.csv
```

Choose a fresh output directory on each run. The command admits the saved source data and checks the clean portfolios against the published 0.40 cost-grid row, rebuilds the four cases, and checks every column of the saved table. It writes the CSV, figure, first-event ledger pairs and verification receipt. Source setup, if needed before working offline, is `python3.12 scripts/setup.py`; use the resulting `.venv/bin/python` for the command. This study ships on the review branch. The public v0.5.0 package contains the earlier BTC studies.

[Frozen study protocol](../../studies/backtest_errors/protocol.json) · [Protocol-only commit](https://github.com/hnt119/agenthon-quant-lab/commit/ec67f3d585fe26f0151a3948aa7eeea0b3cce510) · [Market snapshot and first-stage study design](../../experiments/btc-financial-v1/) · [Archived cost-grid reference](../btc-cost-break-even-v1/grid.json)

The table, figure, derived ledgers and data-derived text adapt Zielak (mczielinski), *Bitcoin Historical Data*, Kaggle v706, normalized by ff137. This study uses the existing Quant Lab session extract and adds the declared error simulations and comparisons. [Data attribution and CC BY-SA 4.0 terms](../../DATA-NOTICES.md)
