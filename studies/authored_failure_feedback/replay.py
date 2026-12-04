"""Offline custody capture and public replay. Never dispatches or runs source on host.

Install as studies/authored_failure_feedback/replay.py. Capture requires the
private registered corpus and reads the gateway SQLite ledger in query-only
mode. Public replay uses only closed disclosed action/source/observation records
and the frozen isolated grader, without custody or provider access.
"""
from __future__ import annotations
import argparse
import base64
import copy
import hashlib
import importlib
import json
from pathlib import Path
import sqlite3
import sys

ID = 'authored-failure-feedback-v1'
MODEL = 'gpt-6-luna'
ARMS = ('notice', 'execution')
IDS = ('dev-a', 'dev-b') + tuple(f'{p}{i:02}' for p in 'ab' for i in range(1, 19))

class ReplayError(ValueError):
    pass

def require(ok, code):
    if not ok:
        raise ReplayError(code)

def compact(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)

def identity(value):
    return hashlib.sha256(compact(value).encode()).hexdigest()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, 'duplicate_json_key')
        out[key] = value
    return out

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ReplayError('nonfinite_json')))

def read(path):
    return parse(Path(path).read_bytes())

def scope(case_id):
    return 'development' if case_id in IDS[:2] else 'scored'

def slot(case_id, arm):
    return sha('|'.join((ID, scope(case_id), case_id, MODEL, arm)).encode())[:20]

def load_runtime(study):
    study = Path(study).resolve()
    repo = study.parents[1]
    sys.path[:0] = [str(repo), str(repo/'studies/financial_source_workflows')]
    core = importlib.import_module('studies.authored_failure_feedback.core')
    require(Path(core.__file__).resolve() == study/'core.py', 'runtime_identity')
    independent = importlib.import_module('studies.failed_proposal_feedback.analysis.replay')
    return core, independent

def request(core, prompt):
    return dict(model=MODEL, instructions='Follow the supplied financial code repair workflow.',
                input=[{'role':'user', 'content':prompt}],
                text={'format':core.previous.action_contract.response_format('direct')},
                reasoning={'effort':'low'}, max_output_tokens=2304, store=False,
                stream=False, tools=[], parallel_tool_calls=False, service_tier='default')

def provider_text(record):
    """Decode original completed Responses message, not saved normalized answer."""
    require(isinstance(record.get('raw_response_base64'), str), 'missing_raw_response')
    try:
        raw = base64.b64decode(record['raw_response_base64'], validate=True)
    except (ValueError, TypeError):
        raise ReplayError('raw_response_encoding') from None
    require(sha(raw) == record.get('raw_response_sha256'), 'raw_response_hash')
    body = parse(raw)
    require(isinstance(body, dict) and body.get('model') == MODEL and body.get('status') == 'completed', 'invalid_provider_answer')
    output = body.get('output')
    require(isinstance(output, list), 'invalid_provider_answer')
    messages = [item for item in output if isinstance(item, dict) and item.get('type') == 'message']
    require(len(messages) == 1 and messages[0].get('role') == 'assistant' and messages[0].get('status') == 'completed', 'invalid_provider_answer')
    content = messages[0].get('content')
    require(isinstance(content, list) and len(content) == 1 and content[0].get('type') == 'output_text'
            and isinstance(content[0].get('text'), str) and bool(content[0]['text']), 'invalid_provider_answer')
    return content[0]['text']

def reconstruct(independent, raw, before):
    try:
        action = independent.decode_answer(raw)
        files = independent.apply_action(action, before)
        return action, files, action['action']
    except independent.ReplayError as exc:
        status = str(exc)
        return None, None, 'inapplicable_edit' if status == 'inapplicable_edit' else 'invalid_action'

def corpus_check(corpus):
    require(isinstance(corpus, list) and len(corpus) == len(IDS), 'corpus_roster')
    require({row['id'] for row in corpus} == set(IDS), 'corpus_roster')
    require(len({row['source'] for row in corpus}) == len(IDS), 'duplicate_source')
    from collections import Counter
    families = Counter(row['family'] for row in corpus if scope(row['id']) == 'scored')
    require(len(families) == 12 and set(families.values()) == {3}, 'family_roster')
    return {row['id']: row for row in corpus}

def verify_registration(study, corpus_path, closure, header, mock):
    registration = read(study/'registration.json')
    require(registration.get('study_id') == ID, 'registration_study')
    pin = sha((study/'registration.json').read_bytes())
    require(pin == closure.get('registration') == header.get('registration_sha256'), 'registration_binding')
    require(sha(Path(corpus_path).read_bytes()) == registration.get('corpus_sha256'), 'corpus_binding')
    repo = study.parents[1]
    for name, expected in registration['files'].items():
        path = Path(name)
        require(not path.is_absolute() and '..' not in path.parts, 'registration_path')
        require(not (repo/path).is_symlink() and sha((repo/path).read_bytes()) == expected, 'registered_file_changed')
    return pin, registration

