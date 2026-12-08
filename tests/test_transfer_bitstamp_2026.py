"""Synthetic transfers test independent accounting and fault detection before market run."""
from copy import deepcopy
from datetime import date,timedelta
import unittest

from studies.transfer_bitstamp_2026 import run,independent


def rows():
    # Entire contiguous fixture is synthetic. Prior-year calibration avoids any market-price access.
    start=date(2025,1,1);end=date(2026,11,28);out=[]
    for i in range((end-start).days+1):
        close=100+(i%40 if i//40%2==0 else 40-i%40)
        out.append(dict(date=str(start+timedelta(days=i)),close=float(close),open=float(close),
                        price_5=float(close+.2),price_30=float(close+.4),minute_5=5,minute_30=30,
                        close_minute=1439,positive_minutes=1440,volume_btc=100.))
    return out


class TransferTests(unittest.TestCase):
    def test_all_scenarios_and_fault_match_separate_decimal(self):
        data=rows();weight=run.fit_weight(data)['weight']
        for delay,fee,slip in [(5,0,0),(5,50,10),(5,100,20),(30,50,10),(5,20,4)]:
            for omit in [False,True]:
                books=run.paths(data,weight,delay,fee,slip,omit);summary=run.comparison(books)
                self.assertEqual(independent.verify(data,delay,fee,slip,omit,books,summary)['status'],'PASS')

    def test_charge_inventory_and_terminal_mutations_detected(self):
        data=rows();weight=run.fit_weight(data)['weight'];original=run.paths(data,weight,5,20,4)
        summary=run.comparison(original)
        for key in ['fee','shares']:
            books=deepcopy(original);books['momentum20'][0][key]+=.01
            with self.assertRaises(ValueError):independent.verify(data,5,20,4,False,books,summary)
        changed=deepcopy(summary);changed['portfolios']['momentum20']['ending_equity']+=1
        with self.assertRaises(ValueError):independent.verify(data,5,20,4,False,original,changed)

    def test_clean_zero_cost_fault_identity_and_first_entry(self):
        data=rows();w=run.fit_weight(data)['weight'];a=run.paths(data,w,5,0,0);b=run.paths(data,w,5,0,0,True)
        self.assertEqual(a,b)
        first=a['passive_mix'][0]
        self.assertEqual(first['date'],'2026-10-01');self.assertGreater(first['trade_quantity'],0)
        self.assertEqual(first['signal_session'],'2026-09-30')
        self.assertEqual(sum(x['trade_quantity']!=0 for x in a['passive_mix']),1)

    def test_mutated_chronology_and_truncated_sample_rejected(self):
        data=rows();w=run.fit_weight(data)['weight'];book=run.paths(data,w,5,20,4);summary=run.comparison(book)
        book['momentum20'][0]['signal_session']='2026-10-01'
        with self.assertRaises(ValueError):independent.verify(data,5,20,4,False,book,summary)
        with self.assertRaises(ValueError):run.paths(data[:-1],w,5,20,4)

    def test_rank_ties_and_undefined(self):
        self.assertEqual(run.rank(None,1e-10),'undefined');self.assertEqual(run.rank(float('nan'),1e-10),'undefined')
        self.assertEqual(run.rank(1e-10,1e-10),'tie');self.assertEqual(run.rank(-1e-10,1e-10),'tie')
        self.assertEqual(run.rank(2e-10,1e-10),'momentum')

    def test_bootstrap_reproducible_and_degenerate_suppressed(self):
        data=rows();w=run.fit_weight(data)['weight'];book=run.paths(data,w,5,20,4)
        self.assertEqual(run.intervals(book),run.intervals(book))
        flat={k:[dict(daily_return=0.) for _ in range(59)] for k in book}
        result=run.intervals(flat)
        self.assertIsNone(result['sharpe_delta']['interval95']);self.assertEqual(result['sharpe_delta']['undefined_draws'],4000)
