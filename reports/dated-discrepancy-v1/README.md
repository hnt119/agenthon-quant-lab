# Does a dated financial discrepancy help an agent repair a backtest and report the right comparison?

A backtest can trade on every intended date and still report the wrong winner. This experiment asks what an agent gains *after* a financial verifier has already detected an error. One arm receives the verdict. The other also sees the first affected date, the ledger field, and the observed and expected values. Both must deliver a program and report the leaders on net Sharpe and ending wealth.

## The $25.40 that a trade-date check missed

On 26 February 2020 at 00:05 UTC, two versions of the momentum backtest sold 1.360432 BTC at the same modeled fill of $9,334.054884. At 20 bp of the fill notional, the sale required a $25.396698 fee. The valid book credited $12,672.95 in cash. The faulty book credited $12,698.35.

The trade-date check accepted every decision and execution timestamp. It never compared sale proceeds. Each omitted fee left extra cash available for the next purchase. On the previously examined 2020–2024 BTC/USD history, momentum’s ending wealth rose from $77,551.28 to $93,609.11, an overstatement of $16,057.83. Momentum finished wealthier than passive BTC/cash in both accounts. Their net Sharpe difference changed from −0.0459 to +0.0371, reversing the primary ranking. This example belongs to PR #23 and is excluded from both model stages. [First sale and ledger entries](https://github.com/hnt119/agenthon-quant-lab/blob/047dd5d1a525482e477f8c8ba2b57ef09a551aa3/reports/backtest-error-conclusions-v1/first-events.json) · [Full case table and data attribution](https://github.com/hnt119/agenthon-quant-lab/tree/047dd5d1a525482e477f8c8ba2b57ef09a551aa3/reports/backtest-error-conclusions-v1)

## What the development pilot measured

Both methods repaired the same two defective backtests for which both revisions were delivered. Getting the books right still left a second job. Verdict alone named both portfolio winners correctly on both repairs. With a dated discrepancy, neither repair correctly named the net-Sharpe winner, and one correctly named the ending-wealth winner.

| Development outcome | Verdict alone | Verdict + dated discrepancy |
|---|---:|---:|
| Verified repairs / all assigned defects | 2/5 | 2/5 |
| Correct Sharpe / delivered claims | 2/2 | 0/2 |
| Correct ending wealth / delivered claims | 2/2 | 1/2 |
| Delivered clean programs / assigned clean | 0/1 | 0/1 |
| Incomplete replies / never dispatched | 1 / 3 | 0 / 4 |

The fifth request reached the registered 1,024-output-token ceiling and supplied no complete revision. The frozen stop rule ended development after four deliveries on two paired programs. Seven assignments never reached the provider. The 24 scored programs received zero revisions. The benefit criterion and clean-program preservation remain unmeasured. Two pairs cannot establish whether the additional information helped or hurt. A reviewer can check the financial ledger and the written ranking as separate deliverables.

[Development counts and reconciled usage](development.json) · [Operator and offline replay guide](../../studies/dated_discrepancy/README.md)

## The comparison

| Given to the agent | Verdict | Verdict + dated discrepancy |
|---|---|---|
| Starting executable financial rules, full specification and public price path | Yes | Yes |
| Ordinary coverage/finite-wealth checks and starting-book summary | Yes | Yes |
| Financial verifier pass or fail | Yes | Yes |
| First failing UTC date, qualified field, actual and required values | — | On a failed check |

Each independent request uses the same Luna model, a single revision, no external tools or previous conversation and the same token limits. The starting code is an executable, typed financial rule program. The agent can replace the full program, explicitly keep it, or abstain. The interpreter supports multiple changes and rebuilds both accounts. Its limited vocabulary constrains how this experiment generalizes to editing unrestricted financial software. The task also asks for two short categorical conclusions on the supplied path. Correctly identifying the winners earns reporting credit even when the books are wrong.

**Fresh problems.** Collection retained all 196 synthetic candidate attempts and accepted 30 programs before assigning conditions. Six development cases are separate from 24 scored programs. Each of the six scored families contributes two defects that reverse the primary Sharpe ranking, one defect that preserves it and one correct program. Every defective starting program also fails at least one held path. Each assigned program has one public input path and three withheld paths. In the scored collection, active leads on the correct Sharpe comparison in nine cases and passive in fifteen. The wealth counts are eleven and thirteen. Cases were deliberately selected to cover these behaviors; the proportions do not measure natural error frequencies.

**Grading.** A separately implemented Decimal reference reconstructs both books directly from synthetic market bars. An accepted repair must match the reference ledger and metrics on the public path and all three withheld paths, including information timing, fees, positions, cash, returns and valuations. The primary comparison is the difference in verified repairs divided by all 18 assigned defective programs per arm. Report paired wins, losses, shared successes and shared failures. Report damage to previously valid programs, nondelivery, wrong claims and correct claims attached to faulty books separately. Abstentions, invalid submissions and missing replies remain in the assigned denominators. A recoverable valid program or claim in a partially invalid reply is graded on its own.

**Interpretation.** The paired interval resamples whole financial error families and keeps each program’s two assignments together. A point difference of at least 15 percentage points and a lower 95% percentile bound above zero are required for the registered benefit criterion. One repaired program changes the primary rate by 5.56 percentage points. Six authored families provide limited precision. Every portfolio path is synthetic. The question concerns repair after detection and correct research reporting. [Frozen protocol](../../studies/dated_discrepancy/protocol.json) · [Assignment and custody commitments](../../studies/dated_discrepancy/registration.json)

## Reproduce the public rehearsal

From a Python 3.12 source checkout, run the following command in the repository root with a fresh output filename. It uses disclosed, disposable examples and deterministic submissions. The original market archive and the private evaluation inputs are unnecessary.

```sh
PYTHONPATH=src:. python3.12 -B -m studies.dated_discrepancy.rehearsal --out /tmp/dated-discrepancy-rehearsal.json
cmp /tmp/dated-discrepancy-rehearsal.json reports/dated-discrepancy-v1/rehearsal.json
```

The rehearsal exercises repair, clean damage, abstention, partial or invalid delivery, missing replies, and correct rankings from an incorrect ledger. It measures the evaluator’s behavior with known inputs. The live development pilot stopped on an incomplete reply under its $0.03072 cap. The scored comparison remains unrun. [Operator guide and stage status](../../studies/dated_discrepancy/README.md)

The historical BTC example adapts the Bitstamp extract from Zielak (mczielinski), normalized by ff137, under CC BY-SA 4.0. [Source and redistribution notice](../../DATA-NOTICES.md)
