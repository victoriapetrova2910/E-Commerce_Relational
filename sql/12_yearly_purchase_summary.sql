CREATE MATERIALIZED VIEW mart.yearly_purchase_summary AS
SELECT
    DATE_TRUNC('year', order_date)::date AS purchase_year,
    COUNT(*) AS purchases,
    COUNT(DISTINCT customer_id) AS buyers,
    COUNT(*)::numeric
        / NULLIF(COUNT(DISTINCT customer_id), 0)
        AS purchases_per_buyer
FROM core.orders
WHERE is_purchase
GROUP BY DATE_TRUNC('year', order_date)::date;

GRANT SELECT ON mart.yearly_purchase_summary
TO superset_reader;

SELECT *
FROM mart.yearly_purchase_summary
ORDER BY purchase_year;