-- One row per customer_id. CHAR(32) keys become text so joins and string
-- functions behave the same in every model.
select
    customer_id::text        as customer_id,
    customer_unique_id::text as customer_unique_id,
    customer_city,
    customer_state::text     as customer_state
from {{ source('olist', 'customers') }}
