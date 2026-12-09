CREATE MATERIALIZED VIEW mart.purchase_amount_distribution AS
WITH grouped_orders AS (
    SELECT
        CASE
            WHEN total_amount < 1000 THEN 1
            WHEN total_amount < 2000 THEN 2
            WHEN total_amount < 3000 THEN 3
            WHEN total_amount < 5000 THEN 4
            ELSE 5
        END AS bucket_order,
        CASE
            WHEN total_amount < 1000 THEN 'До 1 000'
            WHEN total_amount < 2000 THEN '1 000–<2 000'
            WHEN total_amount < 3000 THEN '2 000–<3 000'
            WHEN total_amount < 5000 THEN '3 000–<5 000'
            ELSE '5 000 и больше'
        END AS amount_range
    FROM core.orders
    WHERE is_purchase
)
SELECT
    bucket_order,
    amount_range,
    COUNT(*) AS purchases
FROM grouped_orders
GROUP BY bucket_order, amount_range;

GRANT SELECT ON mart.purchase_amount_distribution
TO superset_reader;

SELECT *
FROM mart.purchase_amount_distribution
ORDER BY bucket_order;