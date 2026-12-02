"""Trusted offline scoring for the single-trade financial workflow demonstration.

This module supplies independently calculated answers and transfer fixtures. Keep
it outside the controller's input and feedback surface. ``execute`` is the
allowlisted data-only interpreter supplied by the caller, never generated code.

The fee is a flat USD charge for the one requested, nonzero fill. Slippage is an
absolute adverse USD amount per unit. All balances are Decimal quantities with
fractional units. There is no interest, shorting, borrowing, rounding or tax.
"""
from decimal import Decimal, InvalidOperation, localcontext
import re


STAGES = ("fill", "gross_cash", "cash", "holdings", "equity")
OUTPUT_FIELDS = ("cash", "holdings", "equity")
INPUT_FIELDS = frozenset(("cash", "holdings", "qty", "quote", "slip", "fee", "mark"))
NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z")
PROGRAM_VALUES = {"execution": {"adverse", "mid"}, "charge": {"once", "omit", "twice"}}

# Authored for this offline demonstration. These are evaluator-only probes and
# are never inputs to a repair controller or a source of its feedback.
_TRANSFER_FIXTURES = (
    ("transfer-buy", dict(cash="1200", holdings="2", qty="3", quote="80", slip="2", fee="4", mark="87")),
    ("transfer-sale", dict(cash="75", holdings="8", qty="-3", quote="110", slip="1.5", fee="2.5", mark="95")),
    ("transfer-zero-slip", dict(cash="200", holdings="2", qty="1", quote="50", slip="0", fee="3", mark="48")),
    ("transfer-zero-fee", dict(cash="15", holdings="6", qty="-2", quote="40", slip="0.5", fee="0", mark="44")),
    ("transfer-zero-friction", dict(cash="300", holdings="1", qty="2", quote="60", slip="0", fee="0", mark="61")),
)


def _decimal(value, *, canonical=False):
    if not isinstance(value, str) or len(value) > 48 or NUMBER.fullmatch(value) is None:
        raise ValueError("Expected a bounded decimal string")
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("Invalid decimal") from error
    if not number.is_finite():
        raise ValueError("Expected a finite decimal")
    if canonical and value != _text(number):
        raise ValueError("Expected a canonical decimal string")
    return number


def _text(number):
    if number == 0:
        return "0"
    value = format(number, "f")
    return value.rstrip("0").rstrip(".") if "." in value else value


def _reference(inputs):
    if not isinstance(inputs, dict) or set(inputs) != INPUT_FIELDS:
        raise ValueError("Unexpected input fields")
    values = {name: _decimal(value) for name, value in inputs.items()}
    cash, held, quantity = (values[name] for name in ("cash", "holdings", "qty"))
    quote, slip, fee, mark = (values[name] for name in ("quote", "slip", "fee", "mark"))
    if cash < 0 or held < 0 or quantity == 0 or quote <= 0 or mark <= 0 or slip < 0 or fee < 0:
        raise ValueError("Unsupported financial input")
    with localcontext() as context:
        context.prec = 120
        direction = Decimal(1) if quantity > 0 else Decimal(-1)
        fill = quote + direction * slip
        gross_cash = cash - quantity * fill
        closing_cash = gross_cash - fee
        closing_held = held + quantity
        if fill <= 0 or closing_cash < 0 or closing_held < 0:
            raise ValueError("Trade requires borrowing, shorting or a nonpositive fill")
        equity = closing_cash + closing_held * mark
        reference = dict(fill=fill, gross_cash=gross_cash, cash=closing_cash,
                         holdings=closing_held, equity=equity)
    return values, reference



def reference(inputs):
    """Return trusted public-case answers for a report after observations seal.

    This export is a scoring/reporting interface. The controller and its tool
    gateway must never import it or receive its result during repair.
    """
    _, expected = _reference(inputs)
    return dict(trace=[dict(stage=stage, value=_text(expected[stage])) for stage in STAGES],
                output={name: _text(expected[name]) for name in OUTPUT_FIELDS})

def _program_valid(program):
    return (isinstance(program, dict) and set(program) == set(PROGRAM_VALUES)
            and all(isinstance(value, str) and value in PROGRAM_VALUES[name]
                    for name, value in program.items()))


