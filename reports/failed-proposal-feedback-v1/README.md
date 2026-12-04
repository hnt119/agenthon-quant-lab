# Does seeing a financial discrepancy help a model repair its own failed proposal?

**Only one of 24 scored first proposals needed a revision. Both revisions fixed it with the same edit.** For that pair, supplying the observed and expected numbers changed the whole-program repair rate by **0 percentage points**. One pair gives little evidence about how often those numbers would help on other failures. [Frozen protocol](../../studies/failed_proposal_feedback/protocol.json) · [Checked results](public.json)

## How many failures could we compare?

Each model saw the same twelve synthetic financial projects once. Both revision branches received the exact failed source, financial contract, public example tests and the fact that a numerical check had failed. Each had one edit. Only the detailed-feedback branch received the inputs and up to two observed-versus-expected discrepancies. The grader required the protected examples and all public and hidden numerical checks to pass.

| Scored proposals | Correct first proposals | Eligible failures | Repaired with failure notice alone | Repaired with detailed feedback | Paired difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6 Luna | 11/12 | 1 | 1/1 | 1/1 | 0 pp |
| GPT-6.2 Sol | 12/12 | 0 | — | — | Undefined |
| Both | 23/24 | 1 | 1/1 | 1/1 | 0 pp |

All 24 first answers were evaluable. None failed only on hidden checks. All four development first proposals passed and contributed zero pairs to the scored comparison. Sol had no eligible failure, so its response to detailed feedback was unmeasured. The registered analysis describes this fixed roster and supplies no population confidence interval. [Case and model results](verification.json) · [Registration snapshot](at-registration.json)

## One refund, with the fee deducted twice

A customer paid $206 for ten units, including a $6 nonrefundable fee, and returned five units. The refundable amount was ($206 − $6) × 5/10 = **$100**, leaving **$900** in an account that started at $1,000. Luna's first edit correctly prorated the refundable goods and the $3 share of the fee. The caller then deducted that $3 again, recording a **$97 refund** and **$903 closing cash**.

Those were the two discrepancies shown to the detailed-feedback branch. Both branches removed the second fee deduction and produced identical final files. Each passed the protected examples, both public probes and all four hidden probes. Zero previously passing checks broke. The first proposal had already failed the protected suite and every whole probe, so there were zero previously passing checks at that level to damage. As a separate field-level observation, both revisions preserved the twelve individual field values the first proposal already got right. [Exact feedback and edits](public.json) · [Independent financial arithmetic](arithmetic.json)

## Cost and verification

The 28 first proposals and two revisions used 30 generation requests. All 30 original provider usage records reconciled. There were also 30 free input-token counts. The list-price cost was **$0.105539550** for 70,153 input tokens and 4,043 output tokens, including 1,001 reasoning tokens within the output count. Luna accounted for $0.005797050 across 16 calls and Sol for $0.099742500 across 14. Development cost $0.016587600 and scoring cost $0.088951950. No new charge remains unresolved. Cumulative exposure is $1.822582450, including the earlier $0.020669950 reservation. Actual invoice charges are unknown. [Cost breakdown](costs.json) · [Provider-receipt reconciliation and count correction](billing-audit.json)

The custodian reconstructed the edits from the saved responses and checked them against the registered private financial references. An offline replay in a clean public checkout independently executed all 30 candidate programs against the disclosed closed observations, with zero mismatches. A separate arithmetic check derived 84 expected financial outcomes from the inputs and checked 180 recorded probe outcomes without executing model code. [Source replay receipt](verification.json) · [Arithmetic receipt](arithmetic.json) · [Study guide](../../studies/failed_proposal_feedback/README.md)

## Reproduce the result offline

From the repository revision containing this report, use Python 3.12 and the registered Docker image. The arithmetic and exhibit checks require only Python's standard library. The program replay also needs Docker running and the pinned image available locally. The commands create fresh output files. If the registered image is absent, provision it once with `docker pull python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016`.

```sh
report=reports/failed-proposal-feedback-v1
analysis=studies/failed_proposal_feedback/analysis
out=$(mktemp -d)
python3.12 -B "$analysis/independent_financial_check.py" "$report/closed.json.gz" --output "$out/arithmetic.json"
cmp "$report/arithmetic.json" "$out/arithmetic.json"
python3.12 -B "$analysis/exhibit.py" "$report" > "$out/public.json"
cmp "$report/public.json" "$out/public.json"
gzip -dc "$report/closed.json.gz" > "$out/closed.json"
python3.12 -B "$analysis/replay.py" replay --projection "$out/closed.json" --output "$out/verification.json"
cmp "$report/verification.json" "$out/verification.json"
```

The frozen campaign, its private provider receipts and the earlier source-workflow pilot retain their original records. The earlier pilot compared complete workflows across 96 assignments. This follow-up examined one extra piece of information after an actual numerical failure. [Registered source](../../studies/failed_proposal_feedback/registration.json) · [Offline rehearsal](replay-qualification.json) · [Earlier pilot](../financial-source-workflows-v3/README.md)
