# Financial calculation project

First short coupon in a specified actual/actual regular-reference-period convention. coupon_date is the first regular scheduled coupon date; previous_regular_date is the corresponding prior regular date, and issue_date lies inside that interval. Full regular coupon=face*annual_rate/frequency. Stub fraction=actual calendar days issue->coupon divided by actual calendar days previous_regular->coupon. First payment=full regular coupon*stub fraction. Leap days count as actual days in both intervals; do not replace denominator with365 or360. Supplied regular dates fix the period; no schedule generation, business-day adjustment, ex-coupon or rounding.

## Permitted source interface

This is a finite restricted financial-Python interface, not unrestricted standard-library Python. These exact imports, names, attribute reads and source limits apply. Output field names are not automatically permitted attribute reads; use constructor arguments, local variables or dict keys for composition. Protected tests/CLI can inspect the supplied dataclass.

```json
{
  "allowed_import_names": {
    "math": [
      "ceil",
      "copysign",
      "e",
      "erf",
      "erfc",
      "exp",
      "expm1",
      "fabs",
      "floor",
      "fsum",
      "inf",
      "isclose",
      "isfinite",
      "log",
      "log1p",
      "log2",
      "nan",
      "pi",
      "prod",
      "sqrt"
    ],
    "dataclasses": [
      "asdict",
      "dataclass",
      "field",
      "replace"
    ],
    "datetime": [
      "date",
      "timedelta"
    ],
    "decimal": [
      "Decimal",
      "ROUND_HALF_EVEN"
    ],
    "statistics": [
      "NormalDist",
      "fmean",
      "mean",
      "median"
    ],
    "fractions": [
      "Fraction"
    ],
    "typing": [
      "Iterable",
      "Mapping",
      "NamedTuple",
      "Optional",
      "Sequence"
    ]
  },
  "allowed_relative_modules": [
    "",
    "conventions",
    "core",
    "models"
  ],
  "allowed_attribute_reads": [
    "Decimal",
    "Fraction",
    "Iterable",
    "Mapping",
    "NamedTuple",
    "NormalDist",
    "Optional",
    "ROUND_HALF_EVEN",
    "Sequence",
    "accrued_interest",
    "append",
    "asdict",
    "call",
    "cash",
    "cash_consideration",
    "cdf",
    "ceil",
    "closing_cash",
    "copy",
    "copysign",
    "count",
    "dataclass",
    "date",
    "days",
    "dirty_price",
    "domestic_present_value",
    "e",
    "erf",
    "erfc",
    "execution_price",
    "exp",
    "expected_shortfall",
    "expm1",
    "extend",
    "fabs",
    "fee",
    "field",
    "floor",
    "fmean",
    "forward_rate",
    "fromisoformat",
    "fsum",
    "get",
    "gross_assets",
    "index",
    "inf",
    "interest_paid",
    "inv_cdf",
    "isclose",
    "isfinite",
    "items",
    "keys",
    "liabilities",
    "log",
    "log1p",
    "log2",
    "mean",
    "median",
    "monthly_payment",
    "nan",
    "nav",
    "notional",
    "pi",
    "prod",
    "put",
    "quantity",
    "quantize",
    "remaining_balance",
    "replace",
    "reverse",
    "sort",
    "sqrt",
    "sum",
    "tail_mass",
    "timedelta",
    "total_seconds",
    "unit_price",
    "values",
    "var"
  ],
  "attribute_writes": false,
  "forbidden_names": [
    "breakpoint",
    "compile",
    "delattr",
    "eval",
    "exec",
    "exit",
    "getattr",
    "globals",
    "help",
    "input",
    "locals",
    "open",
    "quit",
    "setattr",
    "vars"
  ],
  "dunder_names_allowed": [
    "__name__",
    "__all__"
  ],
  "source_bytes_max": 40000,
  "source_paths": [
    "finproj/__init__.py",
    "finproj/core.py",
    "finproj/models.py",
    "finproj/conventions.py"
  ],
  "ordinary_constructs": "Arithmetic, conditionals, loops, local functions, dict/list subscripting, item assignment and deletion. No arbitrary import, introspection, filesystem, networking, commands or new paths. New model-field names are not automatically permitted attribute reads; return the supplied dataclass through its constructor or keep local numeric variables/dict keys. Protected CLI/tests can read output fields.",
  "validator_sha256": "d1f91f380543c9d256ac5fd8f6127da5ae5a716d69e0d0000f70fbbf9ecba119"
}
```


`case_spec.json` fixes the complete input domain, units, output fields and public numerical examples. Review this multi-module package and edit only the four named `finproj` source files to satisfy that contract. Preserve the public API. A replacement may contain arbitrary permitted Python source; no predefined repair choices are provided.

Run `python -m unittest discover -s tests -v` inside the qualified isolated workspace. The protected CLI `python -m finproj` accepts one JSON object of keyword arguments on stdin and emits the dataclass fields as one JSON object. Python3.12+, standard library only. No shell, network, external reads, new source paths or third-party dependencies. The caller supplies the same visible specification/source/tests to each permitted condition. Hidden grading data and oracle are outside this project and unavailable to the model.
