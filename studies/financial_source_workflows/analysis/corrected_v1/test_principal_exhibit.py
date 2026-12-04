"""Read-only exhibit tests, no candidate execution."""
import unittest
from corrected_analysis import DEFAULT_BUNDLE,load
from principal_exhibit import build

class PrincipalExhibitTests(unittest.TestCase):
    def test_exhibit_matches_published_bytes_and_separates_diagnostic(self):
        result=build();self.assertEqual(result,load(DEFAULT_BUNDLE/'public.json'))
        self.assertEqual(len(result['official_acceptance_rows']),8);self.assertEqual(len(result['unchanged_source_numerical_diagnostic']),4)
        self.assertEqual(result['official_acceptance_totals']['verified_correct'],91)
        self.assertTrue(all(not r['registered_interface_accepted'] and r['numerical_diagnostic_pass'] for r in result['unchanged_source_numerical_diagnostic']))
    def test_held_and_public_diagnostic_denominators(self):
        result=build();self.assertEqual(result['diagnostic_summary'],dict(programs=4,protected_public_suites_passed=4,public_examples_passed=12,held_passed=33,held_total=33))
    def test_primary_remains_missing_not_a_point_estimate(self):
        primary=build()['registered_primary'];self.assertEqual(primary['sharp_bounds_cases'],[-1,0]);self.assertIsNone(primary['point_effect_percentage_points']);self.assertIsNone(primary['family_reference'])
if __name__=='__main__':unittest.main()
