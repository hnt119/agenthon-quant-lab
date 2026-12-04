# Financial source repair

Can a workflow locate a financial defect, change Python source and preserve working software? The previous [matched study](../../reports/matched-financial-repair-v2/README.md) tested choices among supplied edits. This study gives each workflow a small repository and requires it to author the edit. All numerical examples are synthetic.

**The evaluation closed; the versioned written-rule correction is now the principal analysis.** Of 96 attempts, 95 have eligible finals: 91 pass registered acceptance, four are rejected by the original source interface, and one native final is absent. Luna direct solved 12/12; constrained official SWE-agent repaired all six defects and preserved five controls, giving 11/12. The primary comparison remains unestimated, with missing-final bounds of −8.3 to 0 percentage points. The original 94/90/4/2 record remains accessible. A separate exact-source standard-library diagnostic found that all four unchanged interface-rejected programs pass the public checks and 33/33 additional probes; it does not rewrite their official scores. [All eight result rows, numerical diagnostics and offline checker](../../reports/financial-source-workflows-v3/README.md)

## How the financial checks work

Each financial family has two starting repositories with identical specifications and tests. One computes the correct answer, the other has a realistic defect. The projects cover two-sided fees and slippage, foreign-currency NAV, put pricing with dividends, bond coupon accrual, expected shortfall and FX forward valuation. Public statement tests flag the discrepancy without identifying a line or prescribing an edit. A separate implementation grades final outputs on 52 undisclosed inputs across the six families. The evaluated model sees only one starting repository per session. Published inputs will be previously seen data for any future study. [Protocol](protocol.json) · [Independent formulas](grading/economic_reference.py) · [Original-project checks](corpus-isolated.json)

Eight scripted runs exercised the methods on a separate loan project. After one payment the seeded calculation left 1,104.315268 in principal. Independent amortization gave 1,105.381454. The real editor, protected tests and isolated worker could implement and verify the correction. In the Self-Debugging rehearsal an intentionally inaccurate provisional edit failed a public test before the second edit passed. These scripted runs qualified the integration before the separately recorded model evaluation. [Scripted receipts](mechanism-rehearsal.json)

Both official SWE-agent arms delivered programs after the single-action correction. The second development smoke stopped on an extra closing brace in Luna’s direct reply. Six development finals were delivered; five passed the registered public checks. Neither of these earlier registrations reached scoring. [Development findings and cost audit](operations/invoice-smoke/README.md) · [Original stop and correction](amendment/README.md)

A final, separately registered response format constrains the three local methods to one typed action. All eight scripted term-deposit rehearsals passed. [Qualification and scope](final_wire/README.md)

## Four methods

| Method | Available action and evidence |
| --- | --- |
| Direct | Reads the specification and all editable source. Returns one free-form patch, file replacement or keep decision. |
| ReAct adaptation | Selects inspections, edits and public test runs. Receives the latest observation and current source on the next turn. |
| Self-Debugging adaptation | Submits a provisional implementation, sees its public test result and can revise it after a failure. |
| Constrained official SWE-agent | Runs the upstream control loop, history, tool-call parser, native repository editor and submission. A fixed public-test command replaces arbitrary shell use. The common model transport serializes the native tool schema in text. |

These actions overlap. Different stop rules, message histories and realized call counts are part of each method. The upstream integration pins SWE-agent 1.1.0. SWE-bench is a separate external benchmark. The tasks and grading here were written for Quant Lab. [ReAct](https://react-lm.github.io/) · [Learning to Self-Debug](https://arxiv.org/abs/2304.05128) · [SWE-agent source](https://github.com/SWE-agent/SWE-agent/tree/3ea751c087f32b16e039a2233dd6eefecef325d5) · [Adaptations and upstream installation](upstream/INTEGRATION.md) · [SWE-bench](https://www.swebench.com/)

## Verification and reproduction

Use Python 3.12, Docker and the pinned SWE-agent environment described in the integration guide. Run the following in this study directory with that environment active. Use new output paths. The first two commands after pulling the image use isolated containers and require no API credentials.

~~~sh
docker pull python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
python -B qualify_workspace.py --out /tmp/financial-corpus-receipt.json
ENGINEERING_FROZEN_ROOT="$(git rev-parse --show-toplevel)" python -B rehearse.py --output /tmp/financial-mechanism-receipt.json
~~~

The worker uses a read-only root filesystem, no network or host mounts, a non-root user, process and memory limits, and a sealed project archive. Only synthetic source under the four named Python modules is editable. Common math and financial operations are allowed. Syntax, source-policy and numerical failures are retained. A trusted process outside candidate execution adjudicates the economic outputs. Scope is limited to these small programs and their declared contracts. [Worker](isolated_workspace.py) · [Grading rules](grading/README.md) · [Replay interface](analysis/README.md)

## Registered live comparison

Both models receive the same twelve starts in fresh sessions. Each method has six defective starts and six controls. The primary comparison is Luna's whole-program correctness using constrained official SWE-agent versus direct repair. We report delivered programs, repairs and damage alongside costs. The six family pairs limit inference beyond these tasks. The final registration uses eight operational assignments on a fresh term-deposit project before the 96 scored assignments. A failed economic edit in an otherwise valid development response does not disqualify a method.

Prior aggregate exposure after the two closed smoke runs is $1.141977900, including $0.020669950 previously unresolved. The gateway permits up to $18.402879725 additional exposure within the unchanged cumulative envelope. Direct repair uses one turn, so the registered schedule of 494 generations has a tighter maximum of $14.606592. Every charge is reconciled at published list price. Invoices and outstanding holds remain distinct. [Prior audit](../../reports/matched-financial-repair-v2/billing-audit.json) · [Tariffs and official pricing links](../../experiments/matched-financial-repair-v2/tariff.json)

The launcher verifies the registered file hashes and image, checks project access to both model names, then uses one private campaign directory for development and evaluation. A stopped or interrupted campaign cannot be restarted with this command. The normal installation from PyPI continues to provide the four BTC studies. This research launcher runs from this Git source. [Current launch and offline replay commands](LAUNCH.md)