def _score_one(program, inputs, execute, fixture_id, scope):
    original, expected = _reference(inputs)
    checks = []
    outcome = dict(id=fixture_id, scope=scope, checks=checks, error=None,
                   output_correct=False, first_material_divergence=None)

    def check(name, passed):
        checks.append(dict(name=name, passed=bool(passed)))

    # The fixed denominator retains all eight expected numerical checks and
    # four independent conservation checks even when execution is malformed.
    try:
        response = execute(dict(inputs), dict(program))
        if not isinstance(response, dict) or set(response) != {"trace", "output"}:
            raise ValueError("Unexpected execution envelope")
        trace = response["trace"]
        if not isinstance(trace, list) or len(trace) != len(STAGES):
            raise ValueError("Unexpected trace length")
        actual_trace = {}
        for stage, row in zip(STAGES, trace, strict=True):
            if not isinstance(row, dict) or set(row) != {"stage", "value"} or row["stage"] != stage:
                raise ValueError("Unexpected trace stage")
            actual_trace[stage] = _decimal(row["value"], canonical=True)
        output = response["output"]
        if not isinstance(output, dict) or set(output) != set(OUTPUT_FIELDS):
            raise ValueError("Unexpected final output fields")
        actual = {name: _decimal(output[name], canonical=True) for name in OUTPUT_FIELDS}
        with localcontext() as context:
            context.prec = 120
            for stage in STAGES:
                check("trace." + stage, actual_trace[stage] == expected[stage])
                if actual_trace[stage] != expected[stage] and outcome["first_material_divergence"] is None:
                    outcome["first_material_divergence"] = stage
            for name in OUTPUT_FIELDS:
                check("output." + name, actual[name] == expected[name])
            outcome["output_correct"] = all(actual[name] == expected[name] for name in OUTPUT_FIELDS)
            check("invariant.cash_flow", actual["cash"] + original["qty"] * expected["fill"]
                  + original["fee"] == original["cash"])
            check("invariant.quantity", actual["holdings"] - original["holdings"] == original["qty"])
            check("invariant.marked_wealth", actual["equity"] == actual["cash"] + actual["holdings"] * original["mark"])
            check("invariant.funding", actual["cash"] >= 0 and actual["holdings"] >= 0)
    except Exception as error:
        # Candidate execution/format errors are retained as a failed task. The
        # reference calculation above is outside this handler so fixture defects
        # cannot silently become a candidate failure.
        outcome["error"] = type(error).__name__
        checks[:] = [dict(name="trace." + stage, passed=False) for stage in STAGES]
        checks.extend(dict(name="output." + name, passed=False) for name in OUTPUT_FIELDS)
        checks.extend(dict(name="invariant." + name, passed=False)
                      for name in ("cash_flow", "quantity", "marked_wealth", "funding"))
        outcome["first_material_divergence"] = "execution_or_schema"
    outcome["checks_total"] = len(checks)
    outcome["checks_passed"] = sum(item["passed"] for item in checks)
    outcome["whole"] = outcome["checks_passed"] == outcome["checks_total"]
    return outcome


def grade(program, case_inputs, execute):
    """Grade one declaration on its visible input and five trusted transfers.

    The returned record is a trusted scoring artifact. It must not be passed
    back into the agent/controller, including its transfer results. ``whole``
    requires exact final values, trace values and conservation on all probes.
    ``exact_program`` is a distinct syntactic comparison with the reference
    declaration. Latency and resource accounting are owned by the caller.
    """
    _reference(case_inputs)
    if not callable(execute):
        raise TypeError("Expected the allowlisted executor")
    valid = _program_valid(program)
    fixtures = [("visible", case_inputs, "visible")]
    fixtures.extend((name, inputs, "trusted_transfer") for name, inputs in _TRANSFER_FIXTURES)
    if valid:
        results = [_score_one(program, inputs, execute, name, scope) for name, inputs, scope in fixtures]
    else:
        def invalid_executor(inputs, declaration):
            raise ValueError("Invalid program declaration")
        results = [_score_one({}, inputs, invalid_executor, name, scope) for name, inputs, scope in fixtures]
    return dict(schema_version=1, mode="trusted_offline_scoring",
                whole=all(item["whole"] for item in results),
                visible_output_correct=results[0]["output_correct"],
                transfer_correct=all(item["whole"] for item in results[1:]),
                exact_program=program == {"execution": "adverse", "charge": "once"},
                checks_passed=sum(item["checks_passed"] for item in results),
                checks_total=sum(item["checks_total"] for item in results),
                first_material_divergence=results[0]["first_material_divergence"], fixtures=results)
