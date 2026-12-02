# Did numerical feedback help models repair financial programs?

**GPT-6 Luna repaired 28 of 30 defective assignments without feedback and all 30 with feedback. Both gains came from the same dividend-entitlement case. GPT-6.2 Sol repaired all 30 in both conditions.** In every condition, the model preserved all 30 correct controls. The 240 generations together cost **$0.1321047 at the registered API list prices**.

## What each model had to do

Twenty starting programs covered ten financial mechanisms. Each mechanism supplied one defective program and one correct control. The model saw the financial specification, inputs and starting rule. It could keep the rule, choose the sole alternative or abstain. In one condition it also saw the numerical check verdicts. Both conditions allowed one decision. The comparison used the same programs and three repetitions per model, with matched prompts, token ceilings and reasoning-effort setting. Each row below summarizes 60 generations: three responses to each of ten defective cases and ten controls. [Registered protocol](../../experiments/feedback-comparison-v2/protocol.md) · [Frozen manifest](../../experiments/feedback-comparison-v2/manifest.json)

| Model | Numerical feedback | Repaired / 30 | Correct preserved / 30 | New errors | Invalid / missing | List cost (USD) | Mean seconds / generation |
|---|---|---:|---:|---:|---:|---:|---:|
| GPT-6 Luna | Without | 28 | 30 | 0 | 0 / 0 | 0.0056101 | 1.779 |
| GPT-6 Luna | With | 30 | 30 | 0 | 0 / 0 | 0.0055206 | 1.739 |
| GPT-6.2 Sol | Without | 30 | 30 | 0 | 0 / 0 | 0.0607220 | 1.866 |
| GPT-6.2 Sol | With | 30 | 30 | 0 | 0 / 0 | 0.0602520 | 1.850 |

The independent scorer checked the final financial output. Abstention kept the original program, so it could preserve a correct control while leaving a defect unresolved. All four latency means cover all 60 generation requests in their row. The input-count and model-access operations are excluded. [Machine-readable rows, family effects and paired outcomes](public.json) · [Scorer-generated summary](scored-summary.md)

## Where feedback mattered

For Luna, 28 paired defective assignments were correct in both conditions and two were correct only with feedback. In both missed dividend-entitlement responses, Luna classified the defective rule as clean and left it in place. Once it could see the verdicts, it selected the correct alternative in all three repetitions for that case. The other nine families showed no repair difference.

Luna’s gain was **6.67 percentage points**. Its registered 95% paired family-bootstrap interval ran from **0 to 20 points**. The procedure resampled ten families 10,000 times, keeping their repeated answers together. Sol’s gain and interval were **0 points [0, 0]** because all its answers were already correct without feedback. That ceiling leaves its response to harder cases open. The secondary difference in feedback effects, Sol minus Luna, was **−6.67 points [−20, 0]**. These intervals describe variation across the designed families. They cannot establish a model-wide effect.

A separate deterministic procedure kept the existing rule whenever every check passed and selected the alternative whenever a check failed. On one pass it repaired **10/10 defects** and preserved **10/10 correct controls**, using zero model calls. This explains the scope of the finding: with only two rules, a failed check identifies the available correction. The twelve-program scripted study addressed a different repair problem. The proposed follow-up would test whether inspecting intermediate values distinguishes two plausible causes of the same discrepancy. [Deterministic reference](../feedback-deterministic-reference-v1/README.md) · [Twelve-program study](../workflow-lab-v1/README.md)

## Check the arithmetic

In the excluded public example, a $200 purchase with a 25-basis-point fee costs $0.50 in fees and leaves $799.50 from $1,000. Treating the quote as a percentage charges $50 and leaves $750. With only those two rules available, the failed fee and cash checks resolve the choice. [Worked example and source inputs](../../experiments/feedback-comparison-v2/reproduction.md#worked-example-from-the-public-development-set)

From the repository root, this offline command rebuilds the reported comparison from public family effects, token totals and tariffs, using only the Python 3.12 standard library:

```sh
python3 scripts/check_feedback_exhibit.py reports/feedback-comparison-v2/public.json
```

For the private replay, the frozen scorer re-created the request inventory, independently recalculated the financial references, checked the selected rules, and reconciled the provider responses with the persistent ledger. Separate read-only calculations reproduced the paired repair counts and intervals, then recalculated charges directly from the receipts. Two model lookups, 240 input counts and 240 generation requests were recorded. All 240 generations settled, for a total of **82,224 input tokens, 17,914 output tokens, $0 unresolved and $19.8678953 unused**. The available billing evidence is reported token usage and registered list prices. An invoice was unavailable. [Independent scoring audit](independent-score-audit.json) · [Billing audit](billing-audit.json) · [Public verification receipt](public-check.json) · [Prices](../../experiments/feedback-comparison-v2/pricing-2026-12-02.json)

The public files support independent recalculation of the aggregate results. Regrading each answer requires the owner-held starting programs, reference answers and responses. Both model names are undated aliases, the shared low reasoning setting does not specify equal internal computation, and the twenty programs lack independent human adjudication. [Public and private reproduction instructions](../../experiments/feedback-comparison-v2/reproduction.md)
