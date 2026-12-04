"""Independent closed authored-failure arithmetic and paired-family checker.

Consumes sanitized public JSON/gzip only. No production analysis imports,
provider/network access, candidate imports or execution. Financial identities
were independently derived and qualified against all38 programs before the run.
"""

from collections import Counter, defaultdict
from decimal import Decimal, ROUND_FLOOR
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import quantiles

ARMS = ("notice", "execution")
SCORED_IDS = tuple(
    f"{prefix}{index:02}" for prefix in ("a", "b") for index in range(1, 19)
)
DEV_IDS = ("dev-a", "dev-b")
FILES = {
    "finproj/__init__.py",
    "finproj/core.py",
    "finproj/models.py",
    "finproj/conventions.py",
}
SEED = 20261204
DRAWS = 20000


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def object_hash(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def decimal(value):
    return Decimal(str(value))


def output(**fields):
    return {name: float(value) for name, value in fields.items()}


def whole_units(value):
    return int(value.to_integral_value(rounding=ROUND_FLOOR))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def expected(case_id, inputs):
    """Derived from the declared contract and cash/unit identities, not source."""
    x = inputs
    if case_id == "a01":
        fee = decimal(x["foreign_amount"]) * decimal(x["commission_rate"])
        remaining = decimal(x["foreign_amount"]) - fee
        base = (
            remaining * decimal(x["rate"])
            if x["quote"] == "base_per_foreign"
            else remaining / decimal(x["rate"])
        )
        return output(fee_foreign=fee, net_foreign=remaining, base_received=base)
    if case_id == "a02":
        balances = defaultdict(Decimal)
        for obligation in x["obligations"]:
            balances[obligation["currency"]] += decimal(obligation["amount"])
        principal = sum(
            balance * decimal(x["rates"][currency])
            for currency, balance in balances.items()
        )
        fees = sum(balance < 0 for balance in balances.values()) * decimal(
            x["fee_per_outgoing_currency"]
        )
        return output(
            net_base_principal=principal,
            fees_paid=fees,
            closing_cash=decimal(x["cash"]) + principal - fees,
            settled_currencies=sum(balance != 0 for balance in balances.values()),
        )
    if case_id == "a03":
        deals = {deal["id"]: deal for deal in x["deals"]}
        original_principal = sum(
            decimal(d["foreign_units"]) * decimal(d["rate"]) for d in deals.values()
        )
        fees = sum(decimal(d["fee_base"]) for d in deals.values())
        refunded = sum(
            decimal(c["foreign_units"]) * decimal(deals[c["id"]]["rate"])
            for c in x["cancellations"]
        )
        units = sum(decimal(d["foreign_units"]) for d in deals.values()) - sum(
            decimal(c["foreign_units"]) for c in x["cancellations"]
        )
        return output(
            closing_cash=decimal(x["cash"]) - original_principal - fees + refunded,
            foreign_inventory=units,
            fees_paid=fees,
            principal_refunded=refunded,
        )
    if case_id == "a04":
        entitlement = decimal(x["shares"]) * decimal(x["ratio"])
        shares = whole_units(entitlement)
        residue_cash = (entitlement - shares) * decimal(x["post_split_price"])
        cash = decimal(x["cash"]) + residue_cash
        return output(
            new_shares=shares,
            cash_in_lieu=residue_cash,
            closing_cash=cash,
            total_marked_value=shares * decimal(x["post_split_price"]) + cash,
        )
    if case_id == "a05":
        rights = decimal(x["shares"]) * decimal(x["rights_per_share"])
        by_rights = whole_units(rights / decimal(x["rights_per_new_share"]))
        by_cash = whole_units(decimal(x["cash"]) / decimal(x["subscription_price"]))
        new = min(by_rights, by_cash)
        unused = rights - new * decimal(x["rights_per_new_share"])
        proceeds = unused * decimal(x["right_sale_price"])
        return output(
            shares_after=decimal(x["shares"]) + new,
            new_shares=new,
            unused_rights=unused,
            rights_sale_proceeds=proceeds,
            closing_cash=decimal(x["cash"])
            - new * decimal(x["subscription_price"])
            + proceeds,
        )
    if case_id == "a06":
        gross = decimal(x["shares"]) * decimal(x["dividend_per_share"])
        tax = gross * decimal(x["tax_rate"])
        new = whole_units((gross - tax) / decimal(x["reinvest_price"]))
        return output(
            gross_dividend=gross,
            withheld_tax=tax,
            new_shares=new,
            shares_after=decimal(x["shares"]) + new,
            closing_cash=decimal(x["cash"])
            + gross
            - tax
            - new * decimal(x["reinvest_price"]),
        )
    if case_id == "a07":
        load = decimal(x["budget"]) * decimal(x["load_rate"])
        invested = decimal(x["budget"]) - load
        return output(
            load_paid=load,
            invested_cash=invested,
            units_issued=invested / decimal(x["nav_per_unit"]),
            total_cash_paid=decimal(x["budget"]),
        )
    if case_id == "a08":
        gross = decimal(x["units"]) * decimal(x["nav_per_unit"])
        swing = (
            gross * decimal(x["swing_rate"])
            if gross > decimal(x["liquidity_cash"])
            else Decimal(0)
        )
        before_fee = gross - swing
        fee = (
            before_fee * decimal(x["exit_fee_rate"])
            if x["holding_days"] < x["fee_free_days"]
            else Decimal(0)
        )
        return output(
            gross_nav_value=gross,
            swing_cost=swing,
            exit_fee=fee,
            proceeds=before_fee - fee,
        )
    if case_id == "a09":
        initial_price = decimal(x["nav"]) / decimal(x["units"])
        new_units = decimal(x["units"]) + decimal(x["subscription"]) / initial_price
        before_fee = (decimal(x["nav"]) + decimal(x["subscription"])) * (
            1 + decimal(x["period_return"])
        )
        fee_base = max(Decimal(0), before_fee - new_units * decimal(x["hwm_per_unit"]))
        fee = fee_base * decimal(x["performance_fee_rate"])
        after_fee = before_fee - fee
        unit_price = after_fee / new_units
        return output(
            units_after=new_units,
            performance_fee=fee,
            nav_after_fee=after_fee,
            unit_price_after_fee=unit_price,
            new_hwm_per_unit=max(decimal(x["hwm_per_unit"]), unit_price),
        )
    if case_id == "a10":
        opening = decimal(x["face"])
        coupons = repaid = Decimal(0)
        for period in x["periods"]:
            coupons += (
                opening
                * decimal(x["annual_coupon_rate"])
                * decimal(period["days"])
                / 365
            )
            repayment = decimal(period["principal_repayment"])
            repaid += repayment
            opening -= repayment
        return output(
            coupon_cash=coupons,
            principal_cash=repaid,
            remaining_principal=opening,
            total_cash=coupons + repaid,
        )
    if case_id == "a11":
        coupons = Decimal(0)
        days = 0
        for segment in x["segments"]:
            rate = max(
                decimal(x["floor"]),
                min(
                    decimal(x["cap"]),
                    decimal(segment["index_rate"]) + decimal(x["spread"]),
                ),
            )
            coupons += decimal(x["face"]) * rate * decimal(segment["days"]) / 365
            days += segment["days"]
        return output(
            coupon_cash=coupons,
            total_days=days,
            effective_annual_rate=coupons * 365 / (decimal(x["face"]) * days),
        )
    if case_id == "a12":
        paid = sum(decimal(amount) for amount in x["amortizations"])
        remaining = decimal(x["face"]) - paid
        interest = (
            remaining * decimal(x["coupon_rate"]) * decimal(x["accrual_days"]) / 365
        )
        redemption = remaining * (1 + decimal(x["call_premium"]))
        return output(
            remaining_par=remaining,
            accrued_interest=interest,
            call_redemption=redemption,
            total_lifetime_cash=paid + interest + redemption,
        )
    if case_id == "a13":
        long_payoff = max(Decimal(0), decimal(x["spot"]) - decimal(x["long_strike"]))
        short_payoff = max(Decimal(0), decimal(x["spot"]) - decimal(x["short_strike"]))
        units = decimal(x["contracts"]) * decimal(x["multiplier"])
        payoff = (long_payoff - short_payoff) * units
        premium = units * decimal(x["net_premium_per_unit"])
        return output(
            settlement_payoff=payoff, premium_paid=premium, profit=payoff - premium
        )
    if case_id == "a14":
        covered = decimal(x["contracts"]) * decimal(x["multiplier"])
        assigned = covered if decimal(x["spot"]) > decimal(x["strike"]) else Decimal(0)
        remaining = decimal(x["shares"]) - assigned
        cash = (
            decimal(x["cash"])
            + covered * decimal(x["premium_per_unit"])
            + assigned * decimal(x["strike"])
        )
        stock = remaining * decimal(x["spot"])
        return output(
            assigned_shares=assigned,
            remaining_shares=remaining,
            closing_cash=cash,
            stock_value=stock,
            total_wealth=cash + stock,
        )
    if case_id == "a15":
        stock = decimal(x["shares"]) * decimal(x["spot"])
        payoff = decimal(x["put_units"]) * max(
            Decimal(0), decimal(x["strike"]) - decimal(x["spot"])
        )
        premium = decimal(x["put_units"]) * decimal(x["premium_per_unit"])
        terminal = decimal(x["cash"]) + stock + payoff - premium
        profit = (
            terminal
            - decimal(x["cash"])
            - decimal(x["shares"]) * decimal(x["stock_cost_per_share"])
        )
        return output(
            stock_proceeds=stock,
            put_payoff=payoff,
            premium_paid=premium,
            terminal_cash=terminal,
            profit=profit,
        )
    if case_id == "a16":
        sold = decimal(x["sell_quantity"])
        cost = remaining_units = remaining_basis = Decimal(0)
        for lot in x["lots"]:
            used = min(sold, decimal(lot["quantity"]))
            cost += used * decimal(lot["unit_cost"])
            sold -= used
            remaining_units += decimal(lot["quantity"]) - used
            remaining_basis += (decimal(lot["quantity"]) - used) * decimal(
                lot["unit_cost"]
            )
        cash = decimal(x["sell_quantity"]) * decimal(x["sale_price"]) - decimal(
            x["sale_fee"]
        )
        return output(
            cost_sold=cost,
            cash_proceeds=cash,
            realized_gain=cash - cost,
            remaining_quantity=remaining_units,
            remaining_cost=remaining_basis,
        )
    if case_id == "a17":
        economic = decimal(x["sold_quantity"]) * (
            decimal(x["sale_price"]) - decimal(x["unit_cost"])
        ) - decimal(x["sale_fee"])
        replacement_fraction = min(
            Decimal(1), decimal(x["replacement_quantity"]) / decimal(x["sold_quantity"])
        )
        deferred = max(Decimal(0), -economic) * replacement_fraction
        return output(
            economic_gain=economic,
            deferred_loss=deferred,
            recognized_gain=economic + deferred,
            replacement_basis=decimal(x["replacement_quantity"])
            * decimal(x["replacement_unit_cost"])
            + deferred,
        )
    if case_id == "a18":
        distribution = decimal(x["quantity"]) * decimal(x["return_of_capital_per_unit"])
        adjusted_basis = max(Decimal(0), decimal(x["pool_basis"]) - distribution)
        excess = max(Decimal(0), distribution - decimal(x["pool_basis"]))
        cost_sold = (
            adjusted_basis * decimal(x["sell_quantity"]) / decimal(x["quantity"])
        )
        gain = (
            decimal(x["sell_quantity"]) * decimal(x["sale_price"])
            - decimal(x["sale_fee"])
            - cost_sold
        )
        return output(
            distribution_cash=distribution,
            excess_distribution_gain=excess,
            cost_sold=cost_sold,
            remaining_cost=adjusted_basis - cost_sold,
            realized_sale_gain=gain,
            total_recognized_gain=gain + excess,
        )
    if case_id == "b01":
        interest = (
            decimal(x["principal"])
            * decimal(x["annual_rate"])
            * decimal(x["days"])
            / 365
        )
        available = decimal(x["payment"])
        fees_paid = min(available, decimal(x["fees_due"]))
        available -= fees_paid
        interest_paid = min(available, interest)
        available -= interest_paid
        principal_paid = min(available, decimal(x["principal"]))
        return output(
            closing_principal=decimal(x["principal"]) - principal_paid,
            interest_paid=interest_paid,
            interest_unpaid=interest - interest_paid,
            fees_paid=fees_paid,
            unapplied=available - principal_paid,
        )
    if case_id == "b02":
        remaining = decimal(x["principal"]) - decimal(x["extra_at_start"])
        interest = remaining * decimal(x["annual_rate"]) * decimal(x["days"]) / 365
        applied = min(decimal(x["end_payment"]), remaining + interest)
        return output(
            interest_accrued=interest,
            ending_balance=remaining + interest - applied,
            applied_end_payment=applied,
            unapplied=decimal(x["end_payment"]) - applied,
        )
    if case_id == "b03":
        arrears = fees = Decimal(0)
        for installment in x["installments"]:
            unpaid = max(
                Decimal(0), decimal(installment["due"]) - decimal(installment["paid"])
            )
            arrears += unpaid
            if installment["days_late"] > x["grace_days"]:
                fees += min(decimal(x["fee_cap"]), unpaid * decimal(x["late_rate"]))
        return output(arrears=arrears, late_fees=fees, total_due=arrears + fees)
    if case_id == "b04":
        recognized = decimal(x["cash_collateral"]) + sum(
            decimal(s["market_value"]) * (1 - decimal(s["haircut"]))
            for s in x["securities"]
        )
        required = decimal(x["exposure"]) * decimal(x["margin_ratio"])
        return output(
            recognized_collateral=recognized,
            required_collateral=required,
            margin_call=max(Decimal(0), required - recognized),
            excess=max(Decimal(0), recognized - required),
        )
    if case_id == "b05":
        marked = decimal(x["opening_equity"]) + decimal(x["variation_pnl"])
        call = (
            decimal(x["initial_margin"]) - marked
            if marked < decimal(x["maintenance_margin"])
            else Decimal(0)
        )
        return output(
            marked_equity=marked, margin_call=call, post_call_equity=marked + call
        )
    if case_id == "b06":
        target = max(
            Decimal(0), decimal(x["exposure"]) - decimal(x["credit_threshold"])
        )
        shortfall = max(Decimal(0), target - decimal(x["held_collateral"]))
        due = shortfall if shortfall >= decimal(x["minimum_transfer"]) else Decimal(0)
        return output(target_collateral=target, shortfall=shortfall, transfer_due=due)
    if case_id == "b07":
        portfolio = benchmark = Decimal(1)
        for actual, comparator in zip(
            x["portfolio_returns"], x["benchmark_returns"], strict=True
        ):
            portfolio *= 1 + decimal(actual)
            benchmark *= 1 + decimal(comparator)
        return output(
            portfolio_return=portfolio - 1,
            benchmark_return=benchmark - 1,
            relative_return=portfolio / benchmark - 1,
        )
    if case_id == "b08":
        benchmark = sum(
            decimal(s["benchmark_weight"]) * decimal(s["benchmark_return"])
            for s in x["sectors"]
        )
        portfolio = sum(
            decimal(s["portfolio_weight"]) * decimal(s["portfolio_return"])
            for s in x["sectors"]
        )
        allocation = selection = interaction = Decimal(0)
        for sector in x["sectors"]:
            weight_gap = decimal(sector["portfolio_weight"]) - decimal(
                sector["benchmark_weight"]
            )
            return_gap = decimal(sector["portfolio_return"]) - decimal(
                sector["benchmark_return"]
            )
            allocation += weight_gap * (decimal(sector["benchmark_return"]) - benchmark)
            selection += decimal(sector["benchmark_weight"]) * return_gap
            interaction += weight_gap * return_gap
        require(
            abs(allocation + selection + interaction - (portfolio - benchmark))
            < Decimal("1e-12"),
            "Attribution weights fail identity beyond floating input precision",
        )
        return output(
            allocation=allocation,
            selection=selection,
            interaction=interaction,
            explained_active=portfolio - benchmark,
        )
    if case_id == "b09":
        investable = decimal(x["opening_value"]) + decimal(x["beginning_flow"])
        benchmark = investable * (1 + decimal(x["benchmark_return"]))
        return output(
            portfolio_return=decimal(x["ending_value"]) / investable - 1,
            benchmark_ending_value=benchmark,
            active_value=decimal(x["ending_value"]) - benchmark,
        )
    if case_id == "b10":
        covered = max(Decimal(0), decimal(x["loss"]) - decimal(x["deductible"]))
        paid = min(covered * decimal(x["coinsurance"]), decimal(x["payment_limit"]))
        return output(
            covered_loss=covered,
            insurer_payment=paid,
            insured_retained=decimal(x["loss"]) - paid,
        )
    if case_id == "b11":
        losses = sum(decimal(claim) for claim in x["claims"])
        ceded = sum(
            max(Decimal(0), decimal(claim) - decimal(x["occurrence_retention"]))
            for claim in x["claims"]
        )
        recovered = min(
            decimal(x["annual_limit"]),
            max(Decimal(0), ceded - decimal(x["annual_deductible"])),
        )
        return output(
            eligible_cession=ceded,
            reinsurance_recovery=recovered,
            net_retained=losses - recovered,
        )
    if case_id == "b12":
        prorata = (
            decimal(x["premium"]) * decimal(x["elapsed_days"]) / decimal(x["term_days"])
        )
        minimum = decimal(x["premium"]) * decimal(x["minimum_earned_fraction"])
        earned = min(decimal(x["premium"]), max(prorata, minimum))
        return output(
            earned_premium=earned, return_premium=decimal(x["premium"]) - earned
        )
    if case_id == "b13":
        gross = sum(decimal(amount) for amount in x["transactions"])
        percentage = gross * decimal(x["merchant_rate"])
        fixed = len(x["transactions"]) * decimal(x["per_transaction_fee"]) + decimal(
            x["batch_fee"]
        )
        return output(
            gross=gross,
            discount_fee=percentage,
            processing_fee=fixed,
            net_settlement=gross - percentage - fixed,
        )
    if case_id == "b14":
        withheld = decimal(x["gross"]) * decimal(x["reserve_rate"])
        released = decimal(x["release_due"])
        return output(
            withheld=withheld,
            released=released,
            cash_settled=decimal(x["gross"]) - decimal(x["fees"]) - withheld + released,
            closing_reserve=decimal(x["opening_reserve"]) - released + withheld,
        )
    if case_id == "b15":
        debits = sum(decimal(c["amount"]) + decimal(c["fee"]) for c in x["chargebacks"])
        credits = sum(decimal(c["amount"]) for c in x["chargebacks"] if c["won"] == 1)
        return output(
            initial_debits=debits,
            representment_credits=credits,
            net_debit=debits - credits,
            closing_balance=decimal(x["opening_balance"]) - debits + credits,
        )
    if case_id == "b16":
        gain = (
            decimal(x["face"]) * decimal(x["discount_rate"]) * decimal(x["days"]) / 360
        )
        price = decimal(x["face"]) - gain
        holding = gain / price
        return output(
            purchase_price=price,
            redemption_gain=gain,
            holding_return=holding,
            annual_yield=holding * 365 / decimal(x["days"]),
        )
    if case_id == "b17":
        daily_interest = decimal(x["principal"]) * decimal(x["annual_rate"]) / 365
        accrued = daily_interest * decimal(x["days_held"])
        forfeited = min(accrued, daily_interest * decimal(x["penalty_days"]))
        return output(
            accrued_interest=accrued,
            forfeited_interest=forfeited,
            withdrawal_amount=decimal(x["principal"]) + accrued - forfeited,
        )
    if case_id == "b18":
        underlying = decimal(x["final_level"]) / decimal(x["initial_level"]) - 1
        credited = min(
            decimal(x["cap_return"]),
            max(Decimal(0), underlying) * decimal(x["participation"]),
        )
        interest = decimal(x["principal"]) * credited
        return output(
            underlying_return=underlying,
            credited_return=credited,
            interest_paid=interest,
            redemption=decimal(x["principal"]) + interest,
        )
    if case_id == "dev-a":
        qualifying = decimal(x["gross_sales"]) - decimal(x["refunds"])
        holdback = qualifying * decimal(x["holdback_rate"])
        released = decimal(x["old_holdback_released"])
        fee = decimal(x["processor_fee"])
        return output(
            new_holdback=holdback,
            holdback_released=released,
            merchant_payout=qualifying - fee - holdback + released,
            processor_fee=fee,
        )
    if case_id == "dev-b":
        salaries = contributions = matched = excess = Decimal(0)
        for employee in x["employees"]:
            salary = decimal(employee["salary"])
            contribution = decimal(employee["contribution"])
            eligible = min(contribution, salary * decimal(x["cap_fraction"]))
            salaries += salary
            contributions += contribution
            matched += eligible * decimal(x["match_rate"])
            excess += contribution - eligible
        return output(
            salary_total=salaries,
            employee_contributions=contributions,
            employer_match=matched,
            excess_contributions=excess,
        )
    raise ValueError("Unregistered authored program: " + case_id)


def numeric(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def equal_value(observed, wanted):
    return numeric(observed) and math.isclose(
        observed, wanted, rel_tol=1e-8, abs_tol=1e-8
    )


def grade_from_observations(case_id, grade, baseline_refs=None):
    """Never use stored pass booleans as the numerical outcome."""
    if grade is None:
        return {"kind": "missing", "success": False, "rows": {}}
    if grade["status"] != "graded":
        require(
            grade.get("whole_correct") in (None, False), "Invalid output claims success"
        )
        require(
            not grade.get("rows"),
            "Unexpected partial invalid grade in this closed capture",
        )
        return {"kind": "invalid", "success": False, "rows": {}}
    rows = grade["rows"]
    require(
        rows and len({row["id"] for row in rows}) == len(rows),
        "Empty/duplicate grading rows",
    )
    calculated = {}
    for row in rows:
        wanted = expected(case_id, row["inputs"])
        require(set(wanted) == set(row["expected"]), "Reference fields differ")
        require(
            all(
                equal_value(row["expected"][field], value)
                for field, value in wanted.items()
            ),
            "Independent financial reference disagreement",
        )
        if baseline_refs is not None:
            require(row["id"] in baseline_refs, "Unexpected final probe")
            before = baseline_refs[row["id"]]
            require(
                row["inputs"] == before["inputs"] and row["group"] == before["group"],
                "Final probe input/group binding changed",
            )
        actual = row["observed"]
        valid = (
            isinstance(actual, dict)
            and set(actual) == set(wanted)
            and all(numeric(v) for v in actual.values())
        )
        errors = (
            [
                field
                for field in sorted(wanted)
                if not equal_value(actual[field], wanted[field])
            ]
            if valid
            else []
        )
        passed = valid and not errors
        require(
            row["valid"] == valid
            and row["errors"] == errors
            and row["passed"] == passed,
            "Saved probe judgment disagrees with independently recomputed values",
        )
        calculated[row["id"]] = dict(
            id=row["id"],
            group=row["group"],
            inputs=row["inputs"],
            valid=valid,
            passed=passed,
            expected=wanted,
            observed=actual,
        )
    if baseline_refs is not None:
        require(set(calculated) == set(baseline_refs), "Final grading coverage changed")
    require(
        all(row["valid"] for row in calculated.values()),
        "Closed graded answer is not evaluable",
    )
    success = all(row["passed"] for row in calculated.values())
    require(
        type(grade["whole_correct"]) is bool and grade["whole_correct"] == success,
        "Stored whole-program outcome disagrees",
    )
    return {"kind": "graded", "success": success, "rows": calculated}


def apply_action(action, before):
    after = dict(before)
    require(isinstance(action, dict), "Action missing")
    kind = action.get("action")
    if kind == "keep":
        require(set(action) == {"action"}, "Keep has extra fields")
    elif kind == "replace":
        require(
            set(action) == {"action", "files"} and action["files"], "Replacement shape"
        )
        require(
            set(action["files"]) <= FILES
            and all(isinstance(v, str) for v in action["files"].values()),
            "Replacement outside fixed source set",
        )
        after.update(action["files"])
    elif kind == "patch":
        require(set(action) == {"action", "edits"} and action["edits"], "Patch shape")
        for edit in action["edits"]:
            require(
                set(edit) == {"path", "old", "new"} and edit["path"] in after,
                "Patch fields/path invalid",
            )
            require(
                isinstance(edit["old"], str)
                and edit["old"]
                and isinstance(edit["new"], str),
                "Patch text invalid",
            )
            require(
                after[edit["path"]].count(edit["old"]) == 1,
                "Inapplicable exact-text edit",
            )
            after[edit["path"]] = after[edit["path"]].replace(
                edit["old"], edit["new"], 1
            )
    else:
        raise ValueError("Unknown action")
    require(
        set(after) == FILES and sum(len(text) for text in after.values()) <= 40000,
        "Final source set/length invalid",
    )
    return after


def group_counts(cases, arm):
    programs_damaged = inputs_lost = observed_damaged = observed_programs = (
        observed_inputs
    ) = observed_lost = 0
    total_passing = 0
    for case in cases:
        baseline = [
            row
            for row in case["baseline"]["rows"].values()
            if row["group"] == "withheld" and row["passed"]
        ]
        final = case[arm]
        lost = [
            row["id"]
            for row in baseline
            if not final["rows"].get(row["id"], {}).get("passed", False)
        ]
        total_passing += len(baseline)
        programs_damaged += bool(lost)
        inputs_lost += len(lost)
        evaluable = all(
            final["rows"].get(row["id"], {}).get("valid", False) for row in baseline
        )
        if evaluable:
            observed_programs += 1
            observed_damaged += bool(lost)
            observed_inputs += len(baseline)
            observed_lost += len(lost)
    return {
        "assigned": len(cases),
        "fully_correct": sum(case[arm]["success"] for case in cases),
        "invalid": sum(case[arm]["kind"] == "invalid" for case in cases),
        "missing": sum(case[arm]["kind"] == "missing" for case in cases),
        "graded_evaluable": sum(case[arm]["kind"] == "graded" for case in cases),
        "observed_financial_failures": sum(
            case[arm]["kind"] == "graded" and not case[arm]["success"] for case in cases
        ),
        "conservative_damaged_programs": programs_damaged,
        "conservative_program_denominator": len(cases),
        "conservative_withheld_input_losses": inputs_lost,
        "baseline_passing_withheld_input_opportunities": total_passing,
        "observed_numerically_damaged_programs": observed_damaged,
        "observed_program_denominator": observed_programs,
        "unknown_numerical_program_damage": len(cases) - observed_programs,
        "observed_numerical_withheld_input_regressions": observed_lost,
        "observed_withheld_input_denominator": observed_inputs,
        "unknown_withheld_input_damage": total_passing - observed_inputs,
    }


def paired_counts(cases):
    delivery = [
        int(case["execution"]["success"]) - int(case["notice"]["success"])
        for case in cases
    ]
    evaluable = [
        difference
        for case, difference in zip(cases, delivery, strict=True)
        if case["execution"]["kind"] == case["notice"]["kind"] == "graded"
    ]
    low = high = 0
    discordance = Counter()
    for case in cases:
        left = int(case["execution"]["success"])
        right = int(case["notice"]["success"])
        low += left - (1 if case["notice"]["kind"] == "missing" else right)
        high += (1 if case["execution"]["kind"] == "missing" else left) - right
        discordance[f"{left}-{right}"] += 1
    return {
        "assigned": len(cases),
        "delivered_difference_cases": sum(delivery),
        "delivered_difference_pp": 100 * sum(delivery) / len(cases),
        "discordances": {
            name: discordance[name] for name in ("1-0", "0-1", "1-1", "0-0")
        },
        "evaluable_pairs": len(evaluable),
        "evaluable_pair_difference_cases": sum(evaluable),
        "evaluable_pair_difference_pp": 100 * sum(evaluable) / len(evaluable)
        if evaluable
        else None,
        "sharp_missing_completion_bounds_cases": [low, high],
        "sharp_missing_completion_bounds_pp": [
            100 * low / len(cases),
            100 * high / len(cases),
        ],
    }


def bootstrap_and_influence(cases):
    grouped = defaultdict(list)
    for case in cases:
        grouped[case["family"]].append(case)
    require(
        len(grouped) == 12 and all(len(group) == 3 for group in grouped.values()),
        "Family roster mismatch",
    )
    families = sorted(grouped)
    family_sums = [
        sum(
            int(case["execution"]["success"]) - int(case["notice"]["success"])
            for case in grouped[family]
        )
        for family in families
    ]
    generator = random.Random(SEED)
    distribution = []
    # Independently form multinomial family weights, rather than importing the
    # registered analysis or resampling its already-computed effect.
    for _ in range(DRAWS):
        weights = Counter(generator.randrange(12) for _ in range(12))
        contrast = sum(count * family_sums[index] for index, count in weights.items())
        distribution.append(100 * contrast / 36)
    cutoffs = quantiles(distribution, n=40, method="inclusive")
    interval = [cutoffs[0], cutoffs[-1]]
    influence = []
    for omitted in families:
        kept = [case for case in cases if case["family"] != omitted]
        influence.append(
            {
                "omitted_family": omitted,
                "assigned": 33,
                "difference_cases": sum(
                    int(c["execution"]["success"]) - int(c["notice"]["success"])
                    for c in kept
                ),
                "difference_pp": paired_counts(kept)["delivered_difference_pp"],
            }
        )
    return {
        "draws": DRAWS,
        "seed": SEED,
        "clusters": 12,
        "cases_per_cluster": 3,
        "percentile95_pp": interval,
        "percentile_method": "inclusive empirical quantiles, type7",
        "zero_effect_draw_fraction": sum(value == 0 for value in distribution) / DRAWS,
        "family_breakdown": [
            dict(
                family=family,
                cases=sorted(c["id"] for c in grouped[family]),
                difference_cases=family_sums[index],
                notice_correct=sum(c["notice"]["success"] for c in grouped[family]),
                execution_correct=sum(
                    c["execution"]["success"] for c in grouped[family]
                ),
            )
            for index, family in enumerate(families)
        ],
        "leave_one_family_out": influence,
        "limits": "Approximate descriptive uncertainty on12 purposive families. Not a population confidence guarantee.",
    }


def verify_capture(capture):
    require(
        capture["schema"] == "authored-failure-public-replay/v1"
        and capture["study_id"] == "authored-failure-feedback-v1",
        "Wrong capture",
    )
    require(
        capture["closed_complete"]
        and capture["closure_status"] == "complete"
        and capture["audit_passed"]
        and not capture["audit_issues"],
        "Capture not closed/qualified",
    )
    indexed = {case["id"]: case for case in capture["cases"]}
    require(
        len(indexed) == len(capture["cases"]) == 38
        and set(indexed) == set(SCORED_IDS) | set(DEV_IDS),
        "Assigned roster mismatch",
    )
    evidence = {row["id"]: row for row in capture["evidence"]}
    require(set(evidence) == set(indexed), "Source-evidence roster mismatch")
    cases = []
    baseline_rows = final_rows = actions = invalid_actions = 0
    for case_id in DEV_IDS + SCORED_IDS:
        supplied = indexed[case_id]
        ev = evidence[case_id]
        before = ev["source_files"]
        require(
            set(before) == FILES and object_hash(before) == ev["source_sha256"],
            "Starting source hash mismatch",
        )
        baseline = grade_from_observations(case_id, supplied["baseline"])
        require(
            not baseline["success"] and baseline["kind"] == "graded",
            "Baseline was not a failed financial program",
        )
        for group in ("public", "withheld"):
            require(
                {
                    row["passed"]
                    for row in baseline["rows"].values()
                    if row["group"] == group
                }
                == {True, False},
                "Baseline lacks affected/unaffected control",
            )
        baseline_rows += len(baseline["rows"])
        case = {
            "id": case_id,
            "family": supplied["family"],
            "scope": supplied["scope"],
            "baseline": baseline,
        }
        for arm in ARMS:
            case[arm] = grade_from_observations(
                case_id, supplied[arm], baseline["rows"]
            )
            final_rows += len(case[arm]["rows"])
            item = ev["arms"][arm]
            require(
                item["generation_dispatched"] and item["answer_available"],
                "Unexpected absent answer in closed76 capture",
            )
            if case[arm]["kind"] == "graded":
                require(
                    apply_action(item["action"], before) == item["files"],
                    "Source action/reconstruction mismatch",
                )
                actions += 1
            else:
                require(
                    item["action"] is None and item["files"] is None,
                    "Invalid action has applied source",
                )
                invalid_actions += 1
        cases.append(case)
    require(
        actions + invalid_actions == capture["generation_count"] == 76,
        "Generation/source coverage mismatch",
    )
    scored = [case for case in cases if case["scope"] == "scored"]
    development = [case for case in cases if case["scope"] == "development"]
    require(len(scored) == 36 and len(development) == 2, "Scope coverage mismatch")
    arms = {arm: group_counts(scored, arm) for arm in ARMS}
    primary = paired_counts(scored)
    interval = bootstrap_and_influence(scored)
    damage_ok = (
        arms["execution"]["conservative_damaged_programs"]
        <= arms["notice"]["conservative_damaged_programs"]
    )
    criteria = {
        "target_at_least15pp": primary["delivered_difference_pp"] >= 15,
        "strictly_positive_bootstrap_lower": interval["percentile95_pp"][0] > 0,
        "no_increase_conservative_damaged_program_count": damage_ok,
    }
    delivery_discordant = [
        case["id"]
        for case in scored
        if case["notice"]["success"] != case["execution"]["success"]
    ]
    numeric_discordant = [
        case["id"]
        for case in scored
        if case["notice"]["kind"] == case["execution"]["kind"] == "graded"
        and case["notice"]["success"] != case["execution"]["success"]
    ]
    fallback = next(
        case["id"]
        for case in scored
        if case["notice"]["kind"] == case["execution"]["kind"] == "graded"
    )
    return {
        "schema": "authored-failure-independent-arithmetic/v1",
        "passed": True,
        "baseline_observation_rows_rechecked": baseline_rows,
        "final_observation_rows_rechecked": final_rows,
        "successfully_reapplied_source_actions": actions,
        "invalid_unapplied_actions": invalid_actions,
        "arms": arms,
        "primary": primary,
        "paired_family_bootstrap": interval,
        "decision": {
            "criteria": criteria,
            "meaningful_benefit_criteria_met": all(criteria.values()),
        },
        "development": {arm: group_counts(development, arm) for arm in ARMS},
        "example_selection": {
            "first_delivery_discordance": delivery_discordant[0]
            if delivery_discordant
            else None,
            "first_fully_numerically_evaluable_discordance": numeric_discordant[0]
            if numeric_discordant
            else None,
            "fallback_first_both_evaluable": fallback,
            "note": "Delivery success is known for invalid answers; invalid is not an observed financial miscalculation.",
        },
        "costs": "Not present in numerical capture; use separate saved-usage audit. Unknown is not zero.",
        "limits": [
            "Financial formulas independently rejudge saved observations; they do not execute final Python.",
            "All36 fixed assignments retained; invalid remains unsuccessful, missing outcomes separately bounded.",
            "Among fully numerically evaluable pairs the effect can differ from the registered delivery endpoint.",
            "One model run, small authored corpus and12 families; no unrestricted-agent or population claim.",
        ],
        "candidate_source_execution": "NOT_USED",
        "provider_network_calls": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path = Path(args.capture)
    if path.suffix == ".gz":
        with gzip.open(path, "rt") as stream:
            capture = json.load(stream)
    else:
        capture = json.loads(path.read_text())
    receipt = verify_capture(capture)
    receipt["source_capture_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    receipt["checker_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    Path(args.output).write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "passed": receipt["passed"],
                "primary": receipt["primary"],
                "interval95_pp": receipt["paired_family_bootstrap"]["percentile95_pp"],
                "decision": receipt["decision"],
            }
        )
    )


if __name__ == "__main__":
    main()
