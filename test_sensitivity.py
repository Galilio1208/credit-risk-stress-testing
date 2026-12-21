"""Regression tests for the recovery benchmark, model bands and local explorer."""
import unittest
from unittest.mock import MagicMock

import numpy as np
import pandas as pd

from recovery import benchmark, generate_workouts
from review import ROOT, fit_score, prepare, diagnostics, model_bands, SCENARIOS, scenarios, reconcile_cells
from streamlit_app import compute, run


class SensitivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = prepare(pd.read_csv(ROOT / "data/loans.csv"))
        cls.test, _ = fit_score(cls.d)
        cls.workouts = pd.read_csv(ROOT / "data/workouts.csv")
        cls.reference = benchmark(cls.workouts)

    def test_workouts_are_independent_and_reproducible(self):
        pd.testing.assert_frame_equal(generate_workouts(), self.workouts)
        self.assertEqual(self.reference.workouts.tolist(), [120,120,120])
        self.assertTrue(self.reference.benchmark_lgd.between(self.reference.p025_lgd,
                                                            self.reference.p975_lgd).all())
        self.assertLess(self.workouts.closed_month.max(), "2024-01")
        observed = pd.read_csv(ROOT / "results/recovery.csv")
        pd.testing.assert_frame_equal(self.reference, observed, atol=.000051, rtol=0)

    def test_pv_and_exposure_weighted_severity(self):
        # Two loans per product. Discount $110 to $100, then divide by total EAD $400.
        toy = self.workouts.groupby("product").head(2).copy()
        toy["ead_usd"] = [300,100]*3
        toy["gross_usd"] = [130,0]*3
        toy["cost_usd"] = [20,0]*3
        toy["annual_rate"] = .10
        toy["default_month"], toy["closed_month"] = "2021-01", "2022-01"
        np.testing.assert_allclose(benchmark(toy).benchmark_lgd, .75)

    def test_duplicate_open_and_invalid_workouts(self):
        for bad in [pd.concat([self.workouts,self.workouts.head(1)]),
                    self.workouts.assign(closed_month="2024-01"),
                    self.workouts.assign(cost_usd=-1), self.workouts.assign(ead_usd=0)]:
            with self.assertRaises(ValueError):
                benchmark(bad)

    def test_exposure_calibration_and_recovery_stress(self):
        cal, alt = diagnostics(self.test, self.reference)
        self.assertAlmostEqual(cal.gap_usd.iloc[:-1].sum(), cal.gap_usd.iloc[-1])
        self.assertEqual(round(cal.gap_usd.iloc[-1]), 112482)
        self.assertEqual(round(alt.query('scenario=="Downturn"').expected_loss_usd.sum()), 1014597)
        saved = pd.read_csv(ROOT / "results/alternatives.csv")
        pd.testing.assert_frame_equal(alt, saved, atol=.000051, rtol=0)

    def test_offsetting_quarter_errors_do_not_pass_reconciliation(self):
        cells = pd.read_csv(ROOT / "results/holdout.csv")
        cells.loc[0, "principal_usd"] += 100
        cells.loc[1, "principal_usd"] -= 100
        self.assertEqual(cells.principal_usd.sum(), self.test.principal_usd.sum())
        with self.assertRaises(ValueError):
            reconcile_cells(cells, self.test)

    def test_refits_exclude_test_outcomes(self):
        altered = self.d.copy()
        mask = altered.cohort != "Train"
        altered.loc[mask, "default_12m"] = 1 - altered.loc[mask, "default_12m"]
        baseline = model_bands(self.d, self.test, draws=9)
        changed = model_bands(altered, self.test.assign(default_12m=0), draws=9)
        pd.testing.assert_frame_equal(baseline, changed)

    def test_interval_scope_and_budget(self):
        bands = pd.read_csv(ROOT / "results/model_bands.csv").set_index("scenario")
        estimates = scenarios(self.test).groupby("scenario").expected_loss_usd.sum()
        self.assertTrue(bands.draws.eq(500).all())
        np.testing.assert_allclose(bands.estimate_usd, estimates)
        self.assertTrue(bands.estimate_usd.between(bands.p025_usd, bands.p975_usd).all())
        self.assertEqual(bands.share_above_original_budget.tolist(), [0,1,1])

    def test_explorer_matches_annual_and_quarterly_views(self):
        for preset, (odds, bump) in SCENARIOS.items():
            annual = compute(self.test, self.reference, odds, bump*100, 3, False, "All")
            pieces = [compute(self.test, self.reference, odds, bump*100, 3, False, quarter)
                      for quarter in self.test.vintage.unique()]
            self.assertAlmostEqual(annual.loss_usd.sum(), sum(g.loss_usd.sum() for g in pieces))
            self.assertAlmostEqual(annual.headroom_usd.sum(),
                                   annual.principal_usd.sum()*.03-annual.loss_usd.sum())

    def test_streamlit_callbacks_with_local_ui_double(self):
        ui = MagicMock()
        ui.sidebar.selectbox.return_value = "All"
        ui.sidebar.radio.return_value = "Custom"
        ui.sidebar.slider.side_effect = [1.5, 10, 3]
        ui.sidebar.checkbox.return_value = True
        ui.columns.return_value = [MagicMock() for _ in range(3)]
        run(ui)
        self.assertEqual(ui.columns.return_value[1].metric.call_args.args[1], "$1,014,597")
        self.assertIn(b"headroom_usd", ui.download_button.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
