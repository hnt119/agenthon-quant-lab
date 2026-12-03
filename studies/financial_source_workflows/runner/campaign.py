"""Durable one-attempt assignment scheduler for controlled source workflows."""
from __future__ import annotations
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import random
import tempfile

METHODS = ('direct', 'react', 'self_debugging', 'swe_agent_official')
MODELS = ('gpt-6-luna', 'gpt-6.2-sol')
ROOT = Path(__file__).resolve().parent.parent

class LocalBudgetStop(BaseException):
    """A known local ceiling stopped admission without a provider retry."""


class DispatchUncertain(BaseException):
    """Never consumed by a method adapter's ordinary exception handler."""


def now():
    return datetime.now(timezone.utc).isoformat()


def plain(value):
    if is_dataclass(value):
        return plain(asdict(value))
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    if hasattr(value, 'model_dump'):
        return plain(value.model_dump(mode='json'))
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError('Unsupported record type: ' + type(value).__name__)


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(plain(value), indent=2, sort_keys=True, allow_nan=False) + '\n'
    fd, tmp = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def build_plan(benchmark=ROOT / 'benchmark', development=ROOT / 'development', *,
               models=MODELS, seed=20261203, amended=False, final=False):
    """Private plan. Starting truth is orchestration-only, never model input."""
    if amended and final:
        raise ValueError('Choose a single registered operational version')
    project_id, family = 'development-amortizing-loan', 'amortizing_loan'
    fixture = ROOT / 'development'
    if amended:
        project_id, family = 'development-merchant-discount-v2', 'merchant_discount'
        fixture = ROOT / 'amendment' / 'development_discount'
    if final:
        project_id, family = 'development-term-deposit-withholding-v3', 'term_deposit_withholding'
        fixture = ROOT / 'final_wire' / 'development_deposit'
    if Path(development) == ROOT / 'development':
        development = fixture
    benchmark, development = Path(benchmark), Path(development)
    manifest = json.loads((benchmark / 'private_manifest.json').read_text())
    if len(manifest['projects']) != 12 or len(set(models)) != 2:
        raise ValueError('Expected exactly twelve scored projects and two distinct models')
    projects = []
    for project in manifest['projects']:
        projects.append({'project_id': project['project_id'], 'family': project['family'],
                         'project_dir': str((benchmark / project['workspace']).resolve()),
                         'clean': project['starting_status'] == 'correct', 'scope': 'scored'})
    projects.append({'project_id': project_id,
                     'family': family,
                     'project_dir': str(development.resolve()), 'clean': False, 'scope': 'development'})
    assignments = []
    for project in sorted(projects, key=lambda p: p['project_id']):
        for model in models:
            for method in METHODS:
                row = dict(project, model=model, method=method)
                key = '|'.join((row['scope'], row['project_id'], model, method))
                row['assignment_id'] = hashlib.sha256(key.encode()).hexdigest()[:20]
                assignments.append(row)
    scored = [row for row in assignments if row['scope'] == 'scored']
    smoke = [row for row in assignments if row['scope'] == 'development']
    rng = random.Random(seed)
    rng.shuffle(scored)
    rng.shuffle(smoke)
    return {'schema_version': 1, 'seed': seed, 'models': list(models), 'methods': list(METHODS),
            'scored_assignments': scored, 'development_assignments': smoke,
            'development_policy': 'Operational smoke only; excluded from scores and selection.'}


def write_plan(path, **kwargs):
    plan = build_plan(**kwargs)
    if Path(path).exists():
        raise FileExistsError('Never overwrite an existing campaign plan')
    save(path, plan)
    return plan


def public_assignment(assignment):
    return {k: assignment[k] for k in ('assignment_id', 'project_id', 'scope', 'model', 'method')}


def public_task(project):
    """Public contract plus protected examples, with no scored truth or siblings."""
    project = Path(project)
    return '\n\n'.join('--- ' + name + ' ---\n' + (project / name).read_text()
                         for name in ('README.md', 'case_spec.json', 'tests/test_examples.py'))


