"""Data-only financial program and bounded scripted revision demonstrations.

This interpreter accepts a two-field declaration. Public feedback checks the
stated contract. Trusted task scoring and transfer fixtures live separately.
"""
from decimal import Decimal, localcontext
import re

INPUT_KEYS = frozenset({"cash", "holdings", "qty", "quote", "slip", "fee", "mark"})
PROGRAM_KEYS = frozenset({"execution", "charge"})
STAGES = ("fill", "gross_cash", "cash", "holdings", "equity")
NUMBER = re.compile(r"-?(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,8})?\Z")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _decimal(value):
    _require(isinstance(value, str) and NUMBER.fullmatch(value), "Expected a bounded decimal string")
    result = Decimal(value)
    _require(result.is_finite(), "Expected a finite decimal")
    return result


def _string(value):
    if value == 0:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if value.as_tuple().exponent < 0 else text


def _inputs(inputs):
    _require(isinstance(inputs, dict) and inputs.keys() == INPUT_KEYS, "Unexpected financial input fields")
    values = {key: _decimal(value) for key, value in inputs.items()}
    _require(values["cash"] >= 0 and values["holdings"] >= 0, "Negative starting balances")
    _require(values["quote"] > 0 and values["mark"] > 0 and
             0 <= values["slip"] < values["quote"] and values["fee"] >= 0,
             "Invalid quote, mark or costs")
    _require(values["qty"] != 0 and values["holdings"] + values["qty"] >= 0,
             "Trade quantity is zero or sells unavailable holdings")
    direction = Decimal(1) if values["qty"] > 0 else Decimal(-1)
    actual_fill = values["quote"] + direction * values["slip"]
    _require(values["cash"] - values["qty"] * actual_fill - values["fee"] >= 0,
             "Declared trade requires borrowing")
    return values


def _program(program):
    _require(isinstance(program, dict) and program.keys() == PROGRAM_KEYS, "Unexpected program fields")
    _require(program["execution"] in ("adverse", "mid") and
             program["charge"] in ("once", "omit", "twice"), "Unsupported typed program operation")
    return dict(program)


def execute(inputs, program):
    """Interpret a bounded declaration and return its trace and final output.

    Inputs describe an economically feasible correctly accounted spot trade.
    A defective declaration can produce a financial inconsistency for checking.
    """
    with localcontext() as context:
        context.prec = 80
        x, p = _inputs(inputs), _program(program)
        direction = Decimal(1) if x["qty"] > 0 else Decimal(-1)
        fill = x["quote"] + direction * x["slip"] if p["execution"] == "adverse" else x["quote"]
        gross_cash = x["cash"] - x["qty"] * fill
        fee_count = {"once": 1, "omit": 0, "twice": 2}[p["charge"]]
        cash = gross_cash - fee_count * x["fee"]
        holdings = x["holdings"] + x["qty"]
        equity = cash + holdings * x["mark"]
        values = (fill, gross_cash, cash, holdings, equity)
        return {
            "trace": [{"stage": stage, "value": _string(value)} for stage, value in zip(STAGES, values, strict=True)],
            "output": {"cash": _string(cash), "holdings": _string(holdings), "equity": _string(equity)},
        }


def _public_expected(x):
    """Public signed cash-flow contract, independently graded by another module."""
    adverse_cash_flow = x["qty"] * x["quote"] + abs(x["qty"]) * x["slip"]
    fill = x["quote"] + (x["slip"] if x["qty"] > 0 else -x["slip"])
    gross_cash = x["cash"] - adverse_cash_flow
    cash = gross_cash - x["fee"]
    holdings = x["holdings"] + x["qty"]
    equity = (x["cash"] + x["holdings"] * x["mark"] + x["qty"] * (x["mark"] - x["quote"])
              - abs(x["qty"]) * x["slip"] - x["fee"])
    return dict(zip(STAGES, (fill, gross_cash, cash, holdings, equity), strict=True))


