-- Analytical queries over the star schema built by dbt (schema analytics).
-- Run after dbt build:  psql "$DATABASE_URL" -f sql/analytical_queries.sql
--
-- Sales measure used throughout: item price of orders that were not canceled
-- or unavailable. Freight is reported separately. Every measure is summed at
-- the fact grain (one row per order item); orders are counted with DISTINCT
-- so an order with several items is counted once.


-- Q1. Which product categories lead sales each month, and what share of the
-- month's sales does each of the top three take?
WITH category_month AS (
    SELECT
        d.month_start,
        p.product_category_name,
        SUM(f.price) AS sales
    FROM analytics.fct_order_items AS f
    INNER JOIN analytics.dim_products AS p
        ON f.product_id = p.product_id
    INNER JOIN analytics.dim_date AS d
        ON f.purchase_date_key = d.date_key
    WHERE f.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY d.month_start, p.product_category_name
),

ranked AS (
    SELECT
        month_start,
        product_category_name,
        sales,
        RANK() OVER (PARTITION BY month_start ORDER BY sales DESC) AS sales_rank,
        SUM(sales) OVER (PARTITION BY month_start) AS month_sales
    FROM category_month
)

SELECT
    month_start,
    sales_rank,
    product_category_name,
    sales,
    ROUND(100 * sales / month_sales, 1) AS pct_of_month_sales
FROM ranked
WHERE sales_rank <= 3
ORDER BY month_start, sales_rank, product_category_name;


-- Q2. How heavy is freight relative to price for each seller state, and how
-- much of each state's volume ships to buyers in another state?
SELECT
    s.seller_state,
    COUNT(DISTINCT f.seller_id) AS sellers,
    COUNT(*) AS items,
    SUM(f.price) AS sales,
    ROUND(AVG(f.freight_value), 2) AS avg_freight_per_item,
    ROUND(100 * SUM(f.freight_value) / SUM(f.price), 1) AS freight_pct_of_price,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE c.customer_state <> s.seller_state) / COUNT(*), 1
    ) AS pct_items_shipped_out_of_state
FROM analytics.fct_order_items AS f
INNER JOIN analytics.dim_sellers AS s
    ON f.seller_id = s.seller_id
INNER JOIN analytics.dim_customers AS c
    ON f.customer_id = c.customer_id
WHERE f.order_status NOT IN ('canceled', 'unavailable')
GROUP BY s.seller_state
HAVING COUNT(*) >= 30
ORDER BY freight_pct_of_price DESC, s.seller_state ASC;


-- Q3. How did monthly orders and sales change from one calendar month to the
-- next? Months without sales are kept as zero, so each comparison is with the
-- calendar month before it, not with the last month that had sales.
WITH monthly AS (
    SELECT
        d.month_start,
        COUNT(DISTINCT f.order_id) AS orders,
        COUNT(*) AS items,
        SUM(f.price) AS sales
    FROM analytics.fct_order_items AS f
    INNER JOIN analytics.dim_date AS d
        ON f.purchase_date_key = d.date_key
    WHERE f.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY d.month_start
),

calendar_months AS (
    SELECT DISTINCT d.month_start
    FROM analytics.dim_date AS d
    WHERE
        d.month_start BETWEEN (SELECT MIN(m.month_start) FROM monthly AS m)
        AND (SELECT MAX(m.month_start) FROM monthly AS m)
),

filled AS (
    SELECT
        cm.month_start,
        COALESCE(m.orders, 0) AS orders,
        COALESCE(m.items, 0) AS items,
        COALESCE(m.sales, 0) AS sales
    FROM calendar_months AS cm
    LEFT JOIN monthly AS m
        ON cm.month_start = m.month_start
)

SELECT
    month_start,
    orders,
    items,
    sales,
    ROUND(sales / NULLIF(orders, 0), 2) AS avg_sales_per_order,
    ROUND(
        100 * (sales - LAG(sales) OVER by_month) / NULLIF(LAG(sales) OVER by_month, 0), 1
    ) AS pct_change_vs_previous_month,
    ROUND(
        AVG(sales) OVER (by_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2
    ) AS sales_3_month_moving_avg
FROM filled
WINDOW by_month AS (ORDER BY month_start)
ORDER BY month_start;
