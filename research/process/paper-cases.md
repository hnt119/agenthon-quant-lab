# Research papers as practical financial engineering cases

Each case follows the same eight facets from original idea to inspectable evidence. The four areas organize the next work around engineering questions. The completed offline settlement experiment adapts financial feedback and maintained intermediate checks with zero model calls. The later completed binary-rule comparison uses 240 real generations from two models. Historical comparisons, these two studies and unrun proposals have separate evidence scopes. Detailed primary-source and official-code inspection is in the [workflow audit](../workflow-lab/papers-workflows.md) and [context and frequency audit](../workflow-lab/papers-context-frequency.md).

## Workflow architecture

### ReAct

1. **Original idea.** Interleave reasoning, environment actions and observations so that an agent can gather evidence while working. The paper evaluates this pattern in knowledge and interactive tasks. [Yao et al., first 2022 / ICLR 2023](https://arxiv.org/abs/2210.03629) · [Official implementation](https://github.com/ysymyth/ReAct)
2. **Financial relevance.** Inspecting a cash trace or a discount-rate convention can supply information that a task statement alone leaves unresolved. Each inspection also consumes part of the available compute budget.
3. **Project adaptation.** Team 166's Agenthon solver had bounded tool inspection and feedback-driven repair. Later owner-held Luna work compared inspection and repair conditions. The current public settlement scripts use fixed observations and rules.
4. **Evaluation.** Archived competition and model observations retain their own deployment, task scope and repair rights. In the historical self-debug on/off pilot, both arms passed the same 2/4 exposed tasks, and neither activated a diagnostic call; observer errors and a stopping-rule violation limit interpretation. The scripted settlement demonstration does not measure learned action selection. The completed binary-rule feedback study tests verdict exposure, not a ReAct tool policy.
5. **Finding and lesson.** Tools can expose financial evidence, while a correct final diagnosis still requires interpreting it. Historical inspection-arm results cannot isolate a ReAct benefit when draws or correction rights differ.
6. **Limitation.** There is no matched financial reproduction of the paper's prompting and environments. The archived aggregate alone supplies no causal method comparison.
7. **Runnable path or blocker.** Run the [offline workflow](../../workflow_lab/__main__.py) to inspect a bounded financial observation. A model action-selection study needs fresh tasks, a fixed tool menu, matched total request limits and separately authorized inference.
8. **Evidence.** [Per-paper audit and historical identities](../workflow-lab/papers-workflows.md#react) · [Audited on/off comparison](agenthon-comparisons.md#bounded-inspection-and-optional-self-debugging) · [Public recorded workflow](../../reports/workflow-lab-v1/observations.json) · [Proposed matched comparison](../proposals/matched-financial-repair.md)

### Agentless

1. **Original idea.** Organize repository repair into hierarchical localization, patch generation and validation. The structured stages provide an alternative to open-ended interaction. [Xia et al., 2024](https://arxiv.org/abs/2407.01489) · [Official implementation](https://github.com/OpenAutoCoder/Agentless)
2. **Financial relevance.** A rate-conversion or fee error may require finding the correct function before proposing a repair. Explicit stages make localization mistakes and test assumptions inspectable.
3. **Project adaptation.** Quant Lab separates specification, numerical calculation, independent validation and records. That design shares a staged-workflow principle. It has no evaluated Agentless-style financial patch-localization pipeline.
4. **Evaluation.** Deterministic option and historical workflows test the existing stages. Historical R29 results evaluate one candidate on a public task roster, with its original independent checks.
5. **Finding and lesson.** Successful stage completion can coexist with task failure. R29's 22/86 whole tasks and 1,066/1,167 individual checks illustrate why both units must be recorded.
6. **Limitation.** Neither the option example nor R29 establishes an Agentless improvement. Candidate counts, source localization and regression-based patch selection require their own controlled comparison.
7. **Runnable path or blocker.** `quant-lab example options --out runs/staged-options` exercises the installed deterministic stages. A method experiment is blocked on authored multi-file financial tasks, independent localization labels, a fixed patch budget and qualified execution.
8. **Evidence.** [Audit and official-version distinctions](../workflow-lab/papers-workflows.md#agentless) · [Record implementation](../../src/agenthon_quant/records.py) · [R29 scoped record](../../experiments/experiments.json#L523)

### AlphaCodium

1. **Original idea.** Structure code generation around problem analysis, tests, candidate construction and iterative refinement. The paper's flow coordinates several model operations rather than relying on one generation. [Ridnik, Kredo and Friedman, 2024](https://arxiv.org/abs/2401.08500) · [Official implementation](https://github.com/Codium-ai/AlphaCodium)
2. **Financial relevance.** Independently justified examples can make units, fee timing and edge cases explicit before a proposed program is accepted.
3. **Project adaptation.** Agenthon used bounded execution and repair, while Quant Lab maintains numerical fixtures and verification stages. The settlement experiment holds the reference contract and checks fixed.
4. **Evaluation.** The executed artifact grades declared repairs on additional inputs. It generates no new tests or candidate portfolio. Historical competition records evaluate the actual bounded helpers and retain failed tasks.
5. **Finding and lesson.** Tests need a trusted financial basis. A program can match one visible zero-cost example and still fail when a fee or adverse price is present.
6. **Limitation.** Fixed financial checks evaluate a narrower mechanism than AlphaCodium's generated-test and code-refinement sequence. No project result estimates the complete flow's effectiveness.
7. **Runnable path or blocker.** The settlement reproduction exposes the distinction between the worked example and additional checks. A flow comparison needs a qualified test-generation contract, independent final grader and equal cumulative candidate/test budgets.
8. **Evidence.** [Paper and implementation audit](../workflow-lab/papers-workflows.md#alphacodium) · [Additional-input scorer](../../workflow_lab/grading.py) · [Whole-task outcomes](../../reports/workflow-lab-v1/summary.json)

## Verification and debugging

### CRITIC

1. **Original idea.** Use external tools to critique a provisional answer, then condition a correction on that evidence. The authors study tasks whose tools provide different forms of external validation. [Gou et al., 2023](https://arxiv.org/abs/2305.11738) · [Official implementation](https://github.com/microsoft/ProphetNet/tree/master/CRITIC)
2. **Financial relevance.** A cash-conservation residual provides a precise signal that an answer violates a stated transaction contract, with known units and an independently derivable expected relation.
3. **Project adaptation.** The public settlement lab provides a total-wealth check before one typed correction. The completed two-model study separately shows or masks verdicts before a single binary-rule revision, retaining identical starting programs within the comparison.
4. **Evaluation.** The scripted twelve-case demonstration finishes at 7/12 whole tasks with feedback and 5/12 without. The completed model comparison uses ten defective and ten clean programs, each repeated three times per condition per model: Luna repaired 28/30 versus 30/30 defective assignments; Sol repaired 30/30 both ways. All four conditions preserved 30/30 clean assignments. The 240 generations settled at $0.1321047 in registered list prices; invoices are unavailable.
5. **Finding and lesson.** Both extra Luna repairs concern the same dividend-entitlement problem. Its paired family-bootstrap difference is +6.67 percentage points [0, 20]; Sol's is 0 [0, 0]. The binary choice lets a deterministic verdict-following procedure repair 10/10 underlying defects and preserve 10/10 controls without a model. Separately, the scripted WF05 residual does not disambiguate fee and execution causes and leaves the defect unresolved.
6. **Limitation.** Three repeated answers are not three independent financial problems. Ten designed families, undated model aliases, no independent human adjudication and a ceiling on Sol's outcomes limit inference. Neither study implements the complete CRITIC architecture. Numerical feedback resolving a binary choice does not establish general diagnosis or repair capability.
7. **Runnable path or blocker.** `python3 scripts/check_feedback_exhibit.py reports/feedback-comparison-v2/public.json` independently checks public aggregates without provider calls. Individual response regrading requires private records. The single [proposed matched comparison](../proposals/matched-financial-repair.md) tests one-shot repair, inspection and verifier-guided repair on diagnostically ambiguous cases; it is unexecuted and needs its own frozen qualification and authorization.
8. **Evidence.** [Detailed CRITIC audit](../workflow-lab/papers-workflows.md#critic) · [Completed model comparison](../../reports/feedback-comparison-v2/README.md) · [Public results and cost accounting](../../reports/feedback-comparison-v2/public.json) · [Deterministic baseline](../../reports/feedback-deterministic-reference-v1/README.md) · [Failed WF05 trajectory](../../reports/workflow-lab-v1/public.json)

### LDB

1. **Original idea.** Inspect executed basic blocks and intermediate variables to locate divergence before regenerating a program. The paper evaluates a language-model debugger using visible tests and final hidden-test scoring. [Zhong, Wang and Shang, 2024](https://aclanthology.org/2024.findings-acl.49/) · [Official implementation](https://github.com/FloridSleeves/LLMDebugger)
2. **Financial relevance.** Fill price, gross cash, fee-adjusted cash, quantity and marked wealth have separate contracts. Their order can distinguish an execution-price error from a fee error that yields a similar final residual.
3. **Project adaptation.** Five maintained settlement checkpoints expose intermediate values. A fixed diagnostic policy compares those values with the public financial contract without receiving the program's operation declaration or trusted score.
4. **Evaluation.** Final-output and step-by-step diagnostics inspect the original programs. Separate readback determines the true first divergent stage from the trusted reference.
5. **Finding and lesson.** Step-by-step diagnosis locates 8/8 visibly faulty traces, versus 4/8 from final results. Both recognize 4/4 visible-clean traces. Two of those four still fail additional-input checks, which address a different correctness question.
6. **Limitation.** The checkpoints are predefined and the diagnostics are scripted. This measures information in maintained states, not LDB's model judgment or instrumentation of arbitrary generated programs.
7. **Runnable path or blocker.** The existing offline run and `python3 scripts/settlement_supplement.py --check` reproduce the diagnostic distinction. The completed binary-rule model comparison did not expose intermediate traces. The [proposed matched comparison](../proposals/matched-financial-repair.md) asks whether inspection resolves competing financial causes. General execution tracing additionally needs qualified isolation and a frozen instrumentation policy.
8. **Evidence.** [LDB audit](../workflow-lab/papers-workflows.md#ldb) · [Diagnostic breakdown](../../reports/workflow-lab-supplement-v1/README.md#diagnose-the-error-cases-separately) · [Cash-only trace](../../reports/workflow-lab-supplement-v1/public.json)

### CodeT

1. **Original idea.** Generate candidate programs and tests, then use their execution agreement to select a solution. The paper explores the value of generated tests for code selection. [Chen et al., 2022](https://arxiv.org/abs/2207.10397) · [Official implementation](https://github.com/microsoft/CodeT)
2. **Financial relevance.** Candidate agreement on a single transaction can hide a shared wrong fee or price convention. Additional tests must cover the contract and be scored against trusted financial references.
3. **Project adaptation.** Historical candidate-selection ideas are retained in the archive. The completed lab uses independently authored grading inputs and one final declaration per condition, with no generated-test consensus selector.
4. **Evaluation.** The scorer checks one visible and five additional inputs. Whole-task correctness exposes WF09 and WF10, whose visible traces are clean because their particular slippage or fee is zero.
5. **Finding and lesson.** Passing the worked example is weaker than passing varied accounting inputs. This evidence motivates checking candidate selection against independent grading; it supplies no measured CodeT selection gain.
6. **Limitation.** The five trusted inputs are maintained tests. They are not model-generated tests and cannot establish the reliability of generated consensus.
7. **Runnable path or blocker.** Replaying the settlement artifact exercises multi-input grading. A CodeT comparison requires frozen candidates, a bounded test-generation mechanism and an equal-budget selection baseline, with final grader data isolated from both.
8. **Evidence.** [CodeT audit](../workflow-lab/papers-workflows.md#codet) · [Independent grader](../../workflow_lab/grading.py) · [Visible-clean transfer failures](../../reports/workflow-lab-supplement-v1/README.md#diagnose-the-error-cases-separately)

## Context and experience

### Reflexion

1. **Original idea.** Convert feedback into verbal experience retained for later trials without updating model weights. The actor, evaluator and reflection stages define which experience is carried forward. [Shinn et al., 2023](https://arxiv.org/abs/2303.11366) · [Official implementation](https://github.com/noahshinn/reflexion)
2. **Financial relevance.** A verified lesson about units or fee timing might prevent the same mistake in a later task. An erroneous remembered lesson could spread the error.
3. **Project adaptation.** Quant Lab retains negative results and bounded repair records for human inspection. It has no evaluated reflective-memory controller that transfers experience between tasks.
4. **Evaluation.** Current archive lookup retrieves curated records. Existing financial and agent experiments measure their own declared mechanisms without a memory ablation.
5. **Finding and lesson.** Failure preservation supplies material for a future memory study. It does not establish that a model benefits from reading a reflection or that the reflection is itself financially valid.
6. **Limitation.** There is no controlled local result for reflection generation, retention or task-to-task transfer. Reusing held-out answers as experience would invalidate that evaluation.
7. **Runnable path or blocker.** `quant-lab archive papers reflexion --json` inspects the status. An executable adaptation needs a versioned memory format, independently verified development-only records, fresh task families and separately authorized model resources.
8. **Evidence.** [Audit and proposed comparison](../workflow-lab/papers-context-frequency.md#reflexion) · [Preserved negative results](../../docs/negative-results.md) · [Curated experiment registry](../../experiments/experiments.json)

### RepoCoder

1. **Original idea.** Alternate repository-level completion and retrieval, using an initial completion to improve the next context query. [Zhang et al., 2023](https://aclanthology.org/2023.emnlp-main.151/) · [Official implementation](https://github.com/microsoft/CodeT/tree/main/RepoCoder)
2. **Financial relevance.** Retrieving a repository's actual rate, date or fee helper could prevent an agent from silently inventing a conflicting API convention.
3. **Project adaptation.** Quant Lab provides a curated archive and a reuse map. It implements no completion-driven retrieval loop or embedding-based source index.
4. **Evaluation.** Archive lookup and deterministic research runs are executable. No local retrieval condition has been compared with an equal-budget no-retrieval baseline.
5. **Finding and lesson.** Evidence navigation makes relevant code discoverable. A measured retrieval benefit still needs a task that requires repository knowledge and a controlled observation budget.
6. **Limitation.** The upstream function-completion evaluation has a documented private-library dependency. RepoEval/RepoBench naming differs across the inspected official code and paper record; a reproduction must identify the exact dataset.
7. **Runnable path or blocker.** `quant-lab archive papers repocoder --json` inspects the mapping. A financial adaptation requires an allowlisted public source index, fresh multi-file tasks and independent grading in place of the upstream unavailable component.
8. **Evidence.** [Repository audit and reproduction blocker](../workflow-lab/papers-context-frequency.md#repocoder) · [Source reuse map](../../docs/reuse-map.md) · [Paper catalogue](../papers.json)

### RepoGraph

1. **Original idea.** Use repository definitions and references as a code graph that supports localization and repair. [Ouyang et al., first 2024 / revised 2025](https://arxiv.org/abs/2410.14684) · [Official implementation](https://github.com/ozyyshr/RepoGraph)
2. **Financial relevance.** A financial result can depend on several linked helpers. Structural context may expose a wrong conversion upstream of the visible answer.
3. **Project adaptation.** The architecture and paper notes identify this possibility. Quant Lab has no constructed repository graph or graph-assisted financial repair loop.
4. **Evaluation.** The current programs use explicit paths and financial state checkpoints. No graph-context ablation, graph search or measured graph benefit is recorded.
5. **Finding and lesson.** The small maintained task language supports direct navigation. Before introducing a graph, the task set must show a localization problem that structural context could resolve.
6. **Limitation.** Graph construction, retrieval and context serialization consume resources and can introduce irrelevant context. Downloaded upstream caches also require a trusted ingestion decision.
7. **Runnable path or blocker.** `quant-lab archive papers repograph --json` exposes the deferred status. Implementation needs a pinned graph builder, public code corpus, fixed neighborhood policy and token-matched text retrieval control.
8. **Evidence.** [RepoGraph audit and proposed test](../workflow-lab/papers-context-frequency.md#repograph) · [Current architecture](../../docs/architecture.md) · [Research programme](../workflow-lab/programme.md)

### Repoformer

1. **Original idea.** Learn when repository retrieval will help completion so the model can avoid unhelpful context and unnecessary retrieval. [Wu et al., ICML 2024](https://proceedings.mlr.press/v235/wu24a.html) · [Official implementation](https://github.com/amazon-science/Repoformer)
2. **Financial relevance.** Small tasks may need no repository context; API-dependent tasks may need a specific helper. A selective policy could save context and latency if its decisions preserve correctness.
3. **Project adaptation.** The optional Quant Lab skill recommends relevant references. That maintained guidance is distinct from a learned retrieval gate.
4. **Evaluation.** Current reports record the resources of their own calculations and scripted methods. They include no selection-policy accuracy, retrieval-cost or model-serving comparison.
5. **Finding and lesson.** Selective context is a testable efficiency question only when its overhead and avoided work are counted alongside whole-task correctness.
6. **Limitation.** The upstream training construction includes a documented target-aware query mode. Held-out financial evaluation must exclude target lines, grader details and expected repairs from retrieval inputs.
7. **Runnable path or blocker.** `quant-lab archive papers repoformer --json` retrieves the mapping. A first adaptation needs a frozen deterministic gate with always/never retrieval controls; training the paper's gate additionally needs licensed examples and authorized learning resources.
8. **Evidence.** [Official-code audit and leakage condition](../workflow-lab/papers-context-frequency.md#repoformer) · [Optional skill](../../skills/quant-research/SKILL.md) · [Proposed context comparisons](../workflow-lab/programme.md)

## Frequency-domain analysis

### FITS

1. **Original idea.** Normalize a time-series window, transform it to frequency space, learn complex-valued interpolation and reconstruct a forecast. [Xu, Zeng and Xu, first 2023 / ICLR 2024](https://arxiv.org/abs/2307.03756) · [Official implementation](https://github.com/VEWOXIC/FITS)
2. **Financial relevance.** Compact spectral models may provide forecasting features, but useful prediction and profitable decisions require different endpoints and chronological checks.
3. **Project adaptation.** Quant Lab computes a deterministic 64-return spectral profile. The BTC study admits positive momentum through a fixed spectral-entropy gate fitted in the initial training period. It trains no FITS model.
4. **Evaluation.** The frozen 2020–2024 study compares the gate with plain momentum and passive accounts under costs. The existing financial verifier checks the original portfolio books and outputs.
5. **Finding and lesson.** The gated rule earned +41.83% after base costs versus +294.14% for plain momentum and held less BTC on average. The observed gate underperformed. That result evaluates the declared filter, while learned frequency interpolation remains untested locally.
6. **Limitation.** The official FITS repository reports an evaluation bug and corrected runs. A faithful reproduction must bind the corrected code, split, scaler, horizon and training settings before interpreting comparisons.
7. **Runnable path or blocker.** `quant-lab btc-study --out runs/momentum` reproduces the implemented entropy-gate comparison. A learned FITS case needs a qualified chronological dataset, train-only preprocessing, fixed statistical baselines and a separately approved training scope.
8. **Evidence.** [FITS audit](../workflow-lab/papers-context-frequency.md#fits) · [Spectral implementation](../../src/agenthon_quant/spectral.py) · [Frozen negative financial result](../../reports/btc-financial-v1/README.md#costs-delay-and-the-negative-fft-result)

### FAN

1. **Original idea.** Frequency Adaptive Normalization removes instance-specific dominant frequency components, predicts their changes and combines them with forecasts of the normalized residual. This catalogue entry concerns that method. [Ye et al., NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/37c6d0bc4d2917dcbea693b18504bd87-Abstract-Conference.html) · [Official implementation](https://github.com/wwy155/FAN)
2. **Financial relevance.** Nonstationary price series can alter their spectral structure. A learned normalization could be investigated for prediction if its information and fitting windows are controlled.
3. **Project adaptation.** The paper is an audited research proposal. Quant Lab has no FAN normalizer, spectral-change network or learned residual predictor. Its descriptive FFT filter has a different mechanism.
4. **Evaluation.** No project experiment trains or evaluates FAN. The executed entropy-gate result remains available as a separate, fixed trading-rule observation.
5. **Finding and lesson.** Frequency terminology alone is insufficient to transfer a forecasting claim to this project. Every learned component and its split would need its own evidence.
6. **Limitation.** The official implementation discloses full-dataset scaling and provides a train-only option. Its split conventions also require reconciliation. Future work must freeze leakage-free scaling and guard labels across time boundaries.
7. **Runnable path or blocker.** `quant-lab archive papers fan --json` exposes its status. A controlled implementation needs a fixed backbone, train-only preprocessing, common horizon and stopping budget, followed first by prediction-error comparison. No such training is authorized in this milestone.
8. **Evidence.** [FAN audit and official disclosures](../workflow-lab/papers-context-frequency.md#fan) · [Existing frequency adaptation](../../reports/btc-financial-v1/README.md) · [Chronological methodology](../../docs/methodology.md)

## Additional reading and the next proposed comparison

The original Agenthon notes additionally name SpecPath, LATS, SWE-agent, RepairAgent, CodeMonkeys, Self-Debugging, R2E-Gym, S*, CodePRM, structured frequency evidence, FreqCycle and FreDN. Their primary records, proposed roles and concrete access or implementation limits are reconciled in the [additional literature inventory](../workflow-lab/papers-context-frequency.md#reconciliation-of-the-additional-original-literature). PatchTST, FEDformer and TimesNet occur as forecasting comparator names in those notes. They retain that background status until their own paper and implementation audit is performed.

The completed binary-rule feedback comparison is evidence about verdict-assisted rule selection. It is not a model test of intermediate-state diagnosis. The next single proposed comparison follows that distinction: [matched financial repair](../proposals/matched-financial-repair.md) compares one-shot repair, bounded inspection and verifier-guided repair with matched repair rights and budgets on fresh, independently checked cases that admit competing causes. No new outcomes are claimed. The superseded single-model pilot remains historical preparation; the unrelated 72-case human-adjudicated study retains its own review gate. [Historical and current comparisons](agenthon-comparisons.md) · [Working manuscript](manuscript.md)
