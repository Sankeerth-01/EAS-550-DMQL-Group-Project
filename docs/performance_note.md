# Performance note: one seller's monthly sales

## Query and setup

The planned application will show a page per seller with that seller's sales by month. We investigated that query on the star schema:

```sql
SELECT d.month_start, COUNT(*) AS items, SUM(f.price) AS sales, SUM(f.freight_value) AS freight
FROM analytics.fct_order_items AS f
INNER JOIN analytics.dim_date AS d ON f.purchase_date_key = d.date_key
WHERE f.seller_id = '6560211a19b47992c3666cc44a7e94c0'
GROUP BY d.month_start
ORDER BY d.month_start;
```

This seller has the most items in the subset: 222 of 11,310 fact rows, about 2%, sold in 18 different months. [`sql/performance_analysis.sql`](../sql/performance_analysis.sql) runs the whole experiment, and its complete output, including both plans, is in [`docs/evidence/phase2/performance_run.txt`](evidence/phase2/performance_run.txt). The script runs `VACUUM (ANALYZE)` on the five mart tables before measuring, so the statistics are fresh and empty trailing pages left by the bulk load are removed. It then measures the query without an index and with a B-tree index on `fct_order_items(seller_id)`, on the same data and server, and drops the index at the end. Measured on PostgreSQL 16.15 on Linux with the default 128 MB `shared_buffers`.

| Table | Heap pages | Rows | Heap size |
|---|---:|---:|---:|
| fct_order_items | 333 | 11,310 | 2,664 kB |
| dim_customers | 138 | 10,000 | 1,104 kB |
| dim_products | 84 | 6,686 | 672 kB |
| dim_sellers | 16 | 1,641 | 128 kB |
| dim_date | 10 | 1,096 | 80 kB |

## Baseline plan: no index on seller_id

- **Scan.** A sequential scan of `fct_order_items` reads all 333 pages, keeps the 222 matching rows and removes 11,088. The scan's work is the same however few rows match, because without an index it has no other way to find them.
- **Join.** A hash join. The planner builds the hash table on `dim_date` (1,096 rows, 10 pages) and probes it with the 222 fact rows. Each fact row finds exactly one date, so the join returns 222 rows, the same as its input.
- **Aggregate and sort.** A HashAggregate groups by month and a quicksort orders the 18 groups.
- **Estimated against actual rows.** The scan estimate is exact (222 against 222). This seller is among the most common values that `ANALYZE` recorded for `seller_id`, so the planner knows its frequency. The group estimate is 36 against 18 actual. The planner cannot know that this seller's 222 sales fall in only 18 months, and the error is harmless here, because both numbers are far too small to change the aggregation method.
- **Buffers.** 343 shared buffer hits: 333 for the fact table and 10 for `dim_date`. There were no reads; every page was already in PostgreSQL's buffer cache.

## Change: B-tree index on seller_id

The filter is an equality on `seller_id`, and a seller page always filters on it, so an index on that column is the natural candidate. The index takes 184 kB.

- **Scan.** A Bitmap Index Scan finds the 222 row locations in 2 index pages. A Bitmap Heap Scan then visits the heap pages that hold those rows. Those are 153 of the 333 pages: the table is stored in load order, not by seller, so this unclustered index points to rows scattered over almost half the table. The bitmap sorts the locations so that each of those pages is read once.
- **Join, aggregate and sort.** Unchanged: the same hash join on `dim_date`, the same HashAggregate and sort.
- **Estimated against actual rows.** The same as before, 222 against 222 at the scan and 36 against 18 groups.
- **Buffers.** 165 hits instead of 343: 2 index pages, 153 heap pages and 10 `dim_date` pages. The planner's total cost estimate fell from 515.87 to 363.48; these are planner units, not milliseconds.

**Same results.** The script saves the baseline result before creating the index and compares it with the indexed result in both directions with `EXCEPT`. Both differences are empty, and both versions return the same 18 rows.

## Execution times

Each version ran once untimed to warm the cache, then five times. The times are the Execution Time reported by `EXPLAIN ANALYZE`, so planning time and transfer to the client are excluded.

| Version | Run 1 | Run 2 | Run 3 | Run 4 | Run 5 | Median | Range |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline, no index | 1.206 | 1.412 | 1.280 | 1.155 | 1.221 | 1.221 ms | 1.155 to 1.412 ms |
| With index on seller_id | 0.356 | 0.393 | 0.355 | 0.353 | 0.355 | 0.355 ms | 0.353 to 0.393 ms |

With the index, the median time is about 0.9 ms lower and the buffer work is about half, consistent with visiting 155 fact-table pages instead of 333.

**Selectivity matters.** The script also plans the same query for a seller with 5 items (the median seller has 2). There, the index finds the rows in 4 heap pages, and the planner reverses the join: it builds the hash table on the 5 fact rows, probes it with `dim_date`, and groups with a sort-based GroupAggregate. The busiest seller is therefore the least favourable case for this index: the baseline reads 343 buffers for every seller, while the indexed plan's work shrinks with the seller's item count, to 16 buffers for this one.

## Caching and small-data limitations

- **Everything is cached.** The five mart tables total 4.8 MB and fit easily in the 128 MB buffer cache, so after the warm-up run both versions find every page in memory. A "hit" means the page was in PostgreSQL's shared buffers. A "read" (one appears in the selective-seller plan, for an index page) means it was not, but the operating system may still have served it from its own cache. We did not clear the operating system cache, so these timings are warm-cache timings and show nothing about disk access.
- **Sub-millisecond times are noisy.** Each difference is about a millisecond or less, and `EXPLAIN ANALYZE` adds its own timing overhead. The plan the script prints for the indexed version reported 2.649 ms, slower than any of the five timed runs of either version. We therefore report buffer counts and plans alongside the times, and use the median of five runs rather than any single run.
- **Scale.** With 333 pages a sequential scan is cheap, so the absolute saving is small. The fact table grows linearly with orders, and so does the sequential scan's work, while the indexed plan's work grows only with the chosen seller's own items. We did not measure a larger dataset, so we do not claim a figure for one.
- **Cost of the index.** The index takes 184 kB, must be maintained on every insert, and is lost whenever dbt rebuilds the fact table. If we adopt it for the application, we will declare it in the model's configuration, so that each build recreates it.

## Reproduce

After the Phase 1 load and `dbt build` on the full subset, run `psql "$DATABASE_URL" -f sql/performance_analysis.sql`. The plans, buffer counts and row counts should match the saved output. The execution times will differ from machine to machine.
