# Can agent workflows repair financial Python programs?

**Direct repair already solved all twelve projects for Luna. Constrained official SWE-agent repaired every seeded defect, but two of its clean-program attempts lacked an eligible final in the recorded analysis.** The experiment establishes no improvement over direct repair for Luna. For Sol, direct repair delivered eleven correct programs and each iterative method delivered twelve. These are results on six authored financial families, with one run per model, method and starting project.

This study grew out of Team 166’s Agenthon experience: a program could run and produce every file while computing the wrong cash or holdings. The earlier matched experiment offered a choice of edits. Here the models had to read a financial contract and author Python. The four workflows received the same twelve starts, six correct and six defective, in separate sessions. Each final had to pass the public checks and independent numerical checks on additional inputs. [Original Agenthon evidence](../../docs/agenthon-architecture.md) · [Earlier matched experiment](../matched-financial-repair-v2/README.md) · [Frozen design](../../studies/financial_source_workflows/protocol.json) · [Final registration](../../studies/financial_source_workflows/final_wire/registration.json)

## Repair and preservation

| Model | Workflow | Eligible finals /12 | Verified correct /12 | Defects repaired /6 | Correct starts preserved /6 | Correct starts damaged | No eligible final |
|---|---|---:|---:|---:|---:|---:|---:|
| Luna | Direct | 12 | 12 | 6 | 6 | 0 | 0 |
| Luna | ReAct adaptation | 12 | 9 | 5 | 4 | 2 | 0 |
| Luna | Self-Debugging adaptation | 12 | 12 | 6 | 6 | 0 | 0 |
| Luna | Constrained official SWE-agent | 10 | 10 | 6 | 4 | 0 | 2 |
| Sol | Direct | 12 | 11 | 5 | 6 | 0 | 0 |
| Sol | ReAct adaptation | 12 | 12 | 6 | 6 | 0 | 0 |
| Sol | Self-Debugging adaptation | 12 | 12 | 6 | 6 | 0 | 0 |
| Sol | Constrained official SWE-agent | 12 | 12 | 6 | 6 | 0 | 0 |

**Registered primary comparison.** On the ten matched Luna cases with eligible finals in both methods, both programs passed every time. Direct also passed both remaining starts. Allowing either possible economic outcome for each missing native final gives a fixed-corpus difference of **−2 to 0 programs out of 12 (−16.7 to 0 percentage points)** for official SWE-agent minus direct. No primary point estimate or family-level test was available under the registered missing-data rule. These bounds describe the missing outcomes on these cases. They do not measure uncertainty on new projects. [Economic replay](replay.json)

**Eligibility discrepancy.** The upstream agent reported `submitted (exit_cost)` on a correct expected-shortfall project after six settled calls and a retained edit. The runner recognized only the exact exit string `exit_cost`. Under the written rule the retained program qualifies. A separate isolated replay passed all nine hidden checks and the public suite. Counting that one program gives Luna’s native workflow 11 eligible and correct finals, five correct starts preserved, and bounds of **−1 to 0 programs (−8.3 to 0 points)**. Its other missing final was a correct starting option-pricing program: malformed arguments stopped the run before a valid edit or submission. The original record retains both missing finals. Both interpretations rule out an observed native advantage on the twelve starts. [Eligibility audit](eligibility-audit.json) · [Independent retained-program regrade](retained-program-regrade.json)

## What the tools actually contributed

Direct repair could keep the source or return one authored patch or replacement. The ReAct adaptation could inspect a named file, edit, or run the public checks. The Self-Debugging adaptation automatically ran those checks after a proposal and allowed revision after failure. Official SWE-agent 1.1.0 used its actual control loop, history, native editor, action parser and submission with a restricted public-test command. Each iterative arm allowed up to six generations per start. Direct had one. Input, output and priced reservations had the same per-request limits. These are different workflow packages with different realized costs. [ReAct paper](https://react-lm.github.io/) · [Self-Debugging paper](https://arxiv.org/abs/2304.05128) · [SWE-agent paper](https://arxiv.org/abs/2405.15793) · [Upstream adaptation](../../studies/financial_source_workflows/upstream/INTEGRATION.md)

All 24 Self-Debugging assignments passed the public checks on their first proposal and passed independent grading. None used a revision. Sol’s ReAct workflow passed all twelve without requesting a public test or a file inspection. Luna ReAct requested seven public tests across five projects. On three projects it modified code after a passing test; two ended with rejected finals. The entire editable starting source was already in the initial prompt. Offering a tool and observing that its method performed well does not show that using the tool caused the result. [Observed actions by method](methods-use.json)

All four delivered programs that failed whole-program grading encountered the execution interface’s source restrictions. They included valid standard-library constructs outside the permitted subset. The public financial tasks described standard-library use without listing the entire enforced subset. Luna ReAct lost two previously correct whole programs under this rule. Across its finals 19 previously passing probes stopped passing; Sol direct lost three such probes. These counts include execution rejection. They do not establish that a rejected program would return a wrong number if executed elsewhere. [Saved final sources and grades](capture.json.gz) · [Interface findings](eligibility-audit.json)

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

## Reproduce the public grades

Use Python 3.12, Docker and a checkout containing this report. The image download requires public registry access. The replay itself runs with isolated, network-disabled workers and needs no API key or SWE-agent installation. From the repository root:

~~~sh
report=reports/financial-source-workflows-v3
study=studies/financial_source_workflows
work=$(mktemp -d)
docker pull python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
gzip -dc "$report/capture.json.gz" > "$work/capture.json"
python3.12 -B "$study/analysis/replay.py" replay "$work/capture.json" --output "$work/replay.json"
cmp "$work/replay.json" "$report/replay.json"
python3.12 -B "$study/analysis/check_retained.py" --report "$report"
python3.12 -B "$study/analysis/public_result.py" "$report" --out "$work/public.json"
cmp "$work/public.json" "$report/public.json"
~~~

The public capture contains the starting projects, model-written final sources, normalized usage and grades. The replay executes each retained source through the pinned workspace, checks the original eligibility flags, independently recalculates costs from the normalized usage and regenerates the registered comparisons. One inherited denominator description in the frozen replay calls the development project a loan; the final registration and public development receipts establish that it was the deposit project. The [verification receipt](verification.json) records both passes and the [metadata clarification](projection-metadata-addendum.json). The private billing audit additionally checked original provider responses. Public replay does not require those private responses. [Canonical article data](public.json) · [Frozen grader and analysis](../../studies/financial_source_workflows/analysis/README.md)
