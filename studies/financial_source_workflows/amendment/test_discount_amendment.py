"""Focused authored/offline checks. No provider or Docker execution."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(HERE))
from runner.campaign import build_plan

OLD='present_early = early_payment * discount_factor(annual_rate, due_days / 365)'
GOOD='present_early = early_payment * discount_factor(annual_rate, early_days / 365)'

class AmendmentTests(unittest.TestCase):
    def test_scored_rows_unchanged_new_development_only(self):
        amended=build_plan(amended=True)
        self.assertEqual(amended['scored_assignments'],build_plan()['scored_assignments'])
        self.assertEqual({r['project_id'] for r in amended['development_assignments']},{'development-merchant-discount-v2'})
        self.assertEqual({r['family'] for r in amended['development_assignments']},{'merchant_discount'})
        self.assertEqual({r['project_dir'] for r in amended['development_assignments']},{str(HERE/'development_discount')})
        self.assertFalse({r['assignment_id'] for r in amended['development_assignments']} & {r['assignment_id'] for r in build_plan()['development_assignments']})
    def test_exact_nine_files_and_no_scored_source(self):
        files=[p.relative_to(HERE/'development_discount').as_posix() for p in (HERE/'development_discount').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        self.assertEqual(len(files),9)
        spec=json.loads((HERE/'development_discount/case_spec.json').read_text())
        self.assertEqual(spec['family'],'merchant_discount')
        self.assertNotIn('loan', (HERE/'development_discount/finproj/core.py').read_text())
    def test_authored_start_fails_corrected_visible_suite_passes(self):
        with tempfile.TemporaryDirectory() as temporary:
            project=Path(temporary)/'project'
            shutil.copytree(HERE/'development_discount',project,ignore=shutil.ignore_patterns('__pycache__'))
            command=[sys.executable,'-B','-m','unittest','discover','-s','tests','-v']
            start=subprocess.run(command,cwd=project,capture_output=True,text=True)
            self.assertEqual(start.returncode,1,start.stdout+start.stderr)
            self.assertIn('FAILED (failures=2)',start.stderr)
            core=project/'finproj/core.py'
            core.write_text(core.read_text().replace(OLD,GOOD))
            fixed=subprocess.run(command,cwd=project,capture_output=True,text=True)
            self.assertEqual(fixed.returncode,0,fixed.stdout+fixed.stderr)
            payload=json.loads((project/'case_spec.json').read_text())['examples'][0]
            output=subprocess.run([sys.executable,'-B','-m','finproj'],cwd=project,input=json.dumps(payload),capture_output=True,text=True,check=True)
            result=json.loads(output.stdout)
            self.assertEqual(set(result),{'early_payment','present_cost_waiting','present_cost_early','npv_savings'})
            self.assertGreater(result['npv_savings'],0)
            self.assertLess(result['npv_savings'],200)
    def test_ordinary_runner_amended_opt_in_delegates_native(self):
        from runner.campaign import run_assignment
        from runner.test_campaign import FakeWorkspace,FakeGateway
        class Native:
            workspace_backend=staticmethod(lambda workspace: lambda argv:'not executed')
            @staticmethod
            def run(callback,backend,snapshot,issue,output_dir,max_calls):
                schemas=[{'type':'function','function':{'name':name}} for name in ('str_replace_editor','run_tests','submit')]
                value=callback([],schemas)
                assert len(value['tool_calls'])==1
                assert value['tool_calls'][0]['function']['name']=='submit'
                return {'info':{'exit_status':'submitted'},'trajectory':[{}],'backend_events':[],'history':[]}
        assignment=next(r for r in build_plan(amended=True)['development_assignments'] if r['method']=='swe_agent_official')
        gateway=FakeGateway('{"name":"submit","arguments":"{}"}')
        with tempfile.TemporaryDirectory() as temporary:
            state=run_assignment(assignment,temporary,gateway,FakeWorkspace,'offline',native_bridge=Native,amended=True)
            self.assertEqual(state['status'],'completed',state)
            envelope=json.loads(gateway.calls[0][3])
            self.assertEqual(envelope['mode'],'official_swe_agent_single_action_v1')

    def test_native_delegate_builds_one_action_only(self):
        from native_contract import decode_native
        result=decode_native('{"name":"run_tests","arguments":"{}"}',turn=3)
        self.assertEqual(len(result['tool_calls']),1)
        self.assertEqual(result['tool_calls'][0]['function']['name'],'run_tests')
        with self.assertRaises(ValueError):
            decode_native('{"tool_calls":[{},{}]}',turn=3)

if __name__=='__main__':
    unittest.main()
