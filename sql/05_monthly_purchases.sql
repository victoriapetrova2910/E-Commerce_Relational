SELECT
    DATE_TRUNC('month', order_date)::DATE AS purchase_month,
    COUNT(*) AS purchase_orders,
    COUNT(DISTINCT customer_id) AS purchasing_customers,
    SUM(total_amount) AS purchase_amount,
    ROUND(AVG(total_amount), 2) AS average_order_value
FROM core.orders
WHERE is_purchase
GROUP BY DATE_TRUNC('month', order_date)::DATE
ORDER BY purchase_month;
