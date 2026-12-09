\set ON_ERROR_STOP on
SET statement_timeout = 0;
SET work_mem = '128MB';
SET max_parallel_workers_per_gather = 2;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_year_base AS
SELECT y.purchase_year AS period_date,
       EXTRACT(YEAR FROM y.purchase_year)::int AS purchase_year,
       y.purchases, y.buyers, d.purchase_amount, d.covered_days,
       d.first_date, d.last_date,
       (d.first_date = y.purchase_year AND
        d.last_date = (y.purchase_year + INTERVAL '1 year - 1 day')::date) AS complete_period
FROM mart.yearly_purchase_summary y
JOIN (
 SELECT DATE_TRUNC('year',purchase_date)::date AS period_date,
        SUM(purchase_amount) purchase_amount, COUNT(*) covered_days,
        MIN(purchase_date) first_date,MAX(purchase_date) last_date
 FROM mart.purchase_daily_activity GROUP BY 1
) d ON d.period_date=y.purchase_year;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_kpi AS
SELECT 'Весь период'::text AS period,
       (SELECT SUM(purchases) FROM mart.dash_year_base) AS purchases,
       COUNT(*)::numeric AS buyers,
       SUM(purchase_amount) AS purchase_amount,
       SUM(purchase_amount)/NULLIF(SUM(purchase_orders),0) AS average_check
FROM mart.customer_behavior
UNION ALL
SELECT purchase_year::text,purchases,buyers,purchase_amount,
       purchase_amount/NULLIF(purchases,0) FROM mart.dash_year_base;

CREATE OR REPLACE VIEW mart.dash_year_dynamics AS
SELECT p.period,b.* FROM mart.dash_year_base b
CROSS JOIN LATERAL (VALUES ('Весь период'::text),(b.purchase_year::text)) p(period);

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_quarter_base AS
WITH q AS (
 SELECT DATE_TRUNC('quarter',purchase_date)::date period_date,
        SUM(purchases) purchases,SUM(purchase_amount) purchase_amount,
        COUNT(*) covered_days,MIN(purchase_date) first_date,MAX(purchase_date) last_date
 FROM mart.purchase_daily_activity GROUP BY 1
), c AS (
 SELECT *,first_date=period_date AND last_date=(period_date+INTERVAL '3 months - 1 day')::date AS complete_period
 FROM q
), l AS (
 SELECT *,LAG(purchases) OVER(ORDER BY period_date) AS previous_purchases,
          LAG(complete_period) OVER(ORDER BY period_date) AS previous_complete
 FROM c
)
SELECT *,EXTRACT(YEAR FROM period_date)::int purchase_year,
       CASE WHEN complete_period AND previous_complete
            THEN purchases/NULLIF(previous_purchases,0)-1 END AS purchase_change,
       purchase_amount/NULLIF(purchases,0) AS average_check
FROM l;

CREATE OR REPLACE VIEW mart.dash_quarter_dynamics AS
SELECT p.period,b.* FROM mart.dash_quarter_base b
CROSS JOIN LATERAL (VALUES ('Весь период'::text),(b.purchase_year::text)) p(period);

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_weekday AS
SELECT CASE WHEN GROUPING(EXTRACT(YEAR FROM purchase_date))=1 THEN 'Весь период'
            ELSE EXTRACT(YEAR FROM purchase_date)::int::text END period,
       (ARRAY['1 Пн','2 Вт','3 Ср','4 Чт','5 Пт','6 Сб','7 Вс'])
          [EXTRACT(ISODOW FROM purchase_date)::int] AS weekday_label,
       COUNT(*) covered_days,SUM(purchases) purchases,SUM(purchase_amount) purchase_amount
FROM mart.purchase_daily_activity
GROUP BY GROUPING SETS ((EXTRACT(YEAR FROM purchase_date),EXTRACT(ISODOW FROM purchase_date)),
                       (EXTRACT(ISODOW FROM purchase_date)));

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_payment AS
SELECT CASE WHEN GROUPING(EXTRACT(YEAR FROM order_date))=1 THEN 'Весь период'
            ELSE EXTRACT(YEAR FROM order_date)::int::text END period,
       payment_method,COUNT(*)::numeric purchases,SUM(total_amount) purchase_amount
