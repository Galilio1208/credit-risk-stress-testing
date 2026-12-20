-- Reconcile the loan grain before bringing any tables into a BI model.
CREATE VIEW vintages AS
SELECT vintage, product, cohort,
       COUNT(*) AS loans,
       COUNT(DISTINCT loan_id) AS unique_loans,
       SUM(principal_usd) AS principal_usd,
       SUM(default_12m) AS defaults,
       AVG(default_12m) AS default_rate,
       SUM(principal_usd * default_12m * lgd) AS loss_proxy_usd
FROM loans
GROUP BY vintage, product, cohort;

-- The holdout uses four fully observed quarterly vintages.
CREATE VIEW holdout AS
SELECT vintage, product,
       COUNT(*) AS loans,
       SUM(principal_usd) AS principal_usd,
       SUM(default_12m) AS defaults,
       SUM(pd_12m) AS expected_defaults,
       SUM(principal_usd * default_12m * lgd) AS loss_proxy_usd,
       SUM(principal_usd * pd_12m * lgd) AS expected_loss_usd
FROM scored
GROUP BY vintage, product;
