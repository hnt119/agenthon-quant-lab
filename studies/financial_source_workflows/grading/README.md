# Independent economic grading boundary

This directory belongs to the trusted evaluator and must never be copied into an evaluated project or mounted in its execution sandbox. `economic_reference.py` independently implements the six public economic specifications. `hidden_cases.py` supplies 52 valid-domain adverse, boundary and regression probes. Expectations are calculated only here; the evaluated program receives input kwargs alone, with no expected outputs, classifications, hidden-source files, manifest or feedback oracle.

The JSON interface separates observation from judgment:

```sh
python grade_observations.py requests trade > requests.jsonl
# The qualified isolated dispatcher passes each kwargs object as stdin to
# python -m finproj and records {"id": ..., "output": {...}} or {"id": ..., "error": ...}.
python grade_observations.py grade trade observations.jsonl
```

`grade_observations.py` parses numerical observations only. It never imports, reads or executes candidate source. Output keys must match the specified field set exactly, and oversized integer values are safely rejected. Each expected output field must be a finite non-boolean number, within `1e-8 + 1e-8*abs(expected)` as declared in the public specs. Missing responses, exceptions, malformed output shape and duplicate identifiers fail execution; field mismatches separately fail numerical grading. `regression_pass` checks explicitly tagged boundary/special-case probes. `clean_preservation_pass` is null unless the trusted evaluator supplies `--clean-control`; it is a hidden clean-control classification, not something candidates receive. A clean control must pass the complete probe set, beyond merely running or passing public tests. A defect is repaired only if the complete numerical suite passes.

`python -I`, a subprocess, an empty environment or a timeout alone does **not** isolate hostile code. Actual submissions require a qualified operating-system sandbox denying access to this directory and all other projects, denying network and restricting writable paths/processes. Run observation processes separately from the trusted grader. Do not send hidden input/output transcripts or probe diagnostics back to an evaluated agent under a public-tests-only feedback policy.

`qualify_authored.py` is expressly a developer helper for the original, known-authored starting corpus. It is not an actual-candidate executor and must not run model-edited workspaces. `authored_qualification.json` records the original source hashes and all results: 6/6 clean controls passed, 6/6 seeded defects caught, no execution failures. This is corpus qualification, not a model experiment or proof of financial usefulness.

Reference validation: `python test_reference.py` checks settlement cash conservation, NAV decomposition, discounted option put-call parity and bounds, a manually calculated leap-year bond accrual, a manually calculated fractional-tail ES, discounted FX-leg equivalence, and malformed/duplicate/missing/nonfinite observation handling.

Probe scope deliberately excludes inputs outside the public domains. In particular, expiry/zero-volatility option requests, zero-sized trades, subdomain FX rates and confidence 1 are not used. Risk includes signed gains and ties, and correctly integrates the fractional boundary atom. Tests include no provider calls, network, real trades, new data or model inference.
