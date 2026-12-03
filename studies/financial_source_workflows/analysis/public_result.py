"""Rebuild the article exhibit from the public, independently checked study records."""
import argparse
import hashlib
import json
from pathlib import Path


def read(folder, name):
    return json.loads((folder / name).read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build(folder):
    replay = read(folder, 'replay.json')
    billing = read(folder, 'billing.json')
    ops = read(folder, 'eligibility-audit.json')
    retained = read(folder, 'retained-program-regrade.json')
    examples = read(folder, 'examples.json')
    methods = read(folder, 'methods-use.json')
    closure = read(folder, 'closure.json')
    require(replay['matches'] and not replay['mismatches'], 'Financial replay mismatch')
    require(billing['passed'] and billing['ledger']['settled_nanousd'] == closure['ledger']['settled_nanousd'],
            'Closed campaign and independent accounting disagree')
    require(closure['status'] == 'complete' and closure['terminal_assignments'] == 104,
            'Expected the closed development and scored campaign')
    require(retained['written_rule_eligible'] and retained['independent_hidden_grade']['all_pass'],
            'Retained-program sensitivity lacks an independent regrade')
    scored = {(r['model'], r['method']): r for r in billing['scope_model_method_rows'] if r['scope'] == 'scored'}
    rows = []
    for measurement in replay['aggregate']['rows']:
        row = {name: measurement[name] for name in (
            'model', 'method', 'scheduled', 'graded', 'correct', 'repairs', 'preserved', 'new_errors',
            'repair_denominator_scheduled', 'preservation_denominator_scheduled',
            'repair_denominator_graded', 'preservation_denominator_graded',
            'invalid_outputs', 'ungraded', 'newly_broken_baseline_passing_probe_count')}
        resources = {name: entry['complete_total'] for name, entry in measurement['resources'].items()}
        accounting = scored[(row['model'], row['method'])]
        require(resources['model_calls'] == accounting['generation_dispatched']
                and resources['cost_nanousd'] == accounting['settled_nanousd']
                and resources['held_nanousd'] == accounting['held_nanousd'], 'Per-method resources disagree')
        row.update(resources, input_tokens=accounting['known_token_sums']['input_tokens'],
                   output_tokens=accounting['known_token_sums']['output_tokens'])
        rows.append(row)
    require(len(rows) == 8 and sum(r['scheduled'] for r in rows) == 96, 'Incomplete measured rows')
    primary = next(pair for pair in replay['aggregate']['comparisons'] if pair['registered_primary'])
    alternative = ops['written_rule_secondary_sensitivity']
    require([primary['sharp_observed_correctness_bounds'][k] for k in ('lower_cases', 'upper_cases')]
            == ops['recorded_primary']['sharp_bounds_cases'], 'Primary bounds differ across audits')
    evidence = ['capture.json.gz', 'replay.json', 'billing.json', 'closure.json', 'eligibility-audit.json',
                'retained-program-regrade.json', 'examples.json', 'example-pairs.json', 'methods-use.json']
    return {
        'schema': 'quant-lab-financial-source-results-v1',
        'source_revision': billing['source_revision'], 'registration_sha256': closure['registration'],
        'design': replay['aggregate']['registered_design'], 'rows': rows,
        'measurement_notes': {
            'grade': 'Whole-program acceptance requires the registered source interface, public tests and hidden financial checks. The four graded failures were source-interface rejections.',
            'missing': 'An unanswered assignment has no economic grade. A missing clean final counts as neither preserved nor damaged.',
            'activity': 'Workspace actions count backend invocations. The local methods apply typed edits in memory; the native editor uses the backend.',
            'inference': 'Six authored families, one run per starting project per arm. The primary bounds describe unresolved cases on this corpus.',
            'development': 'The final operational smoke used a separate term-deposit case. Its costs are excluded from all scored-method totals.'},
        'primary': primary,
        'written_rule_sensitivity': {
            'scheduled': alternative['denominator'], 'point_percentage_points': alternative['point_percentage_points'],
            'bounds_cases': alternative['sharp_bounds_cases'],
            'bounds_percentage_points': [v['decimal'] for v in alternative['sharp_bounds_percentage_points']],
            'additional_eligible': sum(item['written_rule_eligible'] - item['recorded_eligible']
                                       for item in ops['eligibility_discrepancies']), 'retained_program_case': retained['case'],
            'independent_checks_passed': retained['independent_hidden_grade']['passed']},
        'billing': billing['ledger'], 'scored_billing': billing['by_scope']['scored'],
        'development_billing': billing['by_scope']['development'],
        'invoice_usd': billing['actual_invoice_paid_usd'],
        'examples': examples['examples'], 'selection_rule': examples['selection_rule'],
        'method_use': methods['groups'],
        'evidence_sha256': {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in evidence}
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = build(args.evidence)
    with args.out.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False, ensure_ascii=False)
        stream.write('\n')
