-- One row per order item, the grain of the fact table.
select
    order_id::text         as order_id,
    order_item_id::integer as order_item_id,
    product_id::text       as product_id,
    seller_id::text        as seller_id,
    price,
    freight_value
from {{ source('olist', 'order_items') }}
