"""Independent economic and isolation checks for the successor authored roster."""
import copy
from fractions import Fraction
import unittest

from matched_v2 import cases, reference


class SuccessorCasesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet=cases.make_packet(b'unit-test-only-evaluation-seed-v2'.ljust(32,b'.'))

    def case(self, family, defective=False):
        return next(c for c in self.packet if c['family']==family and c['defective']==defective)

    def test_twelve_economic_families_and_independent_full_menu_qualification(self):
        receipt=reference.qualify_packet(self.packet)
        self.assertEqual((receipt['cases'],receipt['economic_families'],receipt['defective'],receipt['correct']),(36,12,24,12))
        self.assertGreaterEqual(receipt['independent_output_crosschecks'],7000)
        self.assertEqual(receipt['model_calls'],0)

    def test_menu_decorations_are_symmetric_for_every_authored_alternative(self):
        # Both offered numerical alternatives get the same syntactic treatment;
        # the presence of a sign complement cannot reveal the reference formula.
        for family in cases.EVALUATION_FAMILIES:
            menu=cases._menu(family)
            candidates={(row['stage'],row['expression']) for row in menu.values() if row['stage']}
            for stage,correct,wrong in cases.FAMILIES[family]['legs']:
                for expression in (correct,wrong):
                    self.assertIn((stage,expression),candidates)
                    self.assertIn((stage,'0 - ('+expression+')'),candidates)
            ordered=[(row['stage'],row['expression']) for key,row in menu.items() if key!='KEEP']
            self.assertEqual(ordered,sorted(ordered,key=lambda value:cases.sha256(('\0'.join(value)).encode()).hexdigest()))

    def test_two_causes_share_final_wealth_but_have_distinct_intermediate_states(self):
        for family in cases.EVALUATION_FAMILIES:
            starts=[c for c in self.packet if c['family']==family and c['defective']]
            a,b=(reference.actual(c,'KEEP',c['inputs']) for c in starts)
            self.assertEqual(a['closing_wealth'],b['closing_wealth'],family)
            self.assertTrue(any(a[s]!=b[s] for s in cases.inspection_stages(starts[0])),family)

    def test_smoke_contract_and_cases_are_excluded_from_the_evaluation(self):
        smoke=cases.smoke_packet()
        self.assertEqual(len(smoke),2)
        self.assertEqual(sum(c['defective'] for c in smoke),1)
        self.assertFalse(set(c['family'] for c in smoke)&set(c['family'] for c in self.packet))
        self.assertFalse(set(c['id'] for c in smoke)&set(c['id'] for c in self.packet))
        self.assertEqual(reference.qualify_packet(smoke)['cases'],2)

    def test_fee_rounding_half_away_from_zero_in_two_separate_implementations(self):
        for raw,wanted in [('1.005','1.01'),('-1.005','-1.01'),('0.0049','0'),('0.005','0.01')]:
            self.assertEqual(Fraction(wanted),cases.cents(Fraction(raw)))
            self.assertEqual(Fraction(wanted),reference._cent(Fraction(raw)))
        sample=self.case('spot_execution')
        inputs=dict(sample['inputs'],quantity='1',quote='1',fee_bps='50',slip_bps='0')
        self.assertEqual(reference.expected(sample,inputs)['commission'],'0.01')
        self.assertEqual(cases.execute_inputs(sample,'KEEP',inputs),reference.expected(sample,inputs))

    def test_changed_holdout_cannot_change_public_view_or_selected_edit(self):
        original=copy.deepcopy(self.packet[0]);changed=copy.deepcopy(original)
        changed['probes'][0]['cash']='17'
        self.assertEqual(cases.public_case(original),cases.public_case(changed))
        self.assertEqual(cases.program_for_edit(original,'KEEP'),cases.program_for_edit(changed,'KEEP'))
        public=cases.public_case(original)
        public['program'][next(iter(public['program']))]='forged'
        self.assertNotEqual(public['program'],original['program'])
        self.assertEqual(set(public),{'spec','inputs','program','allowed_edits','original_output'})
        self.assertNotIn('probes',str(cases.public_case(original)))

    def test_direct_references_cover_financial_gain_loss_and_watermark_boundaries(self):
        future=self.case('futures_margin')
        self.assertLess(Fraction(reference.expected(future,dict(future['inputs'],settlement='101'))['variation_loss']),0)
        tax=self.case('realized_gain_tax')
        self.assertEqual(reference.expected(tax,dict(tax['inputs'],sale_price='50',basis_per_share='80'))['gain_tax'],'0')
        fund=self.case('fund_accrual')
        self.assertEqual(reference.expected(fund,dict(fund['inputs'],high_water_mark='20000'))['performance_charge'],'0')
        dividend=self.case('dividend_withholding')
        got=reference.expected(dividend,dividend['inputs'])
        self.assertEqual(Fraction(got['closing_wealth']),Fraction(got['closing_cash'])+Fraction(got['closing_asset']))

    def test_hidden_transactions_vary_drivers_and_preserve_discrete_domain_inputs(self):
        for case in self.packet:
            self.assertEqual(len(case['probes']),4)
            self.assertEqual(len({tuple(sorted(p.items())) for p in case['probes']}),4)
            for probe in case['probes']:
                for key in ('contracts','multiplier','days','accrual_days'):
                    if key in probe:
                        self.assertEqual(Fraction(probe[key]).denominator,1)
                        self.assertGreater(Fraction(probe[key]),0)
                if case['family']=='fx_remittance':
                    self.assertGreater(Fraction(probe['ask']),Fraction(probe['mid']))

    def test_every_edit_observation_matches_independent_reference_and_never_mutates_input(self):
        for case in self.packet:
            before=copy.deepcopy(case)
            for stage in cases.inspection_stages(case):
                self.assertEqual(cases.inspect_case(case,stage),reference.inspect(case,stage))
            for edit in case['allowed_edits']:
                self.assertEqual(cases.execute_public(case,edit),reference.execution_observation(case,edit))
            self.assertEqual(before,case)

    def test_unknown_edits_stages_and_executable_source_are_rejected(self):
        sample=self.packet[0]
        with self.assertRaises(ValueError):cases.program_for_edit(sample,'REPAIR_WITH_PYTHON')
        with self.assertRaises(ValueError):cases.inspect_case(sample,'private_expected_balance')
        self.assertFalse(reference.grade(sample,'unknown')['valid'])
        forged=copy.deepcopy(sample)
        first=next(iter(forged['program']))
        forged['program'][first]="__import__('os').system('echo bad')"
        with self.assertRaises(ValueError):cases.execute_inputs(forged,'KEEP',forged['inputs'])
        self.assertFalse(reference.grade(forged,'KEEP')['valid'])

    def test_packet_identity_is_deterministic_per_seed_and_separate_across_seeds(self):
        seed=b'unit-test-only-evaluation-seed-v2'.ljust(32,b'.')
        self.assertEqual(self.packet,cases.make_packet(seed))
        different=cases.make_packet(b'another-held-test-seed'.ljust(32,b'.'))
        self.assertFalse({c['id'] for c in different}&{c['id'] for c in self.packet})


if __name__=='__main__':
    unittest.main()
