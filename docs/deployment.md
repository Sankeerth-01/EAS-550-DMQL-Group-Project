# Deployment

The service runs as a Render Free web service in front of a free hosted PostgreSQL (Neon). The two parts are created separately: the database is loaded with the loading credential from a team machine, and only the read-only connection string is given to the web service. The settings below are also stored in [render.yaml](../render.yaml).

Free-tier limits change, so check the providers' own pages before creating the accounts. When this was written: a Render Free web service stops after 15 minutes without requests and takes about a minute to start again, with 750 free instance hours per workspace each month; a Neon Free project has no time limit, 1 GB of storage, and suspends its compute after 5 minutes of inactivity. A Render Free PostgreSQL database expires 30 days after creation, which is why this guide uses Neon for the database.

All commands are for bash (macOS, Linux, WSL or Git Bash) and run from the repository root, with the virtual environment from the README active. Use Python 3.13, the version CI uses and the one dbt was tested with.

## 1. Create and load the database

1. Create a Neon project (any name, for example `olist-analytics`). Pick the region closest to the region you will use on Render, for example both on the US East coast.
2. In the project's **Connect** dialog, choose the role that owns the database, turn off connection pooling, and copy the connection string. It looks like `postgresql://OWNER:PASSWORD@HOST/DBNAME?sslmode=require`. If a connection later fails and the string contains `channel_binding=require`, remove that parameter.
3. Put the loading credential in your local `.env` (ignored by Git) and export it. Replace the capitalised parts:

```bash
DATABASE_URL="postgresql://OWNER:PASSWORD@HOST/DBNAME?sslmode=require"
PGHOST=HOST
PGPORT=5432
PGUSER=OWNER
PGPASSWORD=PASSWORD
PGDATABASE=DBNAME
PGSSLMODE=require
DATA_DIR=data/raw
```

```bash
set -a; source .env; set +a
```

4. Build the database exactly as for a local one. Every command must end as the README says: ingestion reports 0 rows rejected, verification ends with `58 checks, 0 failed`, and `dbt build` ends with `PASS=35`.

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f schema.sql
python src/ingest_data.py
python src/verify_ingestion.py
python src/ingest_data.py
python src/verify_ingestion.py
dbt build --project-dir dbt_project --profiles-dir dbt_project --no-use-colors
```

5. Create the read-only role with a new password. Keep the password in your password manager; it is not written to any file.

```bash
export READER_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/create_reader_role.sql
echo "$READER_PASSWORD"
```

6. Build the read-only connection string: the same host, database and `?sslmode=require` as in step 2, with the user `analytics_reader` and the new password. Check it. The first command must print 11310 and the second must fail with `permission denied`:

```bash
APP_DATABASE_URL="postgresql://analytics_reader:PASSWORD@HOST/DBNAME?sslmode=require"
psql "$APP_DATABASE_URL" -Atc "SELECT COUNT(*) FROM analytics.fct_order_items"
psql "$APP_DATABASE_URL" -Atc "SELECT COUNT(*) FROM public.orders"
```

`dbt build` replaces its tables, which removes their grants. If you ever rebuild the models, run step 5 again.

## 2. Create the web service on Render

Any team member can create the service. Because the repository is public, Render can deploy it from its URL without a GitHub connection.

1. 1. Sign in to Render. For a public repository, choose **Public Git Repository** and paste the repository URL. For a private repository, sign in with GitHub and allow Render to read it.
2. **New**, **Web Service**, choose the repository, and set:

| Setting | Value |
|---|---|
| Language | Python 3 |
| Branch | `main` |
| Region | The one that matches the database region |
| Build command | `pip install -r app/requirements.txt` |
| Start command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Instance type | Free |
| Health check path (under Advanced) | `/health` |

3. Add these environment variables:

| Key | Value |
|---|---|
| `PYTHON_VERSION` | `3.13.18`. If the build log says this version is unavailable, use `3.13.5`. |
| `DB_SSLMODE` | `require` |
| `APP_DATABASE_URL` | The read-only connection string from step 1.6 |

Do not add `DATABASE_URL` or any loading credential to the service. The service refuses to start if `APP_DATABASE_URL` is missing or equals `DATABASE_URL`.

4. Create the service and watch the deploy log until it says the service is live. The command binds to `0.0.0.0` and the port Render assigns in `PORT`, which is what Render looks for.

To create the service from the Blueprint instead, choose **New**, **Blueprint**, select the repository and enter `APP_DATABASE_URL` when asked.

## 3. Check the deployment

Replace the address with the service's URL. The first request after a long idle can take about a minute.

```bash
BASE=https://YOUR-SERVICE.onrender.com
curl -s "$BASE/health"
curl -s "$BASE/health/db"
curl -s "$BASE/sales/top-categories?month=2017-11&top_n=3"
curl -s "$BASE/sales/top-categories?month=2017-11&top_n=1"
```

`/health/db` must show `"fact_rows":11310`, `"connected_as":"analytics_reader"` and `"can_modify_data":false`. The two category requests differ only in `top_n` and must return three and one row. Open `$BASE/docs`, expand an endpoint, press **Try it out**, change a parameter and press **Execute**: the rows come from PostgreSQL each time.

Capture the examples and screenshots for the README:

```bash
bash scripts/capture_api_examples.sh "$BASE" | tee docs/evidence/phase3/api_examples_deployed.txt
```

Take screenshots of `$BASE/docs` and of one executed request, and save them in `docs/screenshots/` as `deployed_docs.png` and `deployed_try_it_out.png`.

## 4. Cold starts

- **Web service.** After 15 minutes without a request the free instance stops. The next request starts it again, which takes about a minute, and the first response is that slow. Later requests are fast.
- **Database.** The free database suspends after 5 minutes of inactivity and wakes on the next connection, which usually takes less than a second. The API's connection pool tests each connection before use and replaces stale ones, and it waits up to 10 seconds for a connection, so a request that arrives while the database wakes still succeeds.
- **Before a demonstration or a recording**, open `/health` and then `/health/db` and wait for both to answer. The health check path `/health` does not use the database, so Render's check passes while the database is still waking.

## 5. If the hosted service is not available

The service is a standard FastAPI application and runs the same way anywhere with PostgreSQL. To reproduce it locally, follow the README sections *Setup* and *Run* for the source tables, *Analytical model* for dbt, then *Run the API locally*. Evidence of a local run is in [docs/evidence/phase3/](evidence/phase3/): [api_examples.txt](evidence/phase3/api_examples.txt) and the screenshots in [docs/screenshots/](screenshots/).

## 6. Secrets

- No connection string, password or token is committed. `.env` is ignored by Git, `.env.example` has names only, and the Render value for `APP_DATABASE_URL` is entered in the dashboard.
- To check the whole history for a connection string with a password, run the command below. The only matches should be the throwaway CI credentials `ci:ci@localhost`, variable references such as `${READER_PASSWORD}` and documentation placeholders such as `USER:PASSWORD@localhost`:

```bash
git grep -n -I -E "postgres(ql)?(\+psycopg)?://[^ :]+:[^ @]+@" $(git rev-list --all) -- . ':!docs/evidence'
```

- If a credential is ever exposed (committed, pasted into a chat or a screenshot), rotate it: run `db/create_reader_role.sql` again with a new `READER_PASSWORD` and update `APP_DATABASE_URL` on Render; for the loading credential, reset the owner's password in the Neon console and update `.env`. Deleting the commit is not enough.
