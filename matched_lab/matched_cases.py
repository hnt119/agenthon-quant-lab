"""Typed synthetic settlements for the matched financial-repair experiment.

The model sees the complete starting declaration and financial contract. Private
labels and additional checks are never included in public observations. Source
inspection may itself reveal a repair; the treatment tests the added value of
one calculated stage or a provisional execution, under the frozen budget.
"""
from copy import deepcopy
from decimal import Decimal, localcontext
from hashlib import sha256
import hmac
import re

STAGES = ("fill_price", "notional", "fee", "closing_cash", "closing_units", "closing_wealth")
INSPECTION_STAGES = ("executed_unit_price", "executed_quantity", "cash_before_fees", "cash_after_fees")
INPUT_KEYS = {"side", "cash", "units", "quantity", "quote", "mark", "fee_bps", "slippage_bps", "fixed_fee"}

EXPRESSIONS = {
    "fill_price": (
        "quote * (1 + direction * slippage_bps / 10000)",
        "quote",
        "quote * (1 + direction * slippage_bps / 10000) ** 2",
        "quote * (1 - direction * slippage_bps / 10000)",
    ),
    "notional": ("quantity * fill_price", "quantity * quote", "units * fill_price", "quantity"),
    "fee": (
        "notional * fee_bps / 10000",
        "0",
        "notional * (2 * fee_bps / 10000 + direction * (fee_bps / 10000) ** 2)",
        "0 - notional * fee_bps / 10000",
        "fixed_fee",
        "quantity * quote * fee_bps / 10000",
    ),
    "closing_cash": (
        "cash - direction * notional - fee",
        "cash - direction * notional + fee",
        "cash - notional - fee",
        "cash + direction * notional - fee",
    ),
    "closing_units": ("units + direction * quantity", "units + quantity", "units - direction * quantity", "quantity"),
    "closing_wealth": (
        "closing_cash + closing_units * mark",
        "closing_cash",
        "closing_cash + closing_units * quote",
        "closing_cash + units * mark",
    ),
}
# Enum labels and menu position are derived from expression identities, with no
# correctness index. Readable formulas remain visible for ordinary code review.
_EDIT_ENTRIES = [(stage, expression) for stage in STAGES for expression in EXPRESSIONS[stage]]
_EDIT_ENTRIES.sort(key=lambda item: sha256((item[0] + "\0" + item[1]).encode()).digest())
EDIT_RULES = {stage + "_" + sha256(expression.encode()).hexdigest()[:8]:
              dict(stage=stage, expression=expression) for stage, expression in _EDIT_ENTRIES}
EDITS = ("KEEP", *EDIT_RULES)


def require(ok, message):
    if not ok:
        raise ValueError("matched_settlement/" + message)


def text(value):
    require(isinstance(value, Decimal) and value.is_finite(), "finite_output")
    if value == 0:
        return "0"
    normalized = format(value, "f")
    return normalized.rstrip("0").rstrip(".") if "." in normalized else normalized


