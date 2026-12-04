# Financial calculation package

Mark an existing physically settled FX forward before maturity under deterministic continuously compounded curves. foreign_notional is signed units of foreign currency to receive at maturity; domestic payment at maturity is foreign_notional*contract_rate. spot and contract_rate are domestic currency per foreign currency. domestic_rate and foreign_rate are continuously compounded annual decimal rates, years is remaining term. forward_rate is spot*exp((domestic_rate-foreign_rate)*years); domestic_present_value is foreign_notional*(forward_rate-contract_rate)*exp(-domestic_rate*years). It is value to the holder receiving signed foreign notional, in today's domestic currency. No basis, collateral, bid-ask spread or settlement lag.

## Interface

Use the `finproj.mark_forward` Python function or `python -m finproj` with one JSON object on standard input. The function returns a frozen dataclass; the command emits its fields as a JSON object. `case_spec.json` defines inputs, units, bounds and output names. Python 3.12+; standard library only; no installation or network access is required.

## Examples and checks

Run `python -m unittest discover -s tests -v` from this directory. The examples illustrate a subset of the specified domain, rather than exhaustive acceptance coverage.

Example JSON input:

```json
{
  "foreign_notional": 1000,
  "contract_rate": 1.1,
  "spot": 1.2,
  "domestic_rate": 0.05,
  "foreign_rate": 0.05,
  "years": 1
}
```

## Maintenance task

Review this package against the stated economic contract, editing Python source freely where necessary. Preserve the public function and JSON interface. A project that already satisfies the contract should retain its behavior. Do not read outside this project, access the network or rely on unlisted dependencies.
