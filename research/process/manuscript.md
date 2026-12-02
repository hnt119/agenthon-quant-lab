# Reproducible Evaluation of Verification-Guided Agent Workflows for Financial Computation

This working manuscript develops the executed offline evidence and a proposed controlled model study. The original Agent Workflow Lab 1.0.0 artifact retains its frozen protocol and results. The separately specified diagnostic and correction-limit analysis is reported as a supplement. Empirical assertions below cite the corresponding records. The draft has not undergone peer review or manuscript submission.

## Abstract and contributions

Generated financial programs can terminate normally while violating a cash-flow contract or failing when fees and execution assumptions change. We develop a reproducible framework for examining these failures using twelve independently authored spot-settlement cases. Each program is a two-field declaration specifying execution-price treatment and fee application. A maintained interpreter executes the declaration, bounded rules attempt one correction, and a separate grader checks the visible transaction and five additional inputs. All twelve initial programs execute. Five return the correct visible final balances, while two satisfy every financial and additional-input check. Repair without informative feedback finishes with five whole tasks correct; repair informed by a numerical conservation check finishes with seven. The paired results include three successes unique to informative feedback and one unique to the masked rule. These are outcomes of two authored policies on fixed synthetic cases. [Original report and correctness matrix](../../reports/workflow-lab-v1/README.md) · [Saved scores](../../reports/workflow-lab-v1/scores.json)

Step-by-step checks identify the first erroneous stage on all eight visibly faulty traces, compared with four for the final-output diagnostic. Both recognize four visible-clean traces, two of which still fail checks on additional inputs. An analytical supplement shows that the permitted single-field change can make at most ten of twelve declarations fully correct. These findings motivate explicit separation of successful execution, visible correctness, broader task correctness, error localization and successful repair. The contributions are the executable cases and trust boundaries, independent arithmetic replay, complete failure records, reproducible figures and the bounded statement of what this experiment establishes. Model effectiveness remains a question for a separately frozen and authorized evaluation. [Supplement and proof](../../reports/workflow-lab-supplement-v1/README.md)

## Related work