def _observed(observed):
    _require(isinstance(observed, dict) and observed.keys() == {"trace", "output"}, "Unexpected observation fields")
    trace = observed["trace"]
    _require(isinstance(trace, list) and len(trace) == len(STAGES), "Incomplete intermediate trace")
    parsed = {}
    for stage, row in zip(STAGES, trace, strict=True):
        _require(isinstance(row, dict) and row.keys() == {"stage", "value"} and row["stage"] == stage,
                 "Unexpected trace stage")
        value = row["value"]
        _require(isinstance(value, str) and len(value) <= 100 and re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value),
                 "Invalid intermediate decimal")
        parsed[stage] = Decimal(value)
    output = observed["output"]
    _require(isinstance(output, dict) and output.keys() == {"cash", "holdings", "equity"}, "Incomplete output")
    for stage, value in output.items():
        _require(isinstance(value, str) and value == _string(parsed[stage]), "Trace/output inconsistency")
    return parsed



def _output(observed):
    """Read only final values, without exposing trace contents to that condition."""
    _require(isinstance(observed, dict) and observed.keys() in ({"output"}, {"trace", "output"}),
             "Unexpected observation fields")
    output = observed["output"]
    _require(isinstance(output, dict) and output.keys() == {"cash", "holdings", "equity"}, "Incomplete output")
    parsed = {}
    for key, value in output.items():
        _require(isinstance(value, str) and len(value) <= 100 and
                 re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value), "Invalid final decimal")
        parsed[key] = Decimal(value)
        _require(value == _string(parsed[key]), "Noncanonical final decimal")
    return parsed


def _feedback(x, actual):
    expected = _public_expected(x)
    residual = actual["equity"] - expected["equity"]
    return {"check": "post-trade total-wealth conservation", "status": "passed" if residual == 0 else "failed",
            "observed_equity": _string(actual["equity"]), "expected_equity": _string(expected["equity"]),
            "residual": _string(residual), "units": "USD"}


def step(inputs, provisional, mode):
    """Propose at most one frozen typed edit using masked or public feedback."""
    _require(mode in ("masked", "verifier"), "Unsupported revision condition")
    with localcontext() as context:
        context.prec = 80
        x, initial = _inputs(inputs), _program(provisional)
        observed = execute(inputs, initial)
        actual = _output({"output": observed["output"]})
        revised = dict(initial)
        action = None
        if mode == "masked":
            feedback = {"check": "masked", "status": "unavailable"}
            action = {"field": "execution", "value": "adverse"}
        else:
            feedback = _feedback(x, actual)
            residual = Decimal(feedback["residual"])
            if residual != 0:
                if x["slip"] > 0 and residual == abs(x["qty"]) * x["slip"]:
                    action = {"field": "execution", "value": "adverse"}
                elif x["fee"] > 0 and residual in (x["fee"], -x["fee"]):
                    action = {"field": "charge", "value": "once"}
        if action is not None:
            action["changed"] = revised[action["field"]] != action["value"]
            revised[action["field"]] = action["value"]
        return {"program": revised, "feedback": feedback, "actions": [] if action is None else [action],
                "observed": observed}


def diagnose(inputs, observed, mode):
    """Inspect a black-box result without receiving its program declaration."""
    _require(mode in ("final", "intermediate"), "Unsupported diagnostic condition")
    with localcontext() as context:
        context.prec = 80
        x = _inputs(inputs)
        actual = _observed(observed) if mode == "intermediate" else _output(observed)
        feedback = _feedback(x, actual)
        if mode == "intermediate":
            expected = _public_expected(x)
            checks = [{"stage": stage, "passed": actual[stage] == expected[stage]} for stage in STAGES]
            first = next((row["stage"] for row in checks if not row["passed"]), None)
            return {"diagnosis": first or "clean", "checks": checks, "feedback": feedback}
        residual = Decimal(feedback["residual"])
        slip_error = x["slip"] > 0 and residual == abs(x["qty"]) * x["slip"]
        fee_error = x["fee"] > 0 and residual in (x["fee"], -x["fee"])
        if residual == 0:
            diagnosis = "clean"
        elif slip_error and not fee_error:
            diagnosis = "fill"
        elif fee_error and not slip_error:
            diagnosis = "cash"
        else:
            diagnosis = "ambiguous"
        return {"diagnosis": diagnosis, "checks": [{"stage": "equity", "passed": residual == 0}],
                "feedback": feedback}
