"""Disposable synthetic minute labels exercise admission, never market outcomes."""
from datetime import date
import io
import unittest
from studies.transfer_bitstamp_pre2017.admission import scan


class AdmissionTests(unittest.TestCase):
    start = date(2012, 1, 1)
    epoch = 1325376000

    def rows(self, omit=(), zero=(), extra=()):
        rows = ['timestamp,open,high,low,close,volume']
        for m in range(1440):
            if m not in omit:
                rows.append(f'{self.epoch+m*60},10,10,10,10,{0 if m in zero else 1}')
        rows.extend(extra)
        return io.StringIO('\n'.join(rows)+'\n')

    def run_scan(self, **kw):
        return scan(self.rows(**kw), self.start, self.start)

    def test_complete_day_admitted_and_delays_exact(self):
        report, days = self.run_scan()
        self.assertEqual(report['status'], 'ADMITTED')
        self.assertEqual((days[0]['minute_5'], days[0]['minute_30']), (5,30))
        self.assertFalse(report['performance_computed'])

    def test_sparse_labels_block_even_when_trade_proxies_exist(self):
        report, days = self.run_scan(omit=range(100,120))
        self.assertEqual(report['status'], 'BLOCKED')
        self.assertEqual(days[0]['coverage_failure'], 1)
        self.assertEqual(days[0]['no_proxy_30'], 0)

    def test_zero_volume_grid_does_not_create_executable_fill(self):
        report, days = self.run_scan(zero=range(1440))
        self.assertEqual(report['status'], 'BLOCKED')
        self.assertEqual(days[0]['labels'], 1440)
        self.assertEqual(days[0]['no_proxy_30'], 1)
        self.assertIsNone(days[0]['minute_30'])

    def test_duplicate_does_not_fix_missing_coverage(self):
        row=f'{self.epoch},10,10,10,10,1'
        report, days = self.run_scan(omit=range(100,120),extra=[row]*20)
        self.assertEqual(days[0]['labels'],1420)
        self.assertEqual(report['violations']['duplicates'],20)
        self.assertEqual(report['violations']['unordered'],1)
        self.assertEqual(report['status'],'BLOCKED')

    def test_invalid_and_nonflat_zero_volume_are_separate_failures(self):
        extra=[f'{self.epoch+1},10,9,8,10,1',f'{self.epoch+2},10,11,9,10,0']
        report,_=self.run_scan(extra=extra)
        self.assertEqual(report['violations']['invalid_ohlcv'],1)
        self.assertEqual(report['violations']['nonflat_zero_volume'],1)
        self.assertEqual(report['violations']['off_minute'],2)

    def test_absent_day_retained(self):
        report,days=scan(self.rows(),self.start,date(2012,1,2))
        self.assertEqual(len(days),2)
        self.assertEqual(report['violations']['absent_day'],1)
        self.assertEqual(days[1]['missing_labels'],1440)

    def test_schema_and_width_rejected(self):
        with self.assertRaises(ValueError): scan(io.StringIO('wrong\n'),self.start,self.start)
        with self.assertRaises(ValueError): scan(io.StringIO('timestamp,open,high,low,close,volume\n1,2\n'),self.start,self.start)