def values(inputs):
    require(isinstance(inputs, dict) and set(inputs) == INPUT_KEYS and inputs["side"] in ("BUY", "SELL"), "input_schema")
    numbers = {}
    for key in sorted(INPUT_KEYS - {"side"}):
        raw = inputs[key]
        require(isinstance(raw, str) and len(raw) <= 32 and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", raw), "decimal_input")
        numbers[key] = Decimal(raw)
    require(all(numbers[k] > 0 for k in ("quantity", "quote", "mark"))
            and all(numbers[k] >= 0 for k in ("cash", "units", "fixed_fee"))
            and all(0 <= numbers[k] <= 2000 for k in ("fee_bps", "slippage_bps")), "input_bounds")
    require(inputs["side"] != "SELL" or numbers["units"] >= numbers["quantity"], "sale_inventory")
    numbers["direction"] = Decimal(1 if inputs["side"] == "BUY" else -1)
    return numbers


def validate_spec(spec):
    require(isinstance(spec, dict) and set(spec) == {"fee_basis", "contract"}
            and spec["fee_basis"] in ("fill_notional", "fixed")
            and isinstance(spec["contract"], str) and 1 <= len(spec["contract"]) <= 2000, "specification")


def apply_edit(program, edit):
    require(isinstance(program, dict) and set(program) == set(STAGES)
            and all(program[stage] in EXPRESSIONS[stage] for stage in STAGES), "typed_program")
    require(isinstance(edit, str) and edit in EDITS, "typed_edit")
    result = dict(program)
    if edit != "KEEP":
        replacement = EDIT_RULES[edit]
        result[replacement["stage"]] = replacement["expression"]
    return result


def program_for_edit(case, edit):
    return apply_edit(case["program"], edit)


def calculate(program, inputs):
    """Interpret only the finite, declared expression menu; no generated code runs."""
    program = apply_edit(program, "KEEP")
    v = values(inputs)
    with localcontext() as context:
        context.prec = 256
        q, n, d = v["quote"], v["quantity"], v["direction"]
        s, f = v["slippage_bps"] / 10000, v["fee_bps"] / 10000
        price = (q * (1+d*s), q, q*(1+d*s)**2, q*(1-d*s))[EXPRESSIONS["fill_price"].index(program["fill_price"])]
        notional = (n*price, n*q, v["units"]*price, n)[EXPRESSIONS["notional"].index(program["notional"])]
        fee = (notional*f, Decimal(0), notional*(2*f+d*f*f), -notional*f,
               v["fixed_fee"], n*q*f)[EXPRESSIONS["fee"].index(program["fee"])]
        cash = (v["cash"]-d*notional-fee, v["cash"]-d*notional+fee,
                v["cash"]-notional-fee, v["cash"]+d*notional-fee)[EXPRESSIONS["closing_cash"].index(program["closing_cash"])]
        units = (v["units"]+d*n, v["units"]+n, v["units"]-d*n, n)[EXPRESSIONS["closing_units"].index(program["closing_units"])]
        wealth = (cash+units*v["mark"], cash, cash+units*q,
                  cash+v["units"]*v["mark"])[EXPRESSIONS["closing_wealth"].index(program["closing_wealth"])]
        return dict(zip(STAGES, map(text, (price, notional, fee, cash, units, wealth))))


def contract_program(spec):
    validate_spec(spec)
    result = {stage: EXPRESSIONS[stage][0] for stage in STAGES}
    if spec["fee_basis"] == "fixed":
        result["fee"] = "fixed_fee"
    return result


def execute_inputs(case, edit, inputs):
    validate_spec(case["spec"])
    return calculate(program_for_edit(case, edit), inputs)


def public_case(case):
    """Show the full contract/source and terminal observations, without a cause label."""
    validate_spec(case["spec"])
    original = execute_inputs(case, "KEEP", case["inputs"])
    return deepcopy(dict(spec=case["spec"], inputs=case["inputs"], program=case["program"],
        allowed_edits={"KEEP": dict(stage=None, expression="preserve the original declaration"), **EDIT_RULES},
        original_output={key: original[key] for key in ("closing_cash", "closing_units", "closing_wealth")}))


def inspect_case(case, stage):
    require(stage in INSPECTION_STAGES, "inspection_stage")
    observed = execute_inputs(case, "KEEP", case["inputs"])
    if stage == "executed_unit_price":
        expression, value = case["program"]["fill_price"], observed["fill_price"]
    elif stage == "executed_quantity":
        expression, value = "quantity", text(values(case["inputs"])["quantity"])
    elif stage == "cash_after_fees":
        expression, value = case["program"]["closing_cash"], observed["closing_cash"]
    else:
        # Reconstruct the cash checkpoint just before the declared fee action.
        # This supports each allowed cash expression, including signed-fee faults.
        v = values(case["inputs"])
        rule = EXPRESSIONS["closing_cash"].index(case["program"]["closing_cash"])
        expressions = ("cash - direction * notional", "cash - direction * notional",
                       "cash - notional", "cash + direction * notional")
        with localcontext() as context:
            context.prec = 256
            notional = Decimal(observed["notional"])
            amounts = (v["cash"]-v["direction"]*notional, v["cash"]-v["direction"]*notional,
                       v["cash"]-notional, v["cash"]+v["direction"]*notional)
            expression, value = expressions[rule], text(amounts[rule])
    # Only one requested checkpoint is returned. Cash after fees intentionally
    # repeats the starting terminal cash that all conditions already observe.
    return deepcopy(dict(stage=stage, expression=expression, value=value, inputs=case["inputs"]))


def execute_public(case, edit):
    observed = execute_inputs(case, edit, case["inputs"])
    expected = calculate(contract_program(case["spec"]), case["inputs"])
    with localcontext() as context:
        context.prec = 256
        residual = Decimal(observed["closing_cash"]) - Decimal(expected["closing_cash"])
    return dict(closing_cash=observed["closing_cash"], residual=text(residual))


def _digest(seed, label):
    return hmac.new(seed, label.encode(), sha256).digest()


def make_packet(seed):
    """Create 24 private starts from a steward-held seed, never stored by this module."""
    require(isinstance(seed, bytes) and len(seed) >= 32, "private_seed")
    records = []
    designs = [(profile, side) for profile in ("omission", "compounding", "reversal", "fixed")
               for side in ("BUY", "SELL")]
    for family_index, (profile, side) in enumerate(designs):
        salt = _digest(seed, "parameters/" + str(family_index))
        quote = Decimal(80 + salt[0] % 160) + Decimal(salt[1] % 4) / 4
        quantity = Decimal(2 + salt[2] % 6)
        rate = Decimal((25, 50, 75, 100)[salt[3] % 4])
        inputs = dict(side=side, cash="10000", units=text(quantity*10), quantity=text(quantity),
            quote=text(quote), mark=text(quote+Decimal(3)), fee_bps=text(rate), slippage_bps=text(rate),
            fixed_fee=text(quantity*quote*rate/10000))
        basis = "fixed" if profile == "fixed" else "fill_notional"
        fee_statement = ("Charge exactly fixed_fee in cash on the transaction." if basis == "fixed" else
                         "Charge fee_bps/10000 times the executed notional in cash, once.")
        spec = dict(fee_basis=basis, contract=("direction is +1 for BUY and -1 for SELL. Apply adverse proportional slippage once: "
            "increase the quote for a purchase and reduce it for a sale by slippage_bps/10000. "
            "Executed notional equals quantity times fill price. " + fee_statement +
            " Deduct purchase notional or credit sale notional, then deduct the fee. Adjust units by the signed quantity. "
            "Closing wealth equals closing cash plus closing units times mark. Use fractional units, zero cash interest, "
            "no leverage, and decimal arithmetic. All monetary values use the same quote currency."))
        correct = contract_program(spec)
        first, second = dict(correct), dict(correct)
        if profile in ("omission", "fixed"):
            first["fill_price"] = EXPRESSIONS["fill_price"][1]
            second["fee"] = "0"
        elif profile == "compounding":
            first["fill_price"] = EXPRESSIONS["fill_price"][2]
            second["fee"] = EXPRESSIONS["fee"][2]
        else:
            first["fill_price"] = EXPRESSIONS["fill_price"][3]
            second["fee"] = EXPRESSIONS["fee"][3]
        probes = []
        for i in range(4):
            # Held inputs use an independent keyed domain, shared by the three
            # starts in this family. The visible quote does not determine them.
            hidden = _digest(seed, f"held/{family_index}/{i}")
            probe = dict(inputs, side="BUY" if i % 2 == 0 else "SELL",
                cash=str(15000 + int.from_bytes(hidden[:2], "big") % 6000),
                units=text(quantity * (14 + hidden[2] % 8)),
                quantity=text(quantity + Decimal(i + 1) / 2 + Decimal(hidden[3] % 10) / 10),
                quote=text(quote + Decimal(5 + 9 * i + hidden[4] % 9)),
                mark=text(quote + Decimal(hidden[5] % 21 - 10)),
                fee_bps=str(10 + hidden[6] % 55), slippage_bps=str(80 + hidden[7] % 91),
                fixed_fee=text(Decimal(75 + int.from_bytes(hidden[8:10], "big") % 650) / 100))
            values(probe)
            probes.append(probe)
        family = _digest(seed, "family/"+str(family_index)).hex()[:20]
        for variant, program in enumerate((first, second, correct)):
            records.append(dict(id=_digest(seed, f"case/{family_index}/{variant}").hex()[:24], family=family,
                classification="clean" if variant == 2 else "defective", economic_template=profile, spec=deepcopy(spec), inputs=dict(inputs),
                program=program, hidden_inputs=deepcopy(probes)))
    # Packet order and opaque identifiers carry no correct/defective position.
    return sorted(records, key=lambda row: _digest(seed, "order/"+row["id"]))
