# Transfer to 59 later Bitstamp sessions

**In the fixed 1 October–28 November 2026 window, daily momentum lost 0.96% after the original base costs, while the executable passive BTC/cash account lost 16.30%.** Starting from $10,000 each, they ended at **$9,904.02 and $8,369.60**. Momentum had the better observed net Sharpe and ending wealth in this short period. It did not make a net profit.

The primary net Sharpe difference was **+4.9220** (−0.4791 versus −5.4012). This is the unchanged √365 annualized ratio of daily arithmetic return to sample standard deviation, not a forecast of annual performance. The conditional 95% Sharpe interval is **withheld**: **457 of 4,000** predeclared block-bootstrap draws had an undefined Sharpe contrast. No undefined draw was discarded to manufacture an interval.

## What transferred, and what changed

The 20-session completed-close momentum rule, prior-day information cutoff, positive-volume delayed minute-open proxies, fractional spot balances, both-side costs, zero cash interest and final close mark are unchanged. There is no FFT gate or parameter search. The annual passive weight remains the expanding frequency of positive eligible momentum signals since 2017, measured strictly through the preceding December 31: **1,809/3,267 = 55.3719% BTC for 2026**.

Both accounts start in clean cash on October 1. Passive executes that fixed 2026 weight on the first evaluation day and drifts thereafter; it does not import January–September inventory or returns. This boundary entry differs from an uninterrupted January-start account. Momentum made **two fills**, and was invested for **11 of 59 closing observations**. Passive entered once. Their mean closing BTC exposures were **18.64% and 52.66%**. Lower exposure during this falling market explains much of the relative result; this is not an exposure-matched alpha test.

| Fixed scenario (one-way fee / adverse slippage; delay) | Momentum net Sharpe | Passive net Sharpe | Sharpe difference | Momentum final wealth | Passive final wealth | Wealth difference |
|---|---:|---:|---:|---:|---:|---:|
| Gross: 0 / 0 bp; 5 min | 0.1833 | −5.2689 | +5.4523 | $10,023.58 | $8,397.43 | +$1,626.15 |
| Primary: 50 / 10 bp; 5 min | −0.4791 | −5.4012 | +4.9220 | $9,904.02 | $8,369.60 | +$1,534.41 |
| Double: 100 / 20 bp; 5 min | −1.1395 | −5.5247 | +4.3852 | $9,785.87 | $8,341.91 | +$1,443.96 |
| Later fill: 50 / 10 bp; 30 min | −0.3919 | −5.3876 | +4.9957 | $9,919.54 | $8,372.07 | +$1,547.47 |

At base costs, maximum daily-close drawdowns including initial capital were **5.59% momentum and 18.01% passive**. Gross momentum gained only 0.24%; the prescribed base costs turned that small gross gain into a loss. All four fixed comparisons favor momentum relatively, without establishing positive net performance.

## Transfer of the omitted-sale-fee error

The separate predeclared secondary uses exactly the earlier worked **20 bp fee / 4 bp slippage**. The defective active ledger actually omits the sale fee and its cash debit, retains buy charges and adverse slippage, and carries its resulting cash. The comparator stays clean.

| Worked-cost book | Momentum net Sharpe | Passive net Sharpe | Sharpe difference | Momentum final wealth | Passive final wealth | Rank reversal versus clean |
|---|---:|---:|---:|---:|---:|---|
| Clean | −0.0775 | −5.3228 | +5.2453 | $9,975.58 | $8,386.28 | Reference |
| Sale fee omitted | +0.0317 | −5.3228 | +5.3545 | $9,995.57 | $8,386.28 | Neither criterion |

On **12 October**, both active books sold **0.11950490404148269 BTC** at modeled fill **$83,641.539996** after the October 11 completed-close signal. The correct **$19.9911484222** fee leaves **$9,975.58306268**; its omission credits **$9,995.57421110**. The account stays in cash for the remaining sample, so this one missing fee is the entire **$19.99 terminal overstatement**, with no later compounding. The independent identity `faulty/clean terminal wealth = (1 − .002)^−1` agrees with the fully replayed erroneous ledger.

The error inflates the active Sharpe and wealth, but **does not reverse either momentum-versus-passive ranking here**. Its effect on the ranking in the earlier history is not a universal property of the bug. Both worked-cost active accounts still finish below $10,000.

## Uncertainty and exposure limits

The fixed paired circular bootstrap uses blocks of 20 sessions, 4,000 draws and seed 20261121, with the same sampled dates for both arms. For the primary Sharpe contrast, 457 samples have zero variance in an account (cash-only sampled returns), so the protocol suppresses the interval. The companion total-return-difference interval is **+2.744 to +28.788 percentage points**; all 4,000 return contrasts are defined. This is a conditional resampling summary of only 59 days, roughly three block lengths, with no refitting. It does not establish calibrated market uncertainty, statistical independence, profitability or a general transfer effect. The point difference is +15.344 percentage points.

