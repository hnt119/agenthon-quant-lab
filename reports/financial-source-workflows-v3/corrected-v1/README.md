# Written-final-rule corrected analysis v1

This version applies the written final rule to all 96 completed pilot assignments. It changes one eligibility flag, not a program, model response, numerical check or cost. The result is **95 eligible finals, 91 registered acceptances, four source-interface rejections and one absent final**. The correction was decided from termination and retained-edit facts independently of numerical success.

Luna constrained official SWE-agent has 11 eligible and accepted finals, six repairs and five preserved controls. Its registered comparison with direct remains unestimated: one final is absent, giving sharp fixed-corpus bounds of −1 to 0 cases per 12 (−8.3 to 0 percentage points). These are missing-outcome bounds, not a confidence interval.

- [Compact principal exhibit: all eight rows and four separate numerical diagnostic outcomes](public.json)
- [Complete corrected result](corrected-result.json) · [Structural schema](corrected-result.schema.json)
- [All-96 final-rule facts](final-rule-evidence.json) · [New retained-source Docker regrade](retained-docker-regrade.json)
- [JSON-only checker receipt](checker-receipt.json)
- [Original recorded report](../recorded-analysis-v1.md) · [Original compressed capture](../capture.json.gz) · [Original replay](../replay.json) · [Original article projection](../public.json)

The original 94 eligible / 90 accepted / 4 interface-rejected / 2 absent result remains byte-for-byte accessible. The corrected analysis is a versioned replacement for its eligibility summary. The separate [standard-library diagnostic](../stdlib-feasibility-v1.json) admits four exact unchanged rejected sources under minimal hash-bound allowances; it does not change either version's official acceptance scores.

## Reproduce without models or candidate execution

From the repository root, using Python 3.12+:

```sh
study=studies/financial_source_workflows
report=reports/financial-source-workflows-v3
work=$(mktemp -d)
python3.12 -B "$study/analysis/corrected_v1/corrected_analysis.py" verify \
  --bundle "$report/corrected-v1" --output "$work/checker.json"
python3.12 -B "$study/analysis/corrected_v1/principal_exhibit.py" \
  --bundle "$report/corrected-v1" --output "$work/public.json"
cmp "$work/public.json" "$report/corrected-v1/public.json"
```

The standard-library-only checker reads the existing `capture.json.gz` in memory. It validates the complete unchanged case grid, source hashes, per-probe grade consistency, original aggregate counts and resources, every final rule, normalized usage buckets and list prices, corrected row denominators and sharp missing-final bounds. It compares the regenerated result with the published receipt. No duplicate uncompressed capture is installed. `input-manifest.json` locates the shared original inputs.

The normal-cap native rule requires six answered and settled generations, a retained successful changed edit and a normal call-cap exit. It recognizes the upstream `submitted (exit_cost)` form. Error/uncertain auto-submissions do not qualify. A newly eligible retained source additionally requires a numerical Docker regrade linked to its exact source and frozen runtime hashes. The corrected risk program passed 9/9 hidden probes and its public suite; the parser-error option attempt remains absent.

## Optional numerical reruns and tests

The optional Docker commands in the [main report](../README.md#optional-isolated-numerical-reruns) independently rerun the retained program and all four exact-source diagnostic programs. They require the already available pinned image, use network-disabled containers, and never import candidate code on the host. Missing Docker or an image is a blocked rerun, not a financial failure. No provider credentials or SWE-agent installation are needed.

```sh
python3.12 -B -m unittest discover \
  -s studies/financial_source_workflows/analysis/corrected_v1 -p 'test_*.py' -v
```

The tests are offline and execute no candidates. If `jsonschema` is installed, they also validate the structural result schema; the callable checker's semantic checks always run without it. The original full Docker replay and receipts remain unchanged. The frozen numerical source is identified by `e4cf72c92f0df82b02788c86d8816b0e5a752682` and exact file hashes; additive later checkouts can reproduce against those hashes.
