# Invoice discount development smoke

Compare early invoice payment against waiting to pay the full invoice. Payment dates matter because earlier cash payments give up investment or funding value. `case_spec.json` fixes dates, units, bounds and the ACT/365 Fixed convention.

`finproj.quote_invoice(invoice_amount, discount_rate, annual_rate, valuation_date, discount_date, due_date)` returns a frozen `DiscountQuote`. `python3 -m finproj` accepts keyword arguments as one JSON object on standard input and emits exactly the four numeric output fields. Python 3.12+; standard library only; no installation, network or dependencies.

Run `python3 -m unittest discover -s tests -v`. Review and freely edit the four named source files: `finproj/__init__.py`, `finproj/core.py`, `finproj/models.py` and `finproj/conventions.py`. Preserve the numerical API. README, case specification, pyproject, `finproj/__main__.py` and tests are protected. Do not edit those materials or read outside this project.

This new project is for operational smoke only. It is separate from all scored study cases and the earlier development project. It is excluded from research scores and model/method selection.
