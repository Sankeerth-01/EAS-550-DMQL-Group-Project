# Project work and AI usage

We chose the dataset, designed the five-table database, set the cleaning rules, and tested the Phase 1 workflow on our own machine. Claude produced the first drafts of the files for both phases, helped with debugging and review, and ran the Phase 2 checks. We used ChatGPT to edit the wording of this summary.

## Prompt summaries

1. Phase 1: our written specification of the five tables, their columns, types and constraints, the 10,000-order selection rule, the cleaning and reject rules, the verification checks and the expected figures, with a request to produce the schema, the ingestion and verification scripts, the ERD, the design note and the README to it.
2. Phase 2: the Phase 2 instructions and rubric, with a request to build the dbt models, tests, CI workflow, three analytical queries and the performance investigation on top of our Phase 1 repository.
3. Both phases: requests for setup help on Windows, step-by-step instructions for uploading each member's part through branches and pull requests, and reviews of the pushed repository against the rubric.

## Phase 1 — Database design and ingestion

We limited the project to 10,000 orders and decided how to select them. For each of the five tables, we chose the columns, data types, and constraints. We also decided which records to clean or reject and wrote down the row counts and sums we expected before loading the data.

We tested the project on Windows with Python 3.14.3 and PostgreSQL 18.7. On our first run, an accented character in a seller’s city name came out wrong when we saved the ingestion report. After the report output was changed to UTF-8, we started again with an empty database.

We ran `schema.sql`, loaded the orders with `src/ingest_data.py`, and checked the results with `src/verify_ingestion.py`. Then we ran ingestion a second time to see whether loading the same orders twice would change the database. The second run inserted and updated zero rows across all five tables. All 58 checks passed both times, and the two verification reports matched exactly. We saved them in `docs/evidence/`.

During review, we found that the finished README was in `docs/evidence/` by mistake. We moved it to the repository root and updated it with the software versions we used. A teammate reviewed each pull request before it was merged into `main`.

## Phase 2 — SQL analysis and testing

The dbt project in `dbt_project/` builds five staging views, the `fct_order_items` fact table, and four dimensions. It includes 25 tests. The three analytical queries are in `sql/analytical_queries.sql`, and the performance checks are in `sql/performance_analysis.sql`.

Testing turned up two issues:

- **Monthly sales comparison.** The first version of Q3 compared January 2017 with October 2016 because October was the last month with sales. The revised query includes months with zero sales, so January is compared with December.
- **Fact-table size.** One database reported 333 pages and another reported 384. A bulk load can leave empty pages at the end of a table, so the performance script now runs `VACUUM (ANALYZE)` before measuring.

The Phase 2 checks ran with PostgreSQL 16.15 and Python 3.13.18. All 35 steps in `dbt build` passed on the 10,000-order dataset. The checks also covered SQLFluff, the three queries, the performance script, and the CI workflow. The CI commands ran against a separate database loaded with the 300-order fixture. The deliberate-failure test used its own database, which was dropped afterward.

The results are in `docs/evidence/phase2/`. Our submission links to the passing CI run for the submitted commit.