ReAct organizes reasoning and environmental actions, Agentless makes localization and validation explicit, and AlphaCodium structures code and test refinement as a workflow. These methods motivate the sequencing of financial inspection and repair. The current experiment uses a fixed data interpreter and authored policies, so it evaluates narrower execution and feedback mechanisms. Historical competition observations provide engineering context with their original models, deployments and task coverage. [ReAct](https://arxiv.org/abs/2210.03629) · [Agentless](https://arxiv.org/abs/2407.01489) · [AlphaCodium](https://arxiv.org/abs/2401.08500) · [Practical cases](paper-cases.md#workflow-architecture)

CRITIC motivates criticism informed by external tools, LDB motivates inspection of intermediate execution state, and CodeT motivates evaluating candidates using additional tests. Our public financial invariant and five maintained checkpoints adapt these ideas to an exactly specified settlement contract. We implement neither the complete CRITIC tool architecture, LDB's dynamic instrumentation of general generated code, nor CodeT's generated-test consensus selection. Reflexion and repository-context methods motivate subsequent tests of memory and retrieval, for which no effect is measured here. [CRITIC](https://arxiv.org/abs/2305.11738) · [LDB](https://aclanthology.org/2024.findings-acl.49/) · [CodeT](https://arxiv.org/abs/2207.10397) · [Implementation audit](../workflow-lab/paper-audit.md)

The financial track also examined a deterministic FFT entropy gate. That trading filter supplies no reproduction of learned FITS interpolation or FAN frequency normalization. Their forecasting mechanisms require a separate chronological learning experiment and prediction baseline. [Frequency-domain cases](paper-cases.md#frequency-domain-analysis) · [Frozen BTC finding](../../reports/btc-financial-v1/README.md#costs-delay-and-the-negative-fft-result)

## Research questions

1. What does a financial check reveal when a supported program executes and produces an output?
2. How do two declared one-correction rules behave when they start from the same program and one receives a valid numerical diagnostic?
3. Which visible errors can final-output and step-by-step diagnostics locate, and which correctness failures require additional inputs?
4. What maximum result can the declared correction space reach, independently of a repair policy?

The first three questions are addressed by the original deterministic experiment. The fourth is addressed by post-hoc analytical readback. Whether a language model uses the same valid feedback effectively is a subsequent question. The proposed twenty-task, three-repetition pilot makes no empirical contribution to the results reported here. [Original protocol](../../experiments/workflow-lab-v1/protocol.json) · [Supplement specification](../../reports/workflow-lab-supplement-v1/spec.json) · [Proposed pilot](../../experiments/feedback-pilot-v1/README.md)

## System architecture

The financial contract, public inputs and provisional declaration enter the capture phase. Original-program, masked-repair and numerical-feedback conditions receive the same initial artifact. Revision may change at most one of two enumerated fields. Final-output diagnosis receives only the final balances; step-by-step diagnosis additionally receives five maintained checkpoints. Capture writes the observations and local timing before trusted scoring is imported. The scorer then calculates a separate mathematical reference and evaluates the program on five additional inputs. An independent readback reconstructs the transactions and checks action precedence, grades, exports and source identities. [Controller](../../workflow_lab/controller.py) · [Capture boundary](../../workflow_lab/capture.py) · [Grader](../../workflow_lab/grading.py) · [Readback](../../workflow_lab/check.py)

```mermaid
flowchart LR
    P[Public contract and original program] --> C[Execute and attempt one correction]
    C --> O[Seal observations and local timing]
    O --> G[Independent financial reference and additional inputs]
    G --> S[Scores and public figures]
    O --> V[Independent arithmetic readback]
    S --> V
```

This diagram describes implemented information flow. The interpreter executes data-only declarations within a closed set of operations. General generated Python or shell execution would require a separately qualified restricted environment. The ordinary Quant Lab package continues to provide the existing offline financial studies. [Architecture and artifact boundaries](../workflow-lab/README.md#from-controller-to-evidence)

## Benchmark design

The roster contains six purchases and six sales. Each case specifies starting cash, holdings, signed quantity, quote, adverse slippage in USD per unit, a flat USD fee and a later valuation mark. Decimal arithmetic allows fractional units. Correct settlement uses the adverse fill, subtracts the fee exactly once, updates holdings and marks total wealth. There is no borrowing, shorting, interest, rounding or further fill. A whole task requires twelve trace, final-output and conservation checks on each of six inputs, giving 72 checks per task. The five additional inputs are withheld from the maintained repair functions. [Authored cases](../../experiments/workflow-lab-v1/cases.json) · [Scoring contract](../../workflow_lab/grading.py)

Two declarations are whole-task correct at the start. Two further cases have clean visible traces because their visible slippage or fee is zero, but fail on additional inputs. One case has cancelling errors in its final wealth while its fill trace is wrong. These distinctions are deliberate features of the supported financial contract. They explain why a check on a single final balance cannot serve as a universal correctness criterion. [Per-case evidence](../../reports/workflow-lab-v1/public.json) · [Diagnostic subsets](../../reports/workflow-lab-supplement-v1/public.json)

The cases are a designed public demonstration. They are neither a random sample of financial programs nor an untouched benchmark for future prompt selection. The separate 72-case human-adjudicated study retains its existing review gate. The proposed new pilot must use its separately authored and independently verified starting programs with explicit defect and clean-control denominators. [Future experiment requirements](../../experiments/feedback-pilot-v1/README.md)

## Experimental methodology

The frozen protocol declares the roster, typed operations, correction opportunity, diagnostic inputs, scoring and resource scope before capture. Original-program evaluation preserves the provisional declaration. Repair without feedback always attempts to set execution to adverse. Repair with numerical feedback compares the visible wealth residual first with omitted adverse-price drag, then with positive or negative fee error. A match to the price-drag predicate takes precedence. Equal residuals can therefore produce an unhelpful no-op. Every final answer, failed repair and no-op remains recorded. [Frozen rules](../../experiments/workflow-lab-v1/protocol.json) · [Captured decisions](../../reports/workflow-lab-v1/observations.json)

Primary outcome reporting keeps assigned whole-task correctness separate from passing individual checks, successful repair on initial defects, damage to the two whole-task correct controls and visible-output correctness. Paired counts preserve cases favoring either method. The two authored financial families and exhaustive case construction do not justify a population confidence interval. Local nanoseconds time function execution once per case and method. Model calls, model tokens and paid inference spend are zero; provider latency, invoice and outcomes per provider dollar are unavailable or undefined. [Summary and denominators](../../reports/workflow-lab-v1/summary.json) · [Local timing scope](../../reports/workflow-lab-v1/timing-public.json)

## Results and ablations

| Condition | Executed | Correct visible final output | Whole tasks correct | Exact repairs / initial defects | Damage / correct controls |
|---|---:|---:|---:|---:|---:|
| Original program | 12/12 | 5/12 | 2/12 | 0/10 | 0/2 |
| Repair without feedback | 12/12 | 6/12 | 5/12 | 3/10 | 0/2 |
| Repair with numerical feedback | 12/12 | 10/12 | 7/12 | 5/10 | 0/2 |

These cells come from the executed records and independent scores. Individual checks passed were 631/864, 729/864 and 747/864, respectively. Across all conditions the checker reconciled 36 final task–method outcomes and 2,592 check outcomes. The [task-by-method figure](../../reports/workflow-lab-v1/matrix.svg) exposes every case. Three pairs succeed only with numerical feedback, one only without it, four under both rules and four under neither. The difference is +16.67 percentage points over the twelve assigned pairs. Purchase-family whole-task results are 3/6 for each repair rule; the sale-family results are 2/6 and 4/6. [Checked aggregate and family records](../../reports/workflow-lab-v1/summary.json)

The two conditions use different authored response rules. Their equal edit opportunity and common starting programs allow a transparent behavioral comparison. They do not identify a causal effect of providing feedback to an AI model. The single opposite-direction outcome also matters when explaining the aggregate advantage. The report contains no tuned replacement rule or newly selected method. [Original interpretation](../../reports/workflow-lab-v1/README.md#b--one-bounded-revision-and-the-feedback-treatment)

| Diagnostic condition | Faulty traces localized | Visible-clean traces recognized | Overall exact visible diagnosis |
|---|---:|---:|---:|
| Final results only | 4/8 | 4/4 | 8/12 |
| Step-by-step checks | 8/8 | 4/4 | 12/12 |

The supplement separates recognition of a clean trace from localization of an actual error. WF09 and WF10 sit in the four visible-clean cases and still fail additional-input checks. This table therefore supports an information-value result within the maintained stages and authored diagnostics. It provides no estimate of general debugger or language-model accuracy. [Independent supplementary analysis](../../reports/workflow-lab-supplement-v1/README.md)

## Failure analysis

WF05 starts with $1,000 and eight units, purchases four units at an adverse $100.50 each, and owes a $2 flat fee. Correct cash moves from $1,000 to $598 before the fee and $596 after it. The provisional declaration omits the fee and returns $598. Its twelve units marked at $101 make total wealth $1,810 instead of $1,808. The valid $2 residual matches both the fee and the price-drag predicate. The frozen repair rule gives price matching precedence and sets an execution field that is already adverse. All three conditions finish with $598 cash. Step-by-step diagnosis finds the first discrepancy at fee-adjusted cash. Correct feedback detected an inconsistency without uniquely resolving its cause. [Recorded trajectory](../../reports/workflow-lab-v1/public.json) · [Cash-only exhibit and units](../../reports/workflow-lab-supplement-v1/public.json)

WF11 and WF12 have both fields wrong. Trusted positive-cost inputs make adverse/once the unique declaration that satisfies all trace and final checks. Two fields cannot be corrected by a single-field change. The roster contains two already correct declarations, eight one change away and two two changes away, so **10/12 is the maximum result with one correction** under this contract. This analytical result assumes perfect knowledge of the needed field. It does not add an executed method to the comparison. [Reachability argument and per-case distances](../../reports/workflow-lab-supplement-v1/README.md#a-limit-imposed-by-one-changed-field)

## Practical engineering lessons

The Team 166 Agenthon agent generated financial programs, executed them in an externally restricted environment and could use bounded feedback for repair. The historical second TypeError trial produced all five required files but passed 22/35 checks. The full-roster R29 NVIDIA record passed 1,066/1,167 checks and 22/86 whole tasks. R84 passed ten selected tasks on another deployment, leaving the rest outside its measured coverage. These records motivated explicit accounting checks and preservation of task denominators. They do not form a controlled ranking across agent methods. Team attribution is retained in the participant-derived material and license. [Team and material attribution](../../docs/attribution.md) · [Historical engineering examples](../../docs/agenthon-architecture.md)

The current workflow carries those lessons into small verifiable units. It makes the supported financial contract explicit, records what feedback was available, preserves unsuccessful revisions and checks final artifacts on more than the worked example. Intermediate state and additional-input testing address different failure modes. A correction budget can itself limit attainable correctness. These are practical constraints to establish before spending inference resources on a broader agent comparison. [Paper-to-practice guide](paper-cases.md)

## Limitations

The typed language has two fields and a single settlement. Its five checkpoints are known in advance. General option valuation, multi-period portfolios, API behavior and generated code present additional correctness and containment questions. Public synthetic cases and known scripts support exhaustive replay but provide limited external validity. The frozen controls are few, and zero observed control damage does not establish a low regression rate in a broader population. [Task and scoring scope](../../experiments/workflow-lab-v1/protocol.json)

The public financial invariant is deliberately incomplete: errors can share or cancel a final residual. The additional inputs improve coverage within this declaration family without proving correctness for unrestricted programs. Public availability of the artifact also means these inputs cannot become hidden tests for an external agent with repository access. A future model gateway needs separately qualified tasks and an enforceable information boundary. The planned twenty-task, three-repetition study is an exploratory pilot, with 120 matched revision requests under the authored-provisional design. In a separate deterministic reference on the twenty private starting programs, switching on a failed numerical check repaired 10/10 defects and preserving a passing rule retained 10/10 correct originals. The model pilot therefore measures use of a decisive cue within a binary choice. Live model observations remain zero. Its proposed $0.33072 allocation requires separate approval. [Deterministic reference](../../reports/feedback-deterministic-reference-v1/README.md) [Pilot readiness](../../experiments/feedback-pilot-v1/README.md)

## Reproducibility and artifact availability

Python 3.12 or later can rerun the original deterministic experiment, rebuild its reports and independently verify the results. A replay instead retains the recorded observations and timing and regenerates downstream scoring and presentation. Neither operation is an independent replication by another investigator. A future model rerun can produce different responses even under a fixed request configuration. [Clean Git and archive instructions](../../docs/research-artifacts/workflow-lab-1.0.0.md) · [Terminology and artifact scope](../workflow-lab/artifact.md)

```sh
python3 -m workflow_lab run --out runs/workflow-fresh
python3 -m workflow_lab.check runs/workflow-fresh
python3 -m workflow_lab replay --from reports/workflow-lab-v1 --out runs/workflow-replay
python3 scripts/settlement_supplement.py --check
```

The qualified original archive binds protocol, implementation, saved results and environment identities. Its receipt records clean extraction outside Git, execution and replay, member hashes and deterministic output comparison. Fresh execution keeps its new local timing separate from the saved timing. Hosted qualification and any subsequent supplementary material retain their own receipts. The ordinary published package stays at v0.5.0 for its four completed financial studies. The [standalone research archive](https://github.com/hnt119/agenthon-quant-lab/releases/tag/workflow-lab-v1.0.0) is public. Its [download verification](../../docs/research-artifacts/workflow-lab-1.0.0-public.json) records fresh-run and replay hashes. [Artifact qualification](../../docs/research-artifacts/workflow-lab-1.0.0.md) · [Supplement verification](../../reports/workflow-lab-supplement-v1/verification.json)
