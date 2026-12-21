"""Freeze a model at 2024Q1, evaluate it after 2025Q4, then stress the portfolio."""

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from recovery import benchmark
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
FEATURES = ["score", "debt_pct", "late_count", "product"]
BUDGET = 0.03
SCENARIOS = {"Base": (1, 0), "Downturn": (1.5, 0.10), "Severe": (2, 0.20)}


def prepare(frame):
    d = frame.copy()
    if d.isna().any().any() or d.loan_id.duplicated().any():
        raise ValueError("Loan keys must be unique and fields must be complete")
    checks = [
        np.isfinite(d.principal_usd), np.isfinite(d.late_count),
        d.principal_usd.gt(0), d.score.between(300, 850), d.debt_pct.between(0, 100),
        d.late_count.ge(0), d.lgd.between(0, 1), d.default_12m.isin([0, 1]),
        d["product"].isin(["Vehicle", "Equipment", "Unsecured"]),
    ]
    if not all(check.all() for check in checks):
        raise ValueError("Invalid loan attribute")
    orig = pd.PeriodIndex(d.vintage, freq="Q")
    mature = pd.PeriodIndex(d.matures, freq="Q")
    if not (mature == orig + 4).all() or mature.max() > pd.Period("2025Q4"):
        raise ValueError("Incomplete or misaligned performance window")
    d["cohort"] = np.select([mature < pd.Period("2024Q1"), orig >= pd.Period("2024Q1")],
                            ["Train", "Test"], default="Gap")
    return d


def fitted(train):
    transform = ColumnTransformer([
        ("numeric", StandardScaler(), FEATURES[:3]),
        ("segment", OneHotEncoder(), ["product"]),
    ])
    model = make_pipeline(transform, LogisticRegression(max_iter=500))
    return model.fit(train[FEATURES], train.default_12m)


def fit_score(d):
    train = d[d.cohort == "Train"]
    test = d[d.cohort == "Test"].copy()
    model = fitted(train)
    test["pd_12m"] = model.predict_proba(test[FEATURES])[:, 1]
    baseline = test["product"].map(train.groupby("product").default_12m.mean())
    y = test.default_12m
    rows = []
    for name, prob in [("Product average", baseline), ("Logistic regression", test.pd_12m)]:
        rows.append([name, len(test), y.sum(), prob.sum(), y.mean(), prob.mean(),
                     roc_auc_score(y, prob), brier_score_loss(y, prob)])
    metrics = pd.DataFrame(rows, columns=[
        "model", "loans", "defaults", "expected_defaults", "default_rate",
        "mean_pd", "roc_auc", "brier_score",
    ])
    return test, metrics


def stress(test, odds, lgd_add):
    if not np.isfinite(odds) or odds <= 0 or not 0 <= lgd_add <= 1:
        raise ValueError("Invalid shock")
    p = test.pd_12m
    shocked = p * odds / (1 - p + p * odds)
    return test.principal_usd * shocked * (test.lgd + lgd_add).clip(upper=1)


def scenarios(test):
    rows = []
    for name, (odds, severity) in SCENARIOS.items():
        losses = stress(test, odds, severity)
        for product, loans in test.groupby("product"):
            exposure = loans.principal_usd.sum()
            loss = losses.loc[loans.index].sum()
            rows.append([name, odds, severity, product, exposure, loss,
                         loss / exposure, BUDGET * exposure - loss])
    return pd.DataFrame(rows, columns=["scenario", "odds_multiplier", "lgd_add",
        "product", "principal_usd", "expected_loss_usd", "loss_rate", "headroom_usd"])


def reconcile_cells(output, source):
    """Reject offsetting errors that disappear when the portfolio is added up."""
    keys = ["vintage", "product"]
    expected = source.groupby(keys).agg(loans=("loan_id", "size"),
                                        principal_usd=("principal_usd", "sum"),
                                        defaults=("default_12m", "sum"))
    cells = output.set_index(keys, verify_integrity=True)[expected.columns].sort_index()
    if not cells.index.equals(expected.index) or not np.allclose(
            cells.to_numpy(), expected.to_numpy(), rtol=0, atol=.00001):
        raise ValueError("SQL quarter and product cells do not reconcile")