def native_prompt(messages, tools):
    return json.dumps({'mode': 'official_swe_agent_native_messages',
        'instruction': 'Respond with exactly one JSON object: {"message": string, "tool_calls": list}. '
                       'Use the provided native tool schemas. tool_calls entries must be standard '
                       'OpenAI function-call objects with id, type="function", function.name and '
                       'function.arguments as a JSON string. Do not wrap the JSON in markdown.',
        'messages': plain(messages), 'tools': plain(tools)}, sort_keys=True)


def decode_native(text):
    value = json.loads(text)
    if not isinstance(value, dict) or set(value) - {'message', 'tool_calls'}:
        raise ValueError('Invalid native response envelope')
    message, calls = value.get('message', ''), value.get('tool_calls', [])
    if not isinstance(message, str) or not isinstance(calls, list):
        raise ValueError('Invalid native response fields')
    for call in calls:
        if not isinstance(call, dict) or not isinstance(call.get('id'), str) or call.get('type') != 'function':
            raise ValueError('Invalid native tool call')
        function = call.get('function')
        if not isinstance(function, dict) or not isinstance(function.get('name'), str) or not isinstance(function.get('arguments'), str):
            raise ValueError('Invalid native function fields')
    return {'message': message, 'tool_calls': calls}



class TrackedWorkspace:
    """Count only model-requested capability invocations, excluding grading."""
    def __init__(self, workspace, events, record_path):
        self.workspace, self.events, self.record_path = workspace, events, record_path
    def invoke(self, kind, callback, *, argv=None):
        event = {'kind':kind, 'started_at':now()}
        if argv is not None:
            event['argv'] = list(argv)
        self.events.append(event)
        save(self.record_path,self.events)
        before = self.workspace.snapshot()
        try:
            value = callback()
            event.update(outcome='returned', changed=self.workspace.snapshot()!=before)
            return value
        except BaseException as exc:
            event.update(outcome='error', error_type=type(exc).__name__)
            raise
        finally:
            event['ended_at']=now()
            save(self.record_path,self.events)
    def inspect(self,path,files):
        return self.invoke('inspect',lambda:self.workspace.inspect(path,files))
    def test(self,files):
        return self.invoke('test',lambda:self.workspace.test(files))
    def snapshot(self):
        return self.workspace.snapshot()
    def native_editor(self,argv):
        kind='inspect' if len(argv)>1 and argv[1]=='view' else 'edit'
        return self.invoke(kind,lambda:self.workspace.native_editor(argv),argv=argv)


