# Offline candidate-ledger review: public demonstration

This is a reusable source workflow for checking a separately supplied JSON ledger
against a stated financial contract. It adds no model experiment and uses no
registered private cases. See the [input/row schema and user guide](../../studies/ledger_review/README.md).

```sh
python3 scripts/reproduce_ledger_review.py --output /tmp/ledger-review-FRESH
python3 scripts/check_candidate_ledger.py \
  --contract reports/ledger-review-v1/examples/contract.json \
  --ledger reports/ledger-review-v1/examples/clean.ledger.json
```

The replay requires a new directory and checks all ten regenerated artifact hashes
against [manifest.json](manifest.json). Candidate ledgers come from the ordinary
spot accounting engine on a new public 18-date synthetic input (four warmup and
14 evaluated dates). The verifier reconstructs both evaluated accounts separately
using the existing 40-digit Decimal contract implementation; it does not read
precomputed scores. The CLI accepts arbitrary user-supplied files using that
schema. A test also changes cash, costs, lookback, comparator, target and fee basis
to establish that the checker is not a lookup of these examples.

| Supplied book | First mismatch | Observed → correct | Financial conclusion |
| --- | --- | --- | --- |
| Clean | None; all 28 account/date rows reconcile | — | Mechanically derived: passive leads net Sharpe and wealth |
| Omitted sale fee | 2025-01-08, active, `fee` | $0 → $70.02162656420877 | Abstained |
| Lookahead signal | 2025-01-05, active, `signal_date` | 2025-01-05 → 2025-01-04 | Abstained |
| Material intermediate valuation | 2025-01-09, active, `equity` | $9,682.681693961888 → $8,682.681693961888 | Abstained |

The $1,000 valuation error preserves every supplied information/decision/execution
time, the submitted return series and terminal wealth. Both diagnostic rankings
remain passive. It still fails independent financial reconciliation. The omitted
fee also leaves both leaders unchanged here. The lookahead book incorrectly makes
active lead both metrics. These are demonstrations of verification, not estimates
of error prevalence or investment outcomes.

[`examples/summary.json`](examples/summary.json) records the exact results;
`examples/*.ledger.json` are candidate inputs and `*.review.json` are independent
receipts. Each receipt binds canonical inputs and the checker/accounting/engine
source hashes. CLI receipts additionally bind the original input-file bytes and
entry-point source. No absolute paths or timestamps are needed for deterministic
reproduction. Byte reproduction was checked on Python 3.12.7 on macOS; other
Python/platform combinations must be checked rather than assumed byte-identical.

Acceptance requires complete account/date coverage, every required row field,
finite numeric agreement under the original `1e-7` absolute / `1e-10` relative
tolerances, independent summary agreement and matching implied leaders. Numeric
fields use `math.isclose`, i.e. the maximum of those absolute and relative bounds.
Nonnumeric fields require exact types/values. Ties retain the original `1e-10`
Sharpe / `$1e-6` wealth bounds; zero-variance Sharpe is undefined. A failed,
missing or invalid book has no publishable leader in `financial_conclusion`.
Candidate-implied leaders remain diagnostic only.

Tests cover reordered rows, missing/duplicate/unexpected/misaligned observations,
missing fields, numeric type and threshold handling, unsupported contracts,
duplicate JSON keys, nonfinite inputs, output overwrite refusal, all four
examples and byte reproduction. [validation.json](validation.json) records the
checks actually run. Existing registered v1/v2 modules, datasets and dependencies
were unchanged.

The supported adapter assumes the declared two-account daily spot contract.
Passing does not authenticate prices, validate arbitrary strategy semantics,
prove executable programs correct on unseen inputs, or establish profitability.
No provider or paid-data request was made. This source workflow is separate from
the existing v0.5.0 release.
