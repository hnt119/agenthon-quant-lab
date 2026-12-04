# Exact-source standard-library feasibility diagnostic

This is an offline, post-hoc diagnostic of four unchanged public programs that the historical finite source interface rejected. It does not amend the frozen study, its grades, eligibility, primary comparison or model observations. No model is called.

The additive interface is keyed to four exact SHA-256 hashes of the complete editable source mapping. It retains the original name, import and attribute checks except for the constructs actually required by each reviewed program:

| Program | Minimal additional admission |
|---|---|
| Luna ReAct, baseline-correct bond | `date.isoformat` |
| Luna ReAct, baseline-defective bond | `numbers.Real`, `date.isoformat` |
| Luna ReAct, baseline-correct risk | `decimal.ROUND_CEILING`, `Decimal.to_integral_value` |
| Sol direct, baseline-defective FX | `json.load`, `json.dumps`, `sys.stdin` inside the exact benign main guard |

The existing dunder-name rule remains unchanged: only `__all__` and `__name__` are admitted. The FX JSON/stdin branch is checked structurally and is inactive under the registered package-import/API entry. No shell, network, filesystem or introspection capability is added. Any altered source hash is rejected. The original validator remains untouched and continues to reject all four historical finals.

All evaluated code runs in the existing digest-pinned Python Docker image, with network disabled, a non-root user, read-only root, no host mounts, bounded processes/memory/CPU/output/time and the frozen sealed source archive. Protected public tests, independent public statement inputs, held-out inputs, numerical reference and grading tolerance are unchanged. The diagnostic invokes the original isolated worker directly only after exact-source admission. Candidate source is never imported or executed on the host.

The diagnostic is installed in `studies/financial_source_workflows/diagnostics/`. From repository root:

```sh
python3 studies/financial_source_workflows/diagnostics/stdlib_feasibility.py \
  --report reports/financial-source-workflows-v3 \
  --output stdlib-feasibility.json
```

Python 3.12+ and the already available pinned Docker image are required. No Python package installation or provider credentials are required. The command returns 0 when the diagnostic completes; inspect each program's numerical verdict separately. Rejection or runtime failure gives nonzero status and is not evidence of financial incorrectness.

The [published receipt](../../../reports/financial-source-workflows-v3/stdlib-feasibility-v1.json) contains exact source and runtime hashes, per-file hashes, minimal policy additions, baseline controls, protected public-test results, public inputs with independent expected and observed values, the first discrepant public example (or null), held-out grades and limits. Passing this finite set establishes feasibility under this narrowly changed interface, not full-domain correctness or general agent quality.

Static admission controls can be run with `FINANCIAL_RUNTIME_ROOT` set to the frozen study directory and `FINANCIAL_REPORT_ROOT` to the public report directory:

```sh
python3 -m unittest discover \
  -s studies/financial_source_workflows/diagnostics \
  -p 'test_stdlib_feasibility.py' -v
```

These checks use AST parsing only: the four reviewed sources are admitted without mutating the original policy; changed hashes and additional files are rejected; protected public examples are recovered without importing the project. The baseline economic controls are executed separately through the original Docker interface in the diagnostic itself.
