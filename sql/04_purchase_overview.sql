SELECT
    COUNT(*) AS purchase_orders,
    COUNT(DISTINCT customer_id) AS purchasing_customers,
    SUM(total_amount) AS purchase_amount,
    ROUND(AVG(total_amount), 2) AS average_order_value,
    MIN(order_date) AS first_order_date,
    MAX(order_date) AS last_order_date
FROM core.orders
WHERE is_purchase;




WITH customer_purchases AS (
    SELECT
        customer_id,
        COUNT(*) AS order_count
    FROM core.orders
    WHERE is_purchase
    GROUP BY customer_id
)
SELECT  
    COUNT(*) AS purchasing_customers,

    COUNT(*) FILTER (
        WHERE order_count = 1
    ) AS one_order_customers,

    COUNT(*) FILTER (
        WHERE order_count >= 2
    ) AS repeat_customers,

    ROUND(
        100.0 * COUNT(*) FILTER (WHERE order_count >= 2)
        / NULLIF(COUNT(*), 0),
        2
    ) AS repeat_customer_percent,

    ROUND(AVG(order_count), 2) AS average_orders_per_customer

FROM customer_purchases;