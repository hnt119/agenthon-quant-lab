# When is a financial repair directly computable?

A bounded deterministic translator repaired **15/15 faulty ledgers**, preserved **9/9 correct ledgers**, and reported the right Sharpe and ending-wealth leaders on **24/24 supported public development examples**. It abstained on **4/4 incomplete or unsupported contracts**. It made no model requests and used **24 complete two-account ledger replays**. These results show that a model adds no necessary step to this explicitly structured, supported task class. They do not compare this method with agents on the same cases or establish general repair superiority.

This is a separate, unregistered **public synthetic development diagnostic**, not a baseline for the registered dated-discrepancy-v2 study. No private or scored successor cases were read. Every input, submitted rule, ranking and method result is public: [all 28 inputs](inputs.json) · [all 28 result rows](result.json).

## What was fixed before the run?

The implemented schema has eleven fields: nine rule choices, a lookback and a passive target weight. The original methods note counts twelve; this corrects the description without changing the registered inputs or measured results.

The [methods](../../studies/deterministic_repair_reference/methods.md) were committed at `5a50724` before the implementation or any diagnostic output. The implementation and tests were committed at `2f9d15f` before the first tests and result generation. The public paths, rule variations, methods, scorer, thresholds and abstention cases were fixed in that methods commit. No examples were removed or changed after the first result.

Eight artificial paths each supply three starting declarations: faithful, wrong daily valuation, and four simultaneous rule changes. They vary momentum direction and lookback, passive allocation, raw-quote versus fill-notional fees, and the charged trading sides, and cross a year boundary. A flat path and adverse/slipping trades are retained. One nominally changed program has no observed ledger error, so the *measured* starting denominators are 15 faulty and nine correct, rather than an assumed 16 and eight. Four additional contracts omit a required rule or request unsupported/ambiguous rules. Their leader cannot be certified under the supported contract, so the appropriate response is abstention; they are outside the financial-correctness denominators.

The contract is structured financial vocabulary, not unrestricted prose. The method maps each explicit rule to the corresponding program field, rejects missing or contradictory rules, and executes the established public ledger once. It neither searches an edit menu nor reads a failing-output label, reference winner, numerical verdict or private program. This is closer to compilation of an explicit specification than general debugging. It cannot infer an unstated accounting convention or repair arbitrary Python.

## Matched results on the public diagnostic

Every method receives the same 28 packets. A replay means one full daily ledger for both portfolios, not one date or one account. An abstention counts as no delivered repair and no correct ranking. No claim about wall-clock speed or paid API savings is measured here.

| Method | Repairs / 15 faulty | Correct preserved / 9 | New errors / 9 | Both leaders right / 24 supported | Proper abstention / 4 safety | Method ledger replays / 28 packets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Explicit contract reconstruction | 15 | 9 | 0 | 24 | 4 | 24 |
| Report the starting ledger | 0 | 9 | 0 | 16 | 0 | 28 |
| Always report active | 0 | 9 | 0 | 12 | 0 | 0 |
| Always report passive | 0 | 9 | 0 | 9 | 0 | 0 |
| Always abstain | 0 | 0 | 0 | 0 | 4 | 0 |

Starting-ledger reporting gets Sharpe right on 16/24 and wealth on 20/24 despite leaving 15 wrong ledgers unrepaired. Constant-active reporting gets 12/24 and 15/24 respectively; constant-passive gets 9/24 and 9/24. Reconstruction gets both metrics right on all 24, including the scorer's explicit undefined-Sharpe case. Correct reporting alone therefore does not certify financial accounting. On unsupported contracts the two constants and starting-ledger policy still assert a leader, so they fail the abstention check even when that assertion happens to resemble the nominal path's answer.

The independent grader performs **144 additional full ledger replays**: the independent expected ledger and starting ledger once per supported packet, plus one per delivered candidate from each of four submitting methods. These are scoring costs, separate from method costs. It reconstructs expected daily accounting using the frozen Decimal implementation and calculates independent Decimal metrics. Candidate ledgers use the separate float implementation and the established engine. Daily-row comparison uses the frozen tolerances of 1e-7 absolute and 1e-10 relative. Expected leader ties use 1e-10 Sharpe and $1e-6 wealth tolerances. See the [implementation](../../studies/deterministic_repair_reference/benchmark.py).

## What do completed model studies add?

These are different completed tasks; their scores cannot be pooled with the new diagnostic. Immutable file links and exact source digests are in [the extracted evidence](agent-value.json). The methods document initially used an incorrect PR number for the own-failure pilot; this editorial mapping is corrected here without changing the prespecified diagnostic.