def capture(study, vault, corpus_path, *, allow_mock=False, assess=None):
    """Return closed sanitized evidence; discrepancies block a clean audit claim."""
    study, vault = Path(study).resolve(), Path(vault).resolve()
    core, independent = load_runtime(study)
    assess = core.evaluate if assess is None else assess
    closure = read(vault/'closure.json')
    require(closure.get('status') in ('complete', 'stopped'), 'campaign_not_closed')
    corpus = corpus_check(read(corpus_path))
    connection = sqlite3.connect((vault/'gateway/gateway.sqlite3').as_uri()+'?mode=ro', uri=True)
    try:
        connection.execute('PRAGMA query_only=ON')
        connection.execute('BEGIN')
        header = parse(connection.execute('SELECT identity FROM header WHERE singleton=1').fetchone()[0])
        sql = connection.execute('SELECT rowid,model,assignment,turn,state,reserved,settled,counted,request,record FROM calls ORDER BY rowid').fetchall()
    finally:
        connection.close()
    require(header.get('schema') == 'authored-failure-provider/v1', 'ledger_schema')
    require(header.get('mode') in ('live','offline_mock'), 'ledger_mode')
    fixture = header.get('mode') == 'offline_mock'
    require(not fixture or allow_mock, 'mock_override_required')
    pin, registration = verify_registration(study, corpus_path, closure, header, fixture)
    require(registration['image'] == core.IMAGE, 'image_binding')
    assignments = read(study/'assignments.json')['cases'] if (study/'assignments.json').exists() else None
    require(assignments is not None or fixture, 'missing_registered_assignments')
    if assignments is not None:
        require([row['id'] for row in assignments] == list(IDS), 'assignment_roster')
        assignments = {row['id']:row for row in assignments}
        for case_id in IDS:
            require(assignments[case_id]['case_hash'] == identity(corpus[case_id]) and assignments[case_id]['eligible'] is True, 'registered_case_identity')
    registered = {slot(case_id, arm):(case_id, arm) for case_id in IDS for arm in ARMS}
    indexed = {}
    issues = []
    def issue(code, case_id=None, arm=None):
        issues.append(dict(code=code, **({'id':case_id} if case_id else {}), **({'arm':arm} if arm else {})))
    for order, model, assignment, turn, state, reserved, settled, counted, raw_request, raw_record in sql:
        require(model == MODEL and assignment in registered and turn == 1, 'unregistered_or_repeated_dispatch')
        coordinate = registered[assignment]
        require(coordinate not in indexed, 'duplicate_dispatch')
        record = parse(raw_record)
        require(record.get('mode') == header['mode'], 'record_mode')
        require((record.get('model'),record.get('assignment'),record.get('turn'),record.get('state')) == (model,assignment,turn,state), 'ledger_record_identity')
        if record.get('reserved_nanousd') != reserved or record.get('settled_nanousd') != settled or record.get('counted_input') != counted:
            issue('ledger_accounting_columns', *coordinate)
        encoded = raw_request.encode() if isinstance(raw_request, str) else raw_request
        require(sha(encoded) == record.get('request_sha256'), 'request_digest')
        require((record.get('scope'), record.get('case_id'), record.get('phase')) == (scope(coordinate[0]), *coordinate), 'ledger_slot_components')
        indexed[coordinate] = (order, parse(raw_request), record)
    records = [entry[2] for entry in indexed.values()]
    generation_count = sum(record.get('generation_dispatched') is True for record in records)
    ledger = closure.get('ledger', {})
    if ledger.get('calls_reserved') != len(sql):
        issue('closure_call_inventory')
    if ledger.get('settled_nanousd') != sum(record.get('settled_nanousd') or 0 for record in records):
        issue('closure_settlement_inventory')
    if ledger.get('held_nanousd') != sum(record['reserved_nanousd'] for record in records if record.get('settled_nanousd') is None):
        issue('closure_hold_inventory')
    result = dict(schema='authored-failure-public-replay/v1', study_id=ID,
                  data_kind='synthetic_fixture' if fixture else 'saved_measurements' if generation_count else 'not_run',
                  generation_count=generation_count, closed_complete=closure['status']=='complete',
                  closure_status=closure['status'], registration_sha256=pin,
                  corpus_sha256=registration['corpus_sha256'], image=core.IMAGE,
                  registration_files=registration['files'], cases=[], evidence=[], audit_issues=issues,
                  privacy='No provider identifiers, SQL keys, raw replies, private paths, withheld unevaluated witnesses or corrected source. Closed evaluated financial references and parsed actions are disclosed.')
    expected_final_paths = set()
    for case_id in IDS:
        case = corpus[case_id]
        touched = any((case_id, arm) in indexed for arm in ARMS)
        if not touched:
            result['cases'].append(dict(id=case_id, family=case['family'], scope=scope(case_id), baseline=None, notice=None, execution=None))
            result['evidence'].append(dict(id=case_id, title=None, contract=None, source_files=None, source_sha256=None, arms=None))
            for arm in ARMS:
                name = f'{case_id}-{arm}.json'
                expected_final_paths.add(name)
                if (vault/'answers'/name).exists():
                    issue('final_without_dispatch', case_id, arm)
            continue
        before = core.sources(case['source'])
        baseline = assess(case, before)
        require(core.eligible(baseline), 'ineligible_registered_baseline')
        prompts = core.paired_prompts(case, baseline)
        if assignments is not None:
            binding = assignments[case_id]
            require(binding['baseline_hash'] == identity(baseline) and binding['attempted_source_hash'] == identity(before), 'registered_baseline_identity')
            require(binding['prompt_hashes'] == {arm:identity(prompts[arm]) for arm in ARMS}, 'registered_prompt_identity')
        row = dict(id=case_id, family=case['family'], scope=scope(case_id), baseline=baseline, notice=None, execution=None)
        evidence = dict(id=case_id, title=case['title'], contract=case['contract'],
                        source_files=before, source_sha256=identity(before), arms={})
        for arm in ARMS:
            path = vault/'answers'/f'{case_id}-{arm}.json'
            expected_final_paths.add(path.name)
            saved = read(path) if path.exists() else None
            entry = indexed.get((case_id, arm))
            item = dict(status='not_run', generation_dispatched=False, answer_available=False,
                        scope=scope(case_id), arm=arm, slot_identity_verified=False,
                        prompt_sha256=identity(prompts[arm]), action=None, files=None, raw_text_sha256=None)
            evidence['arms'][arm] = item
            if entry is None:
                if saved is not None:
                    issue('final_without_dispatch', case_id, arm)
                continue
            order, actual_request, record = entry
            item.update(status=record['state'], slot_identity_verified=True, generation_dispatched=record.get('generation_dispatched') is True)
            if actual_request != request(core, prompts[arm]):
                issue('request_or_feedback_mismatch', case_id, arm)
            if record['state'] == 'complete':
                try:
                    raw = provider_text(record)
                except ReplayError as exc:
                    if str(exc) != 'invalid_provider_answer':
                        raise
                    raw = None
                    issue('completed_invalid_provider_answer', case_id, arm)
                if raw is not None:
                    item['answer_available'] = True
                    item['raw_text_sha256'] = sha(raw.encode())
                    if record.get('answer') != raw:
                        issue('normalized_answer_mismatch', case_id, arm)
                    action, files, status = reconstruct(independent, raw, before)
                    item.update(action=action, files=files, status=status)
                    grade = assess(case, files) if files is not None else dict(status=status, whole_correct=None, rows=[])
                    row[arm] = grade
                else:
                    row[arm] = dict(status='invalid_provider_answer', whole_correct=None, rows=[])
            elif record['state'] == 'invalid_response':
                # Original raw-body integrity remains checked even for a rejected response.
                if record.get('raw_response_base64') is not None:
                    body = base64.b64decode(record['raw_response_base64'], validate=True)
                    require(sha(body) == record.get('raw_response_sha256'), 'raw_response_hash')
                row[arm] = dict(status='invalid_provider_answer', whole_correct=None, rows=[])
            if saved is None:
                issue('dispatch_without_final', case_id, arm)
            else:
                expected = dict(id=case_id, arm=arm, source_sha256=identity(before),
                                prompt_sha256=identity(prompts[arm]), raw_sha256=item['raw_text_sha256'],
                                grade=row[arm], files_sha256=identity(item['files']) if item['files'] is not None else None)
                for key, wanted in expected.items():
                    if saved.get(key) != wanted:
                        issue('saved_'+key+'_mismatch', case_id, arm)
                if saved.get('status') != (row[arm] or {}).get('status'):
                    issue('saved_status_mismatch', case_id, arm)
        result['cases'].append(row)
        result['evidence'].append(evidence)
    for path in (vault/'answers').glob('*.json'):
        require(path.name in expected_final_paths, 'unregistered_final')
    development_ok = all(row[arm] is not None and row[arm].get('whole_correct') is not None
                         for row in result['cases'][:2] for arm in ARMS)
    if any(scope(case_id)=='scored' for case_id, _ in indexed) and not development_ok:
        issue('scored_before_evaluable_development')
    if closure['status']=='complete' and not development_ok:
        issue('complete_without_evaluable_development')
    actual_order = [registered[assignment] for _, _, assignment, *_ in sql]
    expected_order = []
    for group in ('development', 'scored'):
        for index, case_id in enumerate(i for i in IDS if scope(i)==group):
            arms = ARMS if index % 2 == 0 else ARMS[::-1]
            expected_order.extend((case_id, arm) for arm in arms)
    if actual_order != expected_order[:len(actual_order)]:
        issue('counterbalanced_order_mismatch')
    if closure['status'] == 'complete' and len(sql) != 76:
        issue('complete_roster_missing_dispatches')
    terminal = closure.get('terminal_answers')
    if terminal is not None and terminal != sum((vault/'answers'/name).exists() for name in expected_final_paths):
        issue('closure_final_inventory')
    result['audit_passed'] = not issues
    result['closed_complete'] = closure['status'] == 'complete' and len(sql) == 76 and not issues
    result['analysis_ready'] = all(row['baseline'] is not None for row in result['cases'])
    return result