FROM core.orders WHERE is_purchase
GROUP BY GROUPING SETS ((EXTRACT(YEAR FROM order_date),payment_method),(payment_method));

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_amount AS
WITH b AS (
 SELECT EXTRACT(YEAR FROM order_date)::int yr,total_amount,
 CASE WHEN total_amount<1000 THEN '0–<1 000' WHEN total_amount<2000 THEN '1 000–<2 000'
      WHEN total_amount<3000 THEN '2 000–<3 000' WHEN total_amount<5000 THEN '3 000–<5 000'
      ELSE '5 000 и больше' END amount_range
 FROM core.orders WHERE is_purchase
)
SELECT CASE WHEN GROUPING(yr)=1 THEN 'Весь период' ELSE yr::text END period,
       amount_range,COUNT(*)::numeric purchases,SUM(total_amount) purchase_amount
FROM b GROUP BY GROUPING SETS ((yr,amount_range),(amount_range));

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_basket AS
WITH items AS (
 SELECT order_id,SUM(quantity) units FROM core.order_items GROUP BY order_id
), b AS (
 SELECT EXTRACT(YEAR FROM o.order_date)::int yr,o.total_amount,i.units,
 CASE WHEN units=1 THEN '01 · 1 товар' WHEN units<=3 THEN '02 · 2–3 товара'
      WHEN units<=5 THEN '03 · 4–5 товаров' WHEN units<=10 THEN '04 · 6–10 товаров'
      WHEN units<=15 THEN '05 · 11–15 товаров' ELSE '06 · 16 и больше' END basket_range
 FROM core.orders o JOIN items i USING(order_id) WHERE o.is_purchase
)
SELECT CASE WHEN GROUPING(yr)=1 THEN 'Весь период' ELSE yr::text END period,
       basket_range,COUNT(*)::numeric purchases,SUM(total_amount) purchase_amount,SUM(units) units
FROM b GROUP BY GROUPING SETS ((yr,basket_range),(basket_range));

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_segments AS
SELECT customer_segment,COUNT(*)::numeric buyers,SUM(purchase_orders) purchases,
       SUM(purchase_amount) purchase_amount,SUM(recency_days)::numeric recency_total,
       MIN(analysis_date) analysis_date
FROM mart.customer_segments GROUP BY 1;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_behavior_kpi AS
SELECT COUNT(*)::numeric buyers,COUNT(*) FILTER(WHERE purchase_orders>=2)::numeric repeat_buyers,
       SUM(purchase_orders) purchases,SUM(purchase_amount) purchase_amount,
       PERCENTILE_DISC(0.5) WITHIN GROUP(ORDER BY recency_days) median_recency,
       MIN(analysis_date) analysis_date
FROM mart.customer_behavior;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_frequency AS
SELECT CASE WHEN purchase_orders=1 THEN '01 · 1 покупка'
            WHEN purchase_orders=2 THEN '02 · 2 покупки'
            WHEN purchase_orders=3 THEN '03 · 3 покупки'
            WHEN purchase_orders<=5 THEN '04 · 4–5 покупок'
            WHEN purchase_orders<=10 THEN '05 · 6–10 покупок'
            ELSE '06 · 11 и больше' END frequency_group,
       COUNT(*)::numeric buyers,SUM(purchase_amount) purchase_amount
FROM mart.customer_behavior GROUP BY 1;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_recency AS
SELECT CASE WHEN recency_days<=30 THEN '01 · До 30 дней'
            WHEN recency_days<=90 THEN '02 · 31–90 дней'
            WHEN recency_days<=180 THEN '03 · 91–180 дней'
            WHEN recency_days<=365 THEN '04 · 181–365 дней'
            ELSE '05 · Больше года' END recency_group,COUNT(*)::numeric buyers
