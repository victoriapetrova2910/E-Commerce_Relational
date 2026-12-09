CREATE OR REPLACE VIEW mart.purchase_orders AS
SELECT
    o.order_id,
    o.customer_id,
    o.order_date,
    o.total_amount,
    o.payment_method,
    o.shipping_country,
    c.country AS customer_country,
    c.gender,
    o.order_before_signup
FROM core.orders AS o
JOIN core.customers AS c
    ON o.customer_id = c.customer_id
WHERE o.is_purchase;




SELECT
    COUNT(*) AS purchase_orders,
    COUNT(DISTINCT customer_id) AS purchasing_customers,
    SUM(total_amount) AS purchase_amount,
    ROUND(AVG(total_amount), 2) AS average_order_value
FROM mart.purchase_orders;



CREATE OR REPLACE VIEW mart.purchase_items AS
SELECT
    oi.order_item_id,
    oi.order_id,
    o.customer_id,
    o.order_date,
    oi.product_id,
    p.product_name,
    p.category,
    p.brand,
    oi.quantity,
    oi.unit_price,
    oi.quantity * oi.unit_price AS line_amount,
    o.payment_method,
    o.shipping_country,
    o.customer_country,
    o.gender,
    o.order_before_signup
FROM core.order_items AS oi
JOIN mart.purchase_orders AS o
    ON oi.order_id = o.order_id
JOIN core.products AS p
    ON oi.product_id = p.product_id;




SELECT
    COUNT(*) AS order_items,
    COUNT(DISTINCT order_id) AS purchase_orders,
    COUNT(DISTINCT customer_id) AS purchasing_customers,
    SUM(quantity) AS units_purchased,
    SUM(line_amount) AS purchase_amount
FROM mart.purchase_items;