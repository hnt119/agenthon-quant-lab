# When a financial program runs, what has it proved?

The initial declarations completed in 12/12 authored financial cases. Independent grading accepted 2/12 whole initial programs. This demonstrates why successful execution alone leaves the financial answer unresolved.

A fixed scripted revision restored 5/10 initially defective programs when given the public wealth check. Masked revision restored 3/10. These are outcomes of declared deterministic rules on the same provisional programs. They qualify the repair and scoring pipeline. Model effectiveness remains unmeasured.

The typed program performs one spot purchase or sale. It chooses adverse or midpoint execution and charges the stated flat USD fee once, zero times or twice. Inputs are decimal strings, quantities are fractional, slippage is an absolute adverse USD amount per unit, and all traces have five ordered stages. There is no borrowing, shorting, interest, rounding or second trade.

[Frozen protocol](../../experiments/workflow-lab-v1/protocol.json) · [Research programme](../../research/workflow-lab/README.md) · [Machine-readable summary](summary.json) · [Task records and trajectory](public.json)

## A · Execution and independent financial correctness

The trusted scorer derives the adverse fill, cash flow, fee, quantity and closing wealth using a separate Decimal calculation. It also evaluates each final declaration on five evaluator-only transfer fixtures. Those probes never enter the controller's feedback. A whole task requires all 72 checks across the visible input and transfers. An exact final result on the visible input has a separate count.

| Method | Completed / assigned | Visible output correct | Whole tasks | Checks passed / total | Exact repairs / initial defects | Damaged / initial controls | Changed but still wrong |
|---|---:|---:|---:|---:|---:|---:|---:|
| Direct scripted emission | 12/12 | 5/12 | 2/12 | 631/864 | 0/10 | 0/2 | 0 |
| Masked revision | 12/12 | 6/12 | 5/12 | 729/864 | 3/10 | 0/2 | 2 |
| Verifier-guided revision | 12/12 | 10/12 | 7/12 | 747/864 | 5/10 | 0/2 | 0 |

| Method | Changed fields | Completed no-ops | Abstentions | Unnecessary changes to initial controls |
|---|---:|---:|---:|---:|
| Direct scripted emission | 0 | 12 | 0 | 0 |
| Masked revision | 5 | 7 | 0 | 0 |
| Verifier-guided revision | 5 | 7 | 0 | 0 |

Initial first-divergence categories across the visible trace and independent transfers are retained below.

| Initial category | Cases |
|---|---:|
| cash | 4 |
| clean | 2 |
| fill | 4 |
| visible_clean_transfer_failure | 2 |

![Whole-task pass/fail for each financial case and scripted method.](matrix.svg)

Component checks and whole tasks answer different questions. Several correct fields do not rescue a program that violates another financial relation or fails a transfer case. Missing, failed or unrun slots remain in assigned denominators. A declared no-op is a completed decision.

## B · One bounded revision and the feedback treatment

Direct emission preserves the supplied provisional declaration. Masked revision has one fixed edit opportunity to set execution to adverse. Verifier revision sees only the public total-wealth conservation check on the original declaration and applies one declared edit rule. Both revision branches start from identical inputs and program and may change at most one field. The verifier policy gives adverse-price residual matching precedence over fee matching. A matching residual can be ambiguous, and two errors can cancel in final wealth.

The paired whole-task table has 3 verifier-only successes, 1 masked-only successes, 4 pairs where both pass and 4 where both fail. Verifier minus masked correctness is +16.67 percentage points across 12 assigned cases. This is an exhaustive descriptive contrast on the fixed roster. The constructed cases support no population confidence interval.

| Family | Cases | Direct whole | Masked whole | Verifier whole | Verifier-only / masked-only pairs |
|---|---:|---:|---:|---:|---:|
| purchase | 6 | 1 | 3 | 3 | 1 / 1 |
| sale | 6 | 1 | 2 | 4 | 2 / 0 |

## Inspect the predeclared WF05 trajectory

The following values are the actual saved execution and the independent post-run reference for WF05. The reference is a reporting and scoring output. It was unavailable to the controller during revision.

| Input | Value |
|---|---:|
| cash | 1000 |
| fee | 2 |
| holdings | 8 |
| mark | 101 |
| qty | 4 |
| quote | 100 |
| slip | 0.5 |

| Stage | Initial program | Independently expected |
|---|---:|---:|
| fill | 100.5 | 100.5 |
| gross_cash | 598 | 598 |
| cash | 598 | 596 |
| holdings | 12 | 12 |
| equity | 1810 | 1808 |

The public post-trade total-wealth conservation verdict was **failed**, with a residual of **2 USD**. This predicate judges final wealth under the visible financial contract. Intermediate states and transfer fixtures can reveal defects that it leaves unresolved.

## C · Where did the calculation first diverge?

Final-only diagnosis sees the terminal wealth residual and applies its declared residual rules. Intermediate diagnosis compares five ordered maintained-program checkpoints with the public financial contract. Both diagnose the original program without seeing its operation declaration or the trusted scoring result. The reporting layer independently establishes the first material divergence from the trusted reference trace.

| Diagnostics | Exact first stage / assigned | Ambiguous | Incorrect | Missing |
|---|---:|---:|---:|---:|
| final | 8/12 | 3 | 1 | 0 |
| intermediate | 12/12 | 0 | 0 | 0 |

Intermediate state supplies more financial information. This comparison demonstrates which seeded discrepancies the two authored policies distinguish. It does not measure an LLM debugger. The first-divergence verdict is bounded to the five stages and tested path. A clean visible trace can still describe a declaration that fails the independent transfer probes.

## Resources, timing and reproducibility

The run makes zero model calls, consumes zero model tokens and incurs zero provider charges. There is no provider invoice or dollar-efficiency ratio. Local elapsed nanoseconds are saved separately in [timing-public.json](timing-public.json), with per-case and total method measurements. They time deterministic function execution and local validation. They establish neither a provider latency comparison nor a model speed advantage.

From a clean checkout of the reviewed research commit with Python 3.12 or later, run:

```sh
python3 -m workflow_lab run --out runs/workflow-lab
```

Choose a new output directory. The run writes observations before trusted scoring and saves its protocol, source and roster hashes. Compare the deterministic records separately from the new runtime and timing receipt. The source digest identifies the financial implementation used by these artifacts. Detailed qualification and the exact reviewed Git revision are recorded by the release lead.

## Limits and next controlled question

- Twelve designed public cases in two financial families form an exhaustive demonstration, with no random task sampling.
- Scripted controllers execute declared rules. Their scores measure this implementation and these cases, with no estimate of model effectiveness.
- A whole task requires all visible and independent transfer checks. Visible final-output correctness is a separate measure.
- The typed interpreter supports two fixed operations on a single feasible spot trade. It executes no generated Python or shell program.
- A public wealth invariant can miss cancelling financial defects. Independent transfer inputs and intermediate states test that limitation.
- Local elapsed times describe deterministic function execution on one machine. Provider latency and billed costs are unavailable because no provider was invoked.
- The original 72-case model study remains paused pending its human-adjudication gate. This demonstration uses its own authored scope.

A subsequent live comparison could ask whether valid informative feedback improves exact financial repair over masked feedback on a common provisional draft with equal remaining budgets. It requires independently justified tasks, clean controls, family-aware paired analysis, a frozen model/tool/prompt configuration and separate resource authorization. The original human-reviewed study retains its existing eligibility requirements.
