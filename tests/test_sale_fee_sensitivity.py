"""Independent book checks at sampled boundaries and fault-specific mutations."""
from copy import deepcopy
import csv
import json
from unittest import TestCase

from studies.backtest_errors import books, independent
from studies.backtest_errors.summary import ranking, rank_change
from studies.sale_fee_sensitivity.run import boundaries, compact, summarize_ranks, PROTOCOL, PROTOCOL_SHA, sha


class SaleFeeSensitivityTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = books.load_inputs()
        cls.grid = json.loads((books.ROOT/'reports/sale-fee-sensitivity-v1/grid.json').read_text())

    def config(self, lam):
        data = {**self.inputs, 'protocol':deepcopy(self.inputs['protocol'])}
        data['protocol']['cost'] = {'lambda':lam,'fee_bps':50*lam,'adverse_slippage_bps':10*lam}
        data['frozen_grid_row'] = {'portfolios':next(r for r in self.grid if r['lambda']==lam)['clean_portfolios']}
        return data

    def test_boundary_endpoints_reconstructed_without_source_engine(self):
        # These are both endpoints of every observed clean/faulty sign change.
        # Decimal oracle reads CSV, independently builds every fill/balance and
        # computes daily returns; it imports neither source trading nor verifier.
        for lam in (.3,.35,.45,.5,.55,.8,.85):
            data=self.config(lam)
            saved=next(r for r in self.grid if r['lambda']==lam)
            for label,case in [('clean','clean'),('faulty','sale_fee_omitted')]:
                ref=independent.reconstruct(books.ROOT/'experiments/btc-financial-v1/sessions.csv',case,data['protocol'])
                with self.subTest(lam=lam,case=case):
                    self.assertEqual(independent.check_metrics(saved[label+'_portfolios'],ref)['status'],'passed')
                    a,p=(ref['portfolios'][arm]['pooled'] for arm in books.ARMS)
                    self.assertEqual(ranking(a['sharpe']-p['sharpe'],1e-10),saved[label]['sharpe_rank'])
                    self.assertEqual(ranking(a['ending_equity']-p['ending_equity'],1e-6),saved[label]['wealth_rank'])

    def test_zero_fee_identity_and_buy_and_slip_retention(self):
        data=self.config(0)
        self.assertEqual(books.build(data), books.build(data,'sale_fee_omitted'))
        data=self.config(.5)
        clean,bad=books.build(data),books.build(data,'sale_fee_omitted')
        sale=next(i for i,r in enumerate(clean) if r['arm']=='momentum20' and r['trade_quantity']<0)
        self.assertEqual(clean[:sale],bad[:sale])
        self.assertAlmostEqual(bad[sale]['cash']-clean[sale]['cash'],clean[sale]['fee'])
        self.assertEqual(bad[sale]['fee'],0)
        self.assertEqual(bad[sale]['slippage_cost'],clean[sale]['slippage_cost'])
        self.assertEqual([r for r in clean if r['arm']=='passive_mix'],[r for r in bad if r['arm']=='passive_mix'])

    def test_independent_replay_rejects_charge_proceeds_and_metric_mutations(self):
        data=self.config(.5)
        ref=independent.reconstruct(books.ROOT/'experiments/btc-financial-v1/sessions.csv','sale_fee_omitted',data['protocol'])
        entries=books.build(data,'sale_fee_omitted')
        ix=next(i for i,r in enumerate(entries) if r['arm']=='momentum20' and r['trade_quantity']<0)
        for field in ('fee','cash','shares','daily_return'):
            mutated=[dict(row) for row in entries]
            mutated[ix][field]+=1
            with self.subTest(field=field):
                check=independent.audit(mutated,ref)
                self.assertEqual(check['status'],'failed')
                self.assertEqual(check['field'],field)
        for arm in books.ARMS:
            for field in ('sharpe','ending_equity'):
                mutated=deepcopy(ref['portfolios'])
                mutated[arm]['pooled'][field]+=1
                self.assertEqual(independent.check_metrics(mutated,ref)['status'],'failed')

    def test_protocol_identity_grid_and_non_strict_states(self):
        self.assertEqual(sha(PROTOCOL),PROTOCOL_SHA)
        self.assertEqual([r['lambda'] for r in self.grid],[i/20 for i in range(41)])
        self.assertEqual(len({tuple(compact(r)) for r in self.grid}),1)
        self.assertEqual(ranking(None,1e-10),'undefined')
        self.assertEqual(ranking(float('nan'),1e-10),'undefined')
        self.assertEqual(ranking(1e-10,1e-10),'tie')
        self.assertEqual(rank_change('tie','momentum'),'to_or_from_tie')
        self.assertEqual(rank_change('undefined','momentum'),'undefined')
        self.assertEqual(rank_change('passive','momentum'),'reversal')
        self.assertEqual(boundaries(self.grid),{'clean_sharpe':[[.3,.35]],'clean_wealth':[[.45,.5]],'faulty_sharpe':[[.5,.55]],'faulty_wealth':[[.8,.85]]})

    def test_joint_tie_is_reported_even_when_ranking_is_unchanged(self):
        row = deepcopy(self.grid[0])
        row['clean']['sharpe_rank'] = row['faulty']['sharpe_rank'] = 'tie'
        row['faulty']['sharpe_rank_change'] = 'unchanged'
        result = summarize_ranks([row])
        self.assertEqual(result['sharpe_ties_or_undefined'], [0.0])
        self.assertEqual(result['sharpe_reversals'], [])

    def test_reinvestment_identity_from_prior_closes(self):
        with (books.ROOT/'experiments/btc-financial-v1/sessions.csv').open() as stream:
            bars = list(csv.DictReader(stream))
        closes = [float(bar['close']) for bar in bars]
        invested = False
        exits = 0
        for i, bar in enumerate(bars):
            if '2020-01-01' <= bar['date'] <= '2024-12-31':
                target = closes[i-1] > closes[i-21]
                exits += invested and not target
                invested = target
        self.assertEqual(exits, 94)
        for row in self.grid:
            clean = row['clean']['momentum_ending_equity']
            faulty = row['faulty']['momentum_ending_equity']
            ratio = (1 - row['fee_bps'] / 10_000) ** -exits
            self.assertAlmostEqual(faulty / clean, ratio, places=12)