def run_assignment(assignment, output_root, gateway, workspace_factory, image, *,
                   budgets=None, native_bridge=None, amended=False, final=False):
    """Run exactly once; caller supplies qualified isolation and dispatch.

    Any preexisting assignment directory is a hard no-repeat boundary. A stale
    running state is converted to unknown without dispatch. No scheduler retry,
    assignment resume, automatic next assignment, live gateway construction,
    native installation, or Docker launch is implemented here.
    """
    from methods import Budgets, run_method
    if amended and final:
        raise ValueError('Choose a single registered operational version')
    budgets = budgets or Budgets(max_calls=6)
    scope = assignment['scope']
    if scope not in ('scored', 'development') or assignment['method'] not in METHODS:
        raise ValueError('Invalid assignment scope or method')
    assignment_id = assignment['assignment_id']
    if not isinstance(assignment_id, str) or len(assignment_id) != 20 or not all(c in '0123456789abcdef' for c in assignment_id):
        raise ValueError('Invalid assignment identifier')
    directory = Path(output_root) / scope / assignment_id
    try:
        directory.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        state_path = directory / 'state.json'
        if state_path.exists():
            previous = json.loads(state_path.read_text())
            if previous.get('status') == 'running':
                previous.update(status='unknown', stop_reason='interrupted_no_resume', ended_at=now())
                save(state_path, previous)
        raise FileExistsError('Assignment already exists; it will never be repeated')
    state = {'schema_version': 1, 'assignment': public_assignment(assignment),
             'status': 'running', 'started_at': now(), 'requests': 0, 'responses': 0,
             'method_turns': 0, 'final_available': False, 'operational_only': scope == 'development'}
    save(directory / 'state.json', state)
    task = None
    workspace = None
    record = None
    baseline_grade = final_grade = None
    tool_calls = 0
    tool_events = []
    requests = []
    def finish(files, record, final, stop_reason):
        nonlocal final_grade
        save(directory / 'method_record.json', record)
        save(directory / 'final_files.json', files)
        # Grade retained last files independently even when no final was produced;
        # eligibility below prevents scoring a missing answer as preservation.
        visible = workspace.test(files)
        visible_pass = getattr(visible, 'passed', None) is True
        save(directory / 'final_visible_tests.json', {'passed': getattr(visible, 'passed', None),
                                                     'text': getattr(visible, 'text', str(visible))})
        if scope == 'scored':
            grade = workspace.grade(assignment['family'], files, clean=assignment['clean'])
            final_grade = dict(grade) if final else None
            if final_grade is not None:
                final_grade['all_pass'] = grade.get('all_pass') is True and visible_pass
                final_grade['visible_pass'] = visible_pass
                if assignment['clean']:
                    final_grade['clean_preservation_pass'] = final_grade['all_pass']
        else:
            grade = None
            # Development measures operation only; it has no scored hidden family.
            final_grade = None
        save(directory / 'grade.json', {'independent_economic_grade': grade,
                                      'final_grade': final_grade, 'visible_pass': visible_pass,
                                      'eligible_final': final, 'operational_only': scope == 'development'})
        state.update(status='completed' if final else 'unanswered', final_available=final,
                     stop_reason=stop_reason, ended_at=now())
    def dispatch(turn, prompt):
        if sum(r['prompt_chars'] for r in requests) + len(prompt) > budgets.max_input_chars:
            raise LocalBudgetStop('cumulative_input_chars')
        number = len(requests) + 1
        if number > budgets.max_calls:
            raise LocalBudgetStop('request_cap')
        entry = {'request_number': number, 'method_turn': turn, 'started_at': now(),
                 'status': 'dispatched', 'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest(),
                 'prompt_chars': len(prompt)}
        requests.append(entry)
        state['method_turns'] = max(state['method_turns'], turn)
        request_file = directory / 'requests' / f'{number:03d}.json'
        save(request_file, dict(entry, prompt=prompt))
        state['requests'] = number
        save(directory / 'state.json', state)
        try:
            raw = gateway.call(assignment['model'], assignment_id, turn, prompt)
            if not isinstance(raw, str):
                raise TypeError('Gateway did not return text')
        except BaseException as exc:
            entry.update(status='unknown', ended_at=now(), error_type=type(exc).__name__)
            save(request_file, dict(entry, prompt=prompt))
            raise DispatchUncertain(type(exc).__name__) from None
        entry.update(status='answered', ended_at=now(), response_chars=len(raw),
                     response_sha256=hashlib.sha256(raw.encode()).hexdigest())
        state['responses'] += 1
        save(request_file, dict(entry, prompt=prompt, response=raw))
        save(directory / 'state.json', state)
        if len(raw) > budgets.max_output_chars or sum(r.get('response_chars', 0) for r in requests) > budgets.max_total_output_chars:
            raise LocalBudgetStop('response_output_chars')
        return raw
    try:
        task = public_task(assignment['project_dir'])
        save(directory / 'task.json', {'public_task': task, 'budgets': budgets})
        workspace = workspace_factory(Path(assignment['project_dir']), image)
        tracked = TrackedWorkspace(workspace,tool_events,directory/'workspace_tool_events.json')
        initial = dict(workspace.files)
        save(directory / 'initial_files.json', initial)
        if scope == 'scored':
            baseline_grade = workspace.grade(assignment['family'], initial, clean=assignment['clean'])
            save(directory / 'baseline_grade.json', baseline_grade)
        if assignment['method'] == 'swe_agent_official':
            if native_bridge is None:
                native_bridge = importlib.import_module('official_bridge')
            native_turn = 0
            def callback(messages, tools):
                nonlocal native_turn
                native_turn += 1
                # Raw native messages/schemas are retained before serialization.
                save(directory / 'native_inputs' / f'{native_turn:03d}.json',
                     {'messages': messages, 'tools': tools})
                if amended or final:
                    from amendment.native_contract import native_prompt as amended_native_prompt
                    from amendment.native_contract import decode_native as amended_decode_native
                    return amended_decode_native(dispatch(native_turn, amended_native_prompt(messages, tools)), turn=native_turn)
                return decode_native(dispatch(native_turn, native_prompt(messages, tools)))
            record = native_bridge.run(callback, native_bridge.workspace_backend(tracked),
                workspace.snapshot, task + '\n\nEditable initial sources:\n' + json.dumps(initial, sort_keys=True), directory / 'native', max_calls=budgets.max_calls)
            files = dict(workspace.snapshot())
            state['native_queries'] = native_turn
            state['method_turns'] = len(record.get('trajectory', []))
            info = plain(record.get('info', {}))
            # Native error auto-submission cannot count as an intentional final.
            normal_cap = info.get('exit_status') == 'exit_cost' and len(requests) == budgets.max_calls and all(r['status']=='answered' for r in requests)
            retained_edit = any(e['kind']=='edit' and e.get('changed') and e.get('outcome')=='returned' for e in tool_events)
            eligible = info.get('exit_status') == 'submitted' or (normal_cap and retained_edit)
            stop_reason = str(info.get('exit_status', 'native_no_submission'))
        else:
            method = assignment['method']
            def request_action(request):
                if not final:
                    return dispatch(request.turn, request.prompt)
                from final_wire.action_contract import prompt_for_wire, decode_text
                raw = dispatch(request.turn, prompt_for_wire(request.prompt, method))
                return decode_text(raw, method)
            record = run_method(method, initial, request_action, tracked, budgets, task=task)
            files = dict(record.files)
            state['method_turns'] = len(record.attempts)
            eligible = any(a.outcome in ('proposal_accepted', 'kept_current_files', 'finished') for a in record.attempts)
            stop_reason = record.stop_reason
        finish(files, record, eligible, stop_reason)
    except LocalBudgetStop as exc:
        retained_edit = any(e['kind']=='edit' and e.get('changed') and e.get('outcome')=='returned' for e in tool_events)
        if assignment['method']=='swe_agent_official' and retained_edit:
            try:
                finish(dict(workspace.snapshot()), {'local_budget':str(exc)}, True, 'normal_local_budget_retained_edit')
            except Exception as failure:
                state.update(status='failed', stop_reason='final_grading_error_no_retry',error_type=type(failure).__name__,ended_at=now())
        else:
            state.update(status='unanswered', stop_reason='local_budget_no_retry',
                         error_type=str(exc), ended_at=now())
    except DispatchUncertain as exc:
        state.update(status='unknown', stop_reason='dispatch_uncertain_no_retry',
                     error_type=str(exc), ended_at=now())
    except Exception as exc:
        state.update(status='failed', stop_reason='orchestration_error_no_retry',
                     error_type=type(exc).__name__, ended_at=now())
    finally:
        if workspace is not None and not (directory / 'final_files.json').exists():
            try:
                save(directory / 'last_observed_files.json', workspace.snapshot())
            except Exception:
                pass
        tool_calls = len(tool_events)
        state['tool_calls'] = tool_calls
        state['requests'] = len(requests)
        state['responses'] = sum(r['status'] == 'answered' for r in requests)
        state['unknown_requests'] = sum(r['status'] == 'unknown' for r in requests)
        ledger = []
        if hasattr(gateway, 'records'):
            ledger = [r for r in gateway.records() if r.get('assignment') == assignment_id
                      and r.get('model') == assignment['model']]
        safe_keys = ('turn', 'state', 'settled_nanousd', 'reserved_nanousd',
                     'usage_known', 'generation_dispatched', 'generation_latency_seconds',
                     'counted_input', 'usage', 'response_status', 'failure_kind')
        safe_ledger = [{k:r.get(k) for k in safe_keys} for r in ledger]
        known_cost = sum(r['settled_nanousd'] for r in ledger if r.get('settled_nanousd') is not None)
        complete_cost = bool(ledger) and len(ledger) == len(requests) and all(r.get('settled_nanousd') is not None for r in ledger)
        held = sum(r.get('reserved_nanousd', 0) for r in ledger if r.get('settled_nanousd') is None) if ledger else None
        timed = [r['generation_latency_seconds'] for r in ledger if r.get('generation_dispatched') and r.get('generation_latency_seconds') is not None]
        dispatched = sum(bool(r.get('generation_dispatched')) for r in ledger)
        latency = sum(timed) if dispatched and len(timed) == dispatched else None
        state['dispatch_outcome'] = 'no_gateway_record' if not ledger else 'generation_complete'
        if ledger:
            last = ledger[-1]
            state['failure_kind'] = last.get('failure_kind')
            if last.get('state') == 'unsent':
                state.update(dispatch_outcome='confirmed_unsent',status='unanswered',stop_reason='confirmed_unsent_no_retry')
            elif last.get('state') == 'invalid_response':
                state.update(dispatch_outcome='generated_invalid_response',status='unanswered',stop_reason='invalid_provider_response_no_retry')
            elif last.get('state') != 'complete':
                state['dispatch_outcome']='uncertain_request'
        state['observed_generation_requests'] = dispatched if ledger else None
        save(directory / 'gateway_accounting.json', {'records':safe_ledger,
             'settled_known_nanousd':known_cost if ledger else None,
             'all_costs_settled':complete_cost, 'held_nanousd':held,
             'generation_requests':dispatched if ledger else None,
             'timed_generation_requests':len(timed) if ledger else None,
             'total_generation_latency_seconds':latency})
        save(directory / 'request_summary.json', {'requests': requests,
             'cost_source': 'Common gateway ledger only; native default statistics are not billing evidence.',
             'cost': None, 'cost_status': 'read_gateway_ledger',
             'method_turns': state['method_turns'], 'gateway_call_attempts': len(requests),
             'provider_generation_requests': dispatched if ledger else None})
        save(directory / 'state.json', state)
        if scope == 'scored':
            analysis_status = {'completed': 'completed', 'unanswered': 'incomplete',
                               'unknown': 'unknown', 'failed': 'incomplete'}[state['status']]
            save(directory / 'analysis_record.json', {
                'case': assignment['project_id'], 'family': assignment['family'],
                'starting_correct': assignment['clean'], 'model': assignment['model'],
                'method': assignment['method'], 'baseline_grade': baseline_grade,
                'final_grade': final_grade if state['status'] == 'completed' else None,
                'stop_reason': analysis_status, 'method_stop_reason': state.get('stop_reason'),
                'dispatch_outcome':state['dispatch_outcome'], 'failure_kind':state.get('failure_kind'),
                'model_calls': dispatched if ledger else None, 'gateway_call_attempts': len(requests),
                'method_turns': state['method_turns'],
                'tool_calls': tool_calls, 'latency_seconds': latency,
                'cost_nanousd': known_cost if complete_cost else None, 'held_nanousd': held,
                'accounting_note': 'Unknown costs, holds and latency require common gateway-ledger reconciliation.'})
    return state


