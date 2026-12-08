# Where a missed sale fee changes the winner

On 26 February 2020, both momentum backtests sold the same BTC at the same price. The correct book held **$12,672.95** after the sale. The other held **$12,698.35** because it omitted a **$25.40** fee. The trade-date check passed both books. Across 94 sales, the faulty account ended **$16,057.83** too high and reversed which strategy led on net Sharpe at the worked cost setting.

**When would a researcher report the wrong winner?** Across the original cost grid, omitting sale fees favoured momentum over executable passive BTC/cash at **4 of 41 settings on net Sharpe** and **7 of 41 on ending wealth** where the correct books favoured passive. These are 41 assumptions applied to one previously examined BTC history.

| Original sampled λ (inclusive, step 0.05) | Net Sharpe winner, clean → faulty | Ending-wealth winner, clean → faulty |
| --- | --- | --- |
| 0.00–0.30 | Momentum → Momentum | Momentum → Momentum |
| 0.35–0.45 | Passive → Momentum | Momentum → Momentum |
| 0.50 | Passive → Momentum | Passive → Momentum |
| 0.55–0.80 | Passive → Passive | Passive → Momentum |
| 0.85–2.00 | Passive → Passive | Passive → Passive |

The four Sharpe reversals occur at λ = 0.35, 0.40, 0.45 and 0.50 (one-way fees 17.5–25 bp and adverse slippage 3.5–5 bp). The seven wealth reversals occur at λ = 0.50 through 0.80 (fees 25–40 bp and adverse slippage 5–8 bp). No sampled ties or undefined statistics occur. The two counts overlap at λ = 0.50; **10 of 41 settings change at least one winner**.

![Clean and faulty momentum-minus-passive differences across all 41 settings](comparison.svg)

[Full accessible 41-row table](grid.csv) · [All pooled and annual portfolio summaries](grid.json) · [Machine-readable summary](summary.json)

## What changed in the accounts

The fault is exactly PR #23’s `sale_fee_omitted`: omit the proportional fee from momentum sales, both in recorded charges and cash proceeds. Retain normal buy fees and adverse slippage. Carry the resulting cash and BTC into every later decision. **The passive comparator stays clean at the same costs.** We reconstruct the full transaction paths at each setting; this is not a fee subtraction from final wealth or an edit to an already computed Sharpe.

At the original worked λ = 0.40 (20 bp fee, 4 bp adverse slippage), the first affected sale is 26 February 2020 at the 00:05 UTC minute proxy. Selling 1.3604322242410387 BTC at $9,334.054884 per BTC produces $12,698.349047 before the fee. The required $25.396698 fee leaves **$12,672.95 cash**; omitting it leaves **$12,698.35**. The trade-date check accepts both books because it checks the decision and execution dates, not the sale proceeds. [Exact paired first sale](first-sale.json).

Those excess dollars can be spent on the next purchase. Repeated omitted sale fees and their subsequent compounding raise momentum’s final marked wealth from **$77,551.28 to $93,609.11**, an overstatement of **$16,057.83**. Passive ends at $71,054.09 in both comparisons. Thus ending wealth still favours momentum at this setting, while the net Sharpe difference changes from **−0.0458704173 to +0.0370629344** and reverses the Sharpe winner. The $16,057.83 is the effect of the full erroneous path, not the isolated first fee.

**A check another quant can use.** At an exit, reconcile net cash received to quantity sold × fill price minus the sale fee. Then compute both rankings from the corrected daily account. With full-investment entries, full exits, proportional costs and the same signals here, each omitted sale fee scales capital available for the next trade by 1/(1 − fee rate). At 20 bp per sale the terminal ratio is 0.998⁻⁹⁴ ≈ 1.20706. This accounts for the repeated reinvestment effect. Sharpe requires the daily returns on the corrected wealth path.

## Sampled boundaries

| Criterion | Last sampled momentum winner, clean | Next sampled passive winner, clean | Last sampled momentum winner, faulty | Next sampled passive winner, faulty |
| --- | --- | --- | --- | --- |
| Net Sharpe | λ 0.30 | λ 0.35 | λ 0.50 | λ 0.55 |
| Ending wealth | λ 0.45 | λ 0.50 | λ 0.80 | λ 0.85 |

These are **adjacent sampled brackets**, not exact continuous crossing estimates. No additional settings or root refinements were calculated. Same-sign samples cannot exclude an unobserved intervening crossing; there is no asserted global monotonicity theorem.

## Reproduce offline

From the source checkout containing this study, use Python 3.12 and the versions in [requirements-verified.txt](../../requirements-verified.txt). The v0.5.0 package predates this command. After dependency installation, both the data and references are local. No API key is needed. Create a fresh environment if necessary:

