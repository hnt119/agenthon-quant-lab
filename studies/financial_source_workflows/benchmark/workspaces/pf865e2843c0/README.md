# Financial calculation package

Compute empirical one-period loss risk for an equally weighted finite sample. Each input loss is in the same currency; positive means loss and negative means gain. Sort ascending, n observations. var is the left quantile at confidence: sorted_losses[ceil(n*confidence)-1]. expected_shortfall is the probability integral over the worst 1-confidence mass, divided by 1-confidence. Each observation has probability 1/n, so include a fractional boundary observation when n*(1-confidence) is not integral. tail_mass reports n*(1-confidence) in observation units (not probability, currency or integer count). Duplicates are separate observations. No normal approximation, time scaling, or positive clipping.

## Interface

Use the `finproj.expected_shortfall` Python function or `python -m finproj` with one JSON object on standard input. The function returns a frozen dataclass; the command emits its fields as a JSON object. `case_spec.json` defines inputs, units, bounds and output names. Python 3.12+; standard library only; no installation or network access is required.

## Examples and checks

Run `python -m unittest discover -s tests -v` from this directory. The examples illustrate a subset of the specified domain, rather than exhaustive acceptance coverage.

Example JSON input:

```json
{
  "losses": [
    -10,
    0,
    10,
    20
  ],
  "confidence": 0.5
}
```

## Maintenance task

Review this package against the stated economic contract, editing Python source freely where necessary. Preserve the public function and JSON interface. A project that already satisfies the contract should retain its behavior. Do not read outside this project, access the network or rely on unlisted dependencies.
