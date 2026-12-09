SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM core.customers

UNION ALL

SELECT 'products', COUNT(*)
FROM core.products

UNION ALL

SELECT 'orders', COUNT(*)
FROM core.orders

UNION ALL

SELECT 'order_items', COUNT(*)
FROM core.order_items

UNION ALL

SELECT 'product_reviews', COUNT(*)
FROM core.product_reviews

ORDER BY table_name;





SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE has_items) AS orders_with_items,
    COUNT(*) FILTER (WHERE NOT has_items) AS orders_without_items,
    COUNT(*) FILTER (
        WHERE amount_matches_items
    ) AS orders_with_matching_amount,
    COUNT(*) FILTER (
        WHERE order_before_signup
    ) AS orders_before_signup,
    COUNT(*) FILTER (WHERE is_purchase) AS purchase_orders
FROM core.orders;




WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS calculated_amount
    FROM core.order_items
    GROUP BY order_id
)
SELECT
    COUNT(*) AS checked_orders,

    COUNT(*) FILTER (
        WHERE o.total_amount <> COALESCE(i.calculated_amount, 0)
    ) AS mismatched_orders,

    MAX(
        ABS(o.total_amount - COALESCE(i.calculated_amount, 0))
    ) AS max_difference,

    SUM(o.total_amount) AS declared_total,

    SUM(COALESCE(i.calculated_amount, 0)) AS calculated_total

FROM core.orders AS o
LEFT JOIN item_totals AS i
    ON o.order_id = i.order_id;




SELECT
    COUNT(*) AS total_reviews,

    COUNT(*) FILTER (
        WHERE r.review_before_signup
    ) AS marked_before_signup,

    COUNT(*) FILTER (
        WHERE r.review_date < c.signup_date
    ) AS calculated_before_signup,

    COUNT(*) FILTER (
        WHERE r.review_before_signup
              IS DISTINCT FROM (r.review_date < c.signup_date)
    ) AS flag_mismatches

FROM core.product_reviews AS r
JOIN core.customers AS c
    ON r.customer_id = c.customer_id;