CREATE MATERIALIZED VIEW mart.purchases_by_payment AS
SELECT
    payment_method,
    COUNT(*) AS purchases,
    SUM(total_amount) AS purchase_amount
FROM core.orders
WHERE is_purchase
GROUP BY payment_method;

GRANT SELECT ON mart.purchases_by_payment
TO superset_reader;

SELECT *
FROM mart.purchases_by_payment
ORDER BY purchases DESC;