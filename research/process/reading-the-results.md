# How to check a Quant Lab finding

## A cash balance anyone can audit

In settlement WF05, a program bought four units at $100.50. Its $598 balance correctly accounted for the $402 purchase from $1,000 cash. The contract also charged a $2 fee. Comparing balances before and after the fee reveals the first wrong step. A final balance alone could also be explained by paying the wrong price. The scripted revisions left this case defective. [Contract inputs, trace and independent arithmetic](../../reports/workflow-lab-supplement-v1/README.md#follow-wf05-cash-without-mixing-units)

Three experiments asked successively narrower questions about model-written Python.

| Question | Comparison and measurement | Finding and verification |
| --- | --- | --- |
| Which workflow delivered correct code? | Direct repair, ReAct, Self-Debugging and constrained official SWE-agent each faced twelve starting programs per model. Count repairs on six defective originals and preservation on six correct originals separately. | Luna’s direct method scored six in both groups. No Self-Debugging proposal triggered a revision in either model. The original scores, eligibility correction and separate standard-library diagnostic have distinct records. [Scoring and replay](../../reports/financial-source-workflows-v3/README.md#reproduce-the-corrected-result) |
| Would more feedback help after a real proposal failed? | Give two revisions of the same failed source the expected public answers. Only one also gets the observed outputs and identified mismatches. Grade both on withheld inputs. | Twenty-three of 24 first proposals passed. Both revisions fixed the one remaining refund error, leaving Sol’s revision effect unmeasured. [Paired refund study](../../reports/failed-proposal-feedback-v1/README.md) |
| Would the extra outputs help on known failures? | Compare the same two conditions on 36 authored programs from twelve families. Count an inapplicable edit as an unsuccessful delivery. | Luna delivered 35/36 versus 36/36. All 35 mutually gradable pairs passed both conditions. The notice-only edit failed to match the merchant-fee source text. This single difference fell below the registered benefit criterion. [Merchant-fee edit and independent replay](../../reports/authored-failure-feedback-v1/README.md#evidence-and-offline-reproduction) |

## One cost setting, two rankings

Can a rule finish with more dollars and still deliver less return per unit of risk? The table selects three **simulated settings from the frozen grid** for 2020–2024. Each account started with $10,000. The last column subtracts the passive BTC/cash Sharpe ratio from daily momentum’s.

| Cost multiplier | Fee / adverse slippage per fill, bp | Momentum ending USD | Passive ending USD | Difference in Sharpe |
| ---: | ---: | ---: | ---: | ---: |
| 0× | 0 / 0 | 121,770.72 | 71,280.72 | +0.152 |
| 0.40× | 20 / 4 | 77,551.28 | 71,054.09 | −0.046 |
| 1× | 50 / 10 | 39,414.43 | 70,715.27 | −0.341 |

**At 0.40×, momentum finished $6,497.19 ahead, but its Sharpe was lower.** Ending wealth compounds every daily return. Sharpe compares the average daily return with how much those returns vary. Here the cash rate is zero. For daily net returns the study uses $S=\sqrt{365}\,\bar r/s(r)$, where $s(r)$ is the sample standard deviation. [Portfolio books at each cost](../../reports/btc-cost-break-even-v1/grid.json) · [Accounting checks](../../reports/btc-cost-break-even-v1/verification.json)

Along this cost path, the risk-adjusted ranking changed first, near **0.3071×** (15.35 bp fee and 3.07 bp slippage). The wealth ranking changed near **0.4781×** (23.90 and 4.78 bp). One basis point is 0.01 percentage points. The estimates are midpoints between two simulated settings with opposite signs. Their bracket widths describe numerical precision. The study did not estimate economic confidence intervals for either crossover. [Curve, search procedure and sign brackets](../../reports/btc-cost-break-even-v1/README.md#where-the-differences-changed-sign)

### What went into the books

Daily momentum buys BTC when the last completed close exceeds the close twenty sessions earlier and holds cash otherwise. Passive BTC/cash resets its BTC weight at the start of each year to the fraction of earlier eligible signals that were positive. It then allows that weight to drift. The separately reported buy-and-hold portfolio keeps full BTC exposure. [Frozen protocol and fit](../../reports/btc-financial-v1/README.md#what-was-frozen)

The books use Bitstamp BTC/USD spot, 2017–2019 development data and five annual evaluation periods across 2020–2024. Positions carry over year ends. Fills use the first trade-bearing minute open at or after 00:05 UTC following a completed close. Each actual trade incurs the scenario’s fee and adverse slippage. At base costs, momentum’s 188 fills incurred $33,621.18 in total friction versus $176.71 across five passive fills. Costs also change subsequent position sizes. Depth, actual spreads and attainable fills were unobserved. [Price provenance and timestamps](../../experiments/btc-financial-v1/README.md) · [Pooled books and fills](../../reports/btc-cost-break-even-v1/README.md#pooled-outcomes-at-the-original-cost-settings)

Across those same years, the next executable-interval return averaged 20.7 bp higher after positive signals. Its paired 95% interval ran from −9.6 to +49.5 bp. Momentum’s base-cost Sharpe difference had an interval of −0.980 to +0.265. The original study resampled paired 20-session blocks within years. Both intervals include zero. None of the four retrospective studies supplies a new market cycle. [Statistical analysis](../../reports/btc-financial-v1/README.md)

### Reproduce the displayed rows

The public [v0.5.0 package](../../README.md#quickstart) includes this command. The frozen cost report retains the setup notes for its original development build. With Python 3.12 or later, run from a writable directory and choose a fresh output folder.

```sh
quant-lab btc-cost-break-even --out runs/costs
```

Open `runs/costs/README.md` for the figure. In `runs/costs/grid.json`, select the rows whose `lambda` is 0, 0.4 or 1. Each row gives `ending_equity` and `sharpe` under `portfolios.momentum20.pooled` and `portfolios.passive_mix.pooled`. The file `crossings.json` gives the differences at both ends of each sign bracket. For the settlement example, use the [source checkout and offline checker](../../reports/workflow-lab-supplement-v1/README.md#reproduce-this-readback).

The financial table adapts Zielak’s *Bitcoin Historical Data*, Kaggle v706, normalized by ff137, into simulated portfolio outcomes. The data-derived material carries CC BY-SA 4.0. [Attribution, source and license](../../DATA-NOTICES.md)
