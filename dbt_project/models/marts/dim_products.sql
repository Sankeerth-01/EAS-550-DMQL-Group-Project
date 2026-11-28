-- One row per product.
select
    product_id,
    product_category_name,
    is_category_missing,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm,
    product_length_cm * product_height_cm * product_width_cm as product_volume_cm3
from {{ ref('stg_products') }}
