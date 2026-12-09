-- Покупки по дням.
-- Календарь учитывает все дни внутри периода данных.

CREATE MATERIALIZED VIEW mart.purchase_daily_activity AS
WITH daily AS (
    SELECT
        order_date::date AS purchase_date,
        COUNT(*) AS purchases,
        SUM(total_amount) AS purchase_amount
    FROM core.orders
    WHERE is_purchase
    GROUP BY order_date::date
),
bounds AS (
    SELECT
        MIN(purchase_date) AS first_date,
        MAX(purchase_date) AS last_date
    FROM daily
),
calendar AS (
    SELECT day_value::date AS purchase_date
    FROM bounds
    CROSS JOIN LATERAL GENERATE_SERIES(
        first_date::timestamp,
        last_date::timestamp,
        INTERVAL '1 day'
    ) AS dates(day_value)
)
SELECT
    c.purchase_date,
    COALESCE(d.purchases, 0) AS purchases,
    COALESCE(d.purchase_amount, 0) AS purchase_amount
FROM calendar c
LEFT JOIN daily d USING (purchase_date);


-- Сводка для тепловой карты.

CREATE VIEW mart.purchase_monthly_activity AS
SELECT
    DATE_TRUNC('month', purchase_date)::date AS purchase_month,
    EXTRACT(YEAR FROM purchase_date)::integer AS purchase_year,
    (ARRAY[
        '01 Янв', '02 Фев', '03 Мар', '04 Апр',
        '05 Май', '06 Июн', '07 Июл', '08 Авг',
        '09 Сен', '10 Окт', '11 Ноя', '12 Дек'
    ])[EXTRACT(MONTH FROM purchase_date)::integer] AS month_label,
    COUNT(*) AS covered_days,
    SUM(purchases) AS purchases,
    SUM(purchase_amount) AS purchase_amount
FROM mart.purchase_daily_activity
GROUP BY
    DATE_TRUNC('month', purchase_date)::date,
    EXTRACT(YEAR FROM purchase_date)::integer,
    EXTRACT(MONTH FROM purchase_date)::integer;


-- Сводка для сравнения дней недели.
-- Год сохраняем для будущего фильтра.

CREATE VIEW mart.purchase_weekday_activity AS
SELECT
    EXTRACT(YEAR FROM purchase_date)::integer AS purchase_year,
    (ARRAY[
        '1 Пн', '2 Вт', '3 Ср', '4 Чт',
        '5 Пт', '6 Сб', '7 Вс'
    ])[EXTRACT(ISODOW FROM purchase_date)::integer] AS weekday_label,
    COUNT(*) AS covered_days,
    SUM(purchases) AS purchases,
    SUM(purchase_amount) AS purchase_amount
FROM mart.purchase_daily_activity
GROUP BY
    EXTRACT(YEAR FROM purchase_date)::integer,
    EXTRACT(ISODOW FROM purchase_date)::integer;


GRANT SELECT ON
    mart.purchase_daily_activity,
    mart.purchase_monthly_activity,
    mart.purchase_weekday_activity
TO superset_reader;


-- Проверка итогов: ожидаем 7 344 075 покупок
-- и сумму 15 084 012 109.31.

SELECT
    SUM(purchases) AS purchases,
    SUM(purchase_amount) AS purchase_amount
FROM mart.purchase_daily_activity;