FROM mart.customer_behavior GROUP BY 1;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_rf_matrix AS
SELECT r_score::text AS r_score,f_score::text AS f_score,COUNT(*)::numeric buyers
FROM mart.customer_rfm GROUP BY 1,2;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_product AS
SELECT CASE WHEN GROUPING(EXTRACT(YEAR FROM o.order_date))=1 THEN 'Весь период'
            ELSE EXTRACT(YEAR FROM o.order_date)::int::text END period,
       p.product_id,p.product_name,p.category,p.brand,
       SUM(i.quantity)::numeric units,SUM(i.quantity*i.unit_price) purchase_amount
FROM core.order_items i JOIN core.orders o USING(order_id)
JOIN core.products p USING(product_id) WHERE o.is_purchase
GROUP BY GROUPING SETS (
 (EXTRACT(YEAR FROM o.order_date),p.product_id,p.product_name,p.category,p.brand),
 (p.product_id,p.product_name,p.category,p.brand));

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_product_kpi AS
SELECT p.period,SUM(p.units) units,COUNT(DISTINCT p.product_id)::numeric products,
       COUNT(DISTINCT p.category)::numeric categories,
       SUM(p.units)/NULLIF(MAX(k.purchases),0) units_per_purchase
FROM mart.dash_product p JOIN mart.dash_kpi k USING(period) GROUP BY p.period;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_category_quarter AS
SELECT DATE_TRUNC('quarter',o.order_date)::date period_date,p.category,
       SUM(i.quantity)::numeric units,SUM(i.quantity*i.unit_price) purchase_amount
FROM core.order_items i JOIN core.orders o USING(order_id)
JOIN core.products p USING(product_id) WHERE o.is_purchase GROUP BY 1,2;

CREATE OR REPLACE VIEW mart.dash_category_dynamics AS
SELECT s.period,q.* FROM mart.dash_category_quarter q
CROSS JOIN LATERAL(VALUES ('Весь период'::text),(EXTRACT(YEAR FROM q.period_date)::int::text)) s(period);

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_country AS
SELECT CASE WHEN GROUPING(EXTRACT(YEAR FROM o.order_date))=1 THEN 'Весь период'
            ELSE EXTRACT(YEAR FROM o.order_date)::int::text END period,
       c.country,COUNT(*)::numeric purchases,COUNT(DISTINCT o.customer_id)::numeric buyers,
       SUM(o.total_amount) purchase_amount,
       COUNT(*) FILTER(WHERE c.country<>o.shipping_country)::numeric different_country_orders
FROM core.orders o JOIN core.customers c USING(customer_id) WHERE o.is_purchase
GROUP BY GROUPING SETS ((EXTRACT(YEAR FROM o.order_date),c.country),(c.country));

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_shipping AS
SELECT CASE WHEN GROUPING(EXTRACT(YEAR FROM order_date))=1 THEN 'Весь период'
            ELSE EXTRACT(YEAR FROM order_date)::int::text END period,
       shipping_country,COUNT(*)::numeric purchases,SUM(total_amount) purchase_amount
FROM core.orders WHERE is_purchase
GROUP BY GROUPING SETS ((EXTRACT(YEAR FROM order_date),shipping_country),(shipping_country));

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.dash_geo_kpi AS
SELECT c.period,COUNT(*)::numeric customer_countries,
       (SELECT COUNT(*) FROM mart.dash_shipping s WHERE s.period=c.period)::numeric shipping_countries,
       SUM(c.purchases) purchases,SUM(c.buyers) buyers,SUM(c.purchase_amount) purchase_amount,
       SUM(c.different_country_orders)/NULLIF(SUM(c.purchases),0) different_country_share
FROM mart.dash_country c GROUP BY c.period;

GRANT SELECT ON ALL TABLES IN SCHEMA mart TO superset_reader;
ANALYZE mart.dash_product;
ANALYZE mart.dash_country;
SELECT period,purchases,buyers,purchase_amount,ROUND(average_check,2) average_check FROM mart.dash_kpi ORDER BY period;
SELECT period,units,products,categories,ROUND(units_per_purchase,2) units_per_purchase FROM mart.dash_product_kpi ORDER BY period;
SELECT period,purchases,buyers,purchase_amount FROM mart.dash_geo_kpi ORDER BY period;
