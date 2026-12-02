# How Quant Lab turns a research idea into evidence

Quant Lab grew out of Team 166's Agenthon work on programs that solve financial tasks. The toolkit brings two questions together. Can we check what a generated program calculated? And, once the accounting is right, does the financial idea survive comparison with a simple alternative? Each question needs its own experiment. [Team attribution](../../docs/attribution.md) · [Historical architecture](../../docs/agenthon-architecture.md) · [Financial studies](../programme.json)

## Follow a finding

Start with the recorded purchase in which a program finished with **$598 in cash**. Its contract required **$596**. The chart and the arithmetic agree on the missing $2 fee. The repair rule still changed nothing because a pricing error could produce exactly the same numerical discrepancy. [Transaction, diagnosis and mathematical limit](../../reports/workflow-lab-supplement-v1/README.md)

| Stage | Reviewer's question | Evidence for that purchase |
|---|---|---|
| Research foundations | Which technique was adapted? | The [CRITIC and LDB audit](../workflow-lab/papers-workflows.md#critic) distinguishes external critique from diagnosing an intermediate calculation. |
| Hypothesis | What difference might feedback or a trace make? | The [predeclared questions](../../experiments/workflow-lab-v1/protocol.json) distinguish repairing a program from locating its first error. |
| Experimental design | Was the comparison fixed before execution? | The [public starting programs](../../experiments/workflow-lab-v1/cases.json) fix WF05. Each revision rule can change at most one field. |
| Implementation | What could the controller actually see and change? | The [typed financial operations](../../workflow_lab/controller.py) restrict the available edits. The [capture phase](../../workflow_lab/capture.py) separates final balances from intermediate states. |
| Evaluation | What did each method do on this transaction? | The [recorded trajectories](../../reports/workflow-lab-v1/observations.json) retain the original, both revision attempts and the unchanged erroneous final cash. |
| Independent verification | Who derived the expected balance? | The [trusted calculation](../../workflow_lab/grading.py) derives the financial contract separately. A [second interpreter](../../workflow_lab/check.py) checks the arithmetic and saved actions. |
| Findings and lessons | What does the example establish? | A valid numerical residual can have more than one cause. The [supplement](../../reports/workflow-lab-supplement-v1/README.md) distinguishes visible diagnosis, additional inputs and reachable repairs. |
| Reproduction | Which calculation can I actually repeat? | [Clone the pinned revision, run, replay and check](../../docs/research-artifacts/workflow-lab-1.0.0.md). The standalone research ZIP has its own qualification identity. |

[Canonical evidence record](record.json) · [Generated public evidence paths](../../site-export/workflow-research.json) · [Paper cases](paper-cases.md) · [Research manuscript](manuscript.md)

## Six connected chapters

1. **From Agenthon to financial verification.** A historical repair completed execution and produced all five required files. Thirteen of the 35 independent checks still failed. Team 166 developed the competition system. The subsequent Quant Lab work extracts reusable financial calculations, records and independent checks. The historical record identifies the candidate and its actual comparison scope. [Archived experiment register](../../experiments/experiments.json)
2. **Evaluating financial correctness.** All twelve synthetic programs executed. Five produced the right final output for the displayed input, and two satisfied all checks on that input and additional inputs. The finite contract covers these two-field settlement programs. [Task matrix](../../reports/workflow-lab-v1/README.md)
3. **Feedback and repair.** The fixed repair rule without feedback finished with five correct programs and the rule with numerical feedback finished with seven. Three cases succeeded only with the latter rule and one only with the former. Policy and information both differ. [Individual responses](../../reports/workflow-lab-v1/public.json)
4. **Step-by-step error diagnosis.** Following the calculation located all eight visible errors. Final balances located four. Both approaches recognized the four clean traces, two of which concealed defects on other inputs. A first wrong stage can be identified even when a permitted repair fails. [Supplementary results](../../reports/workflow-lab-supplement-v1/public.json)
5. **Controlled AI agent evaluation.** With the same programs and repair opportunity, numerical feedback raised Luna from 28 to 30 repairs in 30 defective assignments. Both gains came from the same dividend-entitlement case. Sol repaired all 30 with or without feedback. Every condition preserved all 30 correct controls. The separate deterministic rule repaired ten defects and preserved ten correct programs on one pass. The 72-case study still awaits independent human reviews. [Two-model report and reproduction](../../reports/feedback-comparison-v2/README.md) · [Deterministic reference](../../reports/feedback-deterministic-reference-v1/README.md) · [Historical comparison](../workflow-lab/papers-workflows.md#historical-model-evidence-that-can-be-reused)
6. **Improving agent workflows.** After the binary-rule pilot, prioritize a separately frozen task where two plausible financial faults produce the same balance discrepancy. Compare using the discrepancy alone with inspecting one intermediate calculation under the same repair budget. Use independent checks on additional inputs to distinguish the causes. Retrieval of conventions and selection among candidates can then be tested separately if those failure modes persist. Forecasting ideas require chronological prediction benchmarks before making economic claims. [Paper-to-practice cases](paper-cases.md)

## How to read the records

The [evidence catalogue](record.json) is the maintained map. Its financial entries take their conclusions from the existing financial programme. Historic competition trials retain their own statuses and denominators in the original register. Some have only aggregate scores or owner-held evidence. The earlier BTC pilot also has a narrower public reproduction path than the four studies distributed in v0.5.0. See each stage's status before treating an old result as independently reproducible.

A completed stage has the named evidence. An ongoing stage is collecting observations. A proposed or unrun stage has no measured result. Restricted or partial stages retain the precise public evidence available. An offline verification can qualify the pilot's arithmetic without observing any model responses. Only the separate human-adjudicated study has its original human-review eligibility gate.

**Replay** grades recorded declarations, retains the original timing and rebuilds the saved artifacts. **Deterministic rerun** executes the fixed scripts again with fresh timing. **Model rerun** would request new responses and could change outcomes even at the same configuration. **Independent replication** would require another investigator to perform and document an independent exercise. No such external replication is claimed here.

From a full checkout, regenerate or verify the public research index with Python 3.12+. The first command writes the generated projection, the second checks it and confirms every repository evidence path exists at the cited commit.

~~~sh
python3 scripts/export_research_evidence.py
python3 scripts/export_research_evidence.py --check --verify-pins
~~~
