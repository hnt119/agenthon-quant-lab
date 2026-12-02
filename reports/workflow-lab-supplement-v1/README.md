# What intermediate state reveals, and what one edit can reach

This supplement reads the completed offline settlement demonstration. It recounts its saved observations and proves a limit of the existing one-field action space. The observations, controls, grading rules and original results retain their recorded bytes. [Original study](../workflow-lab-v1/README.md) · [Supplement scope](spec.json) · [Machine-readable readback](public.json)

## Diagnose the error cases separately

Of the twelve original traces, **8 contain a visible stage error**. Final-output diagnostics identified the first wrong stage on **4/8** of these. Intermediate-state diagnostics identified it on **8/8**. On the **4 visible-clean traces**, both diagnosed clean on **4/4**. These are exact-stage results on authored cases.

The clean visible group includes WF09 and WF10. Both fail the trusted transfer fixtures: WF09 uses a mid price when this particular visible input has zero slippage; WF10 omits a fee when this particular visible input has zero fee. WF01 and WF04 are the two whole-task correct controls. Thus the reported 12/12 intermediate diagnostic result establishes exact visible-stage diagnosis. It does not mean that all twelve declarations generalize to the separate transfer inputs. [Trusted scores](../workflow-lab-v1/scores.json)

## A limit imposed by one changed field

**At most 10/12 whole tasks can be correct after a single field change**, even if a repair method knows the required change. This is an analytical bound derived after the original evaluation. It is not the result of a new controller.

The positive-slippage transfer probes force execution to be adverse because the fill checkpoint otherwise differs. Their positive fee forces the charge to be once because cash otherwise differs. The unique passing declaration is therefore adverse/once. An edit can change only one of these two fields. Eight original declarations are one change away; two are already correct. **WF11 and WF12 each require two field changes**. The general one-edit upper bound follows without selecting or running another repair policy.

| Case | Fields differing from adverse/once | Minimum changed fields | Reachable in one edit |
|---|---|---:|---|
| WF01 | None | 0 | Yes |
| WF02 | charge | 1 | Yes |
| WF03 | execution | 1 | Yes |
| WF04 | None | 0 | Yes |
| WF05 | charge | 1 | Yes |
| WF06 | execution | 1 | Yes |
| WF07 | charge | 1 | Yes |
| WF08 | charge | 1 | Yes |
| WF09 | execution | 1 | Yes |
| WF10 | charge | 1 | Yes |
| WF11 | execution, charge | 2 | No |
| WF12 | execution, charge | 2 | No |

A policy can still fall below this bound through feedback ambiguity, a wrong edit or a no-op. The original masked and verifier-informed outcomes remain 5/12 and 7/12. This supplemental bound supplies context for those measurements; it supplies no estimate of model performance.

## Follow WF05 cash without mixing units

WF05 starts with $1,000 cash and purchases four units at an adverse price of $100.50 each. Cash before the fee is $598. The required $2 flat fee leaves **$596**. The recorded provisional program omits that fee and reports **$598**. The cash-only curve therefore has these coordinates:

| Cash checkpoint | Recorded cash, USD | Required cash, USD |
|---|---:|---:|
| Starting cash | 1000 | 1000 |
| After execution, before fee | 598 | 598 |
| After fee | 598 | 596 |

All three recorded conditions leave final cash at $598 for this case. The masked rule chooses the execution field. The verifier-informed rule sees a $2 wealth residual equal to both the flat fee and the omitted-slippage amount; its frozen precedence also chooses the already-adverse execution field. The no-op leaves the charge defect unresolved. A later mark values the twelve units separately; marked total wealth is outside this cash chart. [Recorded WF05 trajectory](../workflow-lab-v1/public.json) · [Cash-only chart records](public.json)

## Reproduce this readback

From the reviewed repository with Python 3.12 or later:

```sh
python3 scripts/settlement_supplement.py --check
```

Without --check the same command regenerates this report and public.json. It reads the frozen input hashes, reruns the independent checker on the saved artifacts, and computes the diagnostic subsets and field-distance bound. It executes no new repair controller and makes zero model calls. The original study's computation and all manuscript conclusions retain their existing scope.
