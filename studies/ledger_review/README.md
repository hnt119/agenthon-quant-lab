# Check a candidate financial ledger offline

This source-checkout tool checks **your supplied ledger**, not a model's answer or
an archived score. It independently reconstructs the declared two-account spot
contract using the Decimal accounting implementation introduced by the dated
financial-discrepancy study. It never executes candidate code, opens a private
study corpus, uses credentials, or calls a provider.

From a source checkout, with Python 3.12 or later:

```sh
python3 scripts/check_candidate_ledger.py \
  --contract /path/to/contract.json \
  --ledger /path/to/candidate-ledger.json \
  --output /path/to/new-review.json
```

The input files remain unchanged. `--output` must name a new file; omit it to
print the receipt. Exit status is **0** for a passing book, **1** for a checked
book with discrepancies, and **2** for invalid JSON/contract or an output-file
error. JSON duplicate keys and nonfinite constants are rejected.

The receipt gives the earliest mismatching **date, account and field**, the
observed and correct values, whether that field was present, a pass/fail verdict,
coverage checks, an explicit financial conclusion or abstention, and diagnostic observed/correct net-Sharpe and ending-wealth leaders
and values. The displayed rankings come from the submitted daily-return series
and terminal equity. A wrong book can still imply the correct leaders; those
leaders do not override the accounting failure. `financial_conclusion.leaders`
is populated mechanically from the submitted metrics only when every row and
summary metric reconciles independently. Failed, incomplete or invalid ledgers
return `financial_conclusion.status: "abstained"` and `leaders: null`. The
`ranking_impact` section is explicitly diagnostic, never a publishable conclusion
from a failed book.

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
| `evaluation_start` | First evaluated ISO date, after adequate warmup |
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
