"""Offline static admission controls. No candidate execution or model access."""
import copy
import gzip
import importlib
import json
import os
from pathlib import Path
import sys
import unittest
from stdlib_feasibility import POLICIES,admit,DiagnosticRejected,public_requests

RUNTIME=os.environ.get('FINANCIAL_RUNTIME_ROOT')
REPORT=os.environ.get('FINANCIAL_REPORT_ROOT')

@unittest.skipUnless(RUNTIME and REPORT,'Set frozen runtime and public report locations')
class StaticAdmissionControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0,RUNTIME)
        cls.frozen=importlib.import_module('isolated_workspace')
        with gzip.open(Path(REPORT)/'capture.json.gz','rt') as stream:cls.capture=json.load(stream)
        cls.rows=[r for r in cls.capture['assignments'] if r['final_source_sha256'] in POLICIES]

    def test_four_exact_sources_admitted_without_changing_frozen_policy(self):
        before=copy.deepcopy((self.frozen.IMPORTS,self.frozen.ATTRIBUTES))
        self.assertEqual(len(self.rows),4)
        for row in self.rows:
            with self.subTest(family=row['family']):
                with self.assertRaises(self.frozen.SourceRejected):self.frozen.validate(row['final_sources'])
                fingerprint,_=admit(row['final_sources'],self.frozen)
                self.assertEqual(fingerprint,row['final_source_sha256'])
        self.assertEqual((self.frozen.IMPORTS,self.frozen.ATTRIBUTES),before)

    def test_changed_or_additional_sources_rejected_before_execution(self):
        for row in self.rows:
            changed=dict(row['final_sources']);changed['finproj/core.py']+='\n# neutral unreviewed change\n'
            with self.assertRaisesRegex(DiagnosticRejected,'unreviewed_source_hash'):admit(changed,self.frozen)
            changed=dict(row['final_sources']);changed['additional.py']='value = 1\n'
            with self.assertRaisesRegex(DiagnosticRejected,'source_shape'):admit(changed,self.frozen)

    def test_public_examples_include_protected_statement_without_importing_project(self):
        for row in self.rows:
            case=next(c for c in self.capture['case_manifest'] if c['case']==row['case'])
            requests,spec=public_requests(case['project_files'])
            self.assertEqual(len(requests),3)
            self.assertTrue(any(x['inputs']==spec['public_statement_check']['inputs'] for x in requests))
            self.assertTrue(any(x['label']=='test_statement_reconciliation' for x in requests))

if __name__=='__main__':unittest.main()