def public_replay(study, result, *, assess=None):
    """Re-execute disclosed sources with frozen isolated grader, never custody."""
    core, independent = load_runtime(study)
    assess = core.evaluate if assess is None else assess
    require(result['schema']=='authored-failure-public-replay/v1' and result['study_id']==ID, 'capture_identity')
    require(result['image']==core.IMAGE, 'image_binding')
    for name, expected in result['registration_files'].items():
        path = Path(name)
        require(not path.is_absolute() and '..' not in path.parts, 'registration_path')
        require(sha((Path(study).resolve().parents[1]/path).read_bytes())==expected, 'registered_file_changed')
    require([row['id'] for row in result['cases']]==list(IDS), 'capture_roster')
    require([item['id'] for item in result['evidence']]==list(IDS), 'evidence_roster')
    for row, item in zip(result['cases'], result['evidence'], strict=True):
        case_id = row['id']
        require(row['scope']==scope(case_id), 'capture_scope')
        before = item['source_files']
        if row['baseline'] is None:
            require(before is None and item['arms'] is None and row['notice'] is None and row['execution'] is None, 'untouched_case_disclosure')
            continue
        require(identity(before)==item['source_sha256'], 'public_source_hash')
        baseline = row['baseline']
        case = dict(id=case_id, title=item['title'], contract=item['contract'], source=before['finproj/core.py'])
        for group in ('public','withheld'):
            case[group] = [dict(input=r['inputs'],expected=r['expected']) for r in baseline['rows'] if r['group']==group]
        require(assess(case,before)==baseline and core.eligible(baseline), 'public_baseline_grade')
        for arm in ARMS:
            evidence = item['arms'][arm]
            require(evidence['prompt_sha256']==identity(core.paired_prompts(case,baseline)[arm]), 'public_prompt_hash')
            if evidence['action'] is None:
                require(evidence['files'] is None and (row[arm] is None or row[arm]['whole_correct'] is None), 'public_missing_action')
                continue
            files = independent.apply_action(evidence['action'], before)
            require(files==evidence['files'], 'public_action_source')
            require(assess(case, files)==row[arm], 'public_final_grade')
    return dict(schema='authored-failure-replay-check/v1', passed=True,
                cases=len(result['cases']), generation_count=result['generation_count'],
                data_kind=result['data_kind'], provider_calls=0, candidate_execution='pinned_offline_container')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('capture','replay'))
    parser.add_argument('--study', default=str(Path(__file__).resolve().parent))
    parser.add_argument('--vault')
    parser.add_argument('--corpus')
    parser.add_argument('--input')
    parser.add_argument('--output', required=True)
    parser.add_argument('--allow-mock', action='store_true')
    args = parser.parse_args()
    if args.command=='capture':
        require(args.vault and args.corpus, 'capture_requires_vault_and_corpus')
        value = capture(args.study,args.vault,args.corpus,allow_mock=args.allow_mock)
    else:
        require(args.input, 'replay_requires_input')
        value = public_replay(args.study,read(args.input))
    with Path(args.output).open('x') as output:
        output.write(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print(json.dumps({key:value[key] for key in ('data_kind','generation_count') if key in value},sort_keys=True))
    if value.get('audit_passed') is False:
        raise SystemExit(1)

if __name__=='__main__':
    main()
