"""Offline orchestration fixtures. No Docker, inference or study measurement."""
from pathlib import Path
import json
import tempfile
import unittest
from types import SimpleNamespace

from runner.campaign import build_plan, run_assignment, decode_native, native_prompt
from methods import Budgets, ToolResult


class FakeWorkspace:
    def __init__(self, project_dir, image):
        self.files = {'finproj/core.py': 'x = 1\n'}
        self.visible_pass = image != 'visible-failure'
    def snapshot(self):
        return dict(self.files)
    def inspect(self, path, files):
        return files[path]
    def test(self, files):
        return ToolResult(text='offline fixed test observation', passed=self.visible_pass)
    def grade(self, family, files, clean=False):
        return dict(all_pass=True, execution_pass=True, numerical_pass=True,
                    regression_pass=True, clean_preservation_pass=True if clean else None)
    def native_editor(self, argv):
        raise AssertionError('Unexpected editor execution in fake fixture')


class FakeGateway:
    def __init__(self, response='{"action":"keep"}', error=False):
        self.calls = []
        self.response, self.error = response, error
    def call(self, model, assignment, turn, prompt):
        self.calls.append((model, assignment, turn, prompt))
        if self.error:
            raise TimeoutError('Do not persist exception text')
        return self.response


class FakeNative:
    @staticmethod
    def workspace_backend(workspace):
        return lambda argv: 'not executed'
    @staticmethod
    def run(callback, backend, snapshot, issue, output_dir, max_calls):
        value = callback([{'role':'user','content':issue}], [{'type':'function','function':{'name':'submit'}}])
        assert value['tool_calls'][0]['function']['name'] == 'submit'
        return {'info': {'exit_status':'submitted'}, 'trajectory':[{'action':'submit'}],
                'history':[], 'backend_events':[{'argv':['submit']}], 'patch':''}