This same-asset, same-venue chronological transfer follows the previous pilot's September 30 endpoint and ends before the separate prospective register starts on November 30. No earlier repository study protocol evaluates these October–November closes as account outcomes. Prospective signal warmup may share some calendar dates through the separate CoinMetrics source; zero account-evaluation overlap does not establish zero market-history exposure. The later source vintage, reused calibration history, author knowledge of the historical era and short chosen calendar gap remain exposure limitations. It is **retrospective**, not a newly witnessed prospective result or an untouched holdout, and contains no model observations.

## Admission, verification and reproduction

The first fixed earlier candidate (2012–2014 calibration, 2015–2016 evaluation) was [blocked before performance](../transfer-bitstamp-pre2017-v1/README.md): three January 2015 days have labels but no trade-bearing close or execution proxy. It remains preserved without substituted subperiods. The single fallback was frozen at `ccf20c3`, its worked-cost addendum at `0ba9f37`, and admitted data plus calculation code at `26d33c1`, all before any candidate-period portfolio outcome computation. One complete successful performance run produced these results; no alternative periods or cost grid were computed.

[Input admission](../../experiments/transfer-bitstamp-octnov2026-v1/admission.json) passed every day in the 2017–November 2026 source chain and confirmed the old 2017–2024 session bytes as an exact prefix. [Saved sessions and attribution](../../experiments/transfer-bitstamp-octnov2026-v1/README.md). The immutable update revision is `caba5c3966a578d42ccd2fb71a0d65af830b118a`; its SHA-256 is `895e050fbffe8ea34aff25b8bc79b525bfeb655056fffbfc780febce6047b3c1`.

A separate Decimal(40) implementation imports neither the trading engine nor its verifier. It reconstructs signals, annual weight, direct fill equations, both accounts and material summaries, checking **708 portfolio-day records and 11,544 fields** over all six paired comparisons. All passed at the original financial tolerances. That checker covers numerical targets, balances, fills, charges and material metrics; it does not independently bind the recorded quote, close or proxy-minute fields, or categorical rank labels. The extra standard-library checker below covers those additional fields and labels. Six synthetic transfer tests cover each scenario and the authored fault, mutations of fees/inventory/terminal summaries, prior-day timing, exact zero-cost identity, first-day passive entry, rank ties and undefined bootstrap samples. Seven separate admission tests exercise data failures.

With Python 3.12+ and the pinned numerical dependencies:

```sh
PYTHONPATH=src:. python -B -m studies.transfer_bitstamp_2026.run experiments/transfer-bitstamp-octnov2026-v1 --out /tmp/transfer-results-fresh
PYTHONPATH=src:. python -B -m unittest discover -s tests -p 'test_transfer_bitstamp*.py' -v
```

The portable extra checker uses only Python's standard library for balances, statistics and the fixed bootstrap arithmetic. Its saved start-index artifact is the exact NumPy PCG64 draw materialization for the frozen seed; it selects no alternative draws. It refuses optimized Python because its checks use assertions, and uses stable `result/<filename>` file identities inside or outside the checkout. Five additional focused tests reject both corrupted categorical ranks, altered quotes/closes/proxy minutes and disabled assertions in either portable checker. All 18 final focused tests passed. It matched **14,325 scalar checks**, including quoted prices, closes, actual proxy minutes, chronology and all summary/rank fields, and independently confirmed the 457 undefined Sharpe draws.

```sh
python3 studies/transfer_bitstamp_2026/verify_transfer_stdlib.py --root . --result reports/transfer-bitstamp-octnov2026-v1 --out /tmp/transfer-independent-fresh --bootstrap-starts reports/transfer-bitstamp-octnov2026-v1/frozen-bootstrap-starts.json
```

[Portable independent receipt](independent-stdlib.json) preserves original independent evidence hashes; [file identities and data licensing](export-manifest.json) accompany every financial CSV/JSON export. Source code is software-licensed separately from derived market data.

Choose fresh output paths. [Data attribution and reuse](DATA-NOTICE.md) · [Full table](table.csv) · [Summary and conditional intervals](summary.json) · [Both clean and erroneous transaction ledgers](ledger.json) · [Independent checks and source-code hashes](verification.json).

Data-derived results adapt **Zielak (mczielinski), Bitcoin Historical Data, Kaggle v706**, normalized by ff137, and **Bitstamp BTC/USD minute data, github.com/ff137/bitstamp-btcusd-minute-data**. Combined adaptations are **CC BY-SA 4.0**. Changes include joining the pinned historical/API portions, aggregating daily proxies, and calculating the fixed hypothetical account paths and summaries. Preserve both credits, license and change notice. [Exact publisher terms verification](../../experiments/transfer-bitstamp-octnov2026-v1/license-verification.json).