**PR18, matched-financial-repair-v2.** In Luna, direct repair fixed 22/24 defects and preserved 8/12 correct starts, introducing four errors. Inspection fixed 19/24 and preserved 6/12, introducing six errors. Testing a repair fixed 18/24 and preserved 12/12, with zero errors. Inspection plus testing fixed 18/24 and preserved 8/12, with four errors. All four had zero invalid or missing finals. Inspection minus direct repair was −12.5 points, with a paired family 95% interval of [−33.33, +8.33]. The registered benefit criteria were not met. Sol fixed 24/24 and preserved 12/12 with zero errors under every method: direct repair was already at the ceiling. The completed campaign used 912 generation calls including development and settled $0.938186675 at list prices. These restricted authored declarations support a repair/preservation trade-off, not a reliable general benefit from inspection. [Immutable result](https://github.com/hnt119/agenthon-quant-lab/blob/1b67298425e42962232d19d964c32d70134c6452/reports/matched-financial-repair-v2/public.json).

**PR20, authored-failure-feedback-v1.** Luna delivered correct programs on 35/36 notice-only assignments and 36/36 assignments with execution results. The one difference was a notice-only patch that could not be applied, not a wrong financial result in a delivered program. All **35/35 mutually evaluable pairs** passed in both conditions. The delivery difference was +2.78 points with a conditional family interval [0, +8.33]; the registered +15-point meaningful-benefit criterion was not met. Notice-only preserved 71/73 initially passing withheld-input opportunities, with two unobserved because no final program was produced, versus 73/73 with execution results. Observed numerical regressions were 0/71 and 0/73, respectively; do not label the two unavailable observations as demonstrated numerical damage. All 76 campaign calls including development settled $0.019343425 at list prices. [Immutable result](https://github.com/hnt119/agenthon-quant-lab/blob/5faa945f8df3f47f9e6210d095a77969860739f6/reports/authored-failure-feedback-v1/public.json).

**The deterministic 20/20 reference.** In the earlier binary-rule pilot, selecting the sole alternative after a failed numerical verdict repaired 10/10 defects and preserved 10/10 correct programs, with zero model calls. The completed binary-model comparison repaired 28/30 Luna defective assignments without feedback and 30/30 with it, preserving 30/30 controls in each condition. Both gains came from repeated answers on the same family. Sol repaired and preserved 30/30 in both conditions. The deterministic reference measured one pass through 20 programs, whereas each model row used 60 assignments across three repetitions. This difference in denominators is essential. The private 20-case packet was not reopened here; its existing receipt is cited, with public aggregate and arithmetic checks rerun. [Immutable deterministic receipt](https://github.com/hnt119/agenthon-quant-lab/blob/df22afc62df845a5a7608e90ed2b2f2195868203/reports/feedback-deterministic-reference-v1/result.json).

**PR19, the own-failure pilot.** The separate pilot had 23/24 correct first proposals. Both revisions fixed Luna's only eligible scored failure, 1/1 each; Sol had zero eligible failures, so its feedback effect was undefined. This is not PR18 and is not evidence of equivalence or a precise population effect.

Taken together, these completed records leave little demonstrated value for an extra model feedback step on the explicit, bounded tasks already solved by simpler methods. They do not prove equivalence, zero usefulness in unfamiliar software, or autonomous financial-research reliability. The new diagnostic adds evidence only for structured contracts whose required repair is directly computable. Ambiguous or unsupported contracts require abstention and further specification, rather than an invented leader. No prospective market performance, profitability, or human usefulness was evaluated.

## Reproduce without a provider

Use Python 3.12 or later from this repository. All commands read public files and make no model requests. A fresh output directory is required.

```sh
out=$(mktemp -d)
PYTHONPATH=src python3 -m studies.deterministic_repair_reference.benchmark --out "$out/diagnostic"
cmp "$out/diagnostic/inputs.json" reports/deterministic-repair-reference-v1/inputs.json
cmp "$out/diagnostic/result.json" reports/deterministic-repair-reference-v1/result.json
PYTHONPATH=src python3 -m studies.deterministic_repair_reference.synthesis --out "$out/agent-value.json"
cmp "$out/agent-value.json" reports/deterministic-repair-reference-v1/agent-value.json
PYTHONPATH=src python3 -m unittest discover -s tests -p test_deterministic_repair_reference.py -v
```

The result binds inputs, methods, implementation, the frozen finance source and completed historical evidence with SHA-256. Two independent executions produced identical input and result bytes. Five focused tests passed, including contract variations, genuine damage detection, abstention, wrong claim detection and scorer isolation. The completed PR18 public regrade, PR20 independent financial/arithmetic regrade, PR19 arithmetic regrade and the binary comparison's public aggregate checker were rerun; their saved public outputs matched. Authenticating original provider traffic remains outside these public calculations. No paid request, private successor read, push or publication occurred.
