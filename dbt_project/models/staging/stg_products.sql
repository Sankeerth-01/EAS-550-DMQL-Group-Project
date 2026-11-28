-- One row per product. A product with no category gets an explicit label, so
-- category totals keep these items instead of dropping them into a NULL group.
select
    product_id::text                                  as product_id,
    coalesce(product_category_name, 'uncategorized')  as product_category_name,
    product_category_name is null                     as is_category_missing,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm
from {{ source('olist', 'products') }}
