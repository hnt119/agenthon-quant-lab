"""Portable authored financial/development checks; no Docker or provider calls."""
from fractions import Fraction
from pathlib import Path
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
OLD='withholding = (principal + gross_interest) * tax_rate'
GOOD='withholding = gross_interest * tax_rate'

class DepositTests(unittest.TestCase):
    def test_nine_public_files_and_contract(self):
        files=[p for p in (HERE/'development_deposit').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        self.assertEqual(len(files),9)
        spec=json.loads((HERE/'development_deposit/case_spec.json').read_text())
        self.assertEqual(spec['family'],'term_deposit_withholding')
        self.assertEqual(spec['fields'],['gross_interest','withholding_tax','net_interest','maturity_cash'])
    def test_independent_expected_and_authored_repair(self):
        # Rational arithmetic, independent of the implementation under repair.
        gross=Fraction(15000)*Fraction(73,1000)*Fraction(90,365)
        tax=gross*Fraction(17,100)
        expected={'gross_interest':float(gross),'withholding_tax':float(tax),
                  'net_interest':float(gross-tax),'maturity_cash':float(Fraction(15000)+gross-tax)}
        self.assertEqual(expected,{'gross_interest':270.,'withholding_tax':45.9,'net_interest':224.1,'maturity_cash':15224.1})
        with tempfile.TemporaryDirectory() as temporary:
            project=Path(temporary)/'project'
            shutil.copytree(HERE/'development_deposit',project,ignore=shutil.ignore_patterns('__pycache__'))
            tests=[sys.executable,'-B','-m','unittest','discover','-s','tests','-v']
            initial=subprocess.run(tests,cwd=project,capture_output=True,text=True)
            self.assertEqual(initial.returncode,1,initial.stdout+initial.stderr)
            self.assertIn('FAILED (failures=2)',initial.stderr)
            core=project/'finproj/core.py';core.write_text(core.read_text().replace(OLD,GOOD))
            fixed=subprocess.run(tests,cwd=project,capture_output=True,text=True)
            self.assertEqual(fixed.returncode,0,fixed.stdout+fixed.stderr)
            request=json.loads((project/'case_spec.json').read_text())['examples'][0]
            result=subprocess.run([sys.executable,'-B','-m','finproj'],cwd=project,input=json.dumps(request),capture_output=True,text=True,check=True)
            values=json.loads(result.stdout)
            self.assertEqual(set(values),set(expected))
            for key,value in expected.items():self.assertAlmostEqual(values[key],value)
    def test_frozen_payloads_and_rehearsal_source_hash(self):
        import hashlib
        spec=importlib.util.spec_from_file_location('neutral_deposit_freeze',HERE/'rehearse_deposit.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        frozen=json.loads((HERE/'neutral-scripts.json').read_text())
        self.assertEqual(frozen['script_sha256'],hashlib.sha256((HERE/'rehearse_deposit.py').read_bytes()).hexdigest())
        self.assertEqual(len(frozen['rows']),8)
        for row in frozen['rows']:
            self.assertEqual(row['scripted_responses'],module.policies(row['method']))

    def test_public_rehearsal_receipt_contains_no_host_paths(self):
        receipt=HERE/'deposit-mechanism-rehearsal.json'
        if not receipt.exists():
            self.skipTest('Run the separate offline Docker rehearsal first')
        text=receipt.read_text()
        for private in ('/private/','/Users/','/var/folders/','/tmp/','file://'):
            self.assertNotIn(private,text)
        data=json.loads(text)
        self.assertEqual(data['live_model_calls'],0)
        self.assertEqual(data['scored_assignments'],0)
        self.assertEqual(data['development_assignments'],8)
        self.assertEqual(data['mock_generation_envelopes'],22)
        self.assertEqual(data['mock_count_envelopes'],22)
        self.assertEqual(len(data['rows']),8)
        for row in data['rows']:
            self.assertEqual(row['state']['status'],'completed')
            self.assertTrue(row['final_test']['passed'])
            self.assertEqual(set(row['final_output']),set(data['independent_expected']))
            for key,value in data['independent_expected'].items():
                self.assertAlmostEqual(row['final_output'][key],value)

    def test_frozen_scripts_keep_economic_edit_unchanged(self):
        from final_wire.action_contract import decode_text
        spec=importlib.util.spec_from_file_location('neutral_deposit_rehearsal',HERE/'rehearse_deposit.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        self.assertEqual([len(module.policies(m)) for m in ('direct','react','self_debugging','swe_agent_official')],[1,4,2,4])
        decoded=[json.loads(decode_text(json.dumps(step),'self_debugging')) for step in module.policies('self_debugging')]
        first,second=decoded
        self.assertEqual(first['edits'][0],{'path':'finproj/core.py','old':OLD,'new':GOOD+' + 1.0'})
        self.assertEqual(second['edits'][0],{'path':'finproj/core.py','old':GOOD+' + 1.0','new':GOOD})
        native=module.policies('swe_agent_official')
        self.assertEqual([step['name'] for step in native],['run_tests','str_replace_editor','str_replace_editor','submit'])
        self.assertTrue(all(set(step)=={'name','arguments'} for step in native))

if __name__=='__main__':unittest.main()
