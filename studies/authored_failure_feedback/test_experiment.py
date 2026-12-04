"""Offline experiment QA: all generation/evaluation capabilities are mocks.

Run with PYTHONPATH set to the repository root. No candidate source is imported
or executed; no credentials, provider network, Docker or image probe.
"""
import copy
import importlib
import json
import os
import subprocess
import shutil
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch
from studies.authored_failure_feedback import core, collection, launch

def fixture(cid='qa01', family='qa_family'):
    initial = (
        '# fixture ' + cid + '\ndef calculate(x):\n'
        "    return {'net_cash': x['gross'] + x['fee']}\n"
    )
    corrected = (
        '# fixture ' + cid + '\ndef calculate(x):\n'
        '    # AUTHOR_CORRECTION_ONLY\n'
        "    return {'net_cash': x['gross'] - x['fee']}\n"
    )
    vectors = [
        ({'gross': 100, 'fee': 5}, {'net_cash': 95}),
        ({'gross': 80, 'fee': 0}, {'net_cash': 80}),
        ({'gross': 901, 'fee': 17}, {'net_cash': 884}),
        ({'gross': 210, 'fee': 2}, {'net_cash': 208}),
        ({'gross': 73, 'fee': 0}, {'net_cash': 73}),
        ({'gross': 451, 'fee': 0}, {'net_cash': 451}),
    ]
    checks = [dict(input=inputs, expected=value) for inputs, value in vectors]
    return dict(
        id=cid,
        family=family,
        title='Trusted numerical fixture ' + cid,
        contract=(
            'x contains nonnegative gross and fee currency amounts. '
            'net_cash=gross-fee; no rounding. Fixture ' + cid
        ),
        entrypoint='calculate',
        source=initial,
        public=checks[:2],
        withheld=checks[2:],
        fixed_source=corrected,
        mechanism='PRIVATE_MECHANISM_NOT_A_PROMPT_FIELD',
    )


def grade(case, correct=False):
    rows = []
    for group in ('public', 'withheld'):
        for i, p in enumerate(case[group], 1):
            want = p['expected']
            actual = dict(want) if correct else {'net_cash': p['input']['gross'] + p['input']['fee']}
            errors = [k for k in sorted(want) if actual[k] != want[k]]
            rows.append(dict(id=f'{group}-{i}', group=group, inputs=p['input'], expected=want, observed=actual, valid=True, errors=errors, passed=not errors))
    return dict(status='graded', rows=rows, whole_correct=all((r['passed'] for r in rows)))

def mock_evaluate(case, files):
    """Use inert text identity to choose trusted synthetic observations."""
    return grade(case, correct=files['finproj/core.py'] == case['fixed_source'])

def wire(action):
    return json.dumps(core.previous.action_contract.encode_action(action, 'direct'))

def correct_reply(case):
    return wire({'action': 'replace', 'files': {'finproj/core.py': case['fixed_source']}})


class Stop(Exception):

    def __init__(self, state='unknown'):
        super().__init__(state)
        self.record = {'state': state}

def slot(scope, case_id, model, arm):
    return '|'.join((scope, case_id, model, arm))


class FakeGateway:

    def __init__(self, replies=None):
        self.replies = list(replies or [])
        self.calls = []
        self.finalized = []
        self.closed = False

    def call(self, model, identity, turn, prompt):
        if identity in [c[1] for c in self.calls]:
            raise AssertionError('Duplicated dispatch')
        self.calls.append((model, identity, turn, prompt))
        result = self.replies.pop(0) if self.replies else wire({'action': 'keep'})
        if isinstance(result, BaseException):
            raise result
        return result

    def finalize(self, status):
        self.finalized.append(status)

    def totals(self):
        return {'settled_nanousd': 0, 'held_nanousd': 0, 'mode': 'offline_mock'}

    def close(self):
        self.closed = True

def policy_module():
    module = types.ModuleType('studies.authored_failure_feedback.policy')
    module.slot_id = slot
    return module

def provider_module(gateway, vault=None):
    module = types.ModuleType('studies.authored_failure_feedback.gateway')
    module.GatewayStop = Stop

    def build(path, *args, **kwargs):
        Path(path).mkdir(parents=True, exist_ok=False)
        return gateway
    module.build_gateway = Mock(side_effect=build)
    return module

