"""The analytical SQL behind each endpoint.

Every query reads only the star schema built by dbt (schema analytics) and takes
its values through named parameters (%(name)s), which psycopg sends to the server
separately from the SQL text. The sort column of the freight query is the one
thing that cannot be a parameter; it is chosen from a fixed table below, keyed by
a validated enumeration, and never built from request text.

Business definition shared by all queries: sales are the item price of orders
that were not canceled or unavailable; freight is reported separately. Measures
are summed at the fact grain (one row per order item), and orders are counted
with COUNT(DISTINCT order_id), because an order with several items has several
fact rows. Q1 to Q3 in sql/analytical_queries.sql are the unparameterized
versions of the first three queries.
"""

# Question 1a. Which product categories lead sales, and what share of the month's
# sales does each take? (Q1, with a month filter and a variable top N.)
TOP_CATEGORIES = """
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
    WHERE
        f.order_status NOT IN ('canceled', 'unavailable')
        AND (%(month_start)s::date IS NULL OR d.month_start = %(month_start)s::date)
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
    TO_CHAR(month_start, 'YYYY-MM') AS month,
    sales_rank,
    COALESCE(product_category_name, 'uncategorized') AS product_category,
    sales::float8 AS sales,
    ROUND(100 * sales / month_sales, 1)::float8 AS pct_of_month_sales
FROM ranked
WHERE sales_rank <= %(top_n)s
ORDER BY month_start, sales_rank, product_category_name
"""

# Question 1b. How did monthly orders and sales change from one calendar month to
# the next? (Q3, with an optional seller-state filter and an output window.)
# The series is built over all calendar months between the first and last month
# with sales, and the window functions run before the output months are cut, so
# the first month shown still compares with the month before it.
MONTHLY_TREND = """
WITH monthly AS (
    SELECT
        d.month_start,
        COUNT(DISTINCT f.order_id) AS orders,
        COUNT(*) AS items,
        SUM(f.price) AS sales
    FROM analytics.fct_order_items AS f
    INNER JOIN analytics.dim_date AS d
        ON f.purchase_date_key = d.date_key
    INNER JOIN analytics.dim_sellers AS s
        ON f.seller_id = s.seller_id
    WHERE
        f.order_status NOT IN ('canceled', 'unavailable')
        AND (%(seller_state)s::text IS NULL OR s.seller_state = %(seller_state)s::text)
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
),

series AS (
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
)

SELECT
    TO_CHAR(month_start, 'YYYY-MM') AS month,
    orders,
    items,
    sales::float8 AS sales,
    avg_sales_per_order::float8 AS avg_sales_per_order,
    pct_change_vs_previous_month::float8 AS pct_change_vs_previous_month,
    sales_3_month_moving_avg::float8 AS sales_3_month_moving_avg
FROM series
WHERE
    (%(from_month)s::date IS NULL OR month_start >= %(from_month)s::date)
    AND (%(to_month)s::date IS NULL OR month_start <= %(to_month)s::date)
ORDER BY month_start
"""

# Question 2. How heavy is freight relative to price for each seller state, and how
# much of each state's volume ships to buyers in another state? (Q2, with a
# variable volume threshold and a variable sort.)
_FREIGHT_BY_STATE = """
SELECT
    s.seller_state,
    COUNT(DISTINCT f.seller_id) AS sellers,
    COUNT(*) AS items,
    SUM(f.price)::float8 AS sales,
    ROUND(AVG(f.freight_value), 2)::float8 AS avg_freight_per_item,
    ROUND(100 * SUM(f.freight_value) / SUM(f.price), 1)::float8 AS freight_pct_of_price,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE c.customer_state <> s.seller_state) / COUNT(*), 1
    )::float8 AS pct_items_shipped_out_of_state
FROM analytics.fct_order_items AS f
INNER JOIN analytics.dim_sellers AS s
    ON f.seller_id = s.seller_id
INNER JOIN analytics.dim_customers AS c
    ON f.customer_id = c.customer_id
WHERE f.order_status NOT IN ('canceled', 'unavailable')
GROUP BY s.seller_state
HAVING COUNT(*) >= %(min_items)s
"""

# Sort columns and directions are fixed text chosen from validated enumerations.
SORT_COLUMNS = {
    "freight_pct_of_price": "freight_pct_of_price",
    "avg_freight_per_item": "avg_freight_per_item",
    "pct_items_shipped_out_of_state": "pct_items_shipped_out_of_state",
    "items": "items",
    "sales": "sales",
}
SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

FREIGHT_BY_STATE = {
    (column, direction): (
        f"{_FREIGHT_BY_STATE}ORDER BY {SORT_COLUMNS[column]} {SORT_DIRECTIONS[direction]}, "
        "s.seller_state ASC"
    )
    for column in SORT_COLUMNS
    for direction in SORT_DIRECTIONS
}

# Question 2 follow-up. One seller's monthly sales: the query studied in
# sql/performance_analysis.sql, with the shared sales definition added.
SELLER_BY_ID = """
SELECT
    seller_id,
    seller_city,
    seller_state
FROM analytics.dim_sellers
WHERE seller_id = %(seller_id)s
"""

SELLER_MONTHLY_SALES = """
SELECT
    TO_CHAR(d.month_start, 'YYYY-MM') AS month,
    COUNT(*) AS items,
    SUM(f.price)::float8 AS sales,
    SUM(f.freight_value)::float8 AS freight
FROM analytics.fct_order_items AS f
INNER JOIN analytics.dim_date AS d
    ON f.purchase_date_key = d.date_key
WHERE
    f.seller_id = %(seller_id)s
    AND f.order_status NOT IN ('canceled', 'unavailable')
    AND (%(from_month)s::date IS NULL OR d.month_start >= %(from_month)s::date)
    AND (%(to_month)s::date IS NULL OR d.month_start <= %(to_month)s::date)
GROUP BY d.month_start
ORDER BY d.month_start
"""

# Used by /health/db: proves the connection works and shows what the role may do.
DATABASE_STATUS = """
SELECT
    (SELECT COUNT(*) FROM analytics.fct_order_items) AS fact_rows,
    CURRENT_USER AS connected_as,
    HAS_TABLE_PRIVILEGE(
        CURRENT_USER, 'analytics.fct_order_items', 'INSERT, UPDATE, DELETE, TRUNCATE'
    ) AS can_modify_data
"""