class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.plan = build_plan()
        self.assignment = self.plan['scored_assignments'][0] | {'method':'direct'}
    def tearDown(self):
        self.tmp.cleanup()
    def record(self, name):
        p = self.root / self.assignment['scope'] / self.assignment['assignment_id'] / name
        return json.loads(p.read_text())
    def test_plan_counts_balance_and_determinism(self):
        self.assertEqual(self.plan, build_plan())
        scored = self.plan['scored_assignments']
        self.assertEqual(len(scored), 96)
        self.assertEqual(len(self.plan['development_assignments']), 8)
        self.assertEqual(len({a['assignment_id'] for a in scored}), 96)
        self.assertEqual({a['model'] for a in scored}, {'gpt-6-luna','gpt-6.2-sol'})
        for family in {a['family'] for a in scored}:
            self.assertEqual(sum(a['family']==family for a in scored),16)
    def test_completed_and_private_truth_absent_from_gateway(self):
        gateway = FakeGateway()
        state = run_assignment(self.assignment,self.root,gateway,FakeWorkspace,'offline')
        self.assertEqual(state['status'],'completed')
        self.assertEqual(len(gateway.calls),1)
        metadata = gateway.calls[0][1]
        self.assertEqual(metadata,self.assignment['assignment_id'])
        self.assertNotIn('private_manifest',gateway.calls[0][3])
        self.assertTrue(self.record('analysis_record.json')['final_grade']['all_pass'])
        self.assertIsNone(self.record('analysis_record.json')['cost_nanousd'])
    def test_visible_failure_forces_whole_program_failure(self):
        run_assignment(self.assignment,self.root,FakeGateway(),FakeWorkspace,'visible-failure')
        self.assertFalse(self.record('analysis_record.json')['final_grade']['all_pass'])
    def test_unknown_is_durable_and_never_repeated(self):
        gateway=FakeGateway(error=True)
        state=run_assignment(self.assignment,self.root,gateway,FakeWorkspace,'offline')
        self.assertEqual(state['status'],'unknown')
        self.assertEqual(len(gateway.calls),1)
        self.assertIsNone(self.record('analysis_record.json')['final_grade'])
        with self.assertRaises(FileExistsError):
            run_assignment(self.assignment,self.root,gateway,FakeWorkspace,'offline')
        self.assertEqual(len(gateway.calls),1)
    def test_malformed_answer_is_unanswered_not_numeric_failure(self):
        state=run_assignment(self.assignment,self.root,FakeGateway('not json'),FakeWorkspace,'offline')
        self.assertEqual(state['status'],'unanswered')
        self.assertIsNone(self.record('analysis_record.json')['final_grade'])
    def test_development_has_no_hidden_economic_grade(self):
        self.assignment=self.plan['development_assignments'][0] | {'method':'direct'}
        state=run_assignment(self.assignment,self.root,FakeGateway(),FakeWorkspace,'offline')
        self.assertTrue(state['operational_only'])
        self.assertIsNone(self.record('grade.json')['final_grade'])
        self.assertFalse((self.root/'scored').exists())
    def test_native_message_serialization_and_final(self):
        self.assignment=self.assignment | {'method':'swe_agent_official'}
        response=json.dumps({'message':'done','tool_calls':[{'id':'c1','type':'function',
                   'function':{'name':'submit','arguments':'{}'}}]})
        gateway=FakeGateway(response)
        state=run_assignment(self.assignment,self.root,gateway,FakeWorkspace,'offline',native_bridge=FakeNative)
        self.assertEqual(state['status'],'completed')
        self.assertEqual(state['native_queries'],1)
        envelope=json.loads(gateway.calls[0][3])
        self.assertEqual(envelope['mode'],'official_swe_agent_native_messages')
        self.assertTrue(self.record('native_inputs/001.json')['tools'])
    def test_all_text_methods_use_bounded_adapter(self):
        for method in ('react','self_debugging'):
            with self.subTest(method=method):
                output=self.root/method
                gateway=FakeGateway()
                state=run_assignment(self.assignment | {'method':method},output,gateway,FakeWorkspace,'offline')
                self.assertEqual(state['status'],'completed')
                self.assertLessEqual(len(gateway.calls),6)

    def test_gateway_accounting_uses_observed_fields(self):
        gateway=FakeGateway()
        identity=self.assignment['assignment_id']
        gateway.records=lambda:[{'assignment':identity,'model':self.assignment['model'],
            'turn':1,'state':'complete','settled_nanousd':1234,'reserved_nanousd':9000,
            'usage_known':True,'generation_dispatched':True,'generation_latency_seconds':1.25}]
        run_assignment(self.assignment,self.root,gateway,FakeWorkspace,'offline')
        result=self.record('analysis_record.json')
        self.assertEqual(result['cost_nanousd'],1234)
        self.assertEqual(result['held_nanousd'],0)
        self.assertEqual(result['latency_seconds'],1.25)

    def test_unknown_gateway_reservation_is_held_not_zero_cost(self):
        gateway=FakeGateway(error=True)
        gateway.records=lambda:[{'assignment':self.assignment['assignment_id'],
            'model':self.assignment['model'],'turn':1,'state':'unknown',
            'settled_nanousd':None,'reserved_nanousd':9000,'generation_dispatched':True,
            'generation_latency_seconds':None}]
        run_assignment(self.assignment,self.root,gateway,FakeWorkspace,'offline')
        result=self.record('analysis_record.json')
        self.assertIsNone(result['cost_nanousd'])
        self.assertEqual(result['held_nanousd'],9000)
        self.assertIsNone(result['latency_seconds'])

    def test_local_input_ceiling_does_not_dispatch(self):
        gateway=FakeGateway()
        state=run_assignment(self.assignment,self.root,gateway,FakeWorkspace,'offline',budgets=Budgets(max_calls=6,max_input_chars=1))
        # The text adapter stops before requesting because its own common cap is
        # even earlier than the runner's admission guard.
        self.assertEqual(state['status'],'unanswered')
        self.assertEqual(len(gateway.calls),0)

    def test_settled_invalid_provider_response_is_unanswered(self):
        gateway=FakeGateway(error=True)
        gateway.records=lambda:[{'assignment':self.assignment['assignment_id'],
            'model':self.assignment['model'],'turn':1,'state':'invalid_response',
            'settled_nanousd':10,'reserved_nanousd':9000,'generation_dispatched':True,
            'generation_latency_seconds':.01}]
        state=run_assignment(self.assignment,self.root,gateway,FakeWorkspace,'offline')
        self.assertEqual(state['status'],'unanswered')
        self.assertEqual(self.record('analysis_record.json')['stop_reason'],'incomplete')
        self.assertIsNone(self.record('analysis_record.json')['final_grade'])

    def test_native_normal_cap_retains_last_successful_edit(self):
        class MutableWorkspace(FakeWorkspace):
            def native_editor(self,argv):
                self.files['finproj/core.py']='x = 2\n'
                return 'successful replacement'
        class CapBridge:
            workspace_backend=staticmethod(lambda ws:ws.native_editor)
            @staticmethod
            def run(callback,backend,snapshot,issue,output_dir,max_calls):
                for _ in range(max_calls):
                    callback([],[])
                backend(['str_replace_editor','str_replace','/workspace/finproj/core.py'])
                return {'info':{'exit_status':'exit_cost'},'trajectory':[{}]*max_calls,'history':[], 'backend_events':[]}
        gateway=FakeGateway('{"message":"edit","tool_calls":[]}')
        state=run_assignment(self.assignment | {'method':'swe_agent_official'},self.root,gateway,MutableWorkspace,'offline',native_bridge=CapBridge)
        self.assertEqual(state['status'],'completed')
        self.assertEqual(state['tool_calls'],1)
        self.assertEqual(len(gateway.calls),6)

    def test_nontext_gateway_is_terminal_unknown(self):
        state=run_assignment(self.assignment,self.root,FakeGateway(None),FakeWorkspace,'offline')
        self.assertEqual(state['status'],'unknown')
        self.assertEqual(state['requests'],1)
    def test_running_record_is_marked_unknown_without_dispatch(self):
        directory=self.root/'scored'/self.assignment['assignment_id']
        directory.mkdir(parents=True)
        (directory/'state.json').write_text('{"status":"running"}')
        gateway=FakeGateway()
        with self.assertRaises(FileExistsError):
            run_assignment(self.assignment,self.root,gateway,FakeWorkspace,'offline')
        self.assertEqual(len(gateway.calls),0)
        self.assertEqual(self.record('state.json')['status'],'unknown')

if __name__=='__main__':
    unittest.main()
