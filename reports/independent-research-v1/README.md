# When can we trust a repaired backtest and its investment conclusion?

Two model replies repaired the same backtest. Both passed the independent books on four price paths. One reply then named the wrong portfolio as the Sharpe leader. Reading the two metrics directly from each verified ledger gave the correct answer both times. This stopped development run has one observed pair. It cannot establish whether revealing a dated discrepancy improves repair or reporting.

A separate financial test illustrates why the accounting matters even when the ranking survives. At the worked 20 bp fee and 4 bp slippage, omitting one sale fee on 59 later Bitstamp sessions overstated momentum wealth by $19.99 and left both leaders unchanged. On the earlier five-year path, repeated omissions of the same kind had overstated wealth by $16,057.83 and reversed the Sharpe ranking. A correct winner can coexist with a wrong book. [Earlier worked sale and cost sensitivity](../sale-fee-sensitivity-v1/README.md) · [Later sale and both books](../transfer-bitstamp-octnov2026-v1/README.md#transfer-of-the-omitted-sale-fee-error)

## What the agent added

Four Sigma (Team 166) encountered this distinction in Agenthon. Its recovered regular R29 Black–Scholes submission passed all 39 local checks on four original files. In a separate Bollinger-band trial, a repaired program delivered all five files but passed only 22 of 35 checks. The archived observations included buy signals while a position was already open. Quant Lab therefore asks three questions of a delivery. Did it produce a program? Does the ledger reconcile? Does the written conclusion follow from it? [Original Analyst and competition evidence](../../docs/agenthon-architecture.md#two-local-results-that-shaped-the-independent-studies)

| On the one completed development pair | Verified repair on four paths | Reported net Sharpe leader | Reported wealth leader |
| --- | --- | --- | --- |
| Pass/fail verdict | Yes | Active, correct | Passive, correct |
| Verdict plus first dated discrepancy | Yes | Passive, incorrect | Passive, correct |
| Repeat the original book's winners | No | Active, correct | Passive, correct |
| Always choose passive | No | Passive, incorrect | Passive, correct |

The active account had public-path Sharpe 7.5036 versus passive 7.4751, but ended with $11,976.76 versus $12,320.03. Scoring the program and the two claims separately exposes both kinds of mistake. A deterministic reporting check can calculate the leaders after reconciliation. Across all six registered development contexts, repeating the starting winners got both right on three and always choosing passive on two. Each repaired zero of five assigned defects. [Completed metrics, assumptions and arithmetic](../dated-discrepancy-v2-development/README.md)

Each arm delivered one repair against five assigned defects. Neither reached its clean control. Two generations used 5,879 input and 1,661 output tokens, 15.41 seconds of measured generation time and $0.001565225 at list prices. Token counting succeeded for a third slot, then the connection reset during qualification before generation. One slot was confirmed unsent and nine were unrun. The frozen stop ended development, and the 24 scored programs stayed sealed. The prior v1 development stopped separately after five generations. [v2 billing and assignments](../dated-discrepancy-v2-development/receipt.json) · [v1 development record](../dated-discrepancy-v1/README.md)

**Where is a model useful?** When a contract specifies every term in a small supported rule vocabulary, the repair itself can be calculated. On eight new *public synthetic* paths with three supported declarations each, reconstruction corrected all 15 faulty books, preserved all nine correct ones, reported both metric outcomes correctly on all 24 (including an undefined Sharpe), and abstained on four additional ambiguous or unsupported contracts. It required 24 two-account replays, plus 144 independent scoring replays and zero model calls. These are repeated paths in a constrained language. They do not measure free-form code repair or form matched comparisons with the stopped pilot. In the earlier completed 36-failure model comparison, both conditions repaired all 35 mutually evaluable pairs. One notice-only edit could not be applied. Taken together, these studies support deriving claims from verified accounts and measuring any added model value on tasks a simple rule cannot already solve. [Deterministic methods and prior comparisons](../deterministic-repair-reference-v1/README.md)

## A reusable check for a supplied ledger

Supply a contract and dated candidate ledger as data. The checker reconstructs cash, units, costs, equity and both leaders with independent Decimal arithmetic. It reports the first divergent date, account and field. Only a fully reconciled book receives an investment conclusion. A diagnostic alongside the verdict shows whether the error changed either ranking. [File formats, CLI and tolerances](../../studies/ledger_review/README.md)

On a clean synthetic example all 28 account-date rows reconciled. Separate, intentionally faulty books first diverged at a January 5 signal that used the same day's information, a January 8 sale that omitted $70.02 in fees, and a January 9 equity mark inflated by $1,000. The last error preserved all trade times, terminal wealth and both reported winners. The independent check caught it at that day's valuation. These authored cases establish detection on known examples. Their frequency says nothing about how often agents make those mistakes. [Inspectable inputs, books and receipts](../ledger-review-v1/README.md)

A separate reviewer wrote a supported 35% passive-target contract and ledger from the public schema. Its first submissions exposed timestamp ambiguities. After correcting only the timestamp fields, all 16 account-date rows reconciled. Adding $2.50 to one cash entry produced an abstention. This agent-authored integration example adds one independently calculated book. Study sample sizes are unchanged. [Independent fixture, first attempts and replay](../ledger-review-usability-v1/README.md) · [Three reader paths and their limits](../research-usability-v1/README.md)

## Did the financial result transfer?

We froze the date boundaries and admission rules before calculating the new returns. The first candidate failed admission. January 6–8, 2015 each had 1,440 minute labels but no positive-volume minute to support a close or fill. The single registered fallback used October 1–November 28, 2026. These dates had not been evaluated as portfolio outcomes in the repository's Bitstamp studies. The venue, partially shared calibration history and hypothetical minute-fill convention carry over. This is retrospective evidence; the separate prospective register continues under its own protocol. [Rejected period](../transfer-bitstamp-pre2017-v1/README.md) · [Admitted data and attribution](../../experiments/transfer-bitstamp-octnov2026-v1/README.md)

| After 50 bp fee and 10 bp adverse slippage per fill | Daily 20-session momentum | Passive BTC/cash |
| --- | ---: | ---: |
| Net return on $10,000 | −0.96% | −16.30% |
| Ending wealth | $9,904.02 | $8,369.60 |
| Net Sharpe, annualized daily | −0.4791 | −5.4012 |
| Mean daily-close BTC exposure | 18.64% | 52.66% |
| Maximum daily-close drawdown | 5.59% | 18.01% |
| Fills | 2 | 1 |
| Modeled fees and slippage | $119.42 | $33.14 |

Momentum held BTC on 11 of 59 closing dates. Lower exposure during a decline helps explain its smaller loss. Passive entered with the 55.37% weight calculated from prior eligible signals through December 2025; both accounts started in cash on October 1. The five-year base-cost Sharpe difference had been −0.3414. Here it was +4.9220, from daily returns annualized over a short window. Under the frozen paired 20-session block procedure, 457 of 4,000 resamples had an undefined Sharpe difference. The rule withholds the entire Sharpe interval. The companion conditional return-difference interval was +2.74 to +28.79 percentage points. With only about three block lengths, two active fills, and the same market, predictive skill remains unresolved. [All cost and timing settings, ledgers and independent verification](../transfer-bitstamp-octnov2026-v1/README.md)

## Offline reproduction

The original Decimal transfer check reconstructs balances, trades and numerical metrics. A second standard-library checker reads the recorded execution timestamps, quotes and close marks against admitted data, and recomputes both categorical leaders. Both checks run during reproduction. [Independent market readback](../transfer-bitstamp-octnov2026-v1/independent-stdlib.json)

The 21-artifact replay is available from the [pinned research source ZIP](https://github.com/hnt119/agenthon-quant-lab/archive/8a620a8d588c36afe79ca033e6b78863938a66c9.zip). Extract it and open a terminal in the extracted repository root. The same ZIP contains the supplied-ledger checker, the [independent usability fixture](../ledger-review-usability-v1/README.md) and the reader assessment. The PyPI v0.5.0 commands cover the earlier four BTC studies.

Set up Python 3.12 once with access to the pinned dependencies, then run the replay to a **new** output directory. With an existing environment containing the repository's pinned NumPy and SciPy, its Python interpreter can run the second command directly in place of `.venv/bin/python`. Only setup requires package access. The replay reads bundled sessions and public scoring evidence offline.

```sh
python3.12 scripts/setup.py
.venv/bin/python -B scripts/reproduce_independent_research.py --out runs/independent-research-fresh
```

Open `runs/independent-research-fresh/reproduction.json` to inspect each comparison. The later portfolio metrics are in `market/summary.json`; `receipt.json` and `mechanical-reporting-check.json` separate verified repairs from written rankings.

The command regenerates the public model-scoring arithmetic, deterministic repair reference, candidate-ledger checks, six paired later-period scenarios and the [article data](public.json). Its reproduction receipt records byte identity separately from numerical agreement under the transfer protocol. Withheld model submissions and price paths remain private. The [method-specific replay](../dated-discrepancy-v2-development/README.md#offline-reproduction-and-its-limits) states what an independent public reader can check.

The later-period session data and derived market figures adapt Zielak (mczielinski), *Bitcoin Historical Data* (Kaggle v706), normalized by ff137, and Bitstamp BTC/USD minute data collected by ff137. Changes include joining source histories, constructing daily trade proxies, and calculating hypothetical portfolios. The combined adaptation is available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source licenses and hashes](../../experiments/transfer-bitstamp-octnov2026-v1/README.md)

Recorded cumulative exposure is $1.827259525 settled plus $0.020669950 held, or **$1.847929475**. These are reconciled local list-price records; provider invoices and unrelated account activity are unknown. The fresh work used no paid inference or data.

**Practical implication.** Check trades and valuations independently, then derive the ranking from those verified numbers. Keep any future evaluation of free-form reasoning for fresh, ambiguous contracts with demonstrated room above deterministic baselines. For investment evidence, let the already registered prospective accounts accrue observations under their fixed rules.
