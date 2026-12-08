# Independent candidate-ledger usability review

An **independent agent reviewer, not a human**, authored one synthetic contract
and its bookkeeping from the public contract/schema. This is an integration and
usability check, not financial evidence or a model experiment. Checker revision at first use:
`0800d693350c74cad524302d86ad589accda78d5`.

The fixed contract starts each account with $12,500, uses twelve invented rising
price bars (four warmup, eight evaluated), lookback 3 / `ge`, a 35% passive target
restored on three dates, 7 bp adverse slippage, and **18 bp quote-notional fees on
sales only**. It differs from the public demo. No existing demo ledger, expected
book, production calculator or reference calculator was read or copied. The
standalone [candidate author](build_candidate.py) imports only Python's standard
library. Its financial equations were unchanged after the first check.

[Pre-check declaration](DECLARATION.md) records the invariant, metadata
interpretation and a single planned $2.50 cash transcription fault before the
checker ran. The primary invariant is `cash_after = cash_before - quantity *
fill - fee`, with units continuity and closing equity `cash + units * close`.
At a restoring fill, the quote-valued holding equals the target fraction of
post-cost quote-valued equity. Fees apply on selling, not buying.

## What happened

| Submission | Exit | Mismatching fields | Earliest mismatch | Conclusion |
| --- | ---: | ---: | --- | --- |
| Initial independent candidate | 1 | 28 | Feb 5 active `information_time`: `+00:00` versus literal `Z` | Abstained |
| UTC suffix normalized | 1 | 16 | Feb 5 active `decision_time`: 00:05 versus 00:00 | Abstained |
| Active decision convention fixed | 1 | 8 | Feb 5 passive `decision_time`: 00:05 versus 00:00 | Abstained |
| Final metadata-conformant candidate | 0 | 0 | None; all 16 account/date rows reconcile | Reconciled |
| Declared single transcription fault | 1 | 1 | Feb 8 active `cash`: $2.50 versus $0 | Abstained; leaders null |

Every rejected attempt and receipt is retained. The three corrections changed
**only timestamps**, never prices, calendar, costs, quantities, cash, valuation,
returns or drawdowns. No parameter search occurred. All finite numeric fields
of the final candidate reconcile within the checker's documented tolerances.
The clean synthetic history mechanically ranks active first for both terminal
wealth and net Sharpe. The fault preserves both diagnostic leaders but still
blocks the publishable conclusion. This illustrates why rankings alone cannot
accept a ledger; it says nothing about market profitability.

## Documentation and interface findings

1. The public row table says “UTC ISO timestamps”, while the exact-match policy
   requires a literal `Z`; the equivalent `+00:00` representation fails. The
   exact-match rule exists, but a canonical timestamp grammar would prevent this
   avoidable first rejection.
2. The public guide specifies midnight information availability and 00:05 quote
   execution, but does not state the required midnight **decision** timestamp.
   It also does not state that passive rows need midnight decision times even
   between rebalances. Adding explicit active/passive and no-trade timestamp
   examples would make the contract independently implementable without these
   feedback-driven metadata corrections.
3. The receipt provides an actionable earliest mismatch, coverage and abstention.
   Its `scope.contract` text resolves the raw-quote, post-cost target equation.
   That wording would help in the input guide too. The brief prose was sufficient
   for this reviewer to derive matching arithmetic on the first attempt.
4. An exit-1 review writes a complete JSON receipt without terminal output when
   `--output` is used. This behavior is consistent with the guide; users must open
   that receipt to diagnose the problem. No tool-source fix was attempted.

The [current input guide](../../studies/ledger_review/README.md#candidate-rows-and-acceptance) now specifies the literal UTC format and both decision clocks, including passive drift days. The [post-cost target equation](../../studies/ledger_review/README.md#supported-contract) specifies the valuation convention.

## Rerun

Use Python 3.12+ and a checkout containing this fixture. From the repository root, choose a new output directory:

```sh
python3 reports/ledger-review-usability-v1/reproduce.py --output /tmp/ledger-usability-FRESH
```

This runs the small independent author and the public offline CLI, checks each
exit/verdict and the planned fault, and requires byte equality of all 11 generated
input/receipt files with the retained bundle. [Reproduction receipt](reproduction.json)
records the actual Python 3.12.7 replay and SHA-256 values. Both scripts and the
pre-check declaration are covered by [manifest.json](manifest.json). The checker
receipts bind input bytes and calculation/checker source identities themselves.

To inspect the clean or intentionally wrong book directly, use respectively
`candidate.json` or `transcription-fault.json` with `contract.json` and the
README's `scripts/check_candidate_ledger.py` command. Fault exit 1 is expected.

The candidate author used no toolkit calculation imports. The separate review ran the public checker on all five submissions, then replayed all five. No provider requests or private grading cases were used.
Passing here establishes only agreement for this supplied supported contract.
It does not authenticate prices or prove correctness on other inputs. Exact-byte
replay on other Python/platform combinations remains unverified.
