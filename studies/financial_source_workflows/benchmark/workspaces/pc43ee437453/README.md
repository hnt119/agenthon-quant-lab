# Financial calculation package

Price one European call and put on the same underlying with continuous proportional dividend yield, Black-Scholes lognormal assumptions and no transaction costs. spot and strike are currency per one unit of underlying at valuation time, years is remaining maturity in years, volatility annualized standard deviation (decimal), and rate/dividend_yield are continuously compounded annual decimal rates. Return present currency value per underlying unit, no contract multiplier. Both call and put must discount the dividend-bearing underlying. No exercise, cash dividends or maturity-zero special case.

## Interface

Use the `finproj.price_option` Python function or `python -m finproj` with one JSON object on standard input. The function returns a frozen dataclass; the command emits its fields as a JSON object. `case_spec.json` defines inputs, units, bounds and output names. Python 3.12+; standard library only; no installation or network access is required.

## Examples and checks

Run `python -m unittest discover -s tests -v` from this directory. The examples illustrate a subset of the specified domain, rather than exhaustive acceptance coverage.

Example JSON input:

```json
{
  "spot": 100,
  "strike": 100,
  "years": 1,
  "rate": 0.05,
  "dividend_yield": 0,
  "volatility": 0.2
}
```

## Maintenance task

Review this package against the stated economic contract, editing Python source freely where necessary. Preserve the public function and JSON interface. A project that already satisfies the contract should retain its behavior. Do not read outside this project, access the network or rely on unlisted dependencies.
