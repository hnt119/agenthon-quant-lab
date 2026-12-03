The current versioned written-final-rule checker is in [`corrected_v1`](corrected_v1/README.md). It reads the existing compressed capture, preserves original receipts, and keeps the four-program standard-library numerical diagnostic separate from official acceptance. The interfaces below describe the original frozen capture/replay.

# Independent saved-assignment replay

This folder operates only on saved JSON observations/grades. It neither executes submitted programs nor imports the economic grader, and has no provider or network dependencies. The standalone scripts use the Python standard library.

## Registered analysis

The primary contrast is **gpt-6-luna, swe_agent_official minus direct, whole-program correctness across the fixed twelve cases**. The code rejects a changed primary registration. The case manifest must contain six families, each with one baseline-correct control and one baseline-defective case. The two models are `gpt-6-luna`, `gpt-6.2-sol`; the four methods are `direct`, `react`, `self_debugging`, `swe_agent_official`.

All eight model/method rows are descriptive. Repair counts have six scheduled defective-case opportunities; preservation and new-error counts have six scheduled clean-case opportunities. Final whole-program correctness requires the trusted grade's `all_pass`. Executing a program, passing numerical checks, passing regression probes and preserving clean controls remain separate evidence. Numerical and regression failures can overlap. An execution failure is an invalid output, not evidence that the numerics ran and failed.

The primary contrast is computed only when all twelve within-model matched cases have final grades and terminal completed/invalid operational states in both arms. Missing/ungraded assignments and incomplete/unknown stops suspend it. They are not silently scored as economic failures. The main table reports observed correct counts over scheduled denominators; JSON separately supplies graded denominators and operational status. A terminal invalid submission with a trusted failing execution grade is a resolved failure, distinct from an absent result.

For the complete primary contrast, combine clean + defective differences within each family, then enumerate all 64 sign choices for the six family contrasts. The reported directional and absolute tail fractions are conditional label-swap references requiring family-label exchangeability. They are **not** population p-values, confidence intervals, evidence of case independence, or causal evidence from a randomized trial. No interval is manufactured from twelve authored cases.

## API

```python
from aggregate import aggregate, markdown
report = aggregate(assignments, case_manifest, data_kind="saved_measurements")
text = markdown(report)
```

Input is an object with `assignments` and `case_manifest`, plus explicit `data_kind` (`saved_measurements` or `synthetic_fixture`). Case manifest rows contain `case`, `family`, `starting_correct`. Each assignment contains:

- `model`, `method`, `case`, `family`, `starting_correct`;
- `baseline_grade`, `final_grade`: trusted grading objects, with boolean `execution_pass`, `numerical_pass`, `regression_pass`, `all_pass`; final may be null;
- `stop_reason`: recorded string, never inferred from numerical results;
- `model_calls`, `tool_calls`: nonnegative integer counts or null;
- `latency_seconds`: saved nonnegative aggregate seconds or null;
- `cost_nanousd`, `held_nanousd`: separate nonnegative integer ledger amounts or null. `cost_nanousd` is recorded usage priced at published list prices; it is not an invoice or confirmed billed charge. Invoice amount is unknown; held amounts may also be unknown.

Unknown resource values and missing assignments keep complete totals null. Known partial sums and observation counts are retained. One USD is 1,000,000,000 nanoUSD. The replay does not infer generation-level latency, billing settlement or prices from the amounts.

The default exact stop vocabulary is in `STOP_STATUS`. Unknown strings are classified unknown and suspend matched analysis. An input `stop_status` mapping may explicitly classify additional recorded reasons as `completed`, `invalid`, `incomplete` or `unknown`; it cannot silently turn absent rows into completions. This mapping is operational metadata and must be published with saved input. Do not classify a billing stop as success because a partial project happened to pass.

```sh
python aggregate.py public_assignments.json --output-prefix public_replay
python test_aggregate.py
```

Outputs are deterministic `.json` and `.md`. Duplicate assignments, unregistered cases/arms, inconsistent case metadata, baseline qualifications, malformed grade flags, nonfinite resources and invalid resource units are rejected.

## Synthetic implementation fixture

`synthetic_fixture.json` contains 96 wholly scripted assignments solely to exercise the replay. `synthetic_replay.json` and `.md` are explicitly labelled **SYNTHETIC FIXTURE — NOT MEASUREMENTS**. They are not model observations or experiments. Regenerate with `python make_fixture.py`; the fixture requires no economic corpus, credentials, grading internals or paid calls. Ten unit tests cover the complete fixture, missing/incomplete/invalid/unknown states, accounting, metadata validation and exact family enumeration boundaries.

## Frozen capture export and public code replay

The additional `replay.py` script recomputes both code grading and accounting. Export takes only the explicit frozen benchmark and private capture paths; it never opens private provider databases, credentials, prompts, responses or model reasoning. It reads each scored assignment's saved source/grade/accounting records, recomputes baseline and final economics and public tests through the common bounded Docker `Workspace`, and compares saved grades/costs/resources with the recomputed values. Retained code without an intentional eligible final remains ungraded in the scientific counts. Both original and retained source presence are explicit.

The public projection includes the twelve public project files, editable final/retained source per assignment, source hashes, whitelisted grades, normalized token buckets, independent list-price amounts, unknown holds, operational classifications and denominator documentation. Each generation's ordinary/cached/short-write/long-write inputs must partition total input. Reasoning tokens are a subset of output, which is charged once. Prices are frozen constants copied into the independent replay, not calls to the gateway's pricing function. Per-call saved settlement and aggregate resource values are checked. Unknown usage remains unknown; its reserved hold is retained separately. Development smoke costs are separately projected and never enter score denominators. No actual invoice amount is inferred.

```sh
python analysis/replay.py capture \
  --manifest benchmark/private_manifest.json --benchmark benchmark \
  --records /private/path/to/frozen-capture --output public_capture.json
python analysis/replay.py replay public_capture.json --output public_replay_receipt.json
```

Run from the frozen study source tree, or supply `--runtime-root /path/to/study` before the `capture`/`replay` subcommand. Both commands use the common Docker image by its exact digest with network disabled and no host source mounts; the image must already be available. Runtime/grading/replay source hashes are frozen into the exported projection and checked before public CLI replay. No provider module or API access is needed. A replay mismatch gives a nonzero exit status and a machine-readable mismatch list. Runtime unavailability is a blocked replay, not a scientific failure.

The primary comparison additionally provides sharp fixed-corpus bounds over twelve cases: each absent/ungraded final can be either economically correct or incorrect. Bounds sum the independent worst/best possible case differences; they are not confidence intervals. Only a fully resolved matched comparison receives a single effect and family-label enumeration. Operational reliability remains visible as assignments attempted, finals delivered and verified-correct finals, each per twelve scheduled opportunities. New failures on baseline-passing probe IDs are shown separately from final failures of the pre-tagged regression suite.

`test_replay.py` uses an explicitly synthetic fake Workspace, never generated code. It checks independent bucket arithmetic, reasoning counted once, malformed usage, missing/unknown holds, ledger disagreements, full projection replay, tamper detection, exact path whitelists, retained-no-final exclusion, and privacy filtering. Actual Docker execution of final captured sources must be reported separately from these implementation tests.