def registrations(cases):
    result = {}
    for cid, case in cases.items():
        baseline = grade(case)
        result[cid] = {'id': cid, 'eligible': True, 'baseline_hash': core.previous.identity(baseline), 'prompt_hashes': {a: core.previous.identity(p) for a, p in core.paired_prompts(case, baseline).items()}}
    return result


class CoreTests(unittest.TestCase):

    def test_packet_spreads_fields_across_public_examples(self):
        baseline = {'rows': [dict(id='public-1', group='public', errors=['a', 'z'], expected={'a': 1, 'z': 2}, observed={'a': 3, 'z': 4}), dict(id='withheld-1', group='withheld', errors=['SECRET'], expected={'SECRET': 999}, observed={'SECRET': 0}), dict(id='public-2', group='public', errors=['b', 'c'], expected={'b': 5, 'c': 6}, observed={'b': 7, 'c': 8})]}
        packet = core.mismatches(baseline)
        self.assertEqual(packet, [dict(example='public-1', field='a', expected=1, observed=3), dict(example='public-2', field='b', expected=5, observed=7)])
        self.assertTrue(all((set(row) == {'example', 'field', 'expected', 'observed'} for row in packet)))

    def test_shared_prompt_is_byte_identical_except_execution_suffix(self):
        case = fixture()
        before = copy.deepcopy(case)
        prompts = core.paired_prompts(case, grade(case))
        notice = prompts['notice']
        execution = prompts['execution']
        self.assertTrue(execution.startswith(notice + '\nExecution results:\n'))
        self.assertEqual(execution[:len(notice)], notice)
        self.assertIn(core.previous.compact(case['public']), notice)
        self.assertIn(core.previous.compact(core.sources(case['source'])), notice)
        for prompt in prompts.values():
            self.assertNotIn('AUTHOR_CORRECTION_ONLY', prompt)
            self.assertNotIn(case['mechanism'], prompt)
            self.assertNotIn(core.previous.compact(case['withheld']), prompt)
            self.assertNotIn('"gross":901', prompt)
            self.assertNotIn('"net_cash":884', prompt)
        self.assertEqual(case, before)
        self.assertEqual(core.paired_prompts(case, grade(case)), prompts)

    def test_arm_validation_and_missing_packet(self):
        c = fixture()
        files = core.sources(c['source'])
        with self.assertRaises(ValueError):
            core.prompt(c, files, 'unknown', [])
        with self.assertRaises(ValueError):
            core.prompt(c, files, 'execution', [])
        with self.assertRaises(ValueError):
            core.mismatches(grade(c, True))

    def test_correct_and_unchanged_source_actions_are_preserved(self):
        case = fixture()
        seen = []

        def evaluate(c, files):
            seen.append(copy.deepcopy(files))
            return mock_evaluate(c, files)
        with patch.object(core, 'evaluate', side_effect=evaluate):
            unchanged, files = core.decode_and_grade(case, wire({'action': 'keep'}))
            corrected, after = core.decode_and_grade(case, correct_reply(case))
        self.assertFalse(unchanged['whole_correct'])
        self.assertTrue(corrected['whole_correct'])
        self.assertEqual(files, core.sources(case['source']))
        self.assertEqual(after, core.sources(case['fixed_source']))
        self.assertEqual(seen, [files, after])

    def test_invalid_missing_and_unknown_paths_do_not_get_financial_grade(self):
        case = fixture()
        with patch.object(core, 'evaluate') as evaluator:
            for raw in (None, 'not JSON', wire({'action': 'patch', 'edits': [{'path': 'finproj/core.py', 'old': 'ABSENT', 'new': 'x'}]})):
                result, files = core.decode_and_grade(case, raw)
                self.assertIsNone(files)
                self.assertIsNone(result['whole_correct'])
            evaluator.assert_not_called()

    def test_evaluate_sends_inputs_only_and_checks_exact_numeric_output(self):
        case = fixture()
        calls = []

        def isolated(payload, *, job):
            calls.append((copy.deepcopy(payload), job))
            return {'observations': [{'output': {'net_cash': x['gross'] - x['fee']}} for x in payload['inputs']]}
        with patch.object(core, 'isolated', side_effect=isolated):
            result = core.evaluate(case, core.sources(case['source']))
        self.assertTrue(result['whole_correct'])
        payload, job = calls[0]
        self.assertEqual(job, 'grade')
        self.assertEqual(set(payload), {'files', 'inputs'})
        self.assertEqual(payload['inputs'], [p['input'] for p in case['public'] + case['withheld']])
        self.assertNotIn('expected', payload)
        self.assertEqual(set(payload['files']), set(core.EDITABLE) | {'finproj/__main__.py', 'tests/test_examples.py'})
        self.assertIn('calculate(json.load(sys.stdin))', payload['files']['finproj/__main__.py'])

    def test_evaluate_preserves_nonfinite_bool_extra_and_missing_outputs(self):
        case = fixture()
        for output in ({'net_cash': True}, {'net_cash': float('nan')}, {'net_cash': 95, 'extra': 1}, {}, None):
            with (
                self.subTest(output=output),
                patch.object(core, 'isolated', return_value={'observations': [{'output': output}] * 6}),
            ):
                result = core.evaluate(case, core.sources(case['source']))
                self.assertEqual(result['status'], 'execution_or_shape_failure')
                self.assertIsNone(result['whole_correct'])
                self.assertFalse(core.eligible(result))

    def test_source_rejection_and_worker_errors_do_not_dispatch_or_retry(self):
        case = fixture()
        with patch.object(core, 'isolated') as worker:
            rejected = core.evaluate(case, core.sources('import os\ndef calculate(x): return {}\n'))
            self.assertEqual(rejected['status'], 'source_interface_rejected')
            worker.assert_not_called()
        with patch.object(core, 'isolated', side_effect=RuntimeError('offline infrastructure failure')) as worker:
            with self.assertRaises(RuntimeError):
                core.evaluate(case, core.sources(case['source']))
            self.assertEqual(worker.call_count, 1)
        with patch.object(core, 'isolated', return_value={'observations': []}):
            with self.assertRaises(ValueError):
                core.evaluate(case, core.sources(case['source']))

    def test_eligibility_requires_both_passing_and_failing_in_both_groups(self):
        c = fixture()
        self.assertTrue(core.eligible(grade(c)))
        self.assertFalse(core.eligible(grade(c, True)))
        for group in ('public', 'withheld'):
            g = grade(c)
            for row in g['rows']:
                if row['group'] == group:
                    row['passed'] = False
            self.assertFalse(core.eligible(g))

    def test_relative_and_absolute_tolerances_use_maximum_not_sum(self):
        case = fixture()
        case['public'][0] = {'input': {'gross': 100, 'fee': 0}, 'expected': {'net_cash': 100.0}}
        observations = [{'output': dict(p['expected'])} for p in case['public'] + case['withheld']]
        observations[0]['output']['net_cash'] = 100.0 + 1.005e-06
        with patch.object(core, 'isolated', return_value={'observations': observations}):
            result = core.evaluate(case, core.sources(case['source']))
        self.assertFalse(result['rows'][0]['passed'])
        self.assertEqual(result['rows'][0]['errors'], ['net_cash'])

    def test_fresh_public_controller_import_does_not_load_private_oracle(self):
        code = "import sys\nfrom studies.authored_failure_feedback import core, collection, launch\nassert 'studies.failed_proposal_feedback.tasks.task_grade' not in sys.modules\n"
        public_files = ('studies/authored_failure_feedback/core.py', 'studies/authored_failure_feedback/collection.py', 'studies/authored_failure_feedback/launch.py', 'studies/failed_proposal_feedback/comparison.py', 'studies/financial_source_workflows/isolated_workspace.py', 'studies/financial_source_workflows/final_wire/action_contract.py', 'studies/financial_source_workflows/methods/__init__.py', 'studies/financial_source_workflows/methods/adapters.py')
        with tempfile.TemporaryDirectory() as directory:
            clean = Path(directory)
            for name in public_files:
                destination = clean / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(core.REPO / name, destination)
            environment = {'PATH': os.defpath, 'PYTHONPATH': str(clean), 'PYTHONDONTWRITEBYTECODE': '1', 'LC_ALL': 'C.UTF-8'}
            result = subprocess.run([sys.executable, '-B', '-c', code], cwd=clean, env=environment, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)


