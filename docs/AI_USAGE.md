# Project work and AI usage

We chose the dataset, designed the five-table database, set the cleaning rules, and tested the Phase 1 workflow on our own machine. Claude helped with debugging and review, and ran the Phase 2 and Phase 3 checks.

## Prompt summaries

1. Phase 1: our written specification of the five tables, their columns, types and constraints, the 10,000-order selection rule, the cleaning and reject rules, the verification checks and the expected figures, with a request to produce the schema, the ingestion and verification scripts, the ERD, the design note and the README to it.
2. Phase 2: a request to verify and debug the dbt models, tests, CI workflow, three analytical queries and the performance investigation on top of our Phase 1 repository.
3. Phase 3: with a request to test and debug the application based op of our Phase 2 , and to find out the efficiency of the repository structure we created..

## Phase 1 — Database design and ingestion

We limited the project to 10,000 orders and decided how to select them. For each of the five tables, we chose the columns, data types, and constraints. We also decided which records to clean or reject and wrote down the row counts and sums we expected before loading the data.

We tested the project on Windows with Python 3.14.3 and PostgreSQL 18.7. On our first run, an accented character in a seller’s city name came out wrong when we saved the ingestion report. After the report output was changed to UTF-8, we started again with an empty database.

We ran `schema.sql`, loaded the orders with `src/ingest_data.py`, and checked the results with `src/verify_ingestion.py`. Then we ran ingestion a second time to see whether loading the same orders twice would change the database. The second run inserted and updated zero rows across all five tables. All 58 checks passed both times, and the two verification reports matched exactly. We saved them in `docs/evidence/`.

During review, we found that the finished README was in `docs/evidence/` by mistake. We moved it to the repository root and updated it with the software versions we used. A teammate reviews each pull request before it is merged into `main`.

## Phase 2 — SQL analysis and testing

The dbt project in `dbt_project/` builds five staging views, the `fct_order_items` fact table, and four dimensions. It includes 25 tests. The three analytical queries are in `sql/analytical_queries.sql`, and the performance checks are in `sql/performance_analysis.sql`.

Testing turned up two issues:

- **Monthly sales comparison.** The first version of Q3 compared January 2017 with October 2016 because October was the last month with sales. The revised query includes months with zero sales, so January is compared with December.
- **Fact-table size.** One database reported 333 pages and another reported 384. A bulk load can leave empty pages at the end of a table, so the performance script now runs `VACUUM (ANALYZE)` before measuring.

The Phase 2 checks ran with PostgreSQL 16.15 and Python 3.13.18. All 35 steps in `dbt build` passed on the 10,000-order dataset. The checks also covered SQLFluff, the three queries, the performance script, and the CI workflow. The CI commands ran against a separate database loaded with the 300-order fixture. The deliberate-failure test used its own database, which was dropped afterward.

The results are in `docs/evidence/phase2/`. Our submission links to the passing CI run for the submitted commit.

## Phase 3 — Application and delivery

We took the FastAPI path. The service in `app/` has four analytical endpoints that answer two questions about the data: where sales revenue comes from and how it changes, and how much freight adds to the price and how much of it crosses state lines. 

- **Empty results.** The first limit for `min_items` was 1,000, but São Paulo alone has 7,968 items, so no value in range could return an empty result on the full data. The limit is now 10,000.
- **Test client.** The test client printed a deprecation warning with `httpx`, so the tests use `httpx2`.
- **A claim in the findings.** A first draft said freight is heavier where a state ships nearly everything out of state. Bahia ships 90.0% out of state and has the lowest freight share, so the sentence was replaced with that observation.

We created the Neon database and the Render service ourselves, following `docs/deployment.md`, loaded the data with the Phase 1 and Phase 2 commands, and checked the deployed service by hand, including changing a parameter in `/docs`. A teammate reviews each pull request before it is merged into `main`.

The results are in `docs/evidence/phase3/`. Our submission links to the final tag and the deployed service.
