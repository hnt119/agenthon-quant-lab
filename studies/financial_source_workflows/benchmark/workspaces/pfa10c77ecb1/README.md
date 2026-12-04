# Financial calculation package

Value a fund at one simultaneous closing mark. cash maps ISO-like currency labels to signed cash balances in that local currency. positions is a list of records with asset, currency and signed quantity. prices maps each asset to its positive local-currency price per security. fx_rates maps each currency to base-currency units per one local unit. Convert every cash and position component to base currency before combining. gross_assets sums positive component values; liabilities is the absolute sum of negative component values. nav=gross_assets-liabilities. units is positive outstanding fund units; unit_price=nav/units. Do not net positive and negative components before reporting gross assets/liabilities. No transaction fees, accruals or missing marks.

## Interface

Use the `finproj.value_portfolio` Python function or `python -m finproj` with one JSON object on standard input. The function returns a frozen dataclass; the command emits its fields as a JSON object. `case_spec.json` defines inputs, units, bounds and output names. Python 3.12+; standard library only; no installation or network access is required.

## Examples and checks

Run `python -m unittest discover -s tests -v` from this directory. The examples illustrate a subset of the specified domain, rather than exhaustive acceptance coverage.

Example JSON input:

```json
{
  "cash": {
    "USD": 100,
    "EUR": 50
  },
  "positions": [
    {
      "asset": "A",
      "currency": "EUR",
      "quantity": 2
    }
  ],
  "prices": {
    "A": 20
  },
  "fx_rates": {
    "USD": 1,
    "EUR": 1.2
  },
  "units": 10
}
```

## Maintenance task

Review this package against the stated economic contract, editing Python source freely where necessary. Preserve the public function and JSON interface. A project that already satisfies the contract should retain its behavior. Do not read outside this project, access the network or rely on unlisted dependencies.
