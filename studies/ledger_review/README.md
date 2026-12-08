# Check a candidate financial ledger offline

This source-checkout tool checks **your supplied ledger**, not a model's answer or
an archived score. It independently reconstructs the declared two-account spot
contract using the Decimal accounting implementation introduced by the dated
financial-discrepancy study. It never executes candidate code, opens a private
study corpus, uses credentials, or calls a provider.

## Check your own book

Extract the [pinned source ZIP](https://github.com/hnt119/agenthon-quant-lab/archive/8a620a8d588c36afe79ca033e6b78863938a66c9.zip). From its repository root, use Python 3.12+ and the standard library. The checker reads two files: a contract declaring the prices and assumptions, and the daily ledger produced by your implementation. No package installation is required for this command.

```sh
python3.12 scripts/check_candidate_ledger.py \
  --contract contract.json --ledger candidate-ledger.json --output review.json
```

Choose an existing parent directory and a new receipt filename. Omit `--output` to print the receipt. For complete, runnable inputs, start with the [public contract](../../reports/ledger-review-v1/examples/contract.json) and the [ledger with an incorrect valuation](../../reports/ledger-review-v1/examples/material_valuation_same_ranking.ledger.json).

| Exit | What to inspect | What you can conclude |
| --- | --- | --- |
| 0 | `financial_conclusion.leaders.sharpe` and `.wealth` | Both accounts reconcile. The leaders follow from their net daily returns and terminal marked wealth; a metric can also tie or be undefined. |
| 1 | `first_discrepancy` gives the earliest date, account, field, observed value and expected value (`correct`). | The supplied book failed a comparison or coverage check. The reviewer abstains and returns no leaders. `ranking_impact` is diagnostic even if both implied leaders agree with the reference. |
| 2 | Read the error on standard error. | The checker could not review the input or write the requested output. Examples include an unsupported contract, invalid JSON or a receipt filename that already exists. |

For example, the faulty valuation on January 9 reads `active / equity / 9682.681693961888`. Cash plus units valued at the close gives `8682.681693961888`. That $1,000 error is visible before the investment ranking is released. [Inspect the full receipt](../../reports/ledger-review-v1/examples/material_valuation_same_ranking.review.json)

## Supported contract

The adapter supports the existing dated-finance daily spot contract, not an
arbitrary trading strategy or broker statement. Unsupported assumptions are
rejected. Supply a JSON object with these required fields:

| Field | Meaning |
| --- | --- |
| `initial_cash` | Positive starting dollars in each account |
| `fee_bps`, `slippage_bps` | Nonnegative basis points, each below 1,000 |
| `lookback` | Integer 2–60 completed daily closes |
| `passive_weight` | Fraction 0–1 on the declared rebalance calendar |
| `rebalance_dates` | Unique ordered ISO dates, including the first evaluation date |
| `evaluation_start` | First evaluated date, preceded by at least `lookback + 1` bars and followed by at least one further evaluation date |
| `bars` | 4–512 contiguous daily `{date, open, close}` objects, finite positive prices |

Optional fields are `comparison` (`gt`, `lt`, `ge`; default `gt`), `fee_basis`
(`fill` or `quote`; default `fill`), and `fee_sides` (`both`, `buy`, `sell`;
default `both`). `synthetic` and `id` are informational metadata only. Other
fields, including unimplemented interest or execution assumptions, are rejected.

The active account targets full investment or cash from the previous completed
close and its lookback close. The passive account restores its fractional target
only on `rebalance_dates`. Quotes execute at 00:05 UTC; the previous daily close
is available at 00:00 UTC. Fractional quantities solve the target from post-cost
equity. Slippage is adverse, units/cash carry continuously, both books mark at
close, day-one return uses initial capital, and net Sharpe uses sample daily
standard deviation and `sqrt(365)`. There is no leverage, shorting, cash interest
or final liquidation. The receipt includes the full resolved contract text.

The producer supplies `bars[].open` as the eligible 00:05 UTC execution quote. A conventional midnight OHLC open has a different meaning. For pretrade cash `C`, units `u`, raw quote `q`, signed order `x`, adverse fill `p` and fee `F`, cash becomes `C − x·p − F`. A scheduled target `w` satisfies

```text
(u + x) · q = w · [(C − x·p − F) + (u + x) · q]
```

The closing mark is used later for equity, exposure and returns. Both accounts start in cash. Drawdown is `1 − closing equity / running peak`, with the peak initialized to starting cash. Carry the closing cash and units into the next date, including across a year boundary.

## Candidate rows and acceptance

Supply a JSON array with **one row for each evaluated date and each `arm`**
(`active`, `passive`). Input row order does not matter. Missing, duplicate,
unexpected and misaligned dates fail coverage; rankings then remain unassessed.
Every required field must be present, including fields whose value is `null`.
Extra fields fail the documented row schema.

| Fields | Units / representation |
| --- | --- |
| `date`, `arm` | ISO date and `active`/`passive` |
| `signal_date` | Active signal's ISO date; passive `null` |
| `information_time`, `decision_time`, `execution_time` | UTC ISO timestamps; unavailable/inapplicable values `null` |
| `cash_before`, `cash`, `fee`, `equity` | Dollars |
| `units_before`, `units`, `quantity` | Spot-asset units; signed traded quantity |
| `target`, `exposure` | Fractions, not percentages; drift target may be `null` |
| `quote`, `fill` | Dollars per unit; no-trade fill `null` |
| `daily_return`, `drawdown` | Fractions, not percentages |

**Timestamp and no-trade rows.** Write dates as `YYYY-MM-DD` and timestamps exactly as `YYYY-MM-DDTHH:MM:SSZ`. The checker compares strings exactly, including the literal `Z`. Record `decision_time` at 00:00:00Z on **every** evaluation date in both accounts. In the active account `signal_date` is the preceding date and `information_time` is the current date at midnight. Both fields are null for passive. Only a nonzero order has a fill and an `execution_time` (00:05:00Z). A no-trade row still has a raw quote and decision time, quantity and fee are zero, and fill and execution time are null. A passive drift day also has a null target. [Complete example rows](../../reports/ledger-review-v1/examples/clean.ledger.json)

Use the generated clean example below as a complete row-format illustration.
Numerics must be finite JSON numbers (booleans are not numbers). Every numeric
field uses the original study's fixed comparison:

```text
abs(observed - correct) <= max(1e-7, 1e-10 * max(abs(observed), abs(correct)))
```

Nonnumeric values require exact value and type. No CLI option can loosen these
thresholds. Ties in rankings retain the original thresholds: `1e-10` Sharpe and
`$1e-6` wealth; zero-variance Sharpe is undefined. All supplied fields are checked,
including intermediate accounting that may leave the final ranking unchanged.

## Check a ledger written from the specification

An independent reviewer wrote a second spot book from the schema using 18 bp sell-side fees and a 35% passive target. Its first three submissions exposed timestamp ambiguities; all are retained. After correcting only timestamps, all 16 rows reconciled. A planned $2.50 cash transcription error then caused exactly one dated failure and an abstention. [Try the independently authored contract and see each receipt](../../reports/ledger-review-usability-v1/README.md)

## Reproduce the public demonstrations

Choose a fresh output directory. To reproduce and hash-check all ten frozen
artifacts in one command:

```sh
python3 scripts/reproduce_ledger_review.py --output /tmp/my-ledger-review-checked
```

To generate inputs and check individual supplied books:

```sh
PYTHONPATH=src python3 -m studies.ledger_review.demonstrate \
  --output /tmp/my-ledger-review
python3 scripts/check_candidate_ledger.py \
  --contract /tmp/my-ledger-review/contract.json \
  --ledger /tmp/my-ledger-review/clean.ledger.json
python3 scripts/check_candidate_ledger.py \
  --contract /tmp/my-ledger-review/contract.json \
  --ledger /tmp/my-ledger-review/material_valuation_same_ranking.ledger.json
```

The final command intentionally exits 1. The generator builds a fresh public
synthetic path and ordinary engine books; it does not load scores or registered
cases. The checker reconstructs accounting separately. There are four examples:
a clean ledger, an omitted sale fee, a lookahead signal, and a $1,000 intermediate
valuation error that preserves information timing and both reported rankings.
The frozen demonstrations and test record are in
[`reports/ledger-review-v1`](../../reports/ledger-review-v1/README.md).

Passing establishes accounting agreement only for the supplied observations and
stated contract. It does not authenticate source prices, prove a submitted
program correct on other inputs, validate a research claim, or predict profit.
This is a new source workflow; it is not included in the previously published
v0.5.0 package.
