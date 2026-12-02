# Provisional technical manuscript outline

**Working title — Reproducible Evaluation of Verification-Guided Agent Workflows for Financial Computation**

This outline organizes evidence already available and identifies the experiments needed for a future manuscript. It records no conclusions for unexecuted model comparisons. The first new artifact is a deterministic public settlement demonstration with scripted responses. A future venue submission and artifact release require owner authorization. [First milestone report and figures](../../reports/workflow-lab-v1/README.md) · [Research programme and proposed model comparison](programme.md)

## Abstract

State the financial-program reliability question, the independently checkable task scope and the implemented workflow boundaries. On the twelve public synthetic settlements, all provisional programs ran and two passed whole-task scoring. Scripted masked and informed revisions finished at five and seven correct programs. Intermediate diagnosis identified all twelve visible first-divergence or clean states, compared with eight for final-only diagnosis. Add a model-effectiveness claim only after a separately frozen, authorized and independently scored model evaluation has produced evidence. State the synthetic/task-language and generalization limitations.

## Research questions and contributions

RQ1 asks what a financial invariant detects when execution succeeds. RQ2 asks how valid external feedback changes a bounded revision under matched resources. RQ3 asks what intermediate checkpoints add to final-only diagnosis. The first artifact contributes executable public tasks, a separate financial grader, bounded repair operations, reproducible trajectories and a checked export. Distinguish implemented mechanisms from proposed architecture, and computation verification from predictive or investment claims.

## Related work

Organize the paper audit by workflow architecture, feedback/debugging, context/memory and frequency research. Identify the precise mechanisms borrowed from CRITIC and LDB. Explain which code paths are narrower adaptations. Record upstream reproduction limitations, including RepoCoder's unavailable function-execution component, FITS's corrected evaluation and FAN's scaling warning. Keep learned forecasting and the existing entropy gate distinct. [Paper-to-implementation audit](paper-audit.md)

## System architecture

Describe modules present in the qualified source, their input/output contracts and trust boundaries. Show specification and allowed artifacts → bounded controller → typed repair → independent scorer → immutable result/export. Add the real workflow diagram from the completed artifact. Locate the model-facing gateway, feedback serializer and trusted grading records. Explain how output directories, environment identities and hashes support replay. State the exact containment qualification if generated code is ever evaluated.

## Benchmark design

Describe independently authored fixtures, financial conventions, valid controls, defect families and expected values. Explain mathematical independence of the grader, the visible contract and information withheld from the actor. Document public-development versus evaluation scopes, task lineage and any adjudication. Preserve the original 72-case study as a paused, separately gated programme. Include a table of the first artifact's actual tasks and supported operations after qualification.

## Experimental methodology

Separate scripted controller qualification, replay of recorded outputs and fresh model inference. Freeze budgets, model snapshot, prompts, allowed tools, wall deadlines and scoring before dispatch. For future feedback comparisons, use identical provisional artifacts, equal revision ceilings and a prespecified masking treatment. Define whole-task correctness, financial check pass rates, exact repair, regression, invalid output, resource usage and missing-cost handling. State paired family-cluster uncertainty and repeated-draw handling from the actual executed protocol.

## Results and ablations

Use the completed report's task-by-method matrix and failure/repair trajectory. State whether each value comes from scripted behavior, measured model responses or a historical record. The paired revision results comprise three verifier-only successes, one masked-only success, four joint successes and four joint failures. Neither script damaged either clean control. The public matrix and recorded local timings support the offline results table. A later model study should report every case, including clean-control damage and NOT_RUN outcomes. Reference figure and table paths from the canonical artifact instead of maintaining a second results table here. [Report, tables and figures](../../reports/workflow-lab-v1/README.md)

## Failure analysis

Explain the financially wrong output that still executed, the particular failed invariant and the earliest independently checked state divergence. Preserve examples where valid feedback fails to help or causes regression when actual records exist. Keep historical Agenthon TypeError, full-roster and selected-task results in a separate contextual table with their denominators, deployments and unknowns. The historical eight-case model comparison and negative verifier-feedback development smoke are evidence of their own scoped methods; they cannot substitute for a matched new evaluation. Link their existing audit when a public-safe source is available.

## Limitations

Cover the narrow financial task language, synthetic validity, finite financial checks, deterministic scripted responses, temporal model variability, shared provisional dependence, small numbers of task families, scoring sensitivity and unresolved billing. Note that more passing checks can coexist with a failed whole task. Discuss controlled tool feedback versus hidden reference leakage. Existing retrospective investment results and the future observation register supply a separate financial research track, with their original inference boundaries.

## Reproducibility and artifact availability

Provide the exact commit, supported environment, public fixture/license inventory, frozen protocol, fresh-output reproduction command, independent grading command, result hashes and qualification receipt for the artifact actually tested. Include a clean Git checkout exercise with no provider key. If a container is used, record digest, platform, dependency pins, read-only mounts, writable outputs, privileges, network policy and measured resource ceilings. Model inference has a separate command, explicit authorization and budget ledger. Record release/publication status accurately. Link a prepared release only after the actual artifact is qualified and publication is authorized.

## Evidence needed before a submission claim

The deterministic milestone can support an engineering case study about financial correctness and reproducibility. A credible agent-method efficacy claim additionally requires the frozen fresh evaluation, independent task validity, an authorized model run, paired analyses and complete accounting. The programme proposes that experiment without claiming its result. A manuscript draft should preserve unavailable cells and unresolved limitations until evidence arrives.
