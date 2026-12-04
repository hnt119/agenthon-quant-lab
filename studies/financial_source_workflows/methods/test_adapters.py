"""Offline mocks only: no Python candidate is executed in these tests."""
import json
import unittest
from dataclasses import replace

from methods import Budgets, ToolResult, run_method


class MockWorkspace:
    def __init__(self):
        self.inspections = []
        self.tests = []

    def inspect(self, path, files):
        self.inspections.append(path)
        return files[path]

    def test(self, files):
        self.tests.append(dict(files))
        ok = files['main.py'] == 'correct'
        return ToolResult('fixed bundle passed' if ok else 'cash invariant failed', ok)


def dispatcher(responses, requests=None):
    responses = iter(responses)
    def dispatch(request):
        if requests is not None:
            requests.append(request)
        response = next(responses)
        if isinstance(response, Exception):
            raise response
        return response
    return dispatch


def action(name, **kwargs):
    return json.dumps(dict(action=name, **kwargs))


class AdapterTests(unittest.TestCase):
    def test_multifile_full_replacement_without_execution(self):
        w = MockWorkspace()
        r = run_method('direct', {'main.py': 'wrong', 'fees.py': 'old'},
                       dispatcher([action('replace', files={'main.py': 'correct', 'fees.py': 'new'})]), w)
        self.assertEqual(r.files, {'main.py': 'correct', 'fees.py': 'new'})
        self.assertEqual(w.tests, [])
        self.assertEqual(r.calls, 1)

    def test_correct_keep_and_fixed_test(self):
        w = MockWorkspace()
        r = run_method('self_debugging', {'main.py': 'correct'}, dispatcher([action('keep')]), w)
        self.assertEqual(r.files['main.py'], 'correct')
        self.assertTrue(r.test_passed)
        self.assertEqual(r.actions, 2)

    def test_self_debugging_feedback_and_patch(self):
        requests = []
        w = MockWorkspace()
        responses = [action('keep'), action('patch', edits=[dict(path='main.py', old='wrong', new='correct')])]
        r = run_method('self_debugging', {'main.py': 'wrong'}, dispatcher(responses, requests), w)
        self.assertEqual(r.stop_reason, 'tests_passed')
        self.assertIn('cash invariant failed', requests[1].prompt)
        self.assertEqual(len(w.tests), 2)

    def test_react_inspect_test_then_edit_invalidates_test_status(self):
        w = MockWorkspace()
        responses = [action('inspect', path='main.py'), action('test'),
                     action('replace', files={'main.py': 'wrong'}), action('finish')]
        r = run_method('react', {'main.py': 'correct'}, dispatcher(responses), w)
        self.assertEqual(w.inspections, ['main.py'])
        self.assertEqual(len(w.tests), 1)
        self.assertIsNone(r.test_passed)

    def test_no_shell_network_or_unknown_paths(self):
        w = MockWorkspace()
        responses = [action('shell', command='anything'), action('inspect', path='../secret.py'),
                     action('replace', files={'extra.py': 'anything'}), action('finish')]
        r = run_method('react', {'main.py': 'wrong'}, dispatcher(responses), w)
        self.assertEqual(w.tests, [])
        self.assertEqual(w.inspections, [])
        self.assertTrue(all(a.outcome.startswith('rejected:') for a in r.attempts[:3]))
        self.assertEqual(r.files['main.py'], 'wrong')

    def test_atomic_patch_failure_preserves_files(self):
        responses = [action('patch', edits=[dict(path='main.py', old='wrong', new='correct'),
                                            dict(path='fees.py', old='absent', new='new')])]
        r = run_method('direct', {'main.py': 'wrong', 'fees.py': 'old'}, dispatcher(responses), MockWorkspace())
        self.assertEqual(r.files, {'main.py': 'wrong', 'fees.py': 'old'})

    def test_preserve_bad_missing_and_failed_attempts(self):
        r = run_method('react', {'main.py': 'wrong'},
                       dispatcher(['not JSON', None, action('finish')]), MockWorkspace())
        self.assertEqual(len(r.attempts), 2)
        self.assertEqual(r.attempts[0].raw, 'not JSON')
        self.assertEqual(r.attempts[1].outcome, 'missing_or_nontext_response')
        self.assertEqual(r.stop_reason, 'missing_response_terminal')

    def test_provider_uncertainty_terminates_every_method_without_retry(self):
        for method in ('direct', 'react', 'self_debugging'):
            w = MockWorkspace()
            r = run_method(method, {'main.py': 'wrong'},
                           dispatcher([RuntimeError('not disclosed'), action('keep')]), w)
            self.assertEqual(r.calls, 1)
            self.assertEqual(r.stop_reason, 'dispatch_error_terminal')
            self.assertEqual(r.attempts[0].outcome, 'dispatch_error:RuntimeError')
            self.assertEqual(r.attempts[0].files, {'main.py': 'wrong'})
            self.assertEqual(w.tests, [])

    def test_all_methods_share_ceiling_and_direct_never_tests(self):
        budget = replace(Budgets(), max_calls=1, max_actions=1)
        for method in ('direct', 'react', 'self_debugging'):
            w = MockWorkspace()
            r = run_method(method, {'main.py': 'wrong'}, dispatcher([action('keep')]), w, budget)
            self.assertLessEqual(r.calls, 1)
            self.assertLessEqual(r.actions, 1)
            self.assertEqual(w.tests, [])
            self.assertEqual(r.budgets, budget)

    def test_oversize_response_retains_prefix_digest_length(self):
        budget = replace(Budgets(), max_output_chars=10)
        r = run_method('direct', {'main.py': 'wrong'}, dispatcher(['x' * 11]), MockWorkspace(), budget)
        self.assertEqual(r.stop_reason, 'output_budget')
        self.assertEqual(r.attempts[0].raw, 'x' * 10)
        self.assertEqual(r.attempts[0].raw_length, 11)
        self.assertEqual(len(r.attempts[0].raw_sha256), 64)

    def test_input_ceiling_prevents_dispatch(self):
        r = run_method('direct', {'main.py': 'wrong'}, lambda _: self.fail('dispatched'),
                       MockWorkspace(), replace(Budgets(), max_input_chars=1))
        self.assertEqual(r.calls, 0)
        self.assertEqual(r.stop_reason, 'input_budget')

    def test_duplicate_keys_and_disallowed_direct_test(self):
        for raw in ('{"action":"keep","action":"finish"}', action('test')):
            w = MockWorkspace()
            r = run_method('direct', {'main.py': 'correct'}, dispatcher([raw]), w)
            self.assertTrue(r.attempts[0].outcome.startswith('rejected:'))
            self.assertEqual(w.tests, [])

    def test_unsafe_initial_paths_rejected(self):
        for path in ('/x.py', '../x.py', 'a/../x.py', './x.py', 'x.txt', 'a\\x.py'):
            with self.assertRaises(ValueError):
                run_method('direct', {path: 'x'}, lambda _: '', MockWorkspace())


if __name__ == '__main__':
    unittest.main()
