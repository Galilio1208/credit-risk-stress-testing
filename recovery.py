"""Synthetic workout benchmark independent of the loan generator's LGD field."""
import numpy as np
import pandas as pd

# Median balance, mean gross collection fraction, amount-based cost, annual rate.
# These are illustrative inputs to a separate simulation, not observed cash flows.
TERMS = {"Equipment": (38000, .60, .06, .08),
         "Unsecured": (11000, .31, .12, .12),
         "Vehicle": (21000, .71, .05, .07)}


def generate_workouts(seed=8712):
    rng = np.random.default_rng(seed)
    rows = []
    for product, (median, fraction, costs, rate) in TERMS.items():
        for _ in range(120):
            ead = round(rng.lognormal(np.log(median), .53))
            # One aggregate recovery at resolution. Include zero recoveries.
            gross = round(ead * rng.beta(6*fraction, 6*(1-fraction))) if rng.random() > .09 else 0
            cost = round(gross * costs)
            months = int(rng.integers(3, 25))
            start = pd.Period("2018-01", "M") + int(rng.integers(0, 48))
            rows.append((f"W{len(rows)+1:04}", product, str(start), str(start + months),
                         ead, gross, cost, rate))
    return pd.DataFrame(rows, columns=["workout_id", "product", "default_month", "closed_month",
                                      "ead_usd", "gross_usd", "cost_usd", "annual_rate"])


def benchmark(workouts, draws=2000):
    """Discount each net receipt to default, then weight severity by exposure."""
    w = workouts.copy()
    end = pd.PeriodIndex(w.closed_month, freq="M")
    start = pd.PeriodIndex(w.default_month, freq="M")
    if (w.isna().any().any() or w.workout_id.duplicated().any()
            or set(w["product"]) != set(TERMS) or (end <= start).any()
            or (end >= pd.Period("2024-01", freq="M")).any()
            or not np.isfinite(w[["ead_usd", "gross_usd", "cost_usd", "annual_rate"]]).all().all()
            or not w.ead_usd.gt(0).all() or not w.annual_rate.ge(0).all()
            or not w.gross_usd.between(0, w.ead_usd).all()
            or not w.cost_usd.between(0, w.gross_usd).all()):
        raise ValueError("Check unique closed workouts, products, dates, exposures and cash amounts")
    years = (end.asi8 - start.asi8) / 12
    w["present_value"] = (w.gross_usd - w.cost_usd) / (1 + w.annual_rate)**years
    rng = np.random.default_rng(185)
    output = []
    for product, g in w.groupby("product"):
        amounts, balances = g.present_value.to_numpy(), g.ead_usd.to_numpy()
        samples = rng.integers(len(g), size=(draws, len(g)))
        l, u = np.quantile(1 - amounts[samples].sum(1)/balances[samples].sum(1), [.025, .975])
        output.append([product, len(g), balances.sum(), amounts.sum(),
                       1 - amounts.sum()/balances.sum(), l, u])
    return pd.DataFrame(output, columns=["product", "workouts", "ead_usd", "net_recovery_pv_usd",
                                         "benchmark_lgd", "p025_lgd", "p975_lgd"])
