# Does showing execution results improve the next financial repair?

GPT-6 Luna delivered a fully correct repair on **35 of 36 programs with a failure notice** and **36 of 36 when the notice included the observed discrepancy**. The one extra delivery came from a merchant-fee task where the notice-only edit could not be applied. On all 35 programs for which both edits could be graded, both passed every financial check. The study found a difference in delivering a usable edit, with no observed difference in numerical correctness among those 35 pairs. [Paired results](public.json) · [Frozen protocol](../../studies/authored_failure_feedback/protocol.json)

## What changed between the two attempts?

Both conditions received the same financial contract, failed Python program, public inputs, expected answers and failure notice. Each got one revision in a fresh context using the same model and resource ceiling. Only the execution-results condition also saw the actual failing outputs and the fields that disagreed with the public examples. Neither condition saw the withheld inputs.

In the [preceding pilot](../failed-proposal-feedback-v1/README.md), only one of 24 first proposals failed. Here we deliberately started with **36 distinct authored failures in 12 financial families**. All 36 attempts met the eligibility rule and were retained. Each starting program passed some inputs and failed others. This measures repair given a known failure. It cannot estimate how frequently a model encounters or fixes its own errors. The four revisions on two separate development programs also passed. They are excluded from the scored comparison. [Collection](collection-scored.json) · [Development cases](collection-development.json) · [Registered assignments](../../studies/authored_failure_feedback/assignments.json)

## Repairs and preservation

| Scored outcome | Failure notice | Failure notice + execution results |
| --- | ---: | ---: |
| Delivered a program passing all six inputs | 35/36 | 36/36 |
| Evaluable programs with a numerical failure | 0/35 | 0/36 |
| Edits that could not be applied | 1 | 0 |
| Missing replies | 0 | 0 |
| Previously correct withheld inputs verified as preserved | 71/73 | 73/73 |
| Previously correct withheld inputs observed to regress | 0/71 tested | 0/73 tested |

The primary comparison counted all 36 assignments per condition. The paired difference was **+2.78 percentage points**, with a **95% family-bootstrap interval of 0.00 to +8.33 points**. The registered meaningful-benefit criterion required at least +15 points, a strictly positive lower interval endpoint, and no increase in programs losing confirmed preservation. Only the preservation requirement was met.

The sole delivery difference occurred in merchant acquiring. The [notice-only edit](inapplicable-edit.json) asked to replace text that did not match the starting file. Its two previously passing withheld inputs could not be tested on a final program. The conservative preservation measure records one program with unconfirmed preservation in that condition and zero with execution results. The other eleven families tied on every delivery. [All family results, missing-answer bounds and preservation denominators](analysis.json)

## Worked example: a foreign-currency commission

A customer exchanges 1,200 foreign units for base currency at 1.5 foreign units per base unit. The commission is 2%, charged in foreign currency. Deducting the 24-unit fee leaves 1,176 foreign units, worth **784 base units**. The starting program converted the gross amount and then subtracted 24 from the result, producing **776**.

Both revisions saw the expected 784. Only the execution-results revision was explicitly told that the starting program had returned 776. Both submitted the same correction to the inverse quote calculation, converting the amount remaining after the fee. Both passed the two public and four withheld inputs. The protocol selected this first evaluable pair because there was no pair in which two gradable repairs differed in whole-program correctness. [Starting program and public example](../../studies/authored_failure_feedback/public-corpus.json) · [Worked result](public.json)

## What the comparison establishes

These short, fully specified programs left little room for improvement once the model had the code and expected answers. Even the notice-only condition could work out the mismatch from those inputs. The interval resamples the twelve observed families, keeping each family's three paired programs together. It describes variation within this purpose-built collection and single model run. It does not establish equivalence or predict performance on unfamiliar software, ambiguous contracts or an agent's own errors.

## Evidence and offline reproduction

The custodian reconstructed the submissions from the saved provider responses. The registered grader re-executed the starting and final programs in its network-disabled container. A separate checker derived the financial reference values from the contracts, verified 228 starting-program and 450 final-program observations, and rebuilt the paired result. Its independently calculated upper interval endpoint agrees to 14 decimal places. The provider envelopes and account identifiers remain private. The four development requests and 72 scored requests together settled at **$0.019343425** in list-price charges for 110,669 input and 11,031 output tokens, with **$0** newly unresolved. Cumulative recorded exposure reached **$1.841925875**, including the earlier **$0.020669950** reservation. Actual invoice charges are unknown. [Independent reference arithmetic](reference-review.json) · [Public source replay](replay.json) · [Verification](independent.json) · [Billing](billing.json) · [Independent raw-usage reconciliation](independent-billing.json)

From a checkout containing this report, run the following commands with Python 3.12. The first checks use the released observations and Python’s standard library. The final check executes the disclosed financial programs again with Docker and the [registered image](../../studies/authored_failure_feedback/registration.json) available locally.

```sh
report=reports/authored-failure-feedback-v1
out=$(mktemp -d)
python3.12 -B scripts/check_authored_feedback.py "$report/closed.json.gz" --output "$out/independent.json"
cmp "$out/independent.json" "$report/independent.json"
python3.12 -B -m studies.authored_failure_feedback.analysis "$report/closed.json.gz" --output "$out/analysis.json"
cmp "$out/analysis.json" "$report/analysis.json"
python3.12 -B scripts/authored_feedback_exhibit.py "$report" --output "$out/public.json"
cmp "$out/public.json" "$report/public.json"
gzip -dc "$report/closed.json.gz" > "$out/closed.json"
python3.12 -B -m studies.authored_failure_feedback.replay replay --input "$out/closed.json" --output "$out/replay.json"
cmp "$out/replay.json" "$report/replay.json"
```

The [sanitized replay data](closed.json.gz) disclose the closed study's evaluated inputs, outputs and applicable edits. The [pre-run record](offline-qualification.json) preserves the offline rehearsal and zero model observations at registration.
