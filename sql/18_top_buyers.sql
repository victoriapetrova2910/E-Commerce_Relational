CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_top_buyers AS
 SELECT customer_id::text AS customer_id,
    purchase_orders,
    purchase_amount,
    average_order_value,
    last_purchase_date,
    analysis_date
   FROM mart.customer_behavior
  WHERE purchase_orders > 0
  ORDER BY purchase_orders DESC, purchase_amount DESC, (customer_id::text)
 LIMIT 10;
GRANT SELECT ON mart.dash_top_buyers TO superset_reader;
