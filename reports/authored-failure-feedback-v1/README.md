# Does explicit execution feedback improve the next financial repair?

The preceding pilot produced one failed proposal among 24 scored attempts. Both revisions repaired it. To compare feedback on a wider range of actual numerical failures, this study starts with **36 distinct authored programs across 12 financial families**. It measures the ability to repair a known failure. The frequency with which a model creates or repairs its own mistakes is a different question. [Pilot findings](../failed-proposal-feedback-v1/README.md) · [Registered design](../../studies/authored_failure_feedback/protocol.json)

## What each revision receives

| Condition | Shared information | Extra information |
| --- | --- | --- |
| Failure notice | Financial contract, failed source, public example inputs and expected answers, and notice of a numerical failure | None |
| Failure notice + execution results | The same material, starting program, model, budget and one edit | Up to two identified mismatches, with actual and expected values on the public examples |

The grader tests both final programs against the same public examples and independently checked withheld inputs. It also counts previously passing withheld inputs that the repair damaged.

## How the failures were selected

All 36 scored attempts qualified and were retained. Each produced at least one incorrect public and one incorrect withheld result while still passing other inputs. In total there are 144 withheld inputs, 73 of which the starting programs already passed. Each authored correction passed every example. An independent calculation reproduced the expected outputs for all 216 scored and 12 development inputs. The two separate development projects exercise delivery and grading before the first scored request. [Collection record](collection-scored.json) · [Development checks](collection-development.json) · [Independent arithmetic review](reference-review.json)

The tasks include coupon accrual on outstanding principal, Brinson–Fachler return attribution, annual insurance deductibles and fractional shares in a stock split. Each program poses a different contractual problem. Ordering cash flows, applying a rate to the right base and enforcing limits recur across families. One development task about merchant holdbacks shares a domain with a scored settlement task. Both revisions run in fresh contexts. Many sources are short enough that a model could calculate the discrepancy from the shared code and examples. The comparison tests the value of supplying that result explicitly. [Programs, contracts and public examples](../../studies/authored_failure_feedback/public-corpus.json)

## How to read the result

The primary measure is the difference in fully correct delivered repairs per 36 assigned programs. The analysis also reports financial failures, invalid or missing answers, damage to initially correct behavior, and how often only one arm succeeded. Twelve whole financial families form the resampling units. A meaningful advantage requires at least a 15-percentage-point improvement, a positive lower interval endpoint and no increase in the number of programs losing confirmed preservation.

This is an exploratory design. The planning assumptions give an approximate 19-point interval half-width, and shared financial mechanisms can widen uncertainty. There is one model run per arm and program. At registration, model observations were **zero**. There is no measured paired result or interval in the registration record. [Frozen assignments](../../studies/authored_failure_feedback/assignments.json) · [Operator and offline verification guide](../../studies/authored_failure_feedback/README.md)

## Registration and offline verification

The collection and independent reference checks preceded assignment. The registered launcher verified the source and private inputs, and a local rehearsal exercised the actual grader, recorded-response replay and accounting with two scripted development answers. A deliberate interruption left the remaining cases unobserved. The registration contains zero model generations. [Registration](../../studies/authored_failure_feedback/registration.json) · [Offline qualification](offline-qualification.json) · [Connected rehearsal](joined-rehearsal.json)
