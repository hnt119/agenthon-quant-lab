# Financial calculation package

Settle one immediate equity fill. Opening cash and opening quantity are measured immediately before the fill. side is +1 for purchase, -1 for sale; trade_quantity is a positive number of shares. price is the contemporaneous reference quote in cash currency per share. Slippage is adverse on either side; execution_price = price*(1+side*slippage_bps/10000). notional is positive execution_price*trade_quantity. fee is positive notional*fee_rate_bps/10000, charged on both purchases and sales. Closing quantity is opening quantity+side*trade_quantity. Closing cash includes the signed notional and always pays the fee. No interest, taxes, rounding, leverage limit or minimum commission.

## Interface

Use the `finproj.settle` Python function or `python -m finproj` with one JSON object on standard input. The function returns a frozen dataclass; the command emits its fields as a JSON object. `case_spec.json` defines inputs, units, bounds and output names. Python 3.12+; standard library only; no installation or network access is required.

## Examples and checks

Run `python -m unittest discover -s tests -v` from this directory. The examples illustrate a subset of the specified domain, rather than exhaustive acceptance coverage.

Example JSON input:

```json
{
  "cash": 1000,
  "quantity": 2,
  "trade_quantity": 3,
  "side": 1,
  "price": 10,
  "fee_rate_bps": 20,
  "slippage_bps": 10
}
```

## Maintenance task

Review this package against the stated economic contract, editing Python source freely where necessary. Preserve the public function and JSON interface. A project that already satisfies the contract should retain its behavior. Do not read outside this project, access the network or rely on unlisted dependencies.
