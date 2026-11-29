-- No fanout and no loss: the fact table has exactly the rows, total price and
-- total freight of the source order_items table.
with fact as (
    select count(*) as item_rows, sum(price) as total_price, sum(freight_value) as total_freight
    from {{ ref('fct_order_items') }}
),

source_items as (
    select count(*) as item_rows, sum(price) as total_price, sum(freight_value) as total_freight
    from {{ source('olist', 'order_items') }}
)

select
    fact.item_rows     as fact_rows,
    source_items.item_rows as source_rows,
    fact.total_price   as fact_price,
    source_items.total_price as source_price,
    fact.total_freight as fact_freight,
    source_items.total_freight as source_freight
from fact
cross join source_items
where fact.item_rows <> source_items.item_rows
   or fact.total_price is distinct from source_items.total_price
   or fact.total_freight is distinct from source_items.total_freight