def load_symbol(value):
    module, name = value.split(':', 1)
    return getattr(importlib.import_module(module), name)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    plan = commands.add_parser('plan')
    plan.add_argument('--output', required=True)
    plan.add_argument('--benchmark', default=str(ROOT / 'benchmark'))
    plan.add_argument('--development', default=str(ROOT / 'development'))
    plan.add_argument('--models', nargs=2, default=list(MODELS))
    plan.add_argument('--seed', type=int, default=20261203)
    run = commands.add_parser('run-one')
    run.add_argument('--plan', required=True)
    run.add_argument('--assignment', required=True)
    run.add_argument('--output-root', required=True)
    run.add_argument('--gateway-factory', required=True, help='module:function, explicit qualified configuration')
    run.add_argument('--workspace-factory', default='isolated_workspace:Workspace')
    run.add_argument('--image', required=True)
    args = parser.parse_args(argv)
    if args.command == 'plan':
        result = write_plan(args.output, benchmark=args.benchmark, development=args.development,
                            models=args.models, seed=args.seed)
        print(json.dumps({'scored':len(result['scored_assignments']), 'development':len(result['development_assignments'])}))
        return 0
    value = json.loads(Path(args.plan).read_text())
    rows = value['scored_assignments'] + value['development_assignments']
    matches = [row for row in rows if row['assignment_id'] == args.assignment]
    if len(matches) != 1:
        parser.error('Assignment must identify exactly one saved plan row')
    result = run_assignment(matches[0], args.output_root, load_symbol(args.gateway_factory)(),
                            load_symbol(args.workspace_factory), args.image)
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] == 'completed' else 1

if __name__ == '__main__':
    raise SystemExit(main())
