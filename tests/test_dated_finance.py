import copy
from datetime import date, timedelta
import math
import unittest

from studies.dated_discrepancy.finance import (
    PROGRAM_OPTIONS, clean_program, contract_text, discrepancy, independent, independent_metrics,
    independent_winners, metrics, program_schema, simulate, validate_program, winners,
)


def fixture():
    prices = [100, 100, 100, 120, 60, 130, 80, 110, 90, 150]
    bars = [dict(date=str(date(2020, 12, 25)+timedelta(days=i)), open=100+(i%3)*3, close=p)
            for i,p in enumerate(prices)]
    return dict(id='synthetic', initial_cash=10000, fee_bps=100, slippage_bps=20,
                lookback=2, passive_weight=.5, comparison='gt', fee_basis='fill', fee_sides='both',
                evaluation_start=bars[4]['date'], rebalance_dates=[bars[4]['date'],bars[7]['date']], bars=bars)


class DatedFinanceTests(unittest.TestCase):
    def test_strict_output_schema_agrees_with_rule_validation(self):
        schema = program_schema()
        self.assertEqual(schema['type'], 'object')
        self.assertIs(schema['additionalProperties'], False)
        self.assertEqual(set(schema['required']), set(clean_program()))
        self.assertEqual(set(schema['properties']), set(clean_program()))
        for field, options in PROGRAM_OPTIONS.items():
            declaration = schema['properties'][field]
            self.assertEqual(declaration['type'], 'integer' if type(options[0]) is int else 'string')
            self.assertEqual(declaration['enum'], options)
            self.assertEqual(set(declaration), {'type', 'enum'})
            for value in options:
                candidate = clean_program()
                candidate[field] = value
                self.assertEqual(validate_program(candidate), candidate)
            candidate = clean_program()
            candidate[field] = 'unsupported'
            with self.assertRaises(ValueError):
                validate_program(candidate)
        self.assertEqual(schema['properties']['lookback'], {'type':'integer','minimum':2,'maximum':60})
        self.assertEqual(schema['properties']['passive_weight'], {'type':'number','minimum':0,'maximum':1})
        for field, outside in [('lookback', 61), ('passive_weight', 1.01)]:
            candidate = clean_program()
            candidate[field] = outside
            with self.assertRaises(ValueError):
                validate_program(candidate)

    def test_independent_clean_books_all_contract_variants(self):
        for basis in ('fill','quote'):
            for sides in ('both','buy','sell'):
                for comparison in ('gt','lt','ge'):
                    path=fixture()
                    path.update(fee_basis=basis,fee_sides=sides,comparison=comparison)
                    actual=simulate(clean_program(path),path)
                    expected=independent(path)
                    self.assertIsNone(discrepancy(actual,expected),(basis,sides,comparison,discrepancy(actual,expected)))
                    self.assertEqual(winners(actual),independent_winners(expected))
                    for arm in ('active','passive'):
                        for key,value in independent_metrics(expected)[arm].items():
                            other=metrics(actual)[arm][key]
                            if value is None:
                                self.assertIsNone(other)
                            else:
                                self.assertTrue(math.isclose(other,value,rel_tol=1e-10,abs_tol=1e-7),(arm,key))

    def test_hand_buy_fee_slip_and_first_return(self):
        path=fixture()
        first=simulate(clean_program(path),path)[0]
        q=10000/(103*1.002*1.01)
        self.assertAlmostEqual(first['units'],q)
        self.assertAlmostEqual(first['fee'],q*103*1.002*.01)
        self.assertAlmostEqual(first['cash'],0)
        self.assertAlmostEqual(first['equity'],q*60)
        self.assertAlmostEqual(first['daily_return'],q*60/10000-1)
        self.assertEqual(first['information_time'],'2020-12-29T00:00:00Z')
        self.assertEqual(first['execution_time'],'2020-12-29T00:05:00Z')

    def test_post_cost_passive_weight(self):
        path=fixture()
        first=next(r for r in simulate(clean_program(path),path) if r['arm']=='passive')
        raw_equity=first['cash']+first['units']*first['quote']
        self.assertAlmostEqual(first['units']*first['quote']/raw_equity,.5)

    def test_each_declared_fault_is_detected(self):
        path=fixture()
        variants={'signal_lag':0,'comparison':'lt','fee_basis':'equity','fee_sides':'buy',
                  'slippage':'favorable','return_origin':'first_close','mark':'open',
                  'passive_schedule':'daily','carry':'cash_at_year'}
        for field,value in variants.items():
            program=clean_program(path);program[field]=value
            with self.subTest(field=field):
                self.assertIsNotNone(discrepancy(simulate(program,path),independent(path)))

    def test_future_mutation_and_year_carry(self):
        path=fixture();program=clean_program(path)
        early=simulate(program,path)
        changed=copy.deepcopy(path)
        changed['bars'][-1]['close']*=3
        revised=simulate(program,changed)
        self.assertEqual([r for r in early if r['date']<'2021-01-03'],
                         [r for r in revised if r['date']<'2021-01-03'])
        for arm in ('active','passive'):
            rows=[r for r in early if r['arm']==arm]
            for a,b in zip(rows,rows[1:]):
                self.assertEqual(a['cash'],b['cash_before'])
                self.assertEqual(a['units'],b['units_before'])

    def test_invalid_interface_paths_and_corruptions(self):
        path=fixture();program=clean_program(path)
        for field,value in [('lookback',True),('passive_weight',True),('signal_lag',False),('mark','eval')]:
            bad=copy.deepcopy(program);bad[field]=value
            with self.assertRaises(ValueError):validate_program(bad)
        for change in ('duplicate','missing','nan'):
            bad=copy.deepcopy(path)
            if change=='duplicate':bad['bars'][1]['date']=bad['bars'][0]['date']
            if change=='missing':bad['evaluation_start']='2025-01-01'
            if change=='nan':bad['bars'][0]['close']=float('nan')
            with self.assertRaises(ValueError):independent(bad)
        expected=independent(path)
        for field in ('cash','units','fee','daily_return','equity','target'):
            bad=copy.deepcopy(expected);bad[0][field]+=1
            self.assertIsNotNone(discrepancy(bad,expected))
        self.assertIn('first_close assigns zero day-one return',contract_text(path))

    def test_ties_and_undefined_ranks(self):
        path=fixture()
        for bar in path['bars']:bar.update(open=100,close=100)
        path.update(fee_bps=0,slippage_bps=0)
        self.assertEqual(independent_winners(independent(path)),dict(sharpe='undefined',wealth='tie'))


if __name__=='__main__':unittest.main()
