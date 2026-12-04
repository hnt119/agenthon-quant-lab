# How Quant Lab turns a research idea into evidence

**Which agent workflows help produce financially correct software under a limited budget?** Team 166’s repaired program could finish and still fail the trade accounting. The original competition trials, the later controlled repair studies and the BTC application answer different parts of this question. [Team attribution](../../docs/attribution.md)

- **Agenthon development.** Follow direct repair, bounded ReAct and the on/off diagnostic trial. The eight live solves produced no diagnostic calls. [Recovered comparisons and receipt identities](agenthon-comparisons.md)
- **Controlled financial debugging.** The twelve settlements share one dataset across execution, repair and diagnosis. The later binary-rule comparison measures how models used decisive feedback on a different set of twenty programs. [Scripted study](../../reports/workflow-lab-v1/README.md) · [Two-model comparison](../../reports/feedback-comparison-v2/README.md) · [Stopped matched comparison and receipt audit](../../reports/matched-financial-repair-v1/README.md)
- **Financial software repair.** Four workflows edited Python on twelve starting projects. Applying the written eligibility rule, Luna direct delivered twelve accepted programs and constrained official SWE-agent delivered eleven, with one final absent. The original analysis had recorded two absent finals. The report distinguishes a tested workflow from a mechanism the model actually used. [Source repair, eligibility and public replay](../../reports/financial-source-workflows-v3/README.md)
- **Execution feedback on a failed proposal.** Both conditions already saw the code, the contract and expected public answers. Adding the actual failing outputs made no observed difference on the one eligible model-generated failure. With 36 authored failures, 35 paired edits could be graded and all 35 passed in both conditions. The one unsuccessful notice-only delivery was an inapplicable edit. [Failed-proposal pilot](../../reports/failed-proposal-feedback-v1/README.md) · [Paired study and independent replay](../../reports/authored-failure-feedback-v1/README.md)
- **Investment research.** Once the calculations are correct, does the investment strategy remain useful after costs and comparison with a simple alternative? The five BTC comparisons use four retrospective experiments. [Study catalogue](../programme.json)

## Follow a finding

[Read the missed-fee calculation and the cost comparison](reading-the-results.md) for a short path from a displayed number to the saved outputs and the command that reproduces it.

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

[Canonical evidence record](record.json) · [Generated public evidence paths](../../site-export/workflow-research.json) · [References and research archive](../README.md) · [Research manuscript](manuscript.md)

## How to read the records

The [evidence catalogue](record.json) is the maintained map. Its financial entries take their conclusions from the existing financial programme. Historic competition trials retain their own statuses and denominators in the original register. Some have only aggregate scores or owner-held evidence. The earlier BTC pilot also has a narrower public reproduction path than the four studies distributed in v0.5.0. See each stage's status before treating an old result as independently reproducible.

A completed stage has the named evidence. An ongoing stage is collecting observations. A proposed or unrun stage has no measured result. Restricted or partial stages retain the precise public evidence available. An offline verification can qualify the pilot's arithmetic without observing any model responses. Only the separate human-adjudicated study has its original human-review eligibility gate.

**Replay** grades recorded declarations, retains the original timing and rebuilds the saved artifacts. **Deterministic rerun** executes the fixed scripts again with fresh timing. **Model rerun** would request new responses and could change outcomes even at the same configuration. **Independent replication** would require another investigator to perform and document an independent exercise. No such external replication is claimed here.

From a full checkout, regenerate or verify the public research index with Python 3.12+. The first command writes the generated projection, the second checks it and confirms every repository evidence path exists at the cited commit.

~~~sh
python3 scripts/export_research_evidence.py
python3 scripts/export_research_evidence.py --check --verify-pins
~~~
