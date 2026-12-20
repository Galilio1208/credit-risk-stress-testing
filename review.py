"""Freeze a model at 2024Q1, evaluate it after 2025Q4, then stress the portfolio."""

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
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


def fit_score(d):
    train = d[d.cohort == "Train"]
    test = d[d.cohort == "Test"].copy()
    transform = ColumnTransformer([
        ("numeric", StandardScaler(), FEATURES[:3]),
        ("segment", OneHotEncoder(), ["product"]),
    ])
    model = make_pipeline(transform, LogisticRegression(max_iter=500))
    model.fit(train[FEATURES], train.default_12m)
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
    if odds <= 0 or not 0 <= lgd_add <= 1:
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


def sql_summary(d, test):
    with sqlite3.connect(":memory:") as db:
        d.to_sql("loans", db, index=False)
        test.to_sql("scored", db, index=False)
        db.executescript((ROOT / "sql" / "vintages.sql").read_text())
        vintage = pd.read_sql("SELECT * FROM vintages ORDER BY vintage, product", db)
        holdout = pd.read_sql("SELECT * FROM holdout ORDER BY vintage, product", db)
    for output, source in [(vintage, d), (holdout, test)]:
        if (output.loans.sum() != len(source)
                or output.principal_usd.sum() != source.principal_usd.sum()
                or output.defaults.sum() != source.default_12m.sum()):
            raise ValueError("SQL cohort totals do not reconcile")
    return vintage, holdout


def main():
    d = prepare(pd.read_csv(ROOT / "data" / "loans.csv"))
    test, metrics = fit_score(d)
    vintages, holdout = sql_summary(d, test)
    summary = scenarios(test)
    OUT.mkdir(exist_ok=True)
    for name, frame in [("vintages", vintages), ("holdout", holdout),
                        ("validation", metrics), ("stress", summary)]:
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


if __name__ == "__main__":
    main()
