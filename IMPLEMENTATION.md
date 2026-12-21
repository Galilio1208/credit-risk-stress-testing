# Credit planning implementation guide

[Decision summary](README.md) · [Interactive case study](https://galilio1208.github.io/Galilio1208/cases/credit-risk.html) · [Loss scenarios](results/stress.csv)

## Executive decision

**Escalate the 3% budget to the portfolio committee.** On $21.28m of originations it provides $638,549. The downturn scenario requires $932,903 using the policy assumptions and $1,014,597 using a separate simulated recovery sample. Even the lower end of the model refit range exceeds the budget by about $200,000.

For this exercise, ask Finance to evaluate an additional **$294,354 to $376,048** for the two downturn assumptions. This spread compares two point estimates. It carries no probability interpretation. Before selecting an amount, ask Collections for observed equipment and unsecured recoveries. All inputs are synthetic.

## Business requirements document

The intended users are the portfolio committee, Finance and Model Risk. The scope is a one-year planning stress on a fixed book. Underwriting, customer pricing, regulatory capital and accounting provisions are outside scope.

| ID | Required decision support | Acceptance evidence | Proposed owner |
|---|---|---|---|
| BR1 | Freeze the model before the first 2024 originations | No training label matures on or after 2024 Q1 | Credit data lead |
| BR2 | Distinguish borrower counts from dollars at risk | Reconcile principal and default flags by product and vintage | Finance control |
| BR3 | Explain the shortfall under transparent shocks | Fixed principal across scenarios, explicit LGD cap and signed headroom | Portfolio analytics |
| BR4 | Separate model sensitivity from recovery sensitivity | Fixed-book refits plus a separately discounted cash-flow benchmark | Model Risk |
| BR5 | Let the committee reproduce the result | Export aggregate product results with scope and scenario settings | Reporting lead |

## Data architecture

```mermaid
flowchart LR
    A[Loan ledger] --> B[Loan and maturity checks]
    B --> C[2018 to 2022 training]
    B --> D[2023 gap held out]
    B --> E[2024 book]
    C --> F[PD model and 500 refits]
    F --> G[Fixed-book scoring]
    E --> G
    G --> H[SQL and exposure checks]
    W[Simulated closed workouts] --> L[Discounted recovery by product]
    L --> S[Alternative scenarios]
    G --> S
    G --> P[Policy scenarios]
    H --> R[Aggregate results]
    S --> R
    P --> R
    R --> V[Offline dashboard and Power BI measures]
    G --> X[Local Streamlit scenario explorer]
    L --> X
```

| Input or output | Grain and key | Validation or use |
|---|---|---|
| [Loans](data/loans.csv) | One row per `loan_id` | Positive USD principal, product, score, debt burden, late payments and maturity |
| [Workouts](data/workouts.csv) | One closed default per `workout_id` | Independent simulated book, one net receipt at resolution |
| [Holdout](results/holdout.csv) | Origination quarter × product | SQL tie-out to principal, loan count and default flags |
| [Calibration](results/calibration.csv) | Product plus one portfolio total | Use the portfolio row separately from the product rows |
| [Scenarios](results/stress.csv) | Scenario × product | Sum dollar amounts, recompute rates using matching exposure |
| [Model bands](results/model_bands.csv) | One row per scenario | 2.5th, 50th and 97.5th percentiles across refits |

The [loan generator](generate.py) sets policy severity by product. A [separate generator](recovery.py) uses its own seed, balances, gross collection fractions, payment timing, collection costs and annual discount rates. No loan-level join connects the two books. Product is the only mapping key. Net cash at resolution is discounted to default. Product LGD equals one minus total discounted net cash divided by total exposure at default. Within each product, 2,000 resamples of closed workouts provide a sensitivity interval.

## Operating workflow

```mermaid
flowchart TD
    A[Freeze the book and model date] --> B{Keys and mature labels valid?}
    B -- No --> C[Quarantine the release and repair the source]
    B -- Yes --> D[Fit and benchmark the model]
    D --> E[Reconcile defaulted principal]
    E --> F[Run policy and recovery scenarios]
    F --> G{Budget covers selected stress?}
    G -- No --> H[Finance quantifies the shortfall]
    G -- Yes --> I[Document remaining headroom]
    H --> J[Independent recovery and model review]
    I --> J
    J --> K[Record assumptions and committee decision]
```

1. Freeze the observation date and refresh the [analysis](review.py). Only labels maturing before 2024 Q1 enter training. Score each 2024 loan at origination. This retrospective exercise holds the realised book fixed and evaluates it after 2025 Q4.
2. Compare the logistic model with historical product rates. Check ranking, probability errors and absolute exposure errors before reviewing stressed losses.
3. Resample the 20 training quarters with replacement, preserving all loans in each chosen quarter. Refit preprocessing and regression 500 times. Hold the 816 scoring records, severity assumptions and odds shifts fixed. The baseline scoring pipeline never learns from evaluation labels.
4. Run the workout alternative separately. Compare both against the same principal budget. Archive the scenario table, software versions, dated assumptions and exceptions.

## Measured quality and acceptance tests

**Observed checks on the synthetic release.** The 5,712 unique loans split into 4,080 training, 816 gap and 816 evaluation records. SQL produces 84 vintage-product rows and 12 evaluation cells. All 53 holdout flags reconcile. The 360 closed workouts include 120 per product. Base model Brier score is 0.0564 versus 0.0599 for product averages.

| Test | Action | Expected result | Review owner |
|---|---|---|---|
| UAT 1 | Duplicate an ID or advance maturity beyond coverage | Reject input before fitting | Data lead |
| UAT 2 | Invert non-training labels | Fitted probabilities and refit bands stay identical | Model Risk |
| UAT 3 | Select the downturn with a 3% budget | $294,354 shortfall and a $838,143–$1,018,814 refit interval | Finance |
| UAT 4 | Inspect equipment exposure | 4.66% predicted vs 6.75% flagged, $182,833 underprediction | Portfolio analytics |
| UAT 5 | Replace assumed severity with workout LGDs | Downturn expected loss rises to $1,014,597 | Collections |
| UAT 6 | Split the book by quarter | Quarterly expected losses sum to the annual estimate | Reporting lead |

Run `python -m unittest -v` after the [rebuild](README.md#reproduce). The 17 tests include a cash-flow fixture, exclusion of immature labels, offsetting errors in quarterly exposure and local app callbacks with a test double. For live Streamlit acceptance, launch the optional app and check CSV export and all four quarters. Power BI Desktop and native Streamlit rendering require separate verification.

## Staged rollout and limits

| Stage | Proposed work | Exit condition |
|---|---|---|
| 1. Data agreement | Collections supplies closed and open files, payment dates, collateral proceeds, balances and direct costs | Finance reconciles cash flows to the ledger and identifies unresolved workouts |
| 2. Independent validation | Model Risk evaluates additional mature years and product-level drift, including economic downturns | Committee records exceptions, severity approval and a monitoring threshold |
| 3. Shadow reporting | Run alongside the existing quarterly forecast and trace differences to exposure, PD or LGD | Finance signs the reconciliation and can reproduce the prior version |
| 4. Controlled use | Review calibration and recoveries quarterly | On a failed control, retain the prior approved release and reopen validation |

Five training years provide limited macroeconomic variation. Quarterly resampling can miss dependence across quarters. The reported bands exclude future default draws, correlated losses, economic regime changes and severity uncertainty. Separate workout simulations demonstrate the calculation only. A live analysis would need actual recovery streams, open-case censoring, effective rates, prepayments and balances at default.
