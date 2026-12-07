"""Small synthetic books isolate each authored fault without changing baselines."""
from copy import deepcopy
from unittest import TestCase

from studies.backtest_errors.books import build, evaluate


def fixture():
    # Two sessions per year suffice for sample-SD period summaries. Synthetic
    # gaps are intentional; production load_inputs separately admits daily CSV.
    days = ("2019-12-31", "2020-01-01", "2020-12-31", "2021-01-01", "2021-12-31")
    rows = [dict(date=day, open=100. + n * 5, price_5=100. + n * 5, close=102. + n * 5, minute_5=5)
            for n, day in enumerate(days)]
    features = [dict(date=day, targets={"momentum20": target})
                for day, target in zip(days, (1, 1, 1, 0, 0))]
    return dict(protocol={"cost": {"lambda": .4}}, rows=rows, features=features,
                weights={year: {"weight": .5} for year in (2020, 2021)},
                spec=dict(evaluation_years=[2020, 2021], initial_cash=10000,
                          arms=["momentum20", "passive_mix"],
                          scenarios={"base": (5, 50., 10.)}))


class BacktestErrorBooksTests(TestCase):
    def test_clean_wraps_unchanged_source_book_fields(self):
        from agenthon_financial.study import books
        data = fixture()
        expected = list(books(data["rows"], data["features"], data["weights"],
                              {**data["spec"], "scenarios": {"cost_path": (5, 20., 4.)}}))
        actual = build(data)
        for source, wrapped in zip(expected, actual, strict=True):
            self.assertEqual(source, {key: wrapped[key] for key in source})
        self.assertEqual(actual[1]["before_shares"], actual[0]["shares"])

    def test_future_information_is_recorded_even_when_target_unchanged(self):
        clean, future = build(fixture()), build(fixture(), "future_close")
        self.assertEqual(clean[0]["cash"], future[0]["cash"])
        self.assertEqual(future[0]["signal_session"], "2020-01-01")
        self.assertEqual(future[0]["feature_cutoff"], "2020-01-02T00:00:00Z")
        self.assertLess(future[0]["execution_proxy_time"], future[0]["feature_cutoff"])
        self.assertEqual(future[0]["decision_time"], clean[0]["decision_time"])
        self.assertEqual(future[2]["target_for_open"], 0)
        self.assertEqual(clean[2]["target_for_open"], 1)

    def test_sale_fault_changes_proceeds_not_slippage_or_buy_fee(self):
        clean, bad = build(fixture()), build(fixture(), "sale_fee_omitted")
        self.assertEqual(clean[:3], bad[:3])
        self.assertEqual(bad[3]["fee"], 0)
        self.assertAlmostEqual(bad[3]["cash"] - clean[3]["cash"], clean[3]["fee"])
        self.assertEqual(bad[3]["trade_quantity"], clean[3]["trade_quantity"])
        self.assertEqual(bad[3]["slippage_cost"], clean[3]["slippage_cost"])

    def test_restart_exposes_discarded_inventory_without_a_sale(self):
        clean, bad = build(fixture()), build(fixture(), "cash_restart")
        row = bad[2]
        self.assertGreater(row["carried_shares"], 0)
        self.assertEqual(row["before_shares"], 0)
        self.assertEqual(row["before_cash"], bad[1]["equity"])
        self.assertGreater(row["trade_quantity"], 0)  # fresh buy, no liquidation
        self.assertEqual(row["carried_cash"], bad[1]["cash"])
        self.assertNotEqual(row["equity"], clean[2]["equity"])

    def test_all_authored_faults_preserve_comparator_and_inputs(self):
        data = fixture()
        saved = deepcopy(data)
        clean = build(data)
        for case in ("future_close", "sale_fee_omitted", "cash_restart"):
            self.assertEqual(build(data, case)[4:], clean[4:])
        self.assertEqual(data, saved)
        with self.assertRaisesRegex(ValueError, "Unknown"):
            build(data, "combined_fault")

    def test_real_existing_replay_accepts_clean_rejects_all_faults(self):
        from agenthon_financial.cost_books import _summaries
        data = fixture()
        data["frozen_grid_row"] = {"portfolios": _summaries(build(data), 10000)}
        clean = evaluate(data)
        self.assertEqual(clean["existing_verification"]["status"], "passed")
        self.assertEqual(clean["frozen_comparison"]["status"], "passed")
        self.assertEqual(clean["existing_decision_check"]["status"], "not_applicable")
        for case, failure in (("future_close", "signal_session"),
                              ("sale_fee_omitted", "fee"), ("cash_restart", "execution_time")):
            with self.subTest(case=case):
                result = evaluate(data, case)
                self.assertEqual(result["completion"]["status"], "completed")
                self.assertEqual(result["existing_verification"]["status"], "failed")
                self.assertIn(failure, result["existing_verification"]["error"])

    def test_grid_mismatch_fails_before_interpretation(self):
        from agenthon_financial.cost_books import _summaries
        data = fixture()
        data["frozen_grid_row"] = {"portfolios": _summaries(build(data), 10000)}
        data["frozen_grid_row"]["portfolios"]["momentum20"]["2021"]["fees"] += 1
        with self.assertRaisesRegex(ValueError, "frozen 0.40"):
            evaluate(data)

    def test_archived_decision_gate_is_exact_and_precedes_financial_replay(self):
        from agenthon_financial.cost_books import _summaries, decision
        data = fixture()
        entries = build(data)
        data["frozen_grid_row"] = {"portfolios": _summaries(entries, 10000)}
        data["archived_base_decisions"] = [decision(row) for row in entries]
        self.assertEqual(evaluate(data)["existing_decision_check"],
                         {"status": "passed", "decision_rows_matched": 8})
        future = evaluate(data, "future_close")["existing_decision_check"]
        self.assertEqual((future["status"], future["first_failure_date"], future["field"]),
                         ("failed", "2020-01-01", "signal_session"))
        self.assertEqual(future["expected"], "2019-12-31")
        self.assertEqual(future["actual"], "2020-01-01")
        self.assertEqual(evaluate(data, "sale_fee_omitted")["existing_decision_check"]["status"], "passed")
        restart = evaluate(data, "cash_restart")["existing_decision_check"]
        self.assertEqual((restart["status"], restart["first_failure_date"], restart["field"]),
                         ("failed", "2021-01-01", "execution_time"))

    def test_archived_decision_gate_rejects_extra_or_missing_rows(self):
        from agenthon_financial.cost_books import _summaries, decision
        data = fixture()
        entries = build(data)
        data["frozen_grid_row"] = {"portfolios": _summaries(entries, 10000)}
        signatures = [decision(row) for row in entries]
        for archived in (signatures[:-1], signatures + signatures[-1:]):
            data["archived_base_decisions"] = archived
            result = evaluate(data)["existing_decision_check"]
            self.assertEqual((result["status"], result["field"]), ("failed", "row_count"))
