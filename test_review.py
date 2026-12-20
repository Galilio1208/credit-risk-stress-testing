import unittest

import numpy as np
import pandas as pd

from generate import generate
from review import BUDGET, ROOT, fit_score, prepare, scenarios, sql_summary, stress


class CreditReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = prepare(pd.read_csv(ROOT / "data" / "loans.csv"))
        cls.test, cls.metrics = fit_score(cls.d)

    def test_source_is_repeatable(self):
        pd.testing.assert_frame_equal(self.d, prepare(generate()))

    def test_maturity_gap(self):
        self.assertEqual(self.d.groupby("cohort").size().to_dict(),
                         {"Train": 4080, "Gap": 816, "Test": 816})
        self.assertLess(self.d[self.d.cohort == "Train"].matures.max(), self.test.vintage.min())
        self.assertLessEqual(self.test.matures.max(), "2025Q4")

    def test_no_label_leakage(self):
        altered = self.d.copy()
        affected = altered.cohort != "Train"
        altered.loc[affected, "default_12m"] = 1 - altered.loc[affected, "default_12m"]
        scored, _ = fit_score(altered)
        np.testing.assert_allclose(scored.pd_12m, self.test.pd_12m)

    def test_duplicate_and_unfinished_loans_fail(self):
        with self.assertRaises(ValueError):
            prepare(pd.concat([self.d, self.d.head(1)]))
        with self.assertRaises(ValueError):
            prepare(self.d.assign(matures="2026Q1"))

    def test_aggregate_reconciliation(self):
        vintages, holdout = sql_summary(self.d, self.test)
        self.assertEqual(len(vintages), 84)
        self.assertEqual(len(holdout), 12)
        self.assertEqual(holdout.defaults.sum(), 53)
        self.assertAlmostEqual(holdout.expected_loss_usd.sum(), stress(self.test, 1, 0).sum())

    def test_published_totals_agree_to_the_cent(self):
        saved = pd.read_csv(ROOT / "results" / "holdout.csv")
        self.assertEqual(round(saved.expected_loss_usd.sum(), 2),
                         round(stress(self.test, 1, 0).sum(), 2))
        published = pd.read_csv(ROOT / "results" / "stress.csv")
        for key in ["expected_loss_usd", "headroom_usd"]:
            actual = scenarios(self.test).groupby("scenario")[key].sum().round(2)
            pd.testing.assert_series_equal(
                published.groupby("scenario")[key].sum().round(2), actual,
                check_exact=True,
            )

    def test_shock_math_and_severity_cap(self):
        toy = pd.DataFrame({"principal_usd": [100], "pd_12m": [0.2], "lgd": [0.9]})
        self.assertAlmostEqual(stress(toy, 2, 0.2).iloc[0], 100 / 3)

    def test_budget_bridge(self):
        totals = scenarios(self.test).groupby("scenario").sum(numeric_only=True)
        np.testing.assert_allclose(totals.expected_loss_usd + totals.headroom_usd,
                                   BUDGET * self.test.principal_usd.sum())
        self.assertEqual(round(totals.loc["Downturn", "headroom_usd"]), -294354)
        self.assertTrue(totals.expected_loss_usd.is_monotonic_increasing)


if __name__ == "__main__":
    unittest.main()