```sh
python3.12 -m venv .venv
```

```sh
.venv/bin/python -m pip install -r requirements-verified.txt
```

Regenerate the table, figure and earliest bad cash entry:

```sh
.venv/bin/python scripts/sale_fee_sensitivity.py --out runs/sale-fee-review --check reports/sale-fee-sensitivity-v1
```

Choose a new output directory. Open `first-sale.json` for the correct and faulty cash entries, `grid.csv` for both winners and `comparison.svg` for the two curves. `--check` compares every byte of the numerical grid, CSV, summary, first sale and figure against the archived outputs. `verification.json` records the frozen input hashes, executed source-file hashes, all-grid verification and output hashes. Its receipt records the frozen protocol commit rather than a self-referential final commit. The source archive’s Git revision identifies the final implementation; source hashes bind the executed implementation.

The protocol was committed at `2f188b1717883cfd09886764e7daa39eb394afeb` before any new outcomes were computed, on PR #23 head `047dd5d1a525482e477f8c8ba2b57ef09a551aa3`. [Frozen protocol](../../studies/sale_fee_sensitivity/protocol.json).

## Checks and limits

At each of 41 settings, the clean momentum and passive books match **all original pooled and five calendar-year portfolio fields**, at the existing strict comparison tolerance. The original financial replay accepts all clean paths. It rejects every positive-cost faulty path at the omitted sale charge and accepts the zero-fee path. Archived decision signatures remain identical; the fault does not alter the dates or signal rule.

For both clean and faulty accounts, a separate Decimal(40) reconstruction reads the admitted CSV and rebuilds signals, annual passive weights, transactions, balances, daily returns and all material metrics without importing the source trading engine or its financial verifier. All **82 two-account daily and metric replays pass**, including the endpoints of every observed ranking boundary. There are 299,628 checked portfolio-session records and 984 checked arm-period summaries. Passive paths match exactly within each clean/faulty pair. At zero fee, clean and faulty books and summaries are exactly identical. The original λ = 0.40 case values and paired first-sale snapshot match PR #23. Mutation tests reject changed sale charges/proceeds, inventory, returns and terminal metrics. [Verification receipt](verification.json).

The primary metric is pooled net daily-return Sharpe: arithmetic mean divided by sample standard deviation, multiplied by √365, with day one relative to initial $10,000 and cash days included. The secondary metric is terminal marked USD wealth. Strict winners require differences outside ±1e−10 Sharpe or ±$0.000001 wealth; inclusive bounds are ties, and missing/nonfinite statistics are undefined. A reversal requires opposite strict winners. Changes involving ties/undefined would be reported separately.

This reuses the original daily 20-session momentum rule, prior-close decisions, five-minute execution proxies, annual passive BTC/cash allocations, continuous inventory, zero interest and no terminal liquidation. The cost grid remains λ = i/20 for i = 0,…,40, with fee 50λ bp and adverse slippage 10λ bp per fill. It is a single retrospective market history with minute fill proxies, no confidence interval, no strategy selection and no prospective observations. It demonstrates sensitivity to one accounting fault; it does not establish profitability, real execution quality or an agent’s ability to find or repair it.

Derived BTC results adapt Zielak (mczielinski), *Bitcoin Historical Data* (Kaggle v706), normalized by ff137, under **CC BY-SA 4.0**. See [DATA-NOTICES.md](../../DATA-NOTICES.md).


## How the two parts fit together

Four Sigma’s recovered Black–Scholes outputs reproduced a local 39/39. A separate repaired backtest delivered five files but failed 13/35 financial checks. These observations motivated transaction-level verification. The historical calculations above show why a discrepancy can matter to a trading decision. A separate development pilot tested what happened when an agent also saw its date, field, observed and expected values. Both arms repaired the two completed pairs, but only verdict alone named both winners correctly in each. The fifth reply hit its output ceiling. The registered scored stage was never reached. [Verified Agenthon origins and attribution](https://github.com/hnt119/agenthon-quant-lab/blob/a9280ec050d72dd5a3fa72dfb186b62188e61e99/docs/agenthon-architecture.md#two-local-results-that-shaped-the-independent-studies) · [Synthetic pilot and private replay boundary](https://github.com/hnt119/agenthon-quant-lab/blob/a9280ec050d72dd5a3fa72dfb186b62188e61e99/reports/dated-discrepancy-v1/README.md#what-the-development-pilot-measured)

The separate prospective observation register follows newly arriving prices for different accounts. It contributes no observations to this retrospective sensitivity or synthetic pilot. [Observation protocol](../../observations/README.md)
