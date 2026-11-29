-- Business rule: every item has a positive price, non-negative freight, and a
-- total equal to their sum.
select
    order_item_key,
    price,
    freight_value,
    item_total_value
from {{ ref('fct_order_items') }}
where price <= 0
   or freight_value < 0
   or item_total_value <> price + freight_value
