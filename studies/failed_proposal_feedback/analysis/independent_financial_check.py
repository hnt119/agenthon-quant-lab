"""Public-only independent arithmetic replay. Never imports or executes candidate code.

Python3.12+ standard library only. Input is sanitized closed.json.gz; no private
records, provider/model access, dispatch code or network libraries are used.
Saved isolated protected-suite verdicts are checked for grade consistency, not
rerun. The separate Docker replay is the source-execution evidence.
"""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
MODELS = ('gpt-6-luna', 'gpt-6.2-sol')
FILES = {'finproj/__init__.py', 'finproj/core.py', 'finproj/conventions.py', 'finproj/models.py'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical_json(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def object_sha256(x):
    return hashlib.sha256(canonical_json(x).encode()).hexdigest()


def decimal_value(value):
    return Decimal(str(value))


def as_float_fields(values):
    return {field_name: float(value) for field_name, value in values.items()}


def independent_reference(case_id, inputs):
    """Direct accounting, weighted tail integration and date identities; trusted only."""
    if case_id == 'p01':
        fees = defaultdict(Decimal)
        cash = decimal_value(inputs['cash'])
        bought = sold = Decimal(0)
        for fill in inputs['fills']:
            notional = decimal_value(fill['quantity']) * decimal_value(fill['price'])
            fees[fill['parent']] += notional
            cash -= decimal_value(fill['side']) * notional
            if fill['side'] == 1:
                bought += decimal_value(fill['quantity'])
            else:
                sold += decimal_value(fill['quantity'])
        charge = sum((max(decimal_value(inputs['min_fee']),
            notional * decimal_value(inputs['fee_bps']) / 10000) for notional in fees.values()))
        return as_float_fields(dict(closing_cash=cash - charge, fees_paid=charge, bought_quantity=bought,
            sold_quantity=sold))
    if case_id == 'p02':
        orders = {o['order_id']: o for o in inputs['orders']}
        refund = retained = units = Decimal(0)
        for event in inputs['refunds']:
            order = orders[event['order_id']]
            quantity = decimal_value(event['units'])
            unit_goods = (decimal_value(order['total_paid']) - decimal_value(order['nonrefundable_fee'])) / decimal_value(order['units'])
            unit_fee = decimal_value(order['nonrefundable_fee']) / decimal_value(order['units'])
            refund += quantity * unit_goods
            retained += quantity * unit_fee
            units += quantity
        return as_float_fields(dict(closing_cash=decimal_value(inputs['cash']) - refund,
            refund_total=refund, fee_not_refunded=retained, units_refunded=units))
    if case_id == 'p03':

        def to_base(currency, amount):
            quote = inputs['quotes'][currency]
            return (decimal_value(amount) * decimal_value(quote['rate'])
                    if quote['convention'] == 'base_per_local'
                    else decimal_value(amount) / decimal_value(quote['rate']))
        flow = sum((to_base(x['currency'], x['amount']) for x in inputs['flows']))
        cash = sum((to_base(c, x) for c, x in inputs['cash'].items())) + flow
        positions = sum((to_base(x['currency'],
            decimal_value(x['quantity']) * decimal_value(x['local_price'])) for x in inputs['positions']))
        return as_float_fields(dict(cash_base=cash, positions_base=positions, external_flows_base=flow,
            nav=cash + positions))
    if case_id == 'p04':
        nav = decimal_value(inputs['initial_nav'])
        units = decimal_value(inputs['initial_units'])
        return_index = Decimal(1)
        for event in inputs['events']:
            grown = nav * (1 + decimal_value(event['pre_flow_return']))
            return_index *= grown / nav
            unit_price = grown / units
            units += decimal_value(event['flow']) / unit_price
            nav = grown + decimal_value(event['flow'])
        return as_float_fields(dict(nav=nav, units=units, unit_price=nav / units,
            time_weighted_return=return_index - 1))
    if case_id == 'p05':
        balance = decimal_value(inputs['initial_cash'])
        position = decimal_value(inputs['initial_position'])
        price = decimal_value(inputs['initial_settlement'])
        pnl = fees = Decimal(0)
        for event in inputs['days']:
            change = position * decimal_value(inputs['multiplier']) * (decimal_value(event['settlement']) - price)
            pnl += change
            fees += decimal_value(event['trade_fee'])
            balance += change - decimal_value(event['trade_fee'])
            price = decimal_value(event['settlement'])
            position = decimal_value(event['new_position'])
        return as_float_fields(dict(closing_cash=balance, total_variation_margin=pnl, fees_paid=fees,
            final_position=position))
    if case_id == 'p06':
        coupons = Decimal(0)
        principal = decimal_value(inputs['notional'])
        knockout = 0
        for event in inputs['observations']:
            if decimal_value(event['level']) <= decimal_value(inputs['barrier']):
                principal = decimal_value(inputs['notional']) * decimal_value(event['level']) / decimal_value(inputs['initial_level'])
                knockout = 1
                break
            if event['coupon_due']:
                coupons += decimal_value(inputs['notional']) * decimal_value(inputs['coupon_rate'])
        return as_float_fields(dict(coupons=coupons, principal_redemption=principal,
            total_cash=coupons + principal, knocked_out=knockout))
    if case_id == 'p07':
        coupon = date.fromisoformat(inputs['coupon_date'])
        days = (coupon - date.fromisoformat(inputs['issue_date'])).days
        regular_days = (coupon - date.fromisoformat(inputs['previous_regular_date'])).days
        regular = decimal_value(inputs['face']) * decimal_value(inputs['annual_rate']) / decimal_value(inputs['frequency'])
        fraction = decimal_value(days) / decimal_value(regular_days)
        return as_float_fields(dict(coupon_amount=regular * fraction, stub_fraction=fraction,
            regular_coupon=regular))
    if case_id == 'p08':
        previous, next_date, settle, ex = (date.fromisoformat(inputs[name]) for name in ('last_coupon',
            'next_coupon', 'settlement', 'ex_date'))
        coupon = decimal_value(100) * decimal_value(inputs['annual_coupon']) / decimal_value(inputs['frequency'])
        fraction = decimal_value((settle - previous).days) / decimal_value((next_date - previous).days)
        accrued = coupon * fraction - (coupon if settle >= ex else 0)
        dirty = decimal_value(inputs['clean_per100']) + accrued
        return as_float_fields(dict(accrued_per100=accrued, dirty_per100=dirty,
            cash_consideration=dirty * decimal_value(inputs['face']) / 100))
    if case_id == 'p09':
        sample = sorted(((decimal_value(loss), decimal_value(probability)) for loss,
            probability in zip(inputs['losses'], inputs['probabilities'])))
        alpha = decimal_value(inputs['confidence'])
        cumulative = Decimal(0)
        var = None
        for loss, prob in sample:
            cumulative += prob
            if var is None and cumulative >= alpha:
                var = loss
        remaining = 1 - alpha
        tail = remaining
        weighted = Decimal(0)
        for loss, prob in reversed(sample):
            take = min(remaining, prob)
            weighted += loss * take
            remaining -= take
            if remaining <= 0:
                break
        return as_float_fields(dict(value_at_risk=var, expected_shortfall=weighted / tail,
            tail_probability=tail))
    if case_id == 'p10':
        wealth = decimal_value(inputs['initial_wealth'])
        index = peak = Decimal(1)
        drawdown = flows = Decimal(0)
        for period in inputs['periods']:
            capital = wealth + decimal_value(period['external_flow'])
            wealth = decimal_value(period['ending_wealth'])
            index *= wealth / capital
            peak = max(peak, index)
            drawdown = max(drawdown, 1 - index / peak)
            flows += decimal_value(period['external_flow'])
        return as_float_fields(dict(max_drawdown=drawdown, time_weighted_return=index - 1,
            terminal_wealth=wealth, total_external_flows=flows))
    if case_id == 'p11':
        balance = decimal_value(inputs['principal'])
        interest = paid = Decimal(0)
        for event in inputs['events']:
            charge = balance * decimal_value(inputs['annual_rate']) * decimal_value(event['days']) / 365
            interest += charge
            payment = min(decimal_value(event['payment']), balance + charge)
            balance += charge - payment
            paid += payment
        return as_float_fields(dict(balance=balance, total_interest=interest, total_paid=paid))
    if case_id == 'p12':
        allowance = decimal_value(inputs['initial_principal']) * decimal_value(inputs['free_fraction'])
        yearly = defaultdict(Decimal)
        for repayment in inputs['repayments']:
            yearly[date.fromisoformat(repayment['date']).year] += decimal_value(repayment['amount'])
        principal = sum(yearly.values())
        chargeable = sum((max(Decimal(0), amount - allowance) for amount in yearly.values()))
        charge = chargeable * decimal_value(inputs['charge_rate'])
        return as_float_fields(dict(balance=decimal_value(inputs['initial_principal']) - principal,
            charges=charge, total_cash_paid=principal + charge, chargeable_principal=chargeable))
    if case_id == 'dev01':
        purchases = [decimal_value(x) * decimal_value(inputs['fx_rate']) for x in inputs['transfers']]
        fees = sum((max(decimal_value(inputs['min_fee']),
            decimal_value(inputs['fixed_fee']) + x * decimal_value(inputs['fee_bps']) / 10000) for x in purchases))
        return as_float_fields(dict(foreign_sent=sum((decimal_value(x) for x in inputs['transfers'])),
            base_purchase=sum(purchases), fees_paid=fees,
            closing_cash=decimal_value(inputs['initial_cash']) - sum(purchases) - fees))
    if case_id == 'dev02':
        lots = [[decimal_value(x['quantity']), decimal_value(x['unit_cost'])] for x in inputs['lots']]
        cost = proceeds = Decimal(0)
        for sale in inputs['sales']:
            remaining = decimal_value(sale['quantity'])
            proceeds += remaining * decimal_value(sale['price']) - decimal_value(sale['fee'])
            for lot in lots:
                used = min(lot[0], remaining)
                cost += used * lot[1]
                lot[0] -= used
                remaining -= used
                if remaining == 0:
                    break
        return as_float_fields(dict(remaining_quantity=sum((x[0] for x in lots)),
            remaining_cost=sum((x[0] * x[1] for x in lots)), cost_sold=cost,
            realized_gain=proceeds - cost, cash_proceeds=proceeds))
    raise ValueError('Unregistered case')


def within_tolerance(observed, expected):
    """Use the registered maximum-of-absolute-and-relative tolerance."""
    try:
        return (
            type(observed) in (int, float)
            and math.isfinite(observed)
            and math.isclose(observed, expected, abs_tol=1e-8, rel_tol=1e-8)
        )
    except (TypeError, ValueError, OverflowError):
        return False



def check_saved_grade(case_id, saved_grade):
    """Recompute financial verdicts; retain the saved isolated suite verdict."""
    require(saved_grade['status'] == 'graded', 'Non-evaluable grade encountered')
    verified_rows = []
    for probe in saved_grade['rows']:
        expected = independent_reference(case_id, probe['inputs'])
        require(set(expected) == set(probe['expected']), 'Expected field set mismatch')
        require(
            all(
                within_tolerance(probe['expected'][field], value)
                for field, value in expected.items()
            ),
            'Trusted expected/reference disagreement',
        )
        observed = probe['observed']
        valid = (
            isinstance(observed, dict)
            and set(observed) == set(expected)
            and all(within_tolerance(value, value) for value in observed.values())
        )
        errors = []
        if valid:
            errors = [
                field for field in sorted(expected)
                if not within_tolerance(observed[field], expected[field])
            ]
        passed = valid and not errors
        require(
            probe['valid'] == valid
            and probe['errors'] == errors
            and probe['passed'] == passed,
            'Saved probe judgement disagreement',
        )
        verified_rows.append({
            'id': probe['id'],
            'group': probe['group'],
            'passed': passed,
            'valid': valid,
            'errors': errors,
            'expected': expected,
            'observed': observed,
            'inputs': probe['inputs'],
        })
    public_rows = [row for row in verified_rows if row['group'] == 'public']
    eligible = (
        all(row['valid'] for row in public_rows)
        and any(row['errors'] for row in public_rows)
    )
    whole_correct = bool(
        saved_grade['protected_passed'] and all(row['passed'] for row in verified_rows)
    )
    require(
        saved_grade['eligible'] == eligible
        and saved_grade['whole_correct'] == whole_correct,
        'Saved aggregate grade disagreement',
    )
    return {
        'eligible': eligible,
        'whole_correct': whole_correct,
        'protected_passed': saved_grade['protected_passed'],
        'rows': verified_rows,
    }



def summarize_group(rows):
    """Count only invited revisions, with explicit regression opportunities."""
    eligible_rows = [row for row in rows if row['grades']['initial']['eligible']]
    eligible_count = len(eligible_rows)
    arms = {}
    for arm in ('masked', 'feedback'):
        regressions = []
        field_regressions = []
        passing_opportunities = 0
        field_opportunities = 0
        for pair in eligible_rows:
            initial = pair['grades']['initial']
            final = pair['grades'][arm]
            final_by_id = {probe['id']: probe for probe in final['rows']}
            lost = [
                probe['id'] for probe in initial['rows']
                if probe['passed'] and not final_by_id[probe['id']]['passed']
            ]
            passing_opportunities += sum(probe['passed'] for probe in initial['rows'])
            passing_opportunities += int(initial['protected_passed'])
            if initial['protected_passed'] and not final['protected_passed']:
                lost.append('protected_suite')
            regressions.append(lost)
            lost_fields = []
            for probe in initial['rows']:
                for field, expected in probe['expected'].items():
                    if within_tolerance(probe['observed'][field], expected):
                        field_opportunities += 1
                        final_value = final_by_id[probe['id']]['observed'][field]
                        if not within_tolerance(final_value, expected):
                            lost_fields.append(probe['id'] + ':' + field)
            field_regressions.append(lost_fields)
        arms[arm] = {
            'eligible_denominator': eligible_count,
            'finals': eligible_count,
            'whole_correct': sum(
                row['grades'][arm]['whole_correct'] for row in eligible_rows
            ),
            'repaired_without_new_failed_checks': sum(
                row['grades'][arm]['whole_correct'] and not regressions[index]
                for index, row in enumerate(eligible_rows)
            ),
            'registered_previously_passing_check_opportunities': passing_opportunities,
            'programs_with_registered_regressions': sum(bool(items) for items in regressions),
            'registered_new_failed_checks': sum(map(len, regressions)),
            'supplementary_previously_correct_field_values': field_opportunities,
            'supplementary_new_failed_field_values': sum(map(len, field_regressions)),
        }
    difference = None
    if eligible_count:
        difference = sum(
            int(row['grades']['feedback']['whole_correct'])
            - int(row['grades']['masked']['whole_correct'])
            for row in eligible_rows
        )
    comparison = {
        'eligible_pairs': eligible_count,
        'resolved_pairs': eligible_count,
        'delta_cases': difference,
        'denominator': eligible_count,
        'percentage_points': 100 * difference / eligible_count if eligible_count else None,
        'sharp_bounds_cases': [difference, difference] if eligible_count else None,
        'status': 'COMPLETE' if eligible_count else 'NO_ELIGIBLE_FAILURES',
        'population_inference': 'NOT_ESTIMATED',
    }
    return {
        'scheduled_initials': len(rows),
        'initial_answers': len(rows),
        'initial_whole_correct': sum(row['grades']['initial']['whole_correct'] for row in rows),
        'eligible_failed_initials': eligible_count,
        'eligible_fraction': eligible_count / len(rows) if rows else None,
        'arms': arms,
        'registered_feedback_minus_masked': comparison,
    }



def apply_saved_action(action, input_sources):
    """Transform strings only; never compile or execute the edited source."""
    output_sources = dict(input_sources)
    action_kind = action['action']
    if action_kind == 'keep':
        require(set(action) == {'action'}, 'Keep shape')
    elif action_kind == 'patch':
        require(set(action) == {'action', 'edits'} and action['edits'], 'Patch shape')
        for edit in action['edits']:
            valid_edit = (
                set(edit) == {'path', 'old', 'new'}
                and edit['path'] in output_sources
                and edit['old']
                and output_sources[edit['path']].count(edit['old']) == 1
            )
            require(valid_edit, 'Inapplicable source edit')
            output_sources[edit['path']] = output_sources[edit['path']].replace(
                edit['old'], edit['new'], 1
            )
    elif action_kind == 'replace':
        require(
            set(action) == {'action', 'files'} and set(action['files']) <= FILES,
            'Replacement shape',
        )
        output_sources.update(action['files'])
    else:
        raise ValueError('Unknown public action')
    require(set(output_sources) == FILES, 'Unexpected source paths')
    return output_sources



def compare_published_group(independent, published):
    """Check the independently counted outcomes against the registered summary."""
    for field in ('scheduled_initials', 'initial_whole_correct', 'eligible_failed_initials'):
        require(independent[field] == published[field], 'Published aggregate count mismatch')
    arm_fields = (
        ('eligible_denominator', 'eligible_denominator'),
        ('finals', 'evaluable_finals'),
        ('whole_correct', 'whole_correct'),
        ('programs_with_registered_regressions', 'programs_with_new_failed_checks'),
        ('registered_new_failed_checks', 'new_failed_checks'),
        ('repaired_without_new_failed_checks', 'repaired_without_new_failed_checks'),
    )
    for arm in ('masked', 'feedback'):
        for independent_field, published_field in arm_fields:
            require(
                independent['arms'][arm][independent_field]
                == published['arms'][arm][published_field],
                'Published arm outcome mismatch',
            )
    actual = independent['registered_feedback_minus_masked']
    expected = published['comparisons'][0]
    require(
        actual['status'] == expected['status']
        and actual['eligible_pairs'] == expected['eligible_pairs']
        and actual['delta_cases'] == expected['point_difference_cases']
        and actual['sharp_bounds_cases'] == expected['bounds_cases'],
        'Published primary contrast mismatch',
    )



def verify_closed(capture):
    """Verify the fixed closed public subset; no candidate/runtime imports."""
    require(
        capture['schema'] == 'failed-proposal-public-replay/v1'
        and capture['study_id'] == 'failed-proposal-feedback-v1',
        'Wrong public capture',
    )
    require(
        capture['closed_complete']
        and capture['registration_verified']
        and capture['closure_status'] == 'complete'
        and not capture['audit_issues'],
        'Capture is not qualified and closed',
    )
    cases = {case['case_id']: case for case in capture['cases']}
    require(
        set(cases) == {'dev01', 'dev02'} | {f'p{index:02}' for index in range(1, 13)},
        'Case roster mismatch',
    )
    expected_pairs = {(case_id, model) for case_id in cases for model in MODELS}
    pairs = {(pair['case_id'], pair['model']): pair for pair in capture['pairs']}
    require(
        len(capture['pairs']) == len(pairs) == 28 and set(pairs) == expected_pairs,
        'Case-model roster mismatch',
    )
    reference_count = observation_count = source_action_count = 0
    rows = []
    for case in cases.values():
        require(
            case['reference_disclosure'] == 'evaluated_closed_observations',
            'Unevaluated fixture disclosure',
        )
        for reference in case['reference_rows']:
            expected = independent_reference(case['case_id'], reference['inputs'])
            matching = (
                set(expected) == set(reference['expected'])
                and all(
                    within_tolerance(reference['expected'][field], value)
                    for field, value in expected.items()
                )
            )
            require(matching, 'Public reference arithmetic mismatch')
            reference_count += 1
    for pair in capture['pairs']:
        case = cases[pair['case_id']]
        require(
            pair['scope'] == case['scope'] and pair['family'] == case['family'],
            'Pair identity mismatch',
        )
        grades = {}
        phases = pair['phases']
        initial = phases['initial']
        initial_sources = {name: case['project_files'][name] for name in FILES}
        for phase in ('initial', 'masked', 'feedback'):
            item = phases[phase]
            if item.get('grade') is None:
                require(
                    not item['answer_available'] and not item['generation_dispatched'],
                    'Undeclared missing grade',
                )
                continue
            require(
                item['answer_available'] and item['generation_dispatched'],
                'Graded phase has no delivered source',
            )
            input_sources = initial_sources if phase == 'initial' else initial['files']
            require(
                object_sha256(input_sources) == item['input_source_sha256'],
                'Fork source hash mismatch',
            )
            require(
                apply_saved_action(item['action'], input_sources) == item['files'],
                'Public action/final source mismatch',
            )
            source_action_count += 1
            references = {reference['id']: reference for reference in case['reference_rows']}
            saved_rows = item['grade']['rows']
            require(
                len(saved_rows) == len(references)
                and {row['id'] for row in saved_rows} == set(references),
                'Probe coverage mismatch',
            )
            for row in saved_rows:
                reference = references[row['id']]
                require(
                    row['inputs'] == reference['inputs'] and row['group'] == reference['group'],
                    'Probe input binding mismatch',
                )
            grades[phase] = check_saved_grade(pair['case_id'], item['grade'])
            observation_count += len(saved_rows)
        require('initial' in grades, 'Missing initial source')
        eligible = grades['initial']['eligible']
        expected_phases = {'initial', 'masked', 'feedback'} if eligible else {'initial'}
        require(set(grades) == expected_phases, 'Wrong feedback invitation coverage')
        rows.append({
            'scope': pair['scope'],
            'case': pair['case_id'],
            'model': pair['model'],
            'family': pair['family'],
            'grades': grades,
        })
    require(
        source_action_count == capture['generation_count'],
        'Generation/source action coverage mismatch',
    )
    scopes = {}
    for scope in ('development', 'scored'):
        scoped_rows = [row for row in rows if row['scope'] == scope]
        models = {}
        for model in MODELS:
            models[model] = summarize_group([row for row in scoped_rows if row['model'] == model])
        scopes[scope] = {'models': models, 'pooled': summarize_group(scoped_rows)}
        published = capture['summary']['scopes'][scope]
        compare_published_group(scopes[scope]['pooled'], published['pooled'])
        for model in MODELS:
            compare_published_group(models[model], published['models'][model])
    return {
        'schema': 'failed-proposal-public-independent-arithmetic-check/v1',
        'passed': True,
        'reference_financial_rows_checked': reference_count,
        'observed_financial_rows_checked': observation_count,
        'source_actions_reapplied': source_action_count,
        'judgement_discrepancies': [],
        'scopes': scopes,
        'registered_primary': scopes['scored']['pooled']['registered_feedback_minus_masked'],
        'verification_limits': [
            'Independent financial identities recheck saved references and observed-output judgements.',
            'Protected-suite verdicts are saved isolated evidence; this checker does not rerun programs.',
            'Sanitized input has no provider responses. Private raw-to-source linkage was checked separately.',
            'Probe rows repeat across models/phases; they are not independent financial cases.',
            'One eligible pair cannot establish equivalence or population effects; Sol has no repair contrast.',
        ],
        'candidate_source_execution': 'NOT_USED',
        'provider_model_network_access': 'NOT_USED',
    }



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('closed_capture')
    parser.add_argument('--output', required=True)
    arguments = parser.parse_args()
    capture_path = Path(arguments.closed_capture)
    if capture_path.suffix == '.gz':
        with gzip.open(capture_path, 'rt') as stream:
            capture = json.load(stream)
    else:
        with capture_path.open() as stream:
            capture = json.load(stream)
    receipt = verify_closed(capture)
    receipt['source_capture_file_sha256'] = hashlib.sha256(capture_path.read_bytes()).hexdigest()
    receipt['checker_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    Path(arguments.output).write_text(json.dumps(receipt, indent=2, allow_nan=False) + '\n')
    summary_fields = (
        'passed', 'reference_financial_rows_checked', 'observed_financial_rows_checked',
        'source_actions_reapplied', 'registered_primary',
    )
    print(json.dumps({field: receipt[field] for field in summary_fields}))


if __name__ == '__main__':
    main()
