SELECT
    p.category,
    COUNT(DISTINCT o.customer_id) AS purchasing_customers,
    COUNT(DISTINCT o.order_id) AS purchase_orders,
    SUM(oi.quantity) AS units_purchased,
    SUM(oi.quantity * oi.unit_price) AS purchase_amount
FROM core.order_items AS oi
JOIN core.orders AS o
    ON oi.order_id = o.order_id
JOIN core.products AS p
    ON oi.product_id = p.product_id
WHERE o.is_purchase
GROUP BY p.category
ORDER BY purchase_amount DESC;