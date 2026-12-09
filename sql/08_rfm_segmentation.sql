SELECT
    PERCENTILE_DISC(
        ARRAY[0.2, 0.4, 0.6, 0.8]
    ) WITHIN GROUP (
        ORDER BY recency_days
    ) AS recency_thresholds,

    PERCENTILE_DISC(
        ARRAY[0.2, 0.4, 0.6, 0.8]
    ) WITHIN GROUP (
        ORDER BY purchase_orders
    ) AS frequency_thresholds,

    PERCENTILE_DISC(
        ARRAY[0.2, 0.4, 0.6, 0.8]
    ) WITHIN GROUP (
        ORDER BY purchase_amount
    ) AS monetary_thresholds

FROM mart.customer_behavior;




CREATE OR REPLACE VIEW mart.customer_rfm AS
SELECT
    cb.*,

    CASE
        WHEN recency_days <= 87 THEN 5
        WHEN recency_days <= 197 THEN 4
        WHEN recency_days <= 351 THEN 3
        WHEN recency_days <= 603 THEN 2
        ELSE 1
    END AS r_score,

    CASE
        WHEN purchase_orders <= 2 THEN 1
        WHEN purchase_orders <= 3 THEN 2
        WHEN purchase_orders <= 4 THEN 3
        WHEN purchase_orders <= 5 THEN 4
        ELSE 5
    END AS f_score,

    CASE
        WHEN purchase_amount <= 3561.69 THEN 1
        WHEN purchase_amount <= 5864.52 THEN 2
        WHEN purchase_amount <= 8259.67 THEN 3
        WHEN purchase_amount <= 11488.52 THEN 4
        ELSE 5
    END AS m_score

FROM mart.customer_behavior AS cb;



SELECT
    s.metric,
    s.score,
    COUNT(*) AS customer_count
FROM mart.customer_rfm AS r
CROSS JOIN LATERAL (
    VALUES
        ('R', r.r_score),
        ('F', r.f_score),
        ('M', r.m_score)
) AS s(metric, score)
GROUP BY s.metric, s.score
ORDER BY s.metric, s.score;

CREATE OR REPLACE VIEW mart.customer_segments AS
 SELECT customer_id,
    analysis_date,
    first_purchase_date,
    last_purchase_date,
    recency_days,
    purchase_orders,
    purchase_amount,
    average_order_value,
    orders_before_signup,
    r_score,
    f_score,
    m_score,
    concat(r_score, f_score, m_score) AS rfm_code,
        CASE
            WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Недавние, высокая частота и сумма'::text
            WHEN r_score >= 4 THEN 'Другие недавние покупатели'::text
            WHEN r_score = 3 THEN 'Средняя давность покупки'::text
            WHEN f_score >= 4 OR m_score >= 4 THEN 'Давние, высокая частота или сумма'::text
            ELSE 'Другие давние покупатели'::text
        END AS customer_segment
   FROM mart.customer_rfm r;
