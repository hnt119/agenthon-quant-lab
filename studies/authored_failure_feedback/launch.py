"""Run the frozen failure corpus once. Status and registration checks perform no inference."""
import argparse
import fcntl
import hashlib
import os
import subprocess
from pathlib import Path

from .core import ARMS, DEV, SCORED, IMAGE, MODEL, REPO, ROOT
from .core import decode_and_grade, evaluate, file_sha, load, paired_prompts, previous, sources, write_new

PARENT = Path.home() / '.local/share/agenthon-quant-lab'
STUDY = 'authored-failure-feedback-v1'
VAULT = PARENT / STUDY
CORPUS = PARENT / 'custody' / STUDY / 'attempts.json'
REGISTER = ROOT / 'registration.json'


def checked_inputs(registration_sha256, corpus):
    if not registration_sha256 or file_sha(REGISTER) != registration_sha256:
        raise ValueError('Registration digest mismatch')
    reg = load(REGISTER)
    if reg['study_id'] != STUDY or reg['image'] != IMAGE or file_sha(corpus) != reg['corpus_sha256']:
        raise ValueError('Corpus or image differs from registration')
    for filename, expected in reg['files'].items():
        path = REPO / filename
        if path.is_symlink() or file_sha(path) != expected:
            raise ValueError('Registered file changed: ' + filename)
    cases = {c['id']:c for c in load(corpus)}
    assignments = load(ROOT/'assignments.json')['cases']
    if tuple(row['id'] for row in assignments) != DEV + SCORED or set(cases) != set(DEV + SCORED):
        raise ValueError('Unexpected roster')
    for row in assignments:
        if previous.identity(cases[row['id']]) != row['case_hash'] or not row['eligible']:
            raise ValueError('Ineligible or changed registered case')
    subprocess.run(['docker','image','inspect',IMAGE,'--format','{{.Id}}'], check=True, timeout=20,
                   stdout=subprocess.DEVNULL)
    return cases, {r['id']:r for r in assignments}


def run_roster(gateway, cases_by_id, records_by_id, vault):
    from .gateway import GatewayStop
    from .policy import slot_id

    directory = Path(vault) / 'answers'
    directory.mkdir(mode=0o700, exist_ok=False)
    count = 0
    for scope, ids in [('development', DEV), ('scored', SCORED)]:
        development_evaluable = True
        for index, case_id in enumerate(ids):
            case, record = cases_by_id[case_id], records_by_id[case_id]
            files = sources(case['source'])
            baseline = evaluate(case, files)
            if previous.identity(baseline) != record['baseline_hash']:
                raise ValueError('Baseline grade differs from frozen collection')
            prompts = paired_prompts(case, baseline)
            if {a:previous.identity(p) for a,p in prompts.items()} != record['prompt_hashes']:
                raise ValueError('Prompt differs from frozen assignment')
            for arm in (ARMS if index % 2 == 0 else tuple(reversed(ARMS))):
                raw_hash = None
                try:
                    text = gateway.call(MODEL, slot_id(scope, case_id, MODEL, arm), 1, prompts[arm])
                except GatewayStop as failure:
                    if (getattr(failure, 'record', None) or {}).get('state') != 'invalid_response':
                        raise
                    grade = dict(status='invalid_provider_answer', rows=[], whole_correct=None)
                    after = None
                else:
                    raw_hash = hashlib.sha256(text.encode()).hexdigest()
                    grade, after = decode_and_grade(case, text)
                write_new(directory / f'{case_id}-{arm}.json', dict(
                    id=case_id, arm=arm, source_sha256=previous.identity(files),
                    prompt_sha256=record['prompt_hashes'][arm], raw_sha256=raw_hash,
                    status=grade['status'], grade=grade, files_sha256=previous.identity(after) if after is not None else None,
                ))
                count += 1
                if scope == 'development' and grade['whole_correct'] is None:
                    development_evaluable = False
            print(scope, case_id, 'both answers recorded', flush=True)
        if scope == 'development' and not development_evaluable:
            raise ValueError('Development produced an unevaluable answer; scored phase unopened')
    return count


def launch(args):
    with (CORPUS.parent/'launcher.lock').open('a') as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another launcher holds this campaign lock') from None
        return start_locked(args)


def start_locked(args):
    from . import gateway as provider
    from .safety import build_gateway
    if args.cumulative_usd != '20':
        raise ValueError('Expected the registered cumulative ceiling of 20 USD')
    if any((VAULT / name).exists() for name in ('gateway', 'answers', 'closure.json')):
        raise ValueError('Campaign directory already exists. Inspect status; no redispatch.')
    cases, records = checked_inputs(args.registration_sha256, args.corpus)
    # Price and credential checks precede the once-only gateway claim.
    os.umask(0o077)
    gateway = build_gateway(VAULT, args.registration_sha256, repo=REPO)
    status, reason = 'stopped', 'interrupted'
    try:
        run_roster(gateway, cases, records, VAULT)
        status, reason = 'complete', None
    except (Exception, KeyboardInterrupt) as failure:
        reason = str(failure)[:160] if isinstance(failure, ValueError) else type(failure).__name__
    finally:
        try:
            gateway.finalize(status)
        except provider.GatewayStop as failure:
            status, reason = 'stopped', str(failure)[:160]
            gateway.finalize(status)
        try:
            closure = dict(status=status, reason=reason, registration=args.registration_sha256,
                           ledger=gateway.totals(), terminal_answers=len(list((VAULT/'answers').glob('*.json'))))
            write_new(VAULT/'closure.json', closure)
            print(status, reason or '', closure['terminal_answers'], 'terminal answers')
        finally:
            gateway.close()
    return 0 if status == 'complete' else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('check','run','status'))
    parser.add_argument('--registration-sha256')
    parser.add_argument('--cumulative-usd')
    parser.add_argument('--corpus', type=Path, default=CORPUS)
    args = parser.parse_args()
    if args.command == 'status':
        print(load(VAULT/'closure.json') if (VAULT/'closure.json').exists()
              else 'opened without closure' if (VAULT/'gateway').exists() else 'not started')
    elif args.command == 'check':
        checked_inputs(args.registration_sha256, args.corpus)
        print('Frozen sources, private corpus, assignments and image verified. No model requests.')
    else:
        return launch(args)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
