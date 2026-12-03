# Can agent workflows repair financial Python programs?

**Applying the written final rule gives Luna direct repair 12/12 accepted programs and constrained official SWE-agent 11/12, with one final still absent.** Across both models the corrected analysis has 95 eligible finals: 91 accepted under the original source interface and four interface rejections. A separate numerical diagnostic admitted the four unchanged rejected programs under minimal, exact-source standard-library allowances; all passed the same public checks and 33/33 additional probes. Those diagnostic passes do not rewrite the registered acceptance scores. For Sol, direct repair delivered eleven accepted programs and each iterative method delivered twelve. These are results on six authored financial families, with one run per model, method and starting project.

This study grew out of Team 166’s Agenthon experience: a program could run and produce every file while computing the wrong cash or holdings. The earlier matched experiment offered a choice of edits. Here the models had to read a financial contract and author Python. The four workflows received the same twelve starts, six correct and six defective, in separate sessions. Each final had to pass the public checks and independent numerical checks on additional inputs. [Original Agenthon evidence](../../docs/agenthon-architecture.md) · [Earlier matched experiment](../matched-financial-repair-v2/README.md) · [Frozen design](../../studies/financial_source_workflows/protocol.json) · [Final registration](../../studies/financial_source_workflows/final_wire/registration.json)

## Repair and preservation

| Model | Workflow | Eligible finals /12 | Verified correct /12 | Defects repaired /6 | Correct starts preserved /6 | Correct starts not accepted | No eligible final |
|---|---|---:|---:|---:|---:|---:|---:|
| Luna | Direct | 12 | 12 | 6 | 6 | 0 | 0 |
| Luna | ReAct adaptation | 12 | 9 | 5 | 4 | 2 | 0 |
| Luna | Self-Debugging adaptation | 12 | 12 | 6 | 6 | 0 | 0 |
| Luna | Constrained official SWE-agent | 11 | 11 | 6 | 5 | 0 | 1 |
| Sol | Direct | 12 | 11 | 5 | 6 | 0 | 0 |
| Sol | ReAct adaptation | 12 | 12 | 6 | 6 | 0 | 0 |
| Sol | Self-Debugging adaptation | 12 | 12 | 6 | 6 | 0 | 0 |
| Sol | Constrained official SWE-agent | 12 | 12 | 6 | 6 | 0 | 0 |

**Corrected registered primary comparison.** On the eleven matched Luna cases with eligible finals in both methods, both programs passed every time. Direct also passed the remaining start. Allowing either possible economic outcome for the absent native final gives a sharp fixed-corpus difference of **−1 to 0 programs out of 12 (−8.3 to 0 percentage points)** for official SWE-agent minus direct. No point estimate, confidence interval or family-level reference is computed while that final is missing. These are missing-outcome bounds on the authored cases, not uncertainty estimates for new projects. [Versioned corrected result and schema](corrected-v1/README.md) · [Compact eight-row exhibit](corrected-v1/public.json)

**Why one eligibility flag changed.** The upstream agent reported `submitted (exit_cost)` on a correct expected-shortfall project after six answered and settled calls and a retained edit. The frozen runner recognized only the exact string `exit_cost`. A callable checker now applies the written final rule to all 96 assignments without using correctness to decide eligibility. It changes exactly that one flag. A fresh pinned-Docker regrade matches the prior independent review: 9/9 hidden probes and the public suite pass. The other absent native final stopped on malformed arguments before a valid edit or submission and remains absent. No source, model response, usage, cost or original receipt changed. [All-96 rule facts](corrected-v1/final-rule-evidence.json) · [Retained-program regrade](corrected-v1/retained-docker-regrade.json)

The **original recorded analysis remains accessible**: 94 eligible, 90 accepted, four interface rejections and two absent finals; Luna native 10/12 with bounds −2 to 0 cases (−16.7 to 0 points). Its capture, replay and article projection are preserved byte-for-byte. [Recorded report](recorded-analysis-v1.md) · [Original replay](replay.json) · [Original article data](public.json)

## What the tools actually contributed

