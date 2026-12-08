"""Financial oracle acceptance, manual micro-case, and corruption rejection."""
from copy import deepcopy
import csv
from datetime import date, timedelta
import json
from pathlib import Path
import tempfile
import unittest

from studies.backtest_errors.independent import audit, check_metrics, reconstruct

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / 'experiments/btc-financial-v1/sessions.csv'


class IndependentBacktestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.references = {case: reconstruct(CSV, case) for case in
                          ('clean', 'future_close', 'sale_fee_omitted', 'cash_restart')}

    def test_source_books_accepted_only_under_declared_mechanism(self):
        # Production imports belong only in the test, never in the oracle.
        from studies.backtest_errors.books import load_inputs, evaluate
        inputs = load_inputs()
        clean = self.references['clean']
        for case, reference in self.references.items():
            candidate = evaluate(inputs, case)
            with self.subTest(case=case):
                self.assertEqual(audit(candidate['entries'], reference)['status'], 'passed')
                self.assertEqual(check_metrics(candidate['portfolios'], reference)['status'], 'passed')
                self.assertEqual(audit(candidate['entries'], clean)['status'],
                                 'passed' if case == 'clean' else 'failed')

    def test_self_acceptance_all_paths_and_all_material_metrics(self):
        for case, ref in self.references.items():
            with self.subTest(case=case):
                self.assertEqual(audit(ref['entries'], ref)['status'], 'passed')
                result = check_metrics(ref['portfolios'], ref)
                self.assertEqual(result['status'], 'passed')
                self.assertEqual(result['period_summaries'], 12)
                self.assertEqual(len(ref['entries']), 3654)

    def test_passive_unchanged_across_all_mechanisms(self):
        paths = [[r for r in ref['entries'] if r['arm'] == 'passive_mix']
                 for ref in self.references.values()]
        for path in paths[1:]:
            self.assertEqual(path, paths[0])

    def test_first_semantic_failure_is_frozen_date_and_field_order(self):
        clean = self.references['clean']
        future = self.references['future_close']
        result = audit(future['entries'], clean)
        self.assertEqual((result['date'], result['field']), ('2020-01-01', 'signal_session'))
        omitted = audit(self.references['sale_fee_omitted']['entries'], clean)
        self.assertEqual(omitted['field'], 'fee')
        restarted = audit(self.references['cash_restart']['entries'], clean)
        self.assertEqual(restarted['date'], '2021-01-01')
        self.assertEqual(restarted['field'], 'before_cash')
        # Put a later violation before the original failure in storage: date-order audit wins.
        rows = deepcopy(clean['entries'])
        rows[-1]['fee'] += 1
        rows[0]['equity'] += 1
        self.assertEqual(audit(rows, clean)['date'], '2020-01-01')

    def test_daily_field_corruptions_both_accounts(self):
        ref = self.references['clean']
        for arm in ('momentum20', 'passive_mix'):
            index = next(i for i, r in enumerate(ref['entries']) if r['arm'] == arm)
            for field in ('carried_cash', 'carried_shares', 'before_cash', 'before_shares',
                          'target_for_open', 'cash', 'shares', 'fee', 'slippage_cost',
                          'equity', 'daily_return', 'turnover', 'exposure'):
                rows = deepcopy(ref['entries'])
                rows[index][field] = rows[index][field]+1
                with self.subTest(arm=arm, field=field):
                    result = audit(rows, ref)
                    self.assertEqual(result['status'], 'failed')
                    self.assertEqual(result['field'], field)
                    self.assertEqual(result['arm'], arm)
        for bad in (None, True, float('nan'), float('inf')):
            rows = deepcopy(ref['entries'])
            rows[0]['cash'] = bad
            self.assertEqual(audit(rows, ref)['status'], 'failed')

    def test_coverage_order_and_missing_field_rejected(self):
        ref = self.references['clean']
        self.assertEqual(audit(ref['entries'][:-1], ref)['status'], 'failed')
        rows = deepcopy(ref['entries'])
        rows[0], rows[1] = rows[1], rows[0]
        self.assertEqual(audit(rows, ref)['field'], 'date')
        rows = deepcopy(ref['entries'])
        del rows[0]['before_cash']
        self.assertEqual(audit(rows, ref)['field'], 'before_cash')

    def test_every_material_metric_is_independently_checked(self):
        for case, ref in self.references.items():
            for arm, periods in ref['portfolios'].items():
                for period, fields in periods.items():
                    for field, value in fields.items():
                        changed = deepcopy(ref['portfolios'])
                        changed[arm][period][field] = value+1 if value is not None else 0
                        with self.subTest(case=case, arm=arm, period=period, field=field):
                            result = check_metrics(changed, ref)
                            self.assertEqual(result['status'], 'failed')
                            self.assertEqual(result['field'], field)

    def test_hand_calculated_two_session_buy_sale_and_initial_return(self):
        protocol = json.loads((ROOT/'studies/backtest_errors/protocol.json').read_text())
        protocol['evaluation'] = ['2020-01-01', '2020-01-02']
        protocol['accounts']['initial_usd'] = 10000
        protocol['cost'] = {'fee_bps': 100, 'adverse_slippage_bps': 20}
        rows = []
        # Prior signal is positive on Dec 31 and negative on Jan 1.
        first = date(2019, 12, 1)
        for i in range(33):
            day = str(first+timedelta(days=i))
            close = 100
            if day == '2019-12-31':
                close = 200
            if day == '2020-01-01':
                close = 50
            rows.append(dict(date=day, close=close, price_5=100, minute_5=5))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'market.csv'
            with path.open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            ref = reconstruct(path, protocol=protocol)
        first, second = [r for r in ref['entries'] if r['arm'] == 'momentum20']
        units = 10000/(100.2*1.01)
        self.assertAlmostEqual(first['shares'], units)
        self.assertEqual(first['cash'], 0)
        self.assertAlmostEqual(first['equity'], units*50)
        self.assertAlmostEqual(first['daily_return'], units*50/10000-1)
        self.assertAlmostEqual(second['cash'], units*99.8*.99)
        self.assertEqual(second['shares'], 0)
        self.assertAlmostEqual(second['fee'], units*99.8*.01)
        # Passive weight uses 11 eligible strictly-prior signals: exactly one positive.
        self.assertEqual(ref['weights'][2020]['valid'], 11)
        self.assertEqual(ref['weights'][2020]['positive'], 1)
        passive = [r for r in ref['entries'] if r['arm'] == 'passive_mix']
        self.assertAlmostEqual(passive[0]['target_for_open'], 1/11)
        self.assertIsNone(passive[1]['target_for_open'])


if __name__ == '__main__':
    unittest.main()
