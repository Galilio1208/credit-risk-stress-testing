# Credit portfolio stress test | Can a 3% loss budget hold?

[Interactive case study](https://galilio1208.github.io/Galilio1208/cases/credit-risk.html) · [2-minute walkthrough](https://galilio1208.github.io/Galilio1208/cases/credit-risk.html#film) · [Implementation and acceptance tests](IMPLEMENTATION.md) · [Streamlit app](streamlit_app.py)

[![Verify analysis](https://github.com/Galilio1208/credit-risk-stress-testing/actions/workflows/analysis.yml/badge.svg?branch=main)](https://github.com/Galilio1208/credit-risk-stress-testing/actions/workflows/analysis.yml) · [Live dashboard](https://galilio1208.github.io/Galilio1208/dashboards/credit-risk.html) · [Portfolio](https://galilio1208.github.io/Galilio1208/) · [All six studies](https://github.com/Galilio1208/Galilio1208/tree/main/projects)

**Synthetic banking case** · Python · scikit-learn · SQLite · [Power BI measures](powerbi/) · [Offline dashboard](dashboard.html)

A hypothetical lender originated **$21.28 million** across 816 loans in 2024. The 3% planning budget covers modeled base losses with $90,352 to spare. In a downturn it falls **$294,354 short**. If the committee wants to cover that scenario, plan for $932,903 in total losses and revisit the assumptions before committing funds.

[Download the dashboard](dashboard.html?raw=true) and open the saved HTML file locally. Switch scenarios and move the budget slider to test the recommendation. The file contains only aggregate results and works offline.

![Interactive stress dashboard showing base, downturn and severe losses, product concentration and validation results](dashboard.png)

## What changes the decision?

| Scenario | Default odds | Added severity | Expected loss | Loss rate | Budget headroom |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base | 1.0× | 0 pp | $548,197 | 2.58% | +$90,352 |
| Downturn | 1.5× | 10 pp | $932,903 | 4.38% | −$294,354 |
| Severe | 2.0× | 20 pp | $1,382,423 | 6.49% | −$743,874 |

**Recoveries.** Unsecured loans account for 16.2% of principal and 42.3% of downturn losses. Ask the recovery team to validate the 72% base loss given default (LGD) before using the shock. Vehicle and equipment loans assume 38% and 44% LGD.

**Model review.** Equipment loans account for the largest gap between modeled base loss ($179,604) and the simulated default loss proxy ($260,050). Check this segment on the next mature vintage before relying on the average prediction. The proxy applies assumed LGD to loans flagged as defaulted. Real recovery cash flows are unavailable.

## How sensitive is the shortfall?

| Scenario | Middle 95% of expected loss estimates | Loss using separate workout assumptions |
|---|---:|---:|
| Base | $489,337–$604,171 | $605,359 |
| Downturn | $838,143–$1,018,814 | $1,014,597 |
| Severe | $1,243,209–$1,506,666 | $1,486,679 |

**The budget fails in all 500 downturn refits.** Sampling [training quarters](results/model_bands.csv) with replacement changes the fitted probabilities while keeping the 2024 loans, LGDs and scenarios fixed. This range describes sensitivity to model fitting. It excludes future default variability, recovery uncertainty and new economic shocks.

**Check the dollars as well as the count.** The model expected $1.069m of principal to default against $1.182m flagged. Equipment alone accounts for a $182,833 underestimate, partly offset by a $73,926 overestimate in vehicle loans. [Inspect calibration by product](results/calibration.csv).

The final column replaces the policy LGDs using [360 separately simulated workouts](data/workouts.csv). Discounting collections after costs produces [exposure-weighted LGDs](results/recovery.csv) of 51.94% for equipment, 77.18% for unsecured loans and 40.17% for vehicles. The [revised stress test](results/alternatives.csv) raises the downturn gap to $376,048. This exercise demonstrates calibration mechanics. Independent observed recoveries are still required to validate the assumptions.

## How the analysis works

1. [Generate 5,712 synthetic loans](generate.py) with a seeded random process, a changing product mix and vintage shocks. The [ledger](data/loans.csv) includes an artificial credit score, debt payments as a percentage of income, prior late payments and product at origination. Each default flag represents a simulated default during the next four quarters. The `matures` field marks the end of that observation window.
2. [Validate the ledger and fit the model](review.py). Freeze the model at the start of 2024. Train on 4,080 loans from 2018–2022. Exclude all 816 loans from 2023 because their labels mature during 2024. Fit numeric scaling, product encoding and logistic regression on the training period only.
3. [Reconcile the SQL cohorts](sql/vintages.sql) to loan count, principal and defaults. Evaluate 816 loans originated in 2024 after all outcomes mature by year-end 2025. Compare with training-period default rates by product.
4. Apply each odds multiplier `m` to the predicted probability of default `p` using `m × p / (1 − p + m × p)`. Multiply by initial principal and stressed LGD capped at 100%, then sum across loans. This holds exposure constant and omits amortization, prepayments and discounting.

| Out-of-time validation | Predicted defaults | Simulated defaults | ROC AUC ↑ | Brier score ↓ |
| --- | ---: | ---: | ---: | ---: |
| Historical product rate | 48.9 | 53 | 0.636 | 0.0599 |
| Logistic regression | 49.1 | 53 | 0.812 | 0.0564 |

Ranking improves, but the model still underpredicts the default rate by 0.48 percentage points. With 53 simulated defaults and one test year, these results demonstrate workflow behavior only. The data generator itself uses a logistic relationship, which favors this model. The scenarios are illustrative sensitivities. No production lending, borrower decisions or accounting provisions can be inferred.

[Vintage cohorts](results/vintages.csv) · [Quarterly holdout](results/holdout.csv) · [Model diagnostics](results/validation.csv) · [Stress outputs](results/stress.csv) · [DAX definitions](powerbi/measures.dax)

## Reproduce

Run from this directory in a Python 3.12 virtual environment.

```sh
python -m pip install -r requirements.txt
python generate.py
python review.py
python dashboard.py
python -m unittest -v
```

For the optional local app, install `python -m pip install -r requirements-app.txt` and run `python -m streamlit run streamlit_app.py`. Select an origination quarter, adjust default odds and severity independently, compare the two LGD sources or export the product breakdown. The offline HTML dashboard provides the three standard scenarios without Streamlit.

The [tests](test_review.py) check data generation, maturity dates, duplicate keys, leakage, SQL totals, shock arithmetic and the budget calculation. The dashboard preview is a static screenshot. The [Power BI guide](powerbi/README.md) includes model setup and acceptance checks.