Direct repair could keep the source or return one authored patch or replacement. The ReAct adaptation could inspect a named file, edit, or run the public checks. The Self-Debugging adaptation automatically ran those checks after a proposal and allowed revision after failure. Official SWE-agent 1.1.0 used its actual control loop, history, native editor, action parser and submission with a restricted public-test command. Each iterative arm allowed up to six generations per start. Direct had one. Input, output and priced reservations had the same per-request limits. These are different workflow packages with different realized costs. [ReAct paper](https://react-lm.github.io/) · [Self-Debugging paper](https://arxiv.org/abs/2304.05128) · [SWE-agent paper](https://arxiv.org/abs/2405.15793) · [Upstream adaptation](../../studies/financial_source_workflows/upstream/INTEGRATION.md)

All 24 Self-Debugging assignments passed the public checks on their first proposal and passed independent grading. None used a revision. Sol’s ReAct workflow passed all twelve without requesting a public test or a file inspection. Luna ReAct requested seven public tests across five projects. On three projects it modified code after a passing test; two ended with rejected finals. The entire editable starting source was already in the initial prompt. Offering a tool and observing that its method performed well does not show that using the tool caused the result. [Observed actions by method](methods-use.json)

All four delivered programs that failed whole-program grading encountered the execution interface’s source restrictions. They included valid standard-library constructs outside the permitted subset. The public financial tasks described standard-library use without listing the entire enforced subset. Luna ReAct lost two previously correct whole programs under this rule. Across its finals 19 previously passing probes stopped passing; Sol direct lost three such probes. These counts include execution rejection. They do not establish that a rejected program would return a wrong number if executed elsewhere. [Saved final sources and grades](capture.json.gz) · [Interface findings](eligibility-audit.json)

### Numerical readback of the four rejected sources

The original validator still rejects these exact sources. An offline post-hoc diagnostic added only the standard-library constructs required by each reviewed source, keyed to its unchanged source hash. The Docker isolation, public tests, economic reference, additional inputs and tolerances stayed fixed.

| Unchanged program | Original interface | Public suite and 3 examples | Additional financial probes |
|---|---|---|---:|
| Luna ReAct, correct-start bond | Rejected | Pass | 8/8 |
| Luna ReAct, defective-start bond | Rejected | Pass | 8/8 |
| Luna ReAct, correct-start expected shortfall | Rejected | Pass | 9/9 |
| Sol direct, defective-start FX forward | Rejected | Pass | 8/8 |

The minimal admissions are `date.isoformat`; `numbers.Real` with `isoformat`; `decimal.ROUND_CEILING` with `Decimal.to_integral_value`; and the exact guarded FX JSON/stdin branch, respectively. Baseline controls still distinguish the original correct and defective programs. Changed hashes and extra paths are rejected. This establishes finite numerical feasibility for these four sources, not full-domain correctness, a general-purpose relaxed interface, or a new agent score. [Diagnostic receipt](stdlib-feasibility-v1.json) · [Scope and reproduction](../../studies/financial_source_workflows/diagnostics/README.md)

### A sale that credited its own fee

We selected examples by frozen assignment order. The first assignment was a correct FX-forward valuation. Luna’s native agent added a docstring and preserved the domestic present value of approximately −567.21. The first defective start involved a sale of two units. With an adverse fill of 36.926 the sale raised 73.852 before a fee of 0.295408. Starting cash was 820. The original program credited the fee and returned **894.147408**. The contract required **893.556592**. The discrepancy was twice the fee.

The native agent inspected the module, ran the three public tests, saw one fail, changed the fee sign, reran the tests and submitted. The repaired program passed all nine independent trade checks. Both one-shot direct arms also repaired this case. The trace demonstrates a working inspection-and-test path; this example alone cannot say that the feedback was necessary. [Worked source changes](examples.json) · [All methods on both selected cases](example-pairs.json)

## Cost and limitations

| Model | Workflow | Generations | Recorded workspace actions | Generation seconds | List-price USD |
|---|---|---:|---:|---:|---:|
| Luna | Direct | 12 | 0 | 24.99 | 0.003838475 |
| Luna | ReAct adaptation | 71 | 7 | 144.42 | 0.014791495 |
| Luna | Self-Debugging adaptation | 12 | 12 | 22.53 | 0.003677975 |
| Luna | Constrained official SWE-agent | 40 | 29 | 68.62 | 0.016786875 |
| Sol | Direct | 12 | 0 | 24.06 | 0.065517500 |
| Sol | ReAct adaptation | 24 | 0 | 44.29 | 0.136737500 |
| Sol | Self-Debugging adaptation | 12 | 12 | 19.35 | 0.064747500 |
| Sol | Constrained official SWE-agent | 30 | 18 | 57.04 | 0.215315000 |

The 96 scored assignments used **213 generations and $0.521412320**. Eight development assignments used **22 generations and $0.053652680**. Total for this run was **$0.575065000**, with zero open reservations. All 235 provider usage records reconciled. This includes 539,561 input and 27,006 output tokens. Reasoning tokens are included in output. Cumulative programme exposure reached $1.717042900, including $0.020669950 held from earlier work. Actual invoice charges remain unknown. Generation seconds exclude test execution and local orchestration. Workspace actions count calls to the instrumented backend. Local adapters apply typed edits in memory; native editor operations use that backend. The counts therefore measure different activity across methods. [Cost audit and token buckets](billing.json) · [Final ledger totals](closure.json)

Two earlier development runs ended on response-format failures. The final run used a fresh deposit case and a registered syntax correction before scoring began. Development results are excluded from the economic denominators. [Operational history](../../studies/financial_source_workflows/operations/invoice-smoke/README.md)

The six families cover trade accounting, multicurrency valuation, put pricing, coupon accrual, expected shortfall and FX forwards. The sample contains small synthetic projects with supplied contracts, many solvable in a single edit. It provides little evidence about diagnosis on large repositories, the value of revision after a failed first proposal, or future model versions. A harder independent test could ask whether test feedback helps after a genuine first-proposal failure, with all permitted Python interfaces disclosed before the run. This report closes the present experiment.

## Reproduce the corrected result

The principal checker uses only Python 3.12+ and the public JSON/gzip files. It makes no model requests and executes no candidate source. From the repository root, choose a fresh output directory:

~~~sh
report=reports/financial-source-workflows-v3
study=studies/financial_source_workflows
work=$(mktemp -d)
python3.12 -B "$study/analysis/corrected_v1/corrected_analysis.py" verify \
  --bundle "$report/corrected-v1" --output "$work/corrected-checker.json"
python3.12 -B "$study/analysis/corrected_v1/principal_exhibit.py" \
  --bundle "$report/corrected-v1" --output "$work/principal.json"
cmp "$work/principal.json" "$report/corrected-v1/public.json"
~~~

The checker reads the original compressed `capture.json.gz` directly, validates all 96 source/grade identities and final rules, independently reprices normalized usage, and regenerates corrected counts, resource rows and sharp bounds. No duplicated uncompressed capture is installed. The [result schema](corrected-v1/corrected-result.schema.json) describes the public receipt; the checker additionally enforces economic and reconciliation invariants. [Detailed reproduction and tests](corrected-v1/README.md)

### Optional isolated numerical reruns

Docker and the already available digest-pinned image are required. These commands use network-disabled workers, no API key and no SWE-agent installation. A public image pull is needed only if that image is absent.

~~~sh
python3.12 -B "$study/analysis/corrected_v1/corrected_analysis.py" regrade \
  --capture "$report/capture.json.gz" \
  --evidence "$report/corrected-v1/final-rule-evidence.json" \
  --runtime-root "$study" --prior-review "$report/retained-program-regrade.json" \
  --output "$work/retained.json"
cmp "$work/retained.json" "$report/corrected-v1/retained-docker-regrade.json"
python3.12 -B "$study/diagnostics/stdlib_feasibility.py" \
  --report "$report" --output "$work/stdlib.json"
cmp "$work/stdlib.json" "$report/stdlib-feasibility-v1.json"
~~~

The full original numerical replay remains documented in the [recorded report](recorded-analysis-v1.md#reproduce-the-public-grades). Its inherited warmup label says loan; the final registration establishes the separate deposit fixture. The [original verification](verification.json) and [metadata clarification](projection-metadata-addendum.json) remain unchanged. The private billing audit also checked original provider responses; public replay needs no private responses. [Current principal exhibit](corrected-v1/public.json) · [Original article data](public.json)
