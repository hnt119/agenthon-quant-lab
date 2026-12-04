"""Commitments for assignment and registration, produced only before a campaign starts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .core import ARMS, DEV, SCORED, IMAGE, REPO, ROOT
from .core import evaluate, file_sha, load, paired_prompts, previous, sources, write_new

REPORT = REPO/'reports/authored-failure-feedback-v1'


def assign(corpus):
    qualification = [load(REPORT/('collection-'+scope+'.json')) for scope in ('development','scored')]
    review = load(REPORT/'reference-review.json')
    if not (review['passed'] and review['all_reference_rows_matched'] and all(q['passed'] for q in qualification)):
        raise ValueError('The collection requires independent numerical verification')
    entries = {row['id']:row for q in qualification for row in q['rows']}
    corpus_by_id = {case['id']:case for case in corpus}
    if set(entries) != set(corpus_by_id) or set(entries) != set(DEV + SCORED):
        raise ValueError('Collection roster mismatch')

    def assignment(case_id):
        case, entry = corpus_by_id[case_id], entries[case_id]
        if not entry['eligible'] or entry['case_hash'] != previous.identity(case):
            raise ValueError('The authored attempt changed')
        grade = evaluate(case, sources(case['source']))
        if previous.identity(grade) != entry['baseline_hash']:
            raise ValueError('Baseline reproduction failed')
        prompts = paired_prompts(case, grade)
        prefix = prompts['notice'] + '\nExecution results:\n'
        if not prompts['execution'].startswith(prefix):
            raise ValueError('Prompt prefix mismatch')
        return dict(entry, prompt_hashes={arm:previous.identity(prompts[arm]) for arm in ARMS})

    with ThreadPoolExecutor(max_workers=2) as workers:
        cases = list(workers.map(assignment, DEV+SCORED))
    return dict(scope='registered assignments; no model observations', model='gpt-6-luna',
                eligible_scored=len(SCORED), eligible_development=len(DEV), cases=cases)


def registration(corpus):
    import subprocess
    paths = [ROOT/'assignments.json', ROOT/'protocol.json', ROOT/'public-corpus.json',
             REPORT/'reference-review.json', REPORT/'collection-development.json',
             REPORT/'collection-scored.json', REPORT/'offline-qualification.json', REPORT/'prior-exposure.json',
             REPORT/'qualification-prices.json', REPORT/'replay-rehearsal.json', REPORT/'joined-rehearsal.json']
    paths.extend(ROOT.glob('*.py'))
    # Include the *tracked* dependency trees only; local grading secrets from an
    # earlier study can exist in the custody checkout.
    tracked = subprocess.check_output(['git','-C',str(REPO),'ls-files','-z',
                'studies/financial_source_workflows','studies/failed_proposal_feedback','matched_v2',
                'experiments/feedback-pilot-v1/gateway.py','scripts/run_feedback_pilot.py',
                'experiments/matched-financial-repair-v2/prior-exposure.json','reports/matched-financial-repair-v2/billing-audit.json',
                'scripts/run_feedback_comparison.py','scripts/prepare_feedback_comparison.py',
                'reports/matched-financial-repair-v1/public.json','reports/failed-proposal-feedback-v1',
                'reports/financial-source-workflows-v3/billing.json','reports/financial-source-workflows-v3/closure.json'])
    paths.extend(REPO / path.decode() for path in tracked.split(b'\x00') if path)
    return dict(study_id='authored-failure-feedback-v1', image=IMAGE, corpus_sha256=file_sha(corpus),
                model_observations_at_registration=0,
                files={path.relative_to(REPO).as_posix():file_sha(path) for path in sorted(set(paths))})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('assign','register'))
    parser.add_argument('--corpus', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'assign':
        write_new(ROOT/'assignments.json', assign(load(args.corpus)))
    else:
        write_new(ROOT/'registration.json', registration(args.corpus))
