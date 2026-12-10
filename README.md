# Olist retail analytics: source schema, ingestion, analytical models and API

[![CI](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/actions/workflows/ci.yml/badge.svg)](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/actions/workflows/ci.yml)
[![App tests](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/actions/workflows/app-tests.yml/badge.svg)](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/actions/workflows/app-tests.yml)

## Project

We model orders from Olist, a Brazilian online marketplace where independent sellers list products and customers buy them. This repository holds the normalized PostgreSQL source schema, a repeatable load of a documented 10,000-order subset, a dbt star schema built on top of it with tests, CI, analytical queries and a query-plan study, and a FastAPI service that answers two domain questions from the star schema. The questions are: where does sales revenue come from and how is it changing, and how much does shipping add to the price and how much of it crosses state lines.

## Data source and terms

- Dataset: Brazilian E-Commerce Public Dataset by Olist, published by Olist on Kaggle.
- URL: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
- Licence: CC BY-NC-SA 4.0. The data is used here for non-commercial educational work, with attribution to Olist. The full CSV files are not committed to this repository. A 300-order extract of them is committed under `data/fixture/` for CI, under the same licence and attribution.
- Version 2, downloaded on 2026-11-11.

We use five files from the download. Ingestion prints the SHA-256 of each file and warns if it differs from the value below.

| File | SHA-256 |
|---|---|
| olist_customers_dataset.csv | `983a422239e1712ded753b3bf9ecf47dc73f144d306029dcfa99e70a226883d2` |
| olist_sellers_dataset.csv | `1f643d2b950373b85735e7794b20986f528d7a000432e7c6f9bcbb44d0846a0e` |
| olist_products_dataset.csv | `3e6569628a17fbc75fd206ee357b59e20364b9afa90f5b6cd5b4d624c58aa9cc` |
| olist_orders_dataset.csv | `8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf` |
| olist_order_items_dataset.csv | `0bc4d068c4fe38cbb01bd90e8746e3c613fe7b4baef75fab7b0e329701c3e279` |

## Subset

Selection rule:

1. Sort `olist_orders_dataset.csv` by `order_id` ascending, as a plain string.
2. Keep the first 10,000 orders, every status included: `00010242fe8c5a6d1ba2dd792cb16214` to `19c37103c79e5f4a03f5fcc5b1fe97e7`.
3. Keep the customers those orders reference and all order items of those orders.
4. Keep the products and sellers those items reference.

`order_id` is a 32-character hex hash that is unrelated to the purchase date, so the sorted prefix behaves like a random sample and anyone can reproduce it without a seed. The subset covers purchases from October 2016 to October 2018 and takes between 9.3% and 11.9% of each month's orders from January 2017 to August 2018.

| Table | Rows in source file | Rows in subset |
|---|---:|---:|
| customers | 99,441 | 10,000 |
| sellers | 3,095 | 1,641 |
| products | 32,951 | 6,686 |
| orders | 99,441 | 10,000 |
| order_items | 112,650 | 11,310 |

We load only the columns that appear in `schema.sql`. The design note explains why the zip code prefixes and `shipping_limit_date` are left out. We also leave out `product_name_lenght`, `product_description_lenght` and `product_photos_qty` (spelled as in the source): they describe the listing page, and no planned question uses them.

## Requirements

The Phase 1 commands were tested with Python 3.14.3 and PostgreSQL 18.7. The Phase 2 and Phase 3 commands were tested with Python 3.13.18 and PostgreSQL 16.15, the versions CI also uses. The Python libraries are pinned in `requirements.txt`: pandas 3.1.1, SQLAlchemy 2.1.8, the psycopg 3.3.9 driver, dbt-core 1.12.7 with dbt-postgres 1.11.0, and SQLFluff 4.5.0, plus, through `app/requirements.txt`, FastAPI 0.165.1, uvicorn 0.55.0 and psycopg-pool 3.3.3, and for the tests pytest 9.2.0 and httpx2 2.17.1. The deployed service installs only `app/requirements.txt`. The commands below are for bash (macOS, Linux, WSL, or Git Bash) and need `psql`, `createdb` and `dropdb` on the PATH.

## Setup

Run everything from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

createdb olist_source

