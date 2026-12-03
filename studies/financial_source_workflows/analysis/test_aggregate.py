from copy import deepcopy
import unittest
from aggregate import aggregate,exact_family_enumeration,markdown
from make_fixture import fixture

class AggregateTests(unittest.TestCase):
    def setUp(self):self.doc=fixture()
    def run_doc(self):return aggregate(self.doc['assignments'],self.doc['case_manifest'],data_kind=self.doc['data_kind'])
    def primary(self,r):return next(c for c in r['comparisons'] if c['registered_primary'])
    def test_fixture_counts_and_primary(self):
        r=self.run_doc();self.assertFalse(r['measurement_claim']);self.assertEqual(len(r['rows']),8)
        rows={(x['model'],x['method']):x for x in r['rows']};d=rows['gpt-6-luna','direct'];a=rows['gpt-6-luna','swe_agent_official']
        self.assertEqual((d['correct'],d['repairs'],d['preserved'],d['new_errors']),(8,2,6,0))
        self.assertEqual((a['correct'],a['repairs'],a['preserved'],a['new_errors']),(9,4,5,1))
        p=self.primary(r);self.assertAlmostEqual(p['difference_percentage_points'],100/12);self.assertEqual(p['conditional_enumeration']['enumerated_assignments'],64)
        self.assertIn('NOT MEASUREMENTS',markdown(r))
    def test_missing_is_missing_and_resources_unknown(self):
        self.doc['assignments'].pop(0);r=self.run_doc();row=r['rows'][0]
        self.assertEqual(row['missing'],1);self.assertEqual(row['graded'],11);self.assertEqual(row['preserved'],5)
        self.assertEqual(row['resources']['model_calls']['unknown_assignments'],1);self.assertIsNone(row['resources']['model_calls']['complete_total'])
        self.assertIsNone(self.primary(r)['difference_percentage_points'])
    def test_ungraded_incomplete_distinct(self):
        self.doc['assignments'][0]['final_grade']=None;self.doc['assignments'][0]['stop_reason']='timeout';r=self.run_doc()
        self.assertEqual(r['rows'][0]['ungraded'],1);self.assertEqual(r['rows'][0]['invalid_outputs'],0);self.assertEqual(r['rows'][0]['operational_counts']['incomplete'],1)
        self.assertIsNone(self.primary(r)['difference_percentage_points'])
    def test_invalid_is_distinct_terminal_failure(self):
        row=self.doc['assignments'][0];row['final_grade']={k:False for k in ('execution_pass','numerical_pass','regression_pass','all_pass')};row['stop_reason']='invalid_output';r=self.run_doc()
        self.assertEqual(r['rows'][0]['invalid_outputs'],1);self.assertEqual(r['rows'][0]['new_errors'],1);self.assertEqual(self.primary(r)['status'],'complete')
    def test_unknown_operational_suspends_even_if_graded(self):
        self.doc['assignments'][0]['stop_reason']='unrecognized';r=self.run_doc();self.assertEqual(r['rows'][0]['operational_counts']['unknown'],1);self.assertIsNone(self.primary(r)['difference_percentage_points'])
    def test_cost_unknown_not_zero(self):
        row=self.run_doc()['rows'][0];cost=row['resources']['cost_nanousd'];self.assertEqual(cost['known_total'],11000000);self.assertIsNone(cost['complete_total']);self.assertEqual(cost['unknown_assignments'],1);self.assertEqual(row['resources']['held_nanousd']['complete_total'],0)
    def test_duplicate_rejected(self):
        self.doc['assignments'].append(deepcopy(self.doc['assignments'][0]))
        with self.assertRaises(ValueError):self.run_doc()
    def test_metadata_and_grade_mismatch_rejected(self):
        self.doc['assignments'][0]['family']='other'
        with self.assertRaises(ValueError):self.run_doc()
        self.doc=fixture();self.doc['assignments'][0]['baseline_grade']['all_pass']=False
        with self.assertRaises(ValueError):self.run_doc()
    def test_nonfinite_negative_and_boolean_cost_rejected(self):
        for value in (float('nan'),-1,True,.5):
            self.doc=fixture();self.doc['assignments'][0]['cost_nanousd']=value
            with self.assertRaises(ValueError):self.run_doc()
    def test_sharp_missing_final_bounds_and_reliability(self):
        self.doc['assignments'].pop(0)
        r=self.run_doc();p=self.primary(r);bounds=p['sharp_observed_correctness_bounds']
        self.assertEqual((bounds['lower_cases'],bounds['upper_cases']),(1,2))
        self.assertIsNone(p['difference_percentage_points'])
        row=r['rows'][0];self.assertEqual((row['attempted_assignments'],row['delivered_final_assignments'],row['delivered_verified_correct']),(11,11,7))
    def test_all_missing_bounds(self):
        self.doc['assignments']=[];p=self.primary(self.run_doc())
        self.assertEqual((p['sharp_observed_correctness_bounds']['lower_cases'],p['sharp_observed_correctness_bounds']['upper_cases']),(-12,12))
        self.assertNotIn('conditional_enumeration',p)
    def test_incomplete_and_newly_broken_probe_identity(self):
        row=self.doc['assignments'][0];row['stop_reason']='incomplete';row['baseline_grade']['details']=[dict(id='already-good',numerical_pass=True),dict(id='already-bad',numerical_pass=False)]
        row['final_grade']['details']=[dict(id='already-good',numerical_pass=False),dict(id='already-bad',numerical_pass=False)]
        result=self.run_doc()['rows'][0]
        self.assertEqual(result['operational_counts']['incomplete'],1)
        self.assertEqual(result['newly_broken_baseline_passing_probe_count'],1)
        self.assertEqual(result['newly_broken_baseline_passing_probes'][0]['probe'],'already-good')
    def test_exact_enumeration_zero_and_extreme(self):
        r=exact_family_enumeration([0]*6,12);self.assertEqual(r['one_sided_tail_fraction'],1);self.assertEqual(r['two_sided_tail_fraction'],1)
        r=exact_family_enumeration([1]*6,12);self.assertEqual(r['one_sided_tail_fraction'],1/64);self.assertEqual(r['two_sided_tail_fraction'],2/64)
if __name__=='__main__':unittest.main()
