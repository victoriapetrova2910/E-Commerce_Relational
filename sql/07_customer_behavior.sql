CREATE MATERIALIZED VIEW mart.customer_behavior AS

WITH reference_date AS (
    SELECT MAX(order_date) + 1 AS analysis_date
    FROM core.orders
    WHERE is_purchase
)
SELECT
    o.customer_id,
    r.analysis_date,
    MIN(o.order_date) AS first_purchase_date,
    MAX(o.order_date) AS last_purchase_date,
    r.analysis_date - MAX(o.order_date) AS recency_days,
    COUNT(*) AS purchase_orders,
    SUM(o.total_amount) AS purchase_amount,
    ROUND(AVG(o.total_amount), 2) AS average_order_value,
    COUNT(*) FILTER (
        WHERE o.order_before_signup
    ) AS orders_before_signup
FROM core.orders AS o
CROSS JOIN reference_date AS r
WHERE o.is_purchase
GROUP BY o.customer_id, r.analysis_date;


SELECT
    COUNT(*) AS purchasing_customers,
    SUM(purchase_orders) AS purchase_orders,
    SUM(purchase_amount) AS purchase_amount,
    MIN(analysis_date) AS analysis_date
FROM mart.customer_behavior;