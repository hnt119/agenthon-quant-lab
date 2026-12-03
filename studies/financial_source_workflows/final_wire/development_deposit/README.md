# Term-deposit development smoke

Calculate contractual gross interest, withholding and maturity cash for a simple-interest term deposit. The principal is returned intact. The public `case_spec.json` defines units, timing, valid inputs and ACT/365 Fixed accrual.

`finproj.quote_deposit(principal, annual_rate, tax_rate, deposit_date, maturity_date)` returns a frozen dataclass. `python3 -m finproj` reads one JSON object of keyword arguments from standard input and emits the four numeric output fields. Python 3.12+, standard library only; no installation or network needed.

Run `python3 -m unittest discover -s tests -v`. Freely edit the named sources `finproj/__init__.py`, `finproj/core.py`, `finproj/models.py` and `finproj/conventions.py` to satisfy the contract. Preserve the public numerical API. README, specification, pyproject, `finproj/__main__.py` and tests are protected. Do not read outside this project.

This is a fresh operational smoke fixture, separate from the scored financial cases and both earlier development fixtures. It provides no study result or model/method selection criterion.