cp .env.example .env
mkdir -p data/raw
```

Then:

1. Edit `.env` and set `DATABASE_URL` in the form `postgresql://USER:PASSWORD@HOST:PORT/DBNAME`, in double quotes, for example `DATABASE_URL="postgresql://USER:PASSWORD@localhost:5432/olist_source"`. `DATA_DIR` can stay empty; it defaults to `data/raw`. Set `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD` and `PGDATABASE` to the same server, user, password and database. dbt reads these five, as do `psql` and `createdb`.
2. Copy the five CSV files listed above into `data/raw/`.
3. Export the variables into the current shell:

```bash
set -a; source .env; set +a
```

If your PostgreSQL superuser is `postgres` and not your own login, create the database with `createdb -U postgres olist_source`. A hosted PostgreSQL works the same way: create an empty database there and put its connection string in `DATABASE_URL`. `.env` and `data/raw/` are ignored by Git.

## Run

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f schema.sql

python src/ingest_data.py     | tee docs/evidence/run1_ingest.txt
python src/verify_ingestion.py | tee docs/evidence/run1_verify.txt

python src/ingest_data.py     | tee docs/evidence/run2_ingest.txt
python src/verify_ingestion.py | tee docs/evidence/run2_verify.txt

diff docs/evidence/run1_verify.txt docs/evidence/run2_verify.txt | tee docs/evidence/rerun_diff.txt
```

`schema.sql` creates the five tables in one transaction. `ingest_data.py` validates the subset and loads it in one transaction, parents before children; rows it rejects are written with a reason to `rejects/`, which Git ignores. `verify_ingestion.py` runs 58 labelled SQL checks and exits non-zero if any value differs from its expected value.

For a quick trial before the full load, `python src/ingest_data.py --limit 200` loads only the first 200 orders. The full load can follow on the same database; it then reports those rows as unchanged.

## Expected results

- First ingestion: 0 rows rejected, and rows inserted equal to the subset counts above.
- Second ingestion: 0 inserted, 0 updated, and every row unchanged, in all five tables.
- Both verification runs end with `58 checks, 0 failed`, and `rerun_diff.txt` is empty.

| Check | Expected |
|---|---:|
| SUM(price) | 1,363,974.94 |
| SUM(freight_value) | 227,417.02 |
| MIN(price), MAX(price) | 3.49, 6,735.00 |
| Distinct orders present in order_items | 9,924 |
| Orders with no items | 76 (55 unavailable, 21 canceled) |
| Highest order_item_id | 8 |
| Distinct customer_unique_id | 9,966 |
| Orders by status | delivered 9,714; shipped 98; canceled 71; unavailable 55; invoiced 31; processing 30; approved 1 |
| Rows corrected | 2 sellers (repeated spaces in the city), 2 products (zero weight stored as NULL) |
| Rows flagged and loaded unchanged | 9 sellers with an unusual city value |

Row counts alone would not show a changed value, so verification also prints an MD5 fingerprint of each table, computed over every column of every row in primary-key order. The fingerprints are identical in the two runs and match the values recorded in the script.

Output of our two runs on an empty database:

- [run1_ingest.txt](docs/evidence/run1_ingest.txt) and [run1_verify.txt](docs/evidence/run1_verify.txt)
- [run2_ingest.txt](docs/evidence/run2_ingest.txt) and [run2_verify.txt](docs/evidence/run2_verify.txt)
- [rerun_diff.txt](docs/evidence/rerun_diff.txt), which is empty

The commands in the Run section overwrite these files. On unchanged input, only the first line of each ingest file, the run time, should differ.

## Analytical model

dbt builds a star schema from the five source tables into the schema `analytics`: five staging views that standardize names and types, the fact table `fct_order_items`, and the dimensions `dim_customers`, `dim_products`, `dim_sellers` and `dim_date`. The fact grain is one row per order item; the measures are `price`, `freight_value` and their sum `item_total_value`. Every join goes from the fact to a dimension's primary key, so no join can multiply fact rows. [docs/star_schema.md](docs/star_schema.md) has the diagram, the join paths and how row counts reconcile with the source.

After the Run section, with the variables from `.env` exported:

```bash
dbt debug --project-dir dbt_project --profiles-dir dbt_project
dbt build --project-dir dbt_project --profiles-dir dbt_project --no-use-colors | tee docs/evidence/phase2/dbt_build.txt
dbt docs generate --project-dir dbt_project --profiles-dir dbt_project
```

`dbt build` creates the models and runs the tests in dependency order. Expected: `PASS=35` (10 models, 25 tests) and these row counts: `fct_order_items` 11,310, `dim_customers` 10,000, `dim_products` 6,686, `dim_sellers` 1,641, `dim_date` 1,096. `dbt docs serve --project-dir dbt_project --profiles-dir dbt_project` opens the generated documentation in a browser.

## Tests

`dbt build` runs 25 data tests. Each line counts once.

| What it protects | Tests |
|---|---|
| Key uniqueness and non-nullness | `unique` and `not_null` on `fct_order_items.order_item_key` and on the primary key of each of the four dimensions (10 tests) |
| Relationships | `relationships` from `fct_order_items` to `dim_customers`, `dim_products`, `dim_sellers` and `dim_date` (4 tests) |
| Required values | `not_null` on `fct_order_items.order_id`, `price`, `freight_value`, and on `dim_products.product_category_name` (4 tests) |
| Accepted values | order status in the eight known values; customer and seller state in the 27 Brazilian state codes, which the source schema checks only for format (3 tests) |
| Expected row count | `assert_fct_order_items_expected_row_count`: the fact table is not empty and has the number of items expected for the input, 11,310 by default; CI passes 331 for the fixture |
| No fanout | `assert_fct_order_items_reconciles_to_source`: same row count, total price and total freight as the source `order_items` table |
| Business rules | `assert_order_item_ids_are_sequential`: items of an order are numbered 1 to n, as the Olist data dictionary defines; `assert_item_amounts_are_valid`: price above 0, freight not negative, total equal to their sum |

Output of our run on the full subset: [dbt_build.txt](docs/evidence/phase2/dbt_build.txt).

### A test catching invalid data

This check uses a separate throwaway database and a copy of the fixture with one item renumbered: the only item of order `00010242fe8c5a6d1ba2dd792cb16214` gets `order_item_id` 2 instead of 1. The source schema accepts this row and the loader rejects nothing; the business-rule test catches it.

```bash
createdb olist_invalid
INVALID_URL="${DATABASE_URL%/*}/olist_invalid"
mkdir -p data/invalid && cp data/fixture/*.csv data/invalid/
python -c "import pandas as pd; p='data/invalid/olist_order_items_dataset.csv'; d=pd.read_csv(p, dtype=str, keep_default_na=False); one=d.groupby('order_id')['order_id'].transform('size').eq(1); i=d[one].index[0]; d.loc[i, 'order_item_id']='2'; d.to_csv(p, index=False); print('renumbered order', d.loc[i, 'order_id'])"
psql "$INVALID_URL" -v ON_ERROR_STOP=1 -f schema.sql
DATABASE_URL="$INVALID_URL" DATA_DIR=data/invalid python src/ingest_data.py --limit 300
PGDATABASE=olist_invalid dbt build --project-dir dbt_project --profiles-dir dbt_project --vars "{expected_fact_rows: 331}" --no-use-colors | tee docs/evidence/phase2/dbt_build_invalid_fixture.txt
psql "$INVALID_URL" -f dbt_project/target/compiled/olist_analytics/tests/assert_order_item_ids_are_sequential.sql | tee -a docs/evidence/phase2/dbt_build_invalid_fixture.txt
dropdb olist_invalid
rm -rf data/invalid
```

Expected: `FAIL 1 assert_order_item_ids_are_sequential` and `PASS=34 ERROR=1`, followed by the failing order with first and last item number 2. The last two commands remove the invalid database and data; `data/invalid/` is ignored by Git. Our output: [dbt_build_invalid_fixture.txt](docs/evidence/phase2/dbt_build_invalid_fixture.txt).

## Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every pull request to `main` and every push to `main`. It has two jobs:

- **Lint SQL in sql/**: SQLFluff, at the version pinned in `requirements.txt`, lints the plain SQL in `sql/` with the PostgreSQL dialect, configured in `.sqlfluff`.
- **Load fixture, dbt build, run SQL**: starts an empty PostgreSQL 16 service container that exists only for the job, creates the schema, loads the fixture with `src/ingest_data.py`, then runs `dbt debug`, `dbt build` with `expected_fact_rows` set to 331, `dbt docs generate`, and both SQL files.

The workflow uses no secrets and connects only to its own service container, so it can never reach a live database. The fixture in `data/fixture/` applies the subset's selection rule with a smaller limit: the first 300 orders by `order_id`, with their 331 items, 300 customers, 297 products and 215 sellers, copied line for line from the source files. It includes orders without items (3 unavailable, 1 canceled), 5 products without a category, items with zero freight, and orders with several items and several sellers. The loader warns that the fixture's checksums differ from the full files' recorded values; that is expected. Runs are listed on the [Actions page](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/actions/workflows/ci.yml).

To run the same lint locally: `sqlfluff lint sql/`.

A second workflow, [`.github/workflows/app-tests.yml`](.github/workflows/app-tests.yml), runs on the same triggers. In its own throwaway PostgreSQL it builds the models from the fixture, creates the read-only role with a one-time password, runs the API tests, and starts the service the way the host does (`--host 0.0.0.0 --port $PORT`) to call it with `curl`.

## Analytical queries

[sql/analytical_queries.sql](sql/analytical_queries.sql) holds three queries over the star schema. Run them after `dbt build`:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f sql/analytical_queries.sql | tee docs/evidence/phase2/analytical_queries_output.txt
```

In all three, sales means the item price of orders that were not canceled or unavailable; freight is reported separately. Measures are summed at the fact grain, and orders are counted with `COUNT(DISTINCT order_id)`, because an order with several items has several fact rows. Our output: [analytical_queries_output.txt](docs/evidence/phase2/analytical_queries_output.txt).

| Query | Question | Measures | What the subset shows |
|---|---|---|---|
| Q1 | Which product categories lead sales each month, and what share of the month does each of the top three take? | Sales per category and month; rank within the month (window `RANK`); share of the month's sales (window `SUM`) | Leadership rotates: 11 different categories lead at least one of the 21 months with sales, `beleza_saude` (health and beauty) most often, in 5 months. The leading category takes between 9.7% and 27.1% of a month's sales, so no single category dominates. |
| Q2 | How heavy is freight relative to price for each seller state, and how much of each state's volume ships to buyers in another state? | Sellers, items, sales, average freight per item, freight as a percentage of price, percentage of items shipped out of state; states with at least 30 items | Across the subset freight adds 16.7% to the item price and 64.0% of items ship out of state. São Paulo sellers carry most of the volume (7,968 items) and ship only 54.7% out of state, at a 16.9% freight share. Sellers in Maranhão and Espírito Santo pay the heaviest freight relative to price (34.5% and 27.9%), shipping almost everything out of state. |
| Q3 | How did monthly orders and sales change from one calendar month to the next? | Orders, items, sales, sales per order, change from the previous calendar month (window `LAG`), three-month moving average (window frame) | Orders grew from 92 in January 2017 to 742 in January 2018, with a peak in November 2017 (722 orders, +34.4% sales) and a drop in December (-22.7%). Through 2018 volume levels off at 610 to 742 orders a month. November and December 2016 have no sales in the subset and are shown as zero months. |

## Performance

[sql/performance_analysis.sql](sql/performance_analysis.sql) investigates one query, a seller's monthly sales, with `EXPLAIN (ANALYZE, BUFFERS)`, with and without an index on `fct_order_items(seller_id)`. It checks that both versions return the same rows, times five runs of each, and drops its index at the end. Run it after `dbt build`:

```bash
psql "$DATABASE_URL" -f sql/performance_analysis.sql 2>&1 | tee docs/evidence/phase2/performance_run.txt
```

[docs/performance_note.md](docs/performance_note.md) interprets the plans. Summary: without the index the query scans all 333 fact pages (343 buffer hits); with it, a bitmap scan touches 153 heap pages (165 buffer hits), and the median of five warm-cache runs falls from 1.221 ms to 0.355 ms. Our output: [performance_run.txt](docs/evidence/phase2/performance_run.txt).

## Schemas

The pipeline uses two schemas in one PostgreSQL database.

**Source schema** (`public`, created by `schema.sql`): five normalized tables in third normal form. `customers` (PK `customer_id`), `sellers` (PK `seller_id`) and `products` (PK `product_id`) are the parents; `orders` (PK `order_id`, FK `customer_id`, unique per order) and `order_items` (PK `order_id` + `order_item_id`, FKs to `orders`, `products` and `sellers`) are the children. `order_items` resolves the many-to-many relationships between orders, products and sellers. The [ERD](docs/erd.md) shows every column and constraint, and the [design note](docs/design_note.md) argues 3NF. ![Source schema ERD](docs/erd.png)

**Analytical schema** (`analytics`, built by dbt): the fact table `fct_order_items` (one row per order item; measures `price`, `freight_value`, `item_total_value`) and the dimensions `dim_customers`, `dim_products`, `dim_sellers` and `dim_date`, plus five staging views. The [star schema page](docs/star_schema.md) has the join paths and how the counts reconcile with the source. ![Star schema](docs/star_schema.png)

## Application

The application is a FastAPI service in `app/`. It has four analytical `GET` endpoints, which answer two domain questions with PostgreSQL queries over the star schema, and two service checks. It has no endpoint that writes, nothing is cached or hard-coded, and every request runs SQL, so changing a parameter changes the rows. Interactive documentation is served at `/docs` (Swagger UI) and `/redoc`, and the OpenAPI description at `/openapi.json`. The [architecture page](docs/architecture.md) has the diagram, the request flow and the credentials; ![Architecture diagram](docs/architecture.png)

| Endpoint | Parameters (validated) | Question it answers |
|---|---|---|
| `GET /sales/top-categories` | `month` (`YYYY-MM`, optional), `top_n` (1 to 10, default 3) | **1. Where does sales revenue come from?** Which categories lead each month, and what share of the month's sales do they take. Query Q1. |
| `GET /sales/monthly-trend` | `seller_state` (one of 27 state codes, optional), `from_month`, `to_month` | **1. How is it changing?** Orders, sales, change from the previous calendar month and a three-month moving average. Query Q3. |
| `GET /freight/by-seller-state` | `min_items` (1 to 10,000, default 30), `sort_by` (5 columns), `order` (`asc`, `desc`) | **2. How much does shipping add to the price?** Freight as a share of price and the share of items shipped to another state, by seller state. Query Q2. |
| `GET /sellers/{seller_id}/monthly-sales` | `seller_id` (32 hex characters), `from_month`, `to_month` | **2, one seller.** Monthly items, sales and freight: the query studied in the performance note. Unknown seller: 404. |
| `GET /health`, `GET /health/db` | none | Liveness without the database; a read from PostgreSQL as the API's role. |

Sales are the item price, in Brazilian reais, of orders that were not canceled or unavailable; freight is reported separately. Invalid parameters return `422`, an empty result returns `200` with an empty list and a note, an unknown seller `404`, a database outage `503` and a query that exceeds its time limit `504`. Every error body is short JSON with a code and a request id; exception text, SQL and stack traces stay in the server log.

## Run the API locally

After the Run and Analytical model sections, with the loading variables from `.env` exported, create the read-only role the API uses and give it a password. The password stays in the environment; it is never written to a file.

```bash
export READER_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/create_reader_role.sql
echo "$READER_PASSWORD"
```

Add the API's settings to `.env`, using the printed password, and export them. A local server without TLS needs `DB_SSLMODE=disable`; the default is `require`.

```bash
APP_DATABASE_URL="postgresql://analytics_reader:PASSWORD@localhost:5432/olist_source"
DB_SSLMODE=disable
```

```bash
set -a; source .env; set +a
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/docs>. On a host, the start command is `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, which binds to every network interface and the port the host assigns. `dbt build` replaces its tables and so removes their grants: after every `dbt build`, run `db/create_reader_role.sql` again.

| Setting | Default | Meaning |
|---|---|---|
| `APP_DATABASE_URL` | none, required | Connection string of the read-only role. The service refuses to start if it is missing or equal to `DATABASE_URL`. |
| `DB_SSLMODE` | `require` | libpq SSL mode: `disable`, `allow`, `prefer`, `require`, `verify-ca` or `verify-full`. |
| `STATEMENT_TIMEOUT_MS` | 5000 | Time limit of each query. |
| `DB_POOL_MIN`, `DB_POOL_MAX` | 1, 5 | Connection pool size. |
| `DB_POOL_TIMEOUT_S`, `DB_CONNECT_TIMEOUT_S` | 10, 10 | How long a request waits for a connection, and how long one connection attempt may take. |

## Test the API

```bash
REQUIRE_DB_TESTS=1 python -m pytest -q
```

This needs `DATABASE_URL` (the loading user, used only to compute expected values) and `APP_DATABASE_URL` (the API's role) in the environment, and a database where `dbt build` has run. Expected: `86 passed`, on the full subset and on the CI fixture. The tests cover:

- **Validation.** Twenty-two bad requests, including injection attempts, get `422` naming the parameter; nothing reaches the database.
- **Results.** The three parameterized endpoints return exactly what the saved queries Q1, Q2 and Q3 in `sql/analytical_queries.sql` return, and totals reconcile with the source tables in `public`.
- **Parameters change results.** `top_n`, `month`, `seller_state`, `min_items`, `sort_by`, `order` and the month window each change the rows as expected; empty results return `200` with a note, and an unknown seller `404`.
- **Role and binding.** `analytics_reader` is not a superuser, has `SELECT` and nothing else on the five tables, cannot read the source tables or the staging views, and cannot write even after turning read-only off for its session. A value that looks like SQL is treated as data. A long query is stopped by the time limit.
- **Errors and configuration.** Timeouts, outages and unexpected exceptions return generic JSON with no host, password or stack trace; missing or invalid settings stop the service at startup without repeating the value.

Output of our run on the full subset: [pytest_output.txt](docs/evidence/phase3/pytest_output.txt). TLS is checked outside CI, because the CI database has none: [tls_check.txt](docs/evidence/phase3/tls_check.txt) shows the API connecting with TLS, and refused when the server would only accept an unencrypted connection.

## Deployed service

Service URL: <https://eas-550-dmql-group-project.onrender.com> (interactive documentation at `/docs`).

The service runs on a Render Free web service and reads from a hosted PostgreSQL (Neon) as the read-only role. A free web service stops after 15 minutes without requests and takes about a minute to start again, so the first request after a pause is slow; `/health` answers without touching the database, and the database wakes on the next connection. Open `/health` and then `/health/db` to warm the service before using it. [docs/deployment.md](docs/deployment.md) has the steps to create the database and the service, the cold-start details, and the way to reproduce everything locally if the host is unavailable.

## API examples and screenshots

Replace the address to repeat them on the deployed service; the script sends the requests in [scripts/api_requests.txt](scripts/api_requests.txt):

```bash
BASE=https://eas-550-dmql-group-project.onrender.com
curl -s "$BASE/sales/top-categories?month=2017-11&top_n=3"
curl -s "$BASE/freight/by-seller-state?min_items=500&sort_by=pct_items_shipped_out_of_state"
curl -s "$BASE/sellers/6560211a19b47992c3666cc44a7e94c0/monthly-sales?from_month=2017-01&to_month=2017-06"
bash scripts/capture_api_examples.sh "$BASE"
```

- [api_examples.txt](docs/evidence/phase3/api_examples.txt): 16 requests and their responses from a local run on the full subset, including pairs that differ in one parameter, empty results and error cases.
- [openapi.json](docs/evidence/phase3/openapi.json): the OpenAPI description the documentation page is built from.
- Screenshots of the documentation page from a local run: ![Swagger UI overview](docs/screenshots/swagger_overview.png) ![A request executed in Swagger UI](docs/screenshots/swagger_try_it_out.png)
- [api_examples_deployed.txt](docs/evidence/phase3/api_examples_deployed.txt): the same requests against the deployed service.
- Screenshots of the deployed documentation page: ![Deployed documentation page](docs/screenshots/deployed_docs.png) ![A request executed on the deployed service](docs/screenshots/deployed_try_it_out.png)

## Findings

Both answers come from the API, on the 10,000-order subset (about a tenth of the orders, October 2016 to October 2018). They describe this sample; they do not show cause.

**1. Where does sales revenue come from, and how is it changing?** No category dominates, and the leader changes. In the 21 months with sales, 11 different categories lead a month; `beleza_saude` (health and beauty) leads most often, in 5 months, and the leader takes between 9.7% and 27.1% of a month's sales (`/sales/top-categories?top_n=1`). Orders grew from 92 in January 2017 to 722 in November 2017, when sales rose 34.4% on October, fell back 22.7% in December, and stayed between 610 and 742 orders a month from January to August 2018 (`/sales/monthly-trend`). Sellers in Rio de Janeiro followed the same seasonal rise at a much smaller scale: their sales grew 148.9% in November 2017 (`/sales/monthly-trend?seller_state=RJ`).

**2. How much does shipping add to the price, and how much of it crosses state lines?** Across the 11,242 counted items, freight adds 16.7% to the item price, and 64.0% of items are shipped to a buyer in another state. São Paulo sellers carry most of the volume (7,968 items), ship 54.7% of it out of state and add 16.9% freight. Among states with at least 30 items, Maranhão (34.5%) and Espírito Santo (27.9%) have the heaviest freight burden and ship almost everything out of state (95.6% and 100%), while Bahia has the lightest at 6.5% (`/freight/by-seller-state`). The out-of-state share alone does not explain the burden: Bahia ships 90.0% of its items out of state and still has the lowest freight share.

## Database roles and security

| Role | Rights | Used by |
|---|---|---|
| Loading user (the database owner) | Creates and changes the tables; runs ingestion, `dbt build` and `db/create_reader_role.sql` | Team members' machines only |
| `analytics_reader` | `SELECT` on `fct_order_items`, `dim_customers`, `dim_products`, `dim_sellers` and `dim_date`; no other privilege on any object | The API |

`analytics_reader` is created without superuser, create-database, create-role, replication or row-security-bypass rights. Server-side, its transactions are read-only by default, a statement is stopped after 5 seconds, an idle transaction after 10 seconds, and it may hold at most 10 connections. The source tables and the staging views are not readable by it. The application adds its own layers: a `READ ONLY` transaction and a statement timeout on every query, parameters sent separately from the SQL, a fixed table for the one sort column that cannot be a parameter, and a connection pool whose connections are tested before use.

Connection strings and passwords exist only in environment variables, never in the repository: `.env` is ignored by Git and `.env.example` has names only. The connection uses TLS by default (`sslmode=require`), and the host serves the API over HTTPS. The loading credential is never given to the service.

## Limitations

- **Data.** The API sees a sample of about 10% of the orders, from one marketplace and two years, with orders and items only: no payments, reviews or costs, so it says nothing about profit. Category names are in Portuguese as in the source. A state is the seller's or the buyer's registered state, so cross-state shipping is a proxy for distance.
- **Definitions.** Sales exclude canceled and unavailable orders. With `seller_state`, an order is counted if any of its items comes from a seller in that state, so orders with sellers in several states count in each.
- **Service.** There is no authentication, rate limiting or caching, and results are not paginated, which suits these small result sets and a demonstration, not production. Free tiers stop idle services and can restart them at any time, and a free database suspends when idle; the first request after a pause is slow.
- **Transport security.** `sslmode=require` encrypts the database connection but does not check the server's certificate, so it does not protect against a server that pretends to be the database. A stricter mode such as `verify-full` can be set through `DB_SSLMODE` when the host trusts the server's certificate authority; we did not test it.
- **Operations.** `dbt build` removes the read-only role's grants until `db/create_reader_role.sql` is run again. The hosted database holds a snapshot loaded by hand; nothing refreshes it.The hosted database uses about 46 MB, under the planned 300 MB.
- **Tests.** CI cannot test TLS, because its database has none; TLS is checked by hand against a local server.

## Design

- [Entity-relationship diagram](docs/erd.md) of the source schema, also exported as [erd.png](docs/erd.png)
- [Design note](docs/design_note.md): functional dependencies, the 3NF argument, decomposition decisions, and the constraints and exceptions. The same note as a PDF: [design_note.pdf](docs/design_note.pdf)
- [Star schema](docs/star_schema.md): grain, measures, join paths, and how the models reconcile with the source, also exported as [star_schema.png](docs/star_schema.png)
- [Performance note](docs/performance_note.md): the query-plan comparison
- [Architecture](docs/architecture.md): the diagram, request flow, credentials and roles, also exported as [architecture.png](docs/architecture.png)
- [Deployment](docs/deployment.md): creating the database and the service, cold starts, secrets and the local fallback
- [Contributions](docs/contributions.md): who built what, with the issues and reviews
- [AI usage](docs/AI_USAGE.md): which tools assisted which parts, and how the output was tested

## Reset

`schema.sql` has no DROP statements and ingestion never deletes rows. To start over, recreate the database, which also removes the dbt schema `analytics`, and repeat the Run section and the dbt commands:

```bash
dropdb olist_source
createdb olist_source
```

To remove the API's role as well, run `psql -d postgres -c "DROP ROLE analytics_reader"` after the database is dropped; roles belong to the server, not to one database. On a hosted service, delete and recreate the database from its console.
