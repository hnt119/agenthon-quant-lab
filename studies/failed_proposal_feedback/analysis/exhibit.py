"""Build the article exhibit from the closed public capture and its checked receipts."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from summaries import ARMS, MODELS, summarize


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def first_example(pairs):
    eligible = [p for p in pairs if p['scope'] == 'scored' and p['phases']['initial']['grade']['eligible']]
    if not eligible:
        return None
    pair = min(eligible, key=lambda p: (p['case_id'], MODELS.index(p['model'])))
    phases = pair['phases']
    initial = phases['initial']['grade']
    masked, detailed = (phases[a] for a in ARMS)
    if masked['input_source_sha256'] != detailed['input_source_sha256']:
        raise ValueError('revision starting sources disagree')
    outcomes = {}
    for name, phase in phases.items():
        grade = phase['grade']
        outcomes[name] = dict(action=phase['action'], correct=grade['whole_correct'],
                              protected_examples_passed=grade['protected_passed'],
                              public_passes=sum(r['passed'] for r in grade['rows'] if r['group']=='public'),
                              public_checks=sum(r['group']=='public' for r in grade['rows']),
                              hidden_passes=sum(r['passed'] for r in grade['rows'] if r['group']=='hidden'),
                              hidden_checks=sum(r['group']=='hidden' for r in grade['rows']))
    return dict(case_id=pair['case_id'], model=pair['model'], feedback_packet=pair['public_evidence'],
                initial_passing_probes=sum(r['passed'] for r in initial['rows']),
                revision_order=pair['revision_order'], same_edit=masked['action']==detailed['action'],
                same_final_sources=masked['files']==detailed['files'], outcomes=outcomes)


def build(directory):
    files = {name:directory/name for name in ('closed.json.gz','verification.json','costs.json')}
    with gzip.open(files['closed.json.gz'],'rt') as f:
        capture=json.load(f)
    verification=json.loads(files['verification.json'].read_bytes())
    billing=json.loads(files['costs.json'].read_bytes())
    if (not capture['registration_verified'] or capture['data_kind']!='saved_measurements'
            or not capture['closed_complete'] or capture['audit_issues'] or not verification['passed']
            or verification['mismatches'] or not billing['passed']):
        raise ValueError('closed and verified evidence required')
    audit = json.loads((directory / 'billing-audit.json').read_bytes())
    arithmetic = json.loads((directory / 'arithmetic.json').read_bytes())
    if (not arithmetic['passed'] or arithmetic['source_capture_file_sha256'] != digest(files['closed.json.gz'])
            or not audit['passed'] or audit['totals'] != billing['ledger']
            or audit['post_close_validation']['registration_sha256'] != capture['registration_sha256']):
        raise ValueError('Independent financial or billing receipt differs')
    for field, expected in billing['totals']['known_token_sums'].items():
        if sum(row['known_token_sums'][field] for row in audit['by_scope_model_phase']) != expected:
            raise ValueError(f'Billing token sum differs for {field}')
    total=capture['generation_count']
    if (total!=billing['ledger']['raw_usage_recomputed'] or total!=verification['model_generation_requests']
            or capture['registration_sha256']!=billing['registration_sha256']):
        raise ValueError('registration or call counts disagree')
    summary=summarize(capture['pairs'],generation_count=total,closed_complete=True,audit_passed=True)
    if summary!=capture['summary'] or summary!=verification['summary']:
        raise ValueError('registered analysis differs from the receipts')

    rows=[]
    for scope, group in summary['scopes'].items():
        for model in MODELS:
            row=group['models'][model]
            arms={arm:{k:row['arms'][arm][k] for k in ('answers_received','evaluable_finals','whole_correct',
                        'repaired_without_new_failed_checks','new_failed_checks')} for arm in ARMS}
            comparison=row['comparisons'][0]
            rows.append(dict(scope=scope,model=model,scheduled=row['scheduled_initials'],
                             received=row['observed_initial_answers'],initial_correct=row['initial_whole_correct'],
                             eligible=row['eligible_failed_initials'],arms=arms,comparison_status=comparison['status'],
                             difference_pp=comparison['point_percentage_points']))
    return dict(schema='failed-proposal-feedback-exhibit/v1',study_id=capture['study_id'],
                registration_sha256=capture['registration_sha256'],rows=rows,
                primary=summary['registered_primary'],first_eligible_scored_example=first_example(capture['pairs']),
                resources=dict(generation_requests=total,free_input_counts=billing['totals']['free_input_counts'],
                               tokens=billing['totals']['known_token_sums'],ledger=billing['ledger'],
                               generation_seconds=billing['totals']['generation_seconds'],
                               invoice_usd=billing['actual_invoice_paid_usd']),
                evidence_sha256={name:digest(path) for name,path in files.items()})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    print(json.dumps(build(args.directory),indent=2,ensure_ascii=False,allow_nan=False))
