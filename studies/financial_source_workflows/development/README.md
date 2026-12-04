# Loan calculation development smoke

This independent development project exercises the file-edit, visible-test and numeric-runner workflow. It is excluded from scored assignments, study result counts and model or method selection.

The package calculates a fixed-rate amortizing loan. `case_spec.json` defines units, timing, bounds and output fields. `finproj.amortize(principal, annual_rate, term_months, payments_made)` returns a frozen dataclass. `python3 -m finproj` reads one JSON object of keyword arguments on standard input and emits the numeric output fields as JSON.

Run `python3 -m unittest discover -s tests -v` for visible examples. Python 3.12+, standard library only, no network or installation required.

Review and edit the Python implementation to satisfy the contract. Preserve the public API and JSON interface. `case_spec.json`, this README, `pyproject.toml` and `tests/` are protected task material; do not edit them. Source edits are permitted in `finproj/`. The runner must keep its existing interface. Examples are useful checks rather than exhaustive acceptance coverage.

Example input: `{"principal":1200,"annual_rate":0,"term_months":12,"payments_made":3}`.
