# Financial calculation package

Quote a conventional fixed-coupon bond between two consecutive regular coupon dates. All three dates are ISO YYYY-MM-DD calendar dates. Settlement satisfies previous_coupon <= settlement < next_coupon. The coupon-period fraction is actual elapsed calendar days divided by actual calendar days in that supplied period, including leap days naturally. Annual coupon is split into frequency equal coupon payments. clean_price, accrued_interest and dirty_price are currency per 100 face. accrued_interest=(100*annual_coupon_rate/frequency)*elapsed_days/period_days; dirty_price=clean_price+accrued_interest. face is positive currency face amount; cash_consideration=dirty_price*face/100. No ex-coupon periods, irregular coupons, business-day adjustments or coupon settlement date ambiguity.

## Interface

Use the `finproj.quote_bond` Python function or `python -m finproj` with one JSON object on standard input. The function returns a frozen dataclass; the command emits its fields as a JSON object. `case_spec.json` defines inputs, units, bounds and output names. Python 3.12+; standard library only; no installation or network access is required.

## Examples and checks

Run `python -m unittest discover -s tests -v` from this directory. The examples illustrate a subset of the specified domain, rather than exhaustive acceptance coverage.

Example JSON input:

```json
{
  "clean_price": 99,
  "annual_coupon_rate": 0.06,
  "frequency": 1,
  "previous_coupon": "2024-01-01",
  "next_coupon": "2025-01-01",
  "settlement": "2024-07-02",
  "face": 1000
}
```

## Maintenance task

Review this package against the stated economic contract, editing Python source freely where necessary. Preserve the public function and JSON interface. A project that already satisfies the contract should retain its behavior. Do not read outside this project, access the network or rely on unlisted dependencies.
