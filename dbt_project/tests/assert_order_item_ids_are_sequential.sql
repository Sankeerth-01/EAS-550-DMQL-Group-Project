-- Business rule from the Olist data dictionary: order_item_id numbers the
-- items of an order 1, 2, 3, ... With (order_id, order_item_id) unique, an
-- order whose smallest number is 1 and largest equals its item count has no
-- gaps.
select
    order_id,
    count(*)           as items,
    min(order_item_id) as first_item,
    max(order_item_id) as last_item
from {{ ref('fct_order_items') }}
group by order_id
having min(order_item_id) <> 1
    or max(order_item_id) <> count(*)
