# What Team 166 actually compared

**Which agent workflows help produce financially correct software under a limited budget?** Team 166 built a solver that could generate a program, execute it, inspect participant-visible inputs and repair a failure. Those capabilities appeared in different candidates. A change in candidate score cannot identify which capability caused it. The comparisons below distinguish a whole task from a check, a real model response from a replay, and a checkpoint diagnosis from a correct repair. [Team attribution](../../docs/attribution.md) · [Architecture](../../docs/agenthon-architecture.md)

## Direct generation and repair

The direct controller generated a complete program from the task and available context. After a failed attempt it could request a replacement using the failure information. In the second TypeError trial the replacement produced five required files and passed 22 of 35 checks. The other 13 checks failed on trade accounting. In the first trial the repair request received HTTP 503 and the numerical checks never ran. These are two individual trials. There is no paired no-repair score for the second program. [Original outcomes and source identities](../../experiments/experiments.json)

A separate comparison ran this older controller on two public tasks per model. NVIDIA Nemotron Super and Ultra each passed one of two tasks. Lightning passed neither. One Super execution was reused. This comparison varied the model, kept failures in the denominator and recorded no dollar cost. A later candidate, R29, passed 1,066 of 1,167 individual checks on the full public roster, but only 22 of 86 tasks passed every required check. [R29 record](../../experiments/experiments.json) · [Source identities below](#historical-source-identities)

## Bounded inspection and optional self-debugging

The ReAct adaptation let the model choose a permitted input to inspect or submit a program to execute. The dispatcher returned a bounded observation, and each model turn spent part of the same call allowance. In two successive credit-task trials on 5 October, each candidate used all four calls and neither executed a generated program. The first lost turns to action formatting. The second accepted the inspection requests, but the input aliases did not resolve and its execute actions contained no program. These runs exposed integration problems; they did not establish whether inspection improved financial correctness. Neither trial paired the candidate with direct generation. [ReAct method](https://react-lm.github.io/) · [Historical source identities](#historical-source-identities)

**Did a separate diagnosis before repair help?** On 6 October, a real on/off pilot used the same image, model and four previously exposed public tasks. Both arms could inspect inputs and directly revise failed code. With self-debugging on, one of the four calls could request a diagnosis using the failed program and bounded execution or validation facts, provided a final repair still fit the budget. With it off, the ordinary repair remained available.

| Per arm, four assigned tasks | Diagnosis off | Diagnosis on |
|---|---:|---:|
| Whole tasks passed | 2/4 | 2/4 |
| Model calls used | 14 | 14 |
| Diagnostic calls actually made | 0 | 0 |
| Input / output tokens | 63,973 / 21,120 | 63,794 / 21,392 |

Both arms passed the same two tasks. An observer error affected all eight solves and the driver continued past its declared stopping rule. Starting generations were separate draws. **The diagnostic never activated**, so this run cannot estimate the benefit or cost of giving a model diagnostic advice. The later replay used zero new model calls. The official direct-repair and ReAct submissions also have archived scores (0.1512 and 0.0698), with incomplete deployment and per-task identities. Those scores describe different submissions. [Submission records](../../experiments/experiments.json)

**What did “SWE” mean?** SWE-agent is a system for using tools to resolve issues in a software repository. SWE-bench is a benchmark of real repository issues. Team 166 implemented its own bounded inspection and execution interface. We found no local evaluation of SWE-agent or a run on SWE-bench in the inspected evidence. The staged solver and its execution-guided repairs have local evidence. The competition archive has no comparison with upstream SWE-agent or Agentless. Quant Lab subsequently ran [constrained official SWE-agent on financial Python projects](../../reports/financial-source-workflows-v3/README.md). [SWE-agent paper](https://arxiv.org/abs/2405.15793) · [SWE-bench benchmark](https://www.swebench.com/) · [Paper inventory](../README.md)

## Later financial debugging comparisons

| Data and actual comparison | Observed result | What can be concluded |
|---|---|---|
| Eight-case offline controller. A checks invariants, B adds a fixed inspection, C adds one typed patch and validation. | Correct diagnoses on six defects were 4, 5 and 5. C repaired 5/6 and preserved both clean controls. | A scripted procedure exercised the tools. Only C could edit. |
| Eight-case live Luna evaluation. A is deterministic; B and C choose a trace and diagnose; only C can repair. | All three classified 8/8. Correct diagnoses on the six defects were 4, 3 and 4. C repaired 3/6. | Repair opportunity, trace choices and model draws differed. C's one diagnostic gain over B occurred before repair. |
| One public development case with a shared provisional result of −1 lot and one matched revision. | Direct and masked revision gave 10 lots (correct). Revision with the failed residual/reconstruction checks gave 11 (incorrect). | The feedback was arithmetically correct, but combined more than one check. One case does not distinguish interpretation of the feedback from variation in generation. |
| Twelve scripted settlement programs, reused for completion, repair and diagnosis. | All finished; 2/12 passed all checks initially, 5/12 after the masked rule, 7/12 after the feedback rule. On eight visibly faulty traces, the first incorrect stage was located in 4/8 from final balances and 8/8 using intermediate states. | The two repair policies also differed. Step-by-step diagnosis helped locate a discrepancy; additional inputs still exposed faults in two apparently clean traces. |
| Twenty binary-rule programs. Within each model, a numerical verdict was shown or masked before one final revision. | Luna repaired 28/30 versus 30/30 defective assignments. Both extra repairs were on one underlying problem. Sol repaired 30/30 both ways. Each arm preserved 30/30 correct assignments. | There were ten defects and ten valid programs, each repeated three times per condition. A deterministic rule repaired 10/10 and preserved 10/10 in one pass. The feedback resolved the binary choice. |

The eight-case and one-case source records are owner-held. The [public provenance summary](../workflow-lab/papers-workflows.md#historical-model-evidence-that-can-be-reused) identifies the Luna audits. The scripted eight-case source is retained at `0a4a7e6052d9a270af54d73e408810c7ac758f2d`. The separate 72-case study reached mock qualification and still awaits independent human adjudication. It has no full live result.

The [twelve-program report](../../reports/workflow-lab-v1/README.md), [diagnosis on the same traces](../../reports/workflow-lab-supplement-v1/README.md), [deterministic reference](../../reports/feedback-deterministic-reference-v1/README.md) and [live binary-rule report](../../reports/feedback-comparison-v2/README.md) have separate reproduction instructions. The final report's public checker recomputes aggregates from released records. Individual response regrading requires the private cases.

## Historical source identities

The table identifies original participant-held records by path and SHA-256. The checked public account above contains aggregate observations. Raw model responses, competition inputs and grading materials stay in the original archive.

| Original participant record | SHA-256 |
|---|---|
| `eval/results/20261004T060813Z-nvidia-model-comparison-baseline-1a71af1f/20261004T061332Z-comparison-run-ba0fa248/report.json` | `83e0e4fd8d6a5b807d6a9f901216dd83cc406751877b8002e1c0b096e161458f` |
| `docs/REACT_LIVE_CREDIT_EVALUATION_20261005.md` | `65d60362152c89b88fd1c96ccabb680b091895147e706de94438e4cfc1fc5249` |
| `docs/REACT_ENVELOPE_LIVE_CREDIT_EVALUATION_20261005.md` | `2b3f5629450bfea4944f3217197ad41278dcf7355308a489af64f3439bdb2a85` |
| `eval/results/20261006T064014Z-nvidia-self-debug-pilot-amended-5f53b321/paired-report.json` | `a0e470fa3c5e3666a1530cf085dbecf6bcd9cfbc2b7a27a5a66c7d634278ec3c` |

The 5 October documents and the 4 October model-comparison summary are tracked at participant commit `f375076b9eae6822719b48b6b1fcf35056bcf628`. The 6 October report is a retained local file. It records image `sha256:5fad864aea95d8f39b6c47fb2cbbcb653eaff50b9bc53a898a4050207560e003`, one solve per task and setting, NVIDIA Nemotron-3-Super, 450 seconds and four calls per solve, 4,000 output tokens per generation and 800 per optional diagnosis. Dollar charges are unknown.

## Subsequent evidence

The [registered matched comparison](../../experiments/matched-financial-repair-v1/README.md) stopped during the first direct-repair turn when its settlement validator rejected nonzero cache-write usage. There were zero final answers across the four methods. The [saved-record audit](../../reports/matched-financial-repair-v1/README.md) establishes the operational outcome and cost exposure. The [successor on supplied edits](../../reports/matched-financial-repair-v2/README.md) completed its evaluation. The [source-repair study](../../reports/financial-source-workflows-v3/README.md) then let the models write Python, measuring repair and preservation on the same starts.
