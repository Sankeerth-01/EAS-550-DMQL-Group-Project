-- One row per seller.
select
    seller_id::text    as seller_id,
    seller_city,
    seller_state::text as seller_state
from {{ source('olist', 'sellers') }}