def sql_summary(d, test):
    with sqlite3.connect(":memory:") as db:
        d.to_sql("loans", db, index=False)
        test.to_sql("scored", db, index=False)
        db.executescript((ROOT / "sql" / "vintages.sql").read_text())
        vintage = pd.read_sql("SELECT * FROM vintages ORDER BY vintage, product", db)
        holdout = pd.read_sql("SELECT * FROM holdout ORDER BY vintage, product", db)
    for output, source in [(vintage, d), (holdout, test)]:
        reconcile_cells(output, source)
    return vintage, holdout


def diagnostics(test, recovery):
    """Check at-risk dollars separately from the share of loan IDs."""
    benchmark_lgd = recovery.set_index("product").benchmark_lgd
    alternative = test.assign(lgd=test["product"].map(benchmark_lgd))
    if alternative.lgd.isna().any():
        raise ValueError("Missing recovery benchmark")
    rows = []
    for name, g in [*test.groupby("product"), ("Portfolio", test)]:
        exposure = g.principal_usd.sum()
        predicted = (g.principal_usd * g.pd_12m).sum()
        observed = (g.principal_usd * g.default_12m).sum()
        rows.append([name, len(g), g.default_12m.sum(), exposure, predicted, observed,
                     predicted / exposure, observed / exposure, observed - predicted])
    return (pd.DataFrame(rows, columns=["product", "loans", "defaults", "principal_usd",
            "predicted_default_usd", "flagged_principal_usd", "weighted_pd",
            "flagged_share", "gap_usd"]), scenarios(alternative))


def model_bands(d, test, draws=500, seed=404):
    """Refit on sampled training quarters. Score the original fixed 2024 book."""
    rng = np.random.default_rng(seed)
    base = d[d.cohort == "Train"].reset_index(drop=True)
    blocks = list(base.groupby("vintage").indices.values())
    scored = test[FEATURES].copy()
    rates = test.lgd.to_numpy()
    exposure = test.principal_usd.to_numpy()
    results = np.empty((draws, len(SCENARIOS)))
    for n in range(draws):
        sample = np.concatenate([blocks[i] for i in rng.integers(len(blocks), size=len(blocks))])
        p = fitted(base.iloc[sample]).predict_proba(scored)[:, 1]
        for j, (odds, severity) in enumerate(SCENARIOS.values()):
            shifted = p * odds / (1 - p + p * odds)
            results[n, j] = (exposure * shifted * np.minimum(1, rates + severity)).sum()
    output = []
    for j, (name, shock) in enumerate(SCENARIOS.items()):
        quantiles = np.quantile(results[:, j], [.025, .5, .975])
        output.append([name, draws, stress(test, *shock).sum(), *quantiles,
                       np.mean(results[:, j] > BUDGET * exposure.sum())])
    return pd.DataFrame(output, columns=["scenario", "draws", "estimate_usd", "p025_usd",
                         "median_usd", "p975_usd", "share_above_original_budget"])


def main():
    d = prepare(pd.read_csv(ROOT / "data" / "loans.csv"))
    test, metrics = fit_score(d)
    vintages, holdout = sql_summary(d, test)
    summary = scenarios(test)
    recovery = benchmark(pd.read_csv(ROOT / "data" / "workouts.csv"))
    bands = model_bands(d, test)
    calibration, estimates = diagnostics(test, recovery)
    OUT.mkdir(exist_ok=True)
    for name, frame in [("vintages", vintages), ("holdout", holdout),
                        ("validation", metrics), ("stress", summary),
                        ("recovery", recovery), ("calibration", calibration),
                        ("model_bands", bands), ("alternatives", estimates)]:
        # Keep full precision for the model. Avoid exporting differences at
        # the eighth decimal of a dollar across numerical libraries.
        export = frame.copy()
        for column in frame.select_dtypes(include="float").columns:
            digits = 4 if column.endswith("_usd") else 8
            export[column] = frame[column].map(lambda x: f"{x:.{digits}f}")
        export.to_csv(OUT / f"{name}.csv", index=False)
    print(d.groupby("cohort").size())
    print(metrics.to_string(index=False))
    print(summary.groupby("scenario")[["principal_usd", "expected_loss_usd", "headroom_usd"]].sum())
    print(holdout.groupby("product").sum(numeric_only=True))
    print("Loss proxy", holdout.loss_proxy_usd.sum())
    print(bands.to_string(index=False))


if __name__ == "__main__":
    main()
