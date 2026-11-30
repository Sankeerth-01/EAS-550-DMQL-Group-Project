-- Performance investigation: monthly sales of one seller, the query behind a
-- seller page in the planned application. We compare the plan without and with
-- a B-tree index on fct_order_items(seller_id), on the same data and server.
--
-- Run after dbt build on the full 10,000-order subset, outside a transaction
-- (VACUUM cannot run inside one):
--   psql "$DATABASE_URL" -f sql/performance_analysis.sql
-- The script creates its index and drops it again at the end, so it leaves the
-- database as it found it and can be rerun.
--
-- The seller below has the most items in the subset (222 of 11,310), so the
-- filter keeps about 2% of the fact rows.


-- 1. Fresh planner statistics after loading and building the models. VACUUM
-- also removes the empty pages that a bulk load can leave at the end of a
-- table, so the page counts below do not depend on whether autovacuum has
-- already run.
VACUUM (ANALYZE) analytics.fct_order_items;
VACUUM (ANALYZE) analytics.dim_date;
VACUUM (ANALYZE) analytics.dim_customers;
VACUUM (ANALYZE) analytics.dim_products;
VACUUM (ANALYZE) analytics.dim_sellers;


-- 2. Table sizes: pages, rows and bytes the scans have to cover.
SELECT
    c.relname AS table_name,
    c.relpages AS heap_pages,
    c.reltuples::bigint AS estimated_rows,
    PG_SIZE_PRETTY(PG_RELATION_SIZE(c.oid)) AS heap_size,
    PG_SIZE_PRETTY(PG_TOTAL_RELATION_SIZE(c.oid)) AS total_size_with_indexes
FROM pg_class AS c
INNER JOIN pg_namespace AS n
    ON c.relnamespace = n.oid
WHERE n.nspname = 'analytics' AND c.relkind = 'r'
ORDER BY c.relname;


-- 3. The investigated query, kept as a temporary view so that every run below
-- executes exactly the same SQL. PostgreSQL expands the view into the query,
-- so its plan is the plan of the query itself.
CREATE TEMPORARY VIEW seller_monthly_sales AS
SELECT
    d.month_start,
    COUNT(*) AS items,
    SUM(f.price) AS sales,
    SUM(f.freight_value) AS freight
FROM analytics.fct_order_items AS f
INNER JOIN analytics.dim_date AS d
    ON f.purchase_date_key = d.date_key
WHERE f.seller_id = '6560211a19b47992c3666cc44a7e94c0'
GROUP BY d.month_start
ORDER BY d.month_start;

CREATE TEMPORARY TABLE perf_timings (
    plan_version text,
    run_number integer,
    execution_ms numeric
);


-- Times the query: one untimed warm-up run, then five timed runs. Execution
-- Time is read from EXPLAIN ANALYZE, so planning and transfer to the client
-- are excluded.
CREATE FUNCTION pg_temp.record_timings(p_version text) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE
    timed_sql constant text := 'EXPLAIN (ANALYZE, FORMAT JSON) '
        || 'SELECT month_start, items, sales, freight FROM seller_monthly_sales';
    plan json;
BEGIN
    EXECUTE timed_sql INTO plan;
    FOR run IN 1..5 LOOP
        EXECUTE timed_sql INTO plan;
        INSERT INTO perf_timings
        VALUES (p_version, run, (plan -> 0 ->> 'Execution Time')::numeric);
    END LOOP;
END
$$;


-- 4. Baseline: no index on seller_id.
DROP INDEX IF EXISTS analytics.ix_fct_order_items_seller_id;

CREATE TEMPORARY TABLE baseline_result AS
SELECT
    month_start,
    items,
    sales,
    freight
FROM seller_monthly_sales;

SELECT pg_temp.record_timings('1 baseline, no index');

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    month_start,
    items,
    sales,
    freight
FROM seller_monthly_sales;


-- 5. Change: a B-tree index on the filter column, then fresh statistics.
CREATE INDEX ix_fct_order_items_seller_id
ON analytics.fct_order_items (seller_id);

ANALYZE analytics.fct_order_items;

SELECT PG_SIZE_PRETTY(PG_RELATION_SIZE('analytics.ix_fct_order_items_seller_id')) AS index_size;

SELECT pg_temp.record_timings('2 with index on seller_id');

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    month_start,
    items,
    sales,
    freight
FROM seller_monthly_sales;


-- For contrast, the same query for a seller with 5 items, a typical seller in
-- this subset (the median seller has 2). With the index in place, compare the
-- access path the planner picks for a far more selective filter.
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    d.month_start,
    COUNT(*) AS items,
    SUM(f.price) AS sales,
    SUM(f.freight_value) AS freight
FROM analytics.fct_order_items AS f
INNER JOIN analytics.dim_date AS d
    ON f.purchase_date_key = d.date_key
WHERE f.seller_id = '0176f73cc1195f367f7b32db1e5b3aa8'
GROUP BY d.month_start
ORDER BY d.month_start;


-- 6. Same results with and without the index: both differences must be empty.
WITH only_in_baseline AS (
    SELECT
        month_start,
        items,
        sales,
        freight
    FROM baseline_result
    EXCEPT
    SELECT
        month_start,
        items,
        sales,
        freight
    FROM seller_monthly_sales
),

only_with_index AS (
    SELECT
        month_start,
        items,
        sales,
        freight
    FROM seller_monthly_sales
    EXCEPT
    SELECT
        month_start,
        items,
        sales,
        freight
    FROM baseline_result
)

SELECT
    (SELECT COUNT(*) FROM only_in_baseline) AS rows_only_in_baseline,
    (SELECT COUNT(*) FROM only_with_index) AS rows_only_with_index,
    (SELECT COUNT(*) FROM baseline_result) AS result_rows;


-- 7. Execution times per version.
SELECT
    plan_version,
    run_number,
    execution_ms
FROM perf_timings
ORDER BY plan_version, run_number;

SELECT
    plan_version,
    COUNT(*) AS runs,
    MIN(execution_ms) AS min_ms,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY execution_ms) AS median_ms,
    MAX(execution_ms) AS max_ms
FROM perf_timings
GROUP BY plan_version
ORDER BY plan_version;


-- 8. Leave the database as it was.
DROP INDEX analytics.ix_fct_order_items_seller_id;
