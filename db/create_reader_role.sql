-- Creates the read-only role the API connects with, and grants it the five
-- analytical tables and nothing else.
--
-- Run as the loading and model-building user (the owner of the analytics
-- schema) after "dbt build", with the new password in the environment so that it
-- never appears in a file or on a command line:
--
--   export READER_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/create_reader_role.sql
--
-- The script can be run again. It resets the password and the grants. dbt
-- replaces its tables on every build, which drops their grants, so run this
-- script again after each "dbt build".

\getenv reader_password READER_PASSWORD
SELECT COALESCE(LENGTH(:'reader_password'), 0) >= 16 AS password_ok \gset
\if :password_ok
\else
  \echo 'READER_PASSWORD must be set in the environment and be at least 16 characters.'
  \quit
\endif

-- The role: can log in and nothing more, at most 10 connections.
SELECT FORMAT(
    'CREATE ROLE analytics_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE '
    'NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 10 PASSWORD %L',
    :'reader_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analytics_reader')
\gexec

SELECT FORMAT('ALTER ROLE analytics_reader WITH LOGIN PASSWORD %L', :'reader_password')
\gexec

-- Server-side limits that hold even if the application is bypassed.
ALTER ROLE analytics_reader SET default_transaction_read_only = ON;
ALTER ROLE analytics_reader SET statement_timeout = '5s';
ALTER ROLE analytics_reader SET idle_in_transaction_session_timeout = '10s';

SELECT FORMAT('GRANT CONNECT ON DATABASE %I TO analytics_reader', CURRENT_DATABASE())
\gexec

-- Start from nothing, then grant only the five tables the endpoints read.
-- The staging views and the source tables in public stay unreadable.
REVOKE ALL ON ALL TABLES IN SCHEMA analytics FROM analytics_reader;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM analytics_reader;
REVOKE ALL ON SCHEMA analytics FROM analytics_reader;

GRANT USAGE ON SCHEMA analytics TO analytics_reader;
GRANT SELECT ON
analytics.fct_order_items,
analytics.dim_customers,
analytics.dim_products,
analytics.dim_sellers,
analytics.dim_date
TO analytics_reader;

\echo 'Role analytics_reader is ready: SELECT on five analytics tables, nothing else.'
