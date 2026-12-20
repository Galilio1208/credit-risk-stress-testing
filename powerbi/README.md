# Power BI implementation

Import the three CSVs from [results](../results/) as `stress`, `vintages` and `holdout`. Keep these aggregate tables disconnected. The same principal appears once per scenario in stress and once per origination quarter and product in each of the other tables. Remove any automatically detected relationships. Keep text labels as text, numeric amounts and expected defaults as decimal numbers, and loan counts and defaults as whole numbers.

Add each formula in [measures.dax](measures.dax) separately with **New measure**. Format monetary measures as USD, rates and shares as percentages, and the calibration gap as a decimal in percentage points.

1. **Budget page.** Use a single-select slicer on `stress[scenario]`. Add cards for principal, expected loss, loss rate and headroom. Display `stress[product]` with loss share in a column chart. The denominator includes all products in the selected scenario.
2. **Validation page.** Plot vintage default rate by `vintages[vintage]` and filter with `vintages[product]`. In a separate visual, compare holdout PD and observed rate across `holdout[vintage]` using `holdout[product]` as its own filter.
3. **Acceptance checks.** With Downturn selected and all products visible, expect $21,284,961 in principal, $932,903 in losses and −$294,354 in headroom. Selecting multiple scenarios must blank the stress cards. The unfiltered holdout calibration gap is +0.48 percentage points.

The DAX uses the case's fixed 3% planning budget. The HTML dashboard separately supports changing it. This folder contains measure definitions and setup instructions. It has no compiled Power BI report.
