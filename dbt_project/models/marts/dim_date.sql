-- One row per calendar day, covering every full year in which an order was
-- placed. Built from the data so the fixture and the full subset both work.
with bounds as (
    select
        date_trunc('year', min(purchase_date))::date as first_day,
        (date_trunc('year', max(purchase_date)) + interval '1 year - 1 day')::date as last_day
    from {{ ref('stg_orders') }}
),

days as (
    select generate_series(first_day, last_day, interval '1 day')::date as calendar_date
    from bounds
)

select
    to_char(calendar_date, 'YYYYMMDD')::integer      as date_key,
    calendar_date,
    extract(year from calendar_date)::integer         as calendar_year,
    extract(quarter from calendar_date)::integer      as calendar_quarter,
    extract(month from calendar_date)::integer        as calendar_month,
    to_char(calendar_date, 'YYYY-MM')                 as year_month,
    date_trunc('month', calendar_date)::date          as month_start,
    extract(isodow from calendar_date)::integer       as iso_day_of_week,
    extract(isodow from calendar_date) in (6, 7)      as is_weekend
from days
