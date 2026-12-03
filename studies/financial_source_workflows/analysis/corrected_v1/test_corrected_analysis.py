"""Offline checker tests. No models, network, Docker or candidate execution."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from corrected_analysis import correct_capture,eligible_from_rule,validate_grade,price_usage,check_public_bundle,digest,DEFAULT_BUNDLE,load as load_data
ROOT=DEFAULT_BUNDLE

def load(name):
    paths={'inputs/original-public-capture.json':'../capture.json.gz','inputs/final-rule-evidence.json':'final-rule-evidence.json','inputs/retained-docker-regrade.json':'retained-docker-regrade.json','inputs/original-public-replay-receipt.json':'../replay.json'}
    return load_data(ROOT/paths.get(name,name))

class CorrectedAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capture=load('inputs/original-public-capture.json');cls.evidence=load('inputs/final-rule-evidence.json');cls.regrades=load('inputs/retained-docker-regrade.json');cls.original_replay=load('inputs/original-public-replay-receipt.json')
    def check(self,capture=None,evidence=None,regrades=None,replay=None):return correct_capture(capture or self.capture,evidence or self.evidence,regrades or self.regrades,replay or self.original_replay)
    def cap_fact(self):return deepcopy(next(x for x in self.evidence['assignments'] if x['native_exit_status']=='submitted (exit_cost)'))
    def test_confirmed_totals_and_exactly_one_change(self):
        r=self.check();self.assertEqual(r['corrected_totals'],dict(scheduled=96,attempted=96,eligible=95,verified_correct=91,invalid_programs=4,missing_finals=1,repairs=46,preserved=45));self.assertEqual(len(r['classification_changes']),1);self.assertEqual(r['original_totals'],dict(eligible=94,verified_correct=90,invalid_programs=4,missing_finals=2))
    def test_corrected_native_row_and_resource_invariance(self):
        r=self.check();new=next(x for x in r['rows'] if x['model']=='gpt-6-luna' and x['method']=='swe_agent_official');old=next(x for x in r['original_rows'] if x['model']==new['model'] and x['method']==new['method'])
        self.assertEqual((new['eligible'],new['verified_correct'],new['repairs'],new['preserved'],new['missing_finals']),(11,11,6,5,1));self.assertEqual(old['resources'],new['resources']);self.assertEqual(r['resource_totals']['total_list_cost_nanousd'],575065000)
    def test_registered_primary_remains_unestimated(self):
        primary=next(x for x in self.check()['comparisons'] if x['registered_primary']);self.assertEqual(primary['sharp_bounds_cases'],[-1,0]);self.assertEqual(primary['resolved_pairs'],11);self.assertIsNone(primary['point_effect_percentage_points']);self.assertIsNone(primary['family_reference'])
    def test_every96_assignment_rule_is_applied(self):
        r=self.check();self.assertEqual(len(r['assignments']),96);self.assertEqual(sum(x['corrected_eligible'] for x in r['assignments']),95);self.assertTrue(r['reconciliation']['all96_final_rules_applied'])
    def test_original_inputs_unchanged(self):
        before=[digest(x) for x in (self.capture,self.evidence,self.regrades,self.original_replay)];self.check();self.assertEqual(before,[digest(x) for x in (self.capture,self.evidence,self.regrades,self.original_replay)])
    def test_cap_rule_independent_of_case_identity_or_correctness(self):
        fact=self.cap_fact();fact.update(case='synthetic-neutral-unit-example',model='gpt-6.2-sol');self.assertEqual(eligible_from_rule(fact),(True,'native_normal_call_cap_retained_edit'))
    def test_cap_rule_rejects_error_autosubmission(self):
        for status in ('submitted (exit_error)','submitted (exit_format)','exit_error',None):
            fact=self.cap_fact();fact['native_exit_status']=status;self.assertFalse(eligible_from_rule(fact)[0])
    def test_cap_rule_requires_every_dispatch_answered_settled(self):
        for name in ('answered_requests','settled_generation_calls','gateway_attempts','recorded_call_limit'):
            fact=self.cap_fact();fact[name]=5;self.assertFalse(eligible_from_rule(fact)[0])
    def test_cap_rule_requires_retained_successful_change(self):
        fact=self.cap_fact();fact['returned_changed_edits']=0;self.assertFalse(eligible_from_rule(fact)[0]);fact=self.cap_fact();fact['source_differs_from_initial']=False;self.assertFalse(eligible_from_rule(fact)[0])
    def test_non_native_rejected_action_does_not_become_final(self):
        fact=dict(method='direct',action_outcomes=['rejected']);self.assertFalse(eligible_from_rule(fact)[0]);fact['action_outcomes']=['proposal_accepted'];self.assertTrue(eligible_from_rule(fact)[0])
    def test_missing_independent_regrade_rejected(self):
        regrades=deepcopy(self.regrades);regrades['regrades']=[]
        with self.assertRaises(ValueError):self.check(regrades=regrades)
    def test_duplicate_proof_rejected(self):
        regrades=deepcopy(self.regrades);regrades['regrades'].append(deepcopy(regrades['regrades'][0]))
        with self.assertRaises(ValueError):self.check(regrades=regrades)
    def test_source_or_regrade_tamper_rejected(self):
        capture=deepcopy(self.capture);capture['assignments'][0]['final_sources']['finproj/core.py']+='\n# synthetic mutation'
        evidence=deepcopy(self.evidence);evidence['source_capture_sha256']=digest(capture);regrades=deepcopy(self.regrades);regrades['source_capture_sha256']=digest(capture)
        with self.assertRaises(ValueError):self.check(capture,evidence,regrades)
    def test_duplicate_or_missing_assignment_rejected(self):
        for mode in ('duplicate','missing'):
            capture=deepcopy(self.capture)
            if mode=='duplicate':capture['assignments'].append(deepcopy(capture['assignments'][0]))
            else:capture['assignments'].pop()
            evidence=deepcopy(self.evidence);evidence['source_capture_sha256']=digest(capture)
            with self.assertRaises(ValueError):self.check(capture,evidence)
    def test_grade_probe_counts_and_flags_checked(self):
        grade=deepcopy(self.capture['assignments'][0]['baseline_grade']);grade['passed']+=1
        with self.assertRaises(ValueError):validate_grade(grade)
        grade=deepcopy(self.capture['assignments'][0]['baseline_grade']);grade['execution_pass']=not grade['execution_pass']
        with self.assertRaises(ValueError):validate_grade(grade)
    def test_independent_pricing_reasoning_once(self):
        usage=dict(input_tokens=10,ordinary_input_tokens=4,cached_input_tokens=2,short_cache_write_tokens=1,long_cache_write_tokens=3,output_tokens=7,reasoning_tokens=5,total_tokens=17)
        self.assertEqual(price_usage('gpt-6-luna',usage),4*100+2*10+125+3*250+7*500)
        usage['reasoning_tokens']=8
        with self.assertRaises(ValueError):price_usage('gpt-6-luna',usage)
    def test_json_only_public_checker_never_invokes_runtime(self):
        with patch('corrected_analysis.subprocess.check_output',side_effect=AssertionError('No runtime calls')),patch('corrected_analysis.importlib.import_module',side_effect=AssertionError('No runtime import')):
            self.assertTrue(check_public_bundle(ROOT)['passed'])
    def test_public_result_schema(self):
        try:from jsonschema import Draft202012Validator
        except ImportError:self.skipTest("Optional structural schema check requires jsonschema")
        schema=load('corrected-result.schema.json');Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(self.check())
if __name__=='__main__':unittest.main()
