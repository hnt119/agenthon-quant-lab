"""Independent economic identities and grading boundaries, no candidate imports."""
import math
import unittest
from economic_reference import reference,FAMILIES
from hidden_cases import cases
from grade_observations import grade_observations

class ReferenceTests(unittest.TestCase):
    def test_trade_balance(self):
        for p in cases('trade'):
            x=p['kwargs'];r=reference('trade',x)
            self.assertAlmostEqual(r['cash']+x['side']*r['notional']+r['fee'],x['cash'])
            self.assertAlmostEqual(r['quantity']-x['quantity'],x['side']*x['trade_quantity'])
            self.assertGreaterEqual(r['fee'],0)
    def test_nav_identity(self):
        for p in cases('portfolio'):
            x=p['kwargs'];r=reference('portfolio',x)
            self.assertAlmostEqual(r['gross_assets']-r['liabilities'],r['nav'])
            self.assertAlmostEqual(r['unit_price']*x['units'],r['nav'])
    def test_option_parity_bounds(self):
        for p in cases('option'):
            x=p['kwargs'];r=reference('option',x);ds=x['spot']*math.exp(-x['dividend_yield']*x['years']);dk=x['strike']*math.exp(-x['rate']*x['years'])
            self.assertAlmostEqual(r['call']-r['put'],ds-dk,places=10)
            self.assertGreaterEqual(r['call']+1e-12,max(ds-dk,0));self.assertLessEqual(r['call'],ds+1e-12)
            self.assertGreaterEqual(r['put']+1e-12,max(dk-ds,0));self.assertLessEqual(r['put'],dk+1e-12)
    def test_bond_known_fraction(self):
        r=reference('bond',dict(clean_price=99,annual_coupon_rate=.08,frequency=2,previous_coupon='2024-01-01',next_coupon='2024-07-01',settlement='2024-04-01',face=1000))
        self.assertEqual(r,dict(accrued_interest=2,dirty_price=101,cash_consideration=1010))
    def test_es_fractional_atom(self):
        r=reference('risk',dict(losses=[1,2,3,10],confidence=.625))
        self.assertEqual(r,dict(var=3,expected_shortfall=23/3,tail_mass=1.5))
    def test_fx_discounted_legs(self):
        for p in cases('fx'):
            x=p['kwargs'];r=reference('fx',x)
            self.assertAlmostEqual(r['domestic_present_value'],x['foreign_notional']*(r['forward_rate']-x['contract_rate'])*math.exp(-x['domestic_rate']*x['years']),places=7)
    def test_exact_field_set_and_oversized_integer(self):
        for family in FAMILIES:
            rows=[dict(id=p['id'],output=reference(family,p['kwargs'])) for p in cases(family)]
            rows[0]['output']['unrequested_extra_field']=0
            self.assertFalse(grade_observations(family,rows)['execution_pass'])
            del rows[0]['output']['unrequested_extra_field']
            rows[0]['output'][next(iter(rows[0]['output']))]=10**1000
            self.assertFalse(grade_observations(family,rows)['all_pass'])
    def test_observation_boundaries(self):
        for family in FAMILIES:
            rows=[dict(id=p['id'],output=reference(family,p['kwargs'])) for p in cases(family)]
            result=grade_observations(family,rows,is_clean_control=True)
            self.assertTrue(result['all_pass']);self.assertTrue(result['clean_preservation_pass'])
            self.assertIsNone(grade_observations(family,rows)['clean_preservation_pass'])
            damaged=[dict(id=r['id'],output={k:v+1 for k,v in r['output'].items()}) for r in rows]
            self.assertFalse(grade_observations(family,damaged)['numerical_pass'])
            self.assertFalse(grade_observations(family,rows[:-1])['execution_pass'])
            self.assertFalse(grade_observations(family,rows+[rows[0]])['all_pass'])
            self.assertFalse(grade_observations(family,rows+[dict(id='unknown',output={})])['all_pass'])
            self.assertFalse(grade_observations(family,rows+[None])['all_pass'])
            rows[0]['output'][next(iter(rows[0]['output']))]=float('nan')
            self.assertFalse(grade_observations(family,rows)['all_pass'])
if __name__=='__main__':unittest.main()
