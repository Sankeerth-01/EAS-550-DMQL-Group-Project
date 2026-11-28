-- Grain: one row per order item, keyed by (order_id, order_item_id).
-- Measures are item-level (price, freight), so they add up across any
-- dimension. Each item joins to exactly one order through the order's primary
-- key, so the join cannot multiply rows; a singular test reconciles the row
-- count and sums with the source table. Orders without items have no row here.
with items as (
    select * from {{ ref('stg_order_items') }}
),

orders as (
    select order_id, customer_id, order_status, purchase_date
    from {{ ref('stg_orders') }}
)

select
    items.order_id || '-' || items.order_item_id          as order_item_key,
    items.order_id,
    items.order_item_id,
    orders.customer_id,
    items.product_id,
    items.seller_id,
    to_char(orders.purchase_date, 'YYYYMMDD')::integer    as purchase_date_key,
    orders.order_status,
    items.price,
    items.freight_value,
    items.price + items.freight_value                     as item_total_value
from items
inner join orders
    on orders.order_id = items.order_id
