"""Optional local Streamlit interface for the synthetic portfolio."""
import pandas as pd

from review import ROOT, SCENARIOS, fit_score, prepare, stress
from recovery import benchmark


def compute(test, reference, odds, extra_pp, budget_pct, use_workouts, quarter):
    """Stress only the selected origination quarter, with the same exposure basis."""
    if quarter != "All":
        test = test[test.vintage == quarter]
    if test.empty or not 0 <= budget_pct <= 100:
        raise ValueError("Check scope and budget")
    portfolio = test.copy()
    if use_workouts:
        portfolio["lgd"] = portfolio["product"].map(reference.set_index("product").benchmark_lgd)
    if not portfolio.lgd.between(0, 1).all():
        raise ValueError("Each product needs a valid LGD")
    portfolio["loss_usd"] = stress(portfolio, odds, extra_pp/100)
    portfolio["flagged_usd"] = portfolio.principal_usd * portfolio.default_12m
    portfolio["predicted_usd"] = portfolio.principal_usd * portfolio.pd_12m
    out = portfolio.groupby("product").agg(
        loans=("loan_id", "size"), principal_usd=("principal_usd", "sum"),
        loss_usd=("loss_usd", "sum"), flagged_usd=("flagged_usd", "sum"),
        predicted_usd=("predicted_usd", "sum"))
    out["loss_pct"] = 100 * out.loss_usd / out.principal_usd
    out["headroom_usd"] = out.principal_usd * budget_pct / 100 - out.loss_usd
    out["default_gap_usd"] = out.flagged_usd - out.predicted_usd
    return out.sort_values("loss_usd", ascending=False)


def run(st):
    st.set_page_config(page_title="Portfolio stress lab", layout="wide")
    st.title("Credit stress lab")
    st.caption("Illustrative 2024 book • All loans and workouts are synthetic • USD")
    st.sidebar.header("Planning assumptions")
    quarter = st.sidebar.selectbox("Origination quarter", ["All"] + [f"2024Q{i}" for i in range(1,5)])
    preset = st.sidebar.radio("Scenario", [*SCENARIOS, "Custom"], index=1)
    if preset == "Custom":
        odds = st.sidebar.slider("Default odds multiplier", 0.5, 3.0, 1.5, 0.05)
        severity = st.sidebar.slider("Additional severity (pp)", 0, 50, 10)
    else:
        odds, bump = SCENARIOS[preset]
        severity = round(bump*100)
    rate = st.sidebar.slider("Loss budget (%)", 1.0, 8.0, 3.0, .25)
    use_workouts = st.sidebar.checkbox("Use discounted workout LGDs")
    test, _ = fit_score(prepare(pd.read_csv(ROOT / "data/loans.csv")))
    reference = benchmark(pd.read_csv(ROOT / "data/workouts.csv"))
    table = compute(test, reference, odds, severity, rate, use_workouts, quarter)
    exposure, loss = table.principal_usd.sum(), table.loss_usd.sum()
    budget = exposure * rate/100
    cols = st.columns(3)
    cols[0].metric("Principal", f"${exposure:,.0f}")
    cols[1].metric("Expected loss", f"${loss:,.0f}", f"{loss/exposure:.2%} of principal", delta_color="off")
    cols[2].metric("Additional budget needed" if loss>budget else "Budget remaining",
                   f"${abs(budget-loss):,.0f}")
    st.write(f"{len(table)} products across {table.loans.sum():,} loans. Odds are multiplied by "
             f"{odds:.2f} and LGD rises {severity} points, capped at 100%.")
    st.subheader("Expected loss by product")
    st.bar_chart(table[["loss_usd"]])
    st.dataframe(table.round(2))
    st.caption("Default gap is flagged principal minus predicted defaulted principal before shocks. "
               "Loan balances remain at origination values.")
    export = table.assign(quarter=quarter, odds_multiplier=odds, severity_pp=severity,
                          budget_pct=rate, workout_lgd=use_workouts)
    st.download_button("Export product results", export.to_csv(float_format="%.4f").encode(),
                       file_name="portfolio_stress.csv", mime="text/csv")
    if quarter == "All" and not use_workouts and preset in SCENARIOS:
        bands = pd.read_csv(ROOT / "results/model_bands.csv").set_index("scenario").loc[preset]
        st.info(f"Across {int(bands.draws)} training-quarter refits, the middle 95% of expected loss "
                f"estimates run from ${bands.p025_usd:,.0f} to ${bands.p975_usd:,.0f}. "
                "Realized loss variability and recovery uncertainty are excluded.")
    else:
        st.info("Refit intervals apply only to standard scenarios for the full book with policy LGDs.")
    st.subheader("Recovery sensitivity")
    st.dataframe(reference.round(4))
    st.caption("These separate simulated collections demonstrate a calibration method. "
               "They cannot validate recoveries for a lender.")


if __name__ == "__main__":
    import streamlit as st
    run(st)
