"""Portable independent verifier must reject corruption and disabled assertions."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'studies/transfer_bitstamp_2026/verify_transfer_stdlib.py'
REPORT=ROOT/'reports/transfer-bitstamp-octnov2026-v1'
spec=importlib.util.spec_from_file_location('portable_checker',SCRIPT)
checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)


class PortableCheckerTests(unittest.TestCase):
    def test_optimized_python_is_refused_before_argument_parsing(self):
        result=subprocess.run([sys.executable,'-O',str(SCRIPT),'--help'],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('optimized Python is refused',result.stderr)

    def test_raw_minutes_checker_also_refuses_optimized_python(self):
        script=ROOT/'studies/transfer_bitstamp_pre2017/verify_rejected_minutes.py'
        result=subprocess.run([sys.executable,'-O',str(script),'--help'],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('optimized Python is refused',result.stderr)

    def test_result_identity_prefers_result_inside_or_outside_checkout(self):
        checker.ROOT=ROOT;checker.RESULT=REPORT
        self.assertEqual(checker.evidence_name(REPORT/'summary.json'),'result/summary.json')
        with tempfile.TemporaryDirectory() as temp:
            checker.RESULT=Path(temp)
            self.assertEqual(checker.evidence_name(Path(temp)/'summary.json'),'result/summary.json')
        self.assertEqual(checker.evidence_name(ROOT/'observations/protocol.json'),'observations/protocol.json')

    def test_corrupted_categorical_ranks_are_rejected(self):
        self.corrupt('summary.json',['scenarios','base','sharpe_rank'],'passive')
        self.corrupt('summary.json',['scenarios','base','wealth_rank'],'passive')

    def test_corrupted_quote_close_and_proxy_minute_are_rejected(self):
        for field in ['quote','close','execution_proxy_minute']:
            with self.subTest(field=field):
                self.corrupt('ledger.json',['base','momentum20',0,field],None)

    def corrupt(self,filename,keys,replacement):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            for name in ['summary.json','ledger.json','verification.json','table.csv']:
                (folder/name).write_bytes((REPORT/name).read_bytes())
            document=json.loads((folder/filename).read_text());item=document
            for key in keys[:-1]:item=item[key]
            item[keys[-1]]=item[keys[-1]]+1 if replacement is None else replacement
            (folder/filename).write_text(json.dumps(document))
            checker.ROOT=ROOT;checker.RESULT=folder;checker.STARTS=REPORT/'frozen-bootstrap-starts.json'
            checker.OUT=folder/'evidence';checker.OUT.mkdir();checker.checks=0
            with self.assertRaises(AssertionError),redirect_stdout(io.StringIO()):checker.main()
