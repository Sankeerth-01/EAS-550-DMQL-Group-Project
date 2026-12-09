# Architecture

The pipeline is: Olist CSV files, Python ingestion, normalized PostgreSQL tables, dbt analytical models, and one FastAPI service that answers two domain questions from those models. An exported image of the diagram is in [architecture.png](architecture.png).

```mermaid
flowchart LR
    csv["Olist CSV files<br/>5 files, on a team machine"]
    ingest["src/ingest_data.py<br/>Pandas + SQLAlchemy"]
    dbt["dbt_project/<br/>dbt build + 25 tests"]

    subgraph pg["PostgreSQL, TLS required"]
        pub[("schema public<br/>5 source tables")]
        ana[("schema analytics<br/>fct_order_items<br/>+ 4 dimensions")]
        pub --> ana
    end

    api["FastAPI service, app/<br/>host: Render Free web service<br/>uvicorn 0.0.0.0:PORT"]
    user["Evaluator, browser, curl"]
    ci["GitHub Actions<br/>throwaway PostgreSQL<br/>+ 300-order fixture"]

    csv --> ingest
    ingest -- "loader credential<br/>DATABASE_URL" --> pub
    dbt -- "loader credential" --> ana
    ana -- "SELECT only, role analytics_reader<br/>APP_DATABASE_URL, TLS" --> api
    user -- "HTTPS GET" --> api
    ci -. "same chain, then API tests" .-> pg
```

## Components

| Component | Location | What it does |
|---|---|---|
| Source schema | `schema.sql`, [erd.md](erd.md) | Five normalized tables in schema `public`, with keys and constraints. |
| Ingestion | `src/ingest_data.py`, `src/verify_ingestion.py` | Validates and loads the 10,000-order subset in one transaction; the second run changes nothing. |
| Analytical model | `dbt_project/`, [star_schema.md](star_schema.md) | Staging views and a star schema in schema `analytics`, with 25 tests. |
| Read-only role | `db/create_reader_role.sql` | Creates `analytics_reader`, which may only `SELECT` the five analytical tables. |
| API | `app/` | FastAPI service: validates parameters, runs bound SQL as `analytics_reader`, returns JSON. |
| API tests | `tests/`, `.github/workflows/app-tests.yml` | Check the answers against the saved queries and the source tables, and check what the role may do. |
| Hosting | `render.yaml`, [deployment.md](deployment.md) | Render Free web service in front of a hosted PostgreSQL. |

## Credentials and roles

Loading and model building use one credential; the API uses another that can only read. They are never in the same place.

| Credential | Held by | Used for | Rights |
|---|---|---|---|
| `DATABASE_URL`, `PG*` (loading user) | Team members' machines, in `.env` (ignored by Git) | `schema.sql`, ingestion, `dbt build`, `db/create_reader_role.sql` | Owns the tables; can create and change them |
| `APP_DATABASE_URL` (`analytics_reader`) | The hosting service's environment settings | The API's queries | `SELECT` on `fct_order_items`, `dim_customers`, `dim_products`, `dim_sellers`, `dim_date`; nothing else |
| CI database | A container that exists for one job | CI only | Throwaway; CI has no secrets and cannot reach any other database |

The role also has server-side limits that apply even if the application were bypassed: read-only transactions by default, a 5 second statement timeout, a 10 second idle-in-transaction timeout and at most 10 connections. The source tables in `public` and the staging views are not readable by it.

## A request, step by step

1. The client sends `GET` over HTTPS to the hosting service, which ends TLS and forwards the request to the process listening on `0.0.0.0:$PORT`.
2. FastAPI validates every parameter against its declared type, range, pattern or enumeration. An invalid request gets a `422` and never reaches the database.
3. The handler takes a connection from a small pool. The pool tests it first and replaces it if the host closed it while idle.
4. The query runs in a `READ ONLY` transaction with a transaction-local statement timeout. Values travel as bound parameters, separate from the SQL text; the one thing a parameter cannot express, the sort column, is picked from a fixed table keyed by a validated enumeration.
5. PostgreSQL returns the rows; the API wraps them with the question, the parameters it ran with, the row count and a note when the result is empty.
6. A failure becomes a short JSON error with a code and a request id (`503` database unavailable, `504` query timeout, `500` anything else). The details go to the server log, never to the client.

## Connections and TLS

- The API connects with `sslmode=require` unless `DB_SSLMODE` says otherwise; local development against a server without TLS sets `DB_SSLMODE=disable` explicitly.
- The pool holds one to five connections, waits at most 10 seconds for one, and opens in the background so the service starts and answers `/health` even while the database is waking up.
- Connection strings and passwords exist only in environment variables. The settings object does not print them, and error messages never repeat them.

## Cold starts

A free web service stops after 15 minutes without requests and takes about a minute to start again; a free database may also suspend when idle and wake on the next connection. `/health` does not touch the database, so the host's health check passes during a start, and `/health/db` shows that the database answers. [deployment.md](deployment.md) says how to warm the service before a demonstration.