class CollectionTests(unittest.TestCase):

    def test_all_ineligible_attempts_retained_in_frozen_order(self):
        cases = [fixture('qa02'), fixture('qa01')]

        def evaluate(c, files):
            if c['id'] == 'qa02' and files['finproj/core.py'] == c['fixed_source']:
                return grade(c)
            return mock_evaluate(c, files)
        with patch.object(collection, 'evaluate', side_effect=evaluate):
            result = collection.qualify(cases, ('qa01', 'qa02'))
        self.assertEqual([r['id'] for r in result['rows']], ['qa01', 'qa02'])
        self.assertEqual(result['attempted'], 2)
        self.assertEqual(result['eligible'], 1)
        self.assertFalse(result['passed'])
        self.assertEqual(result['provider_calls'], 0)

    def test_duplicate_inputs_sources_contracts_and_bad_reference_rejected(self):
        c = fixture()
        bad = copy.deepcopy(c)
        bad['withheld'][0] = copy.deepcopy(bad['public'][0])
        with self.assertRaises(ValueError):
            collection.inspect_case(bad)
        bad = copy.deepcopy(c)
        bad['public'][0]['expected']['net_cash'] = True
        with self.assertRaises(ValueError):
            collection.inspect_case(bad)
        c2 = fixture('qa02')
        c2['source'] = c['source']
        with self.assertRaises(ValueError):
            collection.qualify([c, c2], ('qa01', 'qa02'))
        with self.assertRaises(ValueError):
            collection.qualify([c], ('qa01', 'qa02'))


class LaunchTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name) / 'vault'
        self.cases = {cid: fixture(cid) for cid in ('dev-a', 'dev-b', 'a01', 'a02')}
        self.records = registrations(self.cases)
        self.provider = provider_module(None)

    def tearDown(self):
        self.tmp.cleanup()

    def run_roster(self, gateway, *, records=None, scored=('a01', 'a02')):
        self.vault.mkdir(exist_ok=True)
        self.provider = provider_module(gateway)
        modules = {'studies.authored_failure_feedback.gateway': self.provider, 'studies.authored_failure_feedback.policy': policy_module()}
        with (
            patch.dict(sys.modules, modules),
            patch.object(launch, 'DEV', ('dev-a', 'dev-b')),
            patch.object(launch, 'SCORED', scored),
            patch.object(core, 'evaluate', side_effect=mock_evaluate),
            patch.object(launch, 'evaluate', side_effect=mock_evaluate),
            patch('builtins.print'),
        ):
            return launch.run_roster(gateway, self.cases, records or self.records, self.vault)

    def test_schedule_alternates_once_and_wrong_but_evaluable_dev_is_not_a_gate_failure(self):
        gateway = FakeGateway()
        self.assertEqual(self.run_roster(gateway), 8)
        expected = [('development', 'dev-a', 'notice'), ('development', 'dev-a', 'execution'), ('development', 'dev-b', 'execution'), ('development', 'dev-b', 'notice'), ('scored', 'a01', 'notice'), ('scored', 'a01', 'execution'), ('scored', 'a02', 'execution'), ('scored', 'a02', 'notice')]
        self.assertEqual([c[1] for c in gateway.calls], [slot(s, c, core.MODEL, a) for s, c, a in expected])
        self.assertTrue(all((c[2] == 1 for c in gateway.calls)))
        self.assertEqual(len(set((c[1] for c in gateway.calls))), 8)
        answers = [json.loads(p.read_text()) for p in (self.vault / 'answers').glob('*.json')]
        self.assertEqual(len(answers), 8)
        self.assertTrue(all((a['grade']['whole_correct'] is False for a in answers)))
        for cid in self.cases:
            notice = json.loads((self.vault / 'answers' / f'{cid}-notice.json').read_text())
            execution = json.loads((self.vault / 'answers' / f'{cid}-execution.json').read_text())
            self.assertEqual(notice['source_sha256'], execution['source_sha256'])

    def test_full_registered_76_slot_schedule_has_no_unscheduled_or_duplicate_call(self):
        ids = core.DEV + core.SCORED
        self.cases = {cid: fixture(cid) for cid in ids}
        self.records = registrations(self.cases)
        gateway = FakeGateway()
        self.assertEqual(self.run_roster(gateway, scored=core.SCORED), 76)
        expected = []
        for scope, roster in [('development', core.DEV), ('scored', core.SCORED)]:
            for index, cid in enumerate(roster):
                arms = core.ARMS if index % 2 == 0 else tuple(reversed(core.ARMS))
                expected.extend((slot(scope, cid, core.MODEL, arm) for arm in arms))
        self.assertEqual([call[1] for call in gateway.calls], expected)
        self.assertEqual(len(set(expected)), 76)
        self.assertEqual(len(list((self.vault / 'answers').glob('*.json'))), 76)

    def test_all_four_dev_deliveries_are_retained_before_bad_dev_stops_scoring(self):
        gateway = FakeGateway(['not JSON', wire({'action': 'keep'}), Stop('invalid_response'), correct_reply(self.cases['dev-b'])])
        with self.assertRaisesRegex(ValueError, 'Development'):
            self.run_roster(gateway)
        self.assertEqual(len(gateway.calls), 4)
        self.assertEqual({p.name for p in (self.vault / 'answers').glob('*.json')}, {f'{c}-{a}.json' for c in ('dev-a', 'dev-b') for a in core.ARMS})
        records = [json.loads(p.read_text()) for p in (self.vault / 'answers').glob('*.json')]
        self.assertEqual(sorted((r['status'] for r in records)), ['graded', 'graded', 'invalid_action', 'invalid_provider_answer'])
        invalid = [r for r in records if r['status'].startswith('invalid')]
        self.assertTrue(all((r['files_sha256'] is None and r['grade']['whole_correct'] is None for r in invalid)))

    def test_uncertain_dispatch_stops_immediately_without_retry(self):
        gateway = FakeGateway([wire({'action': 'keep'}), Stop('unknown')])
        with self.assertRaises(Stop):
            self.run_roster(gateway)
        self.assertEqual(len(gateway.calls), 2)
        self.assertEqual(len(list((self.vault / 'answers').glob('*.json'))), 1)

    def test_scored_invalid_response_is_retained_and_not_retried(self):
        gateway = FakeGateway([wire({'action': 'keep'})] * 4 + [Stop('invalid_response')] + [wire({'action': 'keep'})] * 3)
        self.assertEqual(self.run_roster(gateway), 8)
        answer = json.loads((self.vault / 'answers' / 'a01-notice.json').read_text())
        self.assertEqual(answer['status'], 'invalid_provider_answer')
        self.assertIsNone(answer['raw_sha256'])
        self.assertIsNone(answer['grade']['whole_correct'])
        self.assertEqual(len(gateway.calls), 8)

    def test_existing_answer_directory_prevents_any_redispatch(self):
        self.vault.mkdir()
        (self.vault / 'answers').mkdir()
        gateway = FakeGateway()
        with self.assertRaises(FileExistsError):
            self.run_roster(gateway)
        self.assertEqual(gateway.calls, [])

    def test_changed_baseline_or_prompt_hash_prevents_dispatch(self):
        for field in ('baseline_hash', 'prompt_hashes'):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                self.vault = Path(directory) / 'vault'
                records = copy.deepcopy(self.records)
                records['dev-a'][field] = 'changed' if field == 'baseline_hash' else {'notice': 'changed', 'execution': 'changed'}
                gateway = FakeGateway()
                with self.assertRaises(ValueError):
                    self.run_roster(gateway, records=records)
                self.assertEqual(gateway.calls, [])

    def launch_with(self, gateway):
        provider = provider_module(gateway)
        safety = types.ModuleType('studies.authored_failure_feedback.safety')
        safety.build_gateway = provider.build_gateway
        custody = Path(self.tmp.name) / 'custody'
        custody.mkdir(exist_ok=True)
        corpus = custody / 'attempts.json'
        package = importlib.import_module('studies.authored_failure_feedback')
        args = types.SimpleNamespace(cumulative_usd='20', registration_sha256='registered', corpus=corpus)
        with (
            patch.dict(sys.modules, {'studies.authored_failure_feedback.gateway': provider, 'studies.authored_failure_feedback.safety': safety, 'studies.authored_failure_feedback.policy': policy_module()}),
            patch.object(package, 'gateway', provider, create=True),
            patch.object(launch, 'VAULT', self.vault),
            patch.object(launch, 'CORPUS', corpus),
            patch.object(launch, 'DEV', ('dev-a', 'dev-b')),
            patch.object(launch, 'SCORED', ('a01', 'a02')),
            patch.object(launch, 'checked_inputs', return_value=(self.cases, self.records)),
            patch.object(launch.os, 'umask'),
            patch.object(core, 'evaluate', side_effect=mock_evaluate),
            patch.object(launch, 'evaluate', side_effect=mock_evaluate),
            patch('builtins.print'),
        ):
            result = launch.launch(args)
        return (result, provider, safety)

    def test_success_closes_once_and_writes_complete_receipt(self):
        gateway = FakeGateway()
        code, provider, safety = self.launch_with(gateway)
        self.assertEqual(code, 0)
        self.assertEqual(gateway.finalized, ['complete'])
        self.assertTrue(gateway.closed)
        closure = json.loads((self.vault / 'closure.json').read_text())
        self.assertEqual(closure['status'], 'complete')
        self.assertEqual(closure['terminal_answers'], 8)
        provider.build_gateway.assert_called_once()
        safety.build_gateway.assert_called_once_with(self.vault, 'registered', repo=launch.REPO)
        with self.assertRaises(ValueError):
            self.launch_with(gateway)
        self.assertEqual(len(gateway.calls), 8)

    def test_operational_stop_writes_stopped_closure_and_closes(self):
        gateway = FakeGateway([Stop('unknown')])
        code, _, _ = self.launch_with(gateway)
        self.assertEqual(code, 2)
        self.assertEqual(gateway.finalized, ['stopped'])
        self.assertTrue(gateway.closed)
        closure = json.loads((self.vault / 'closure.json').read_text())
        self.assertEqual(closure['status'], 'stopped')
        self.assertEqual(closure['terminal_answers'], 0)
        self.assertEqual(len(gateway.calls), 1)

    def test_financial_dev_failure_waits_for_four_before_stopped_closure(self):
        gateway = FakeGateway(['not JSON'] + [wire({'action': 'keep'})] * 3)
        code, _, _ = self.launch_with(gateway)
        self.assertEqual(code, 2)
        self.assertEqual(len(gateway.calls), 4)
        closure = json.loads((self.vault / 'closure.json').read_text())
        self.assertEqual(closure['status'], 'stopped')
        self.assertEqual(closure['terminal_answers'], 4)
        self.assertTrue(gateway.closed)

    def test_terminal_admission_failure_downgrades_to_stopped_without_redispatch(self):
        gateway = FakeGateway()

        def finalize(status):
            gateway.finalized.append(status)
            if status == 'complete':
                raise Stop('incomplete_ledger')
        gateway.finalize = finalize
        code, _, _ = self.launch_with(gateway)
        self.assertEqual(code, 2)
        self.assertEqual(gateway.finalized, ['complete', 'stopped'])
        self.assertEqual(len(gateway.calls), 8)
        self.assertEqual(json.loads((self.vault / 'closure.json').read_text())['status'], 'stopped')

    def test_registration_check_is_read_only_and_binds_inputs_before_image_probe(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corpus = root / 'corpus.json'
            register = root / 'registration.json'
            corpus.write_text(json.dumps(list(self.cases.values())))
            assignments = [dict(id=cid, eligible=True, case_hash=core.previous.identity(c)) for cid, c in self.cases.items()]
            (root / 'assignments.json').write_text(json.dumps({'cases': assignments}))
            watched = root / 'watched.py'
            watched.write_text('# inert, never imported\n')
            reg = {'study_id': launch.STUDY, 'image': launch.IMAGE, 'corpus_sha256': core.file_sha(corpus), 'files': {'watched.py': core.file_sha(watched), 'assignments.json': core.file_sha(root / 'assignments.json')}}
            register.write_text(json.dumps(reg))
            digest = core.file_sha(register)
            with (
                patch.object(launch, 'REGISTER', register),
                patch.object(launch, 'ROOT', root),
                patch.object(launch, 'REPO', root),
                patch.object(launch, 'DEV', ('dev-a', 'dev-b')),
                patch.object(launch, 'SCORED', ('a01', 'a02')),
                patch.object(launch.subprocess, 'run') as command,
            ):
                cases, rows = launch.checked_inputs(digest, corpus)
                self.assertEqual(set(cases), set(self.cases))
                self.assertEqual(len(rows), 4)
                self.assertEqual(command.call_args.args[0][:3], ['docker', 'image', 'inspect'])
                command.reset_mock()
                watched.write_text('# changed\n')
                with self.assertRaises(ValueError):
                    launch.checked_inputs(digest, corpus)
                command.assert_not_called()

if __name__ == '__main__':
    unittest.main()
