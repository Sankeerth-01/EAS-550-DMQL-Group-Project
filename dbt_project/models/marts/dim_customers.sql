-- One row per customer_id. Because Olist issues a customer_id per order, this
-- row describes the buyer and delivery location of one order.
select
    customer_id,
    customer_unique_id,
    customer_city,
    customer_state
from {{ ref('stg_customers') }}
