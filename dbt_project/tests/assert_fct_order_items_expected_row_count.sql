-- The fact table must not be empty and must hold the number of order items
-- expected for the loaded input: 11,310 for the documented subset, or the
-- value CI passes for the fixture through the expected_fact_rows variable.
select
    counted.actual_rows,
    {{ var('expected_fact_rows') }} as expected_rows
from (
    select count(*) as actual_rows
    from {{ ref('fct_order_items') }}
) as counted
where counted.actual_rows = 0
   or counted.actual_rows <> {{ var('expected_fact_rows') }}
