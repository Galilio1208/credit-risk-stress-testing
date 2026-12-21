"""Create a deterministic, fully synthetic installment loan ledger. No customer data."""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent


def generate(seed=4242):
    rng = np.random.default_rng(seed)
    periods = pd.period_range("2018Q1", "2024Q4", freq="Q")
    records = []
    # Sample shifts toward unsecured lending over time. Default labels include
    # an unobserved vintage shock, so the scoring model is imperfect by design.
    shocks = [0.00, -0.10, 0.28, -0.18, 0.08, 0.14, 0.12]
    for q, period in enumerate(periods):
        n = 180 + (q % 4) * 16
        unsecured = 0.19 + q / 180
        product = rng.choice(3, size=n, p=[0.46, 0.54 - unsecured, unsecured])
        principal = rng.lognormal(0, 0.48, n) * np.take([23500, 42000, 12000], product)
        score = np.clip(rng.normal(703 - product * 12, 55, n), 450, 850).round()
        debt = np.clip(rng.normal(31 + product * 2, 11, n), 3, 70).round(1)
        prior_late = rng.poisson(np.exp(-1.1 + (690 - score) / 105))
        lgd = np.take([0.38, 0.44, 0.72], product)
        log_odds = (-3.77 + (690 - score) / 88 + (debt - 33) / 27
                    + 0.49 * np.minimum(prior_late, 3) + 0.34 * product
                    + shocks[q // 4] + 0.20 * (debt > 49))
        flag = rng.binomial(1, 1 / (1 + np.exp(-log_odds)))
        for i in range(n):
            records.append((f"L{len(records)+1:05}", str(period), str(period + 4),
                            ("Vehicle", "Equipment", "Unsecured")[product[i]],
                            round(principal[i]), int(score[i]), debt[i], prior_late[i],
                            lgd[i], flag[i]))
    return pd.DataFrame(records, columns=[
        "loan_id", "vintage", "matures", "product", "principal_usd", "score",
        "debt_pct", "late_count", "lgd", "default_12m",
    ])


if __name__ == "__main__":
    from recovery import generate_workouts
    destination = ROOT / "data" / "loans.csv"
    destination.parent.mkdir(exist_ok=True)
    generate().to_csv(destination, index=False)
    generate_workouts().to_csv(destination.with_name("workouts.csv"), index=False)
