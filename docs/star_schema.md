# Star schema

dbt builds the analytical model from the five source tables in `public` into the schema `analytics`. Staging views standardize names and types; the marts are one fact table and four dimensions, stored as tables. An exported image is in [star_schema.png](star_schema.png).

```mermaid
erDiagram
    dim_customers ||--o{ fct_order_items : "customer_id"
    dim_products ||--o{ fct_order_items : "product_id"
    dim_sellers ||--o{ fct_order_items : "seller_id"
    dim_date ||--o{ fct_order_items : "purchase_date_key"

    fct_order_items {
        text order_item_key PK "order_id-order_item_id"
        text order_id "degenerate dimension"
        integer order_item_id
        text customer_id FK
        text product_id FK
        text seller_id FK
        integer purchase_date_key FK
        varchar order_status "degenerate dimension"
        numeric price "measure"
        numeric freight_value "measure"
        numeric item_total_value "measure"
    }

    dim_customers {
        text customer_id PK
        text customer_unique_id
        varchar customer_city
        text customer_state
    }

    dim_products {
        text product_id PK
        text product_category_name
        boolean is_category_missing
        integer product_weight_g
        integer product_length_cm
        integer product_height_cm
        integer product_width_cm
        integer product_volume_cm3
    }

    dim_sellers {
        text seller_id PK
        varchar seller_city
        text seller_state
    }

    dim_date {
        integer date_key PK "YYYYMMDD"
        date calendar_date
        integer calendar_year
        integer calendar_quarter
        integer calendar_month
        text year_month
        date month_start
        integer iso_day_of_week
        boolean is_weekend
    }
```

## Grain and measures

`fct_order_items` has one row per order item, identified by (`order_id`, `order_item_id`), the same key as the source `order_items` table. Its measures are `price`, `freight_value` and `item_total_value` (their sum), all in BRL. All three are recorded per item, so they can be summed across any combination of dimensions.

Orders are not a separate table in the star. `order_id` and `order_status` are kept on the fact row as degenerate dimensions: they describe the order the item belongs to, and no other order attribute is needed by the planned questions. To count orders, use `COUNT(DISTINCT order_id)`, because an order with several items has several fact rows.

## Join paths

| From `fct_order_items` | To | Relationship |
|---|---|---|
| `customer_id` | `dim_customers.customer_id` | many to one |
| `product_id` | `dim_products.product_id` | many to one |
| `seller_id` | `dim_sellers.seller_id` | many to one |
| `purchase_date_key` | `dim_date.date_key` | many to one |

Every join goes from the fact to a dimension on that dimension's primary key, so a join can never return more than one dimension row per fact row. dbt tests check that each key is unique in its dimension and that every fact key finds its dimension row.

## Dimensions

- **dim_customers** keeps the source grain, one row per `customer_id`. Olist issues a `customer_id` per order, so this row describes the buyer and delivery location of one order. `customer_unique_id` identifies the person and repeats for a returning buyer. We did not build a person-level dimension: city and state can differ between one person's orders, so they belong to the order's customer row.
- **dim_products** labels the 103 products with no category as `uncategorized` and flags them with `is_category_missing`, so their 167 items stay in category totals instead of falling into a NULL group. It adds `product_volume_cm3`.
- **dim_sellers** is one row per seller.
- **dim_date** is generated with `generate_series`, one row per day for every full year in which an order was placed (2016 to 2018, 1,096 days). Months without orders still have rows, so monthly reports can show a zero month instead of skipping it.

## Transformations in staging

The five staging models are views over the source tables. They cast the `CHAR(32)` identifiers to `text`, rename the order timestamps after the event they record (`purchased_at`, `approved_at`, `delivered_to_carrier_at`, `delivered_to_customer_at`), split out `purchase_date`, and replace a missing product category with `uncategorized`.

## No fanout, no double counting

- The fact model joins `stg_order_items` to `stg_orders` on `order_id`, the primary key of orders. Each item matches exactly one order, so the join keeps one row per item.
- The singular test `assert_fct_order_items_reconciles_to_source` checks that the fact table has the same row count, total price and total freight as the source table: 11,310 rows, 1,363,974.94 and 227,417.02 for the documented subset.
- There are no order-level measures in the model. Payments, which would repeat across an order's items, are out of scope.

## What changes the counts

| Model | Rows | Reason it differs from the source |
|---|---:|---|
| fct_order_items | 11,310 | Same as `order_items`. The 76 orders without items have no fact row. |
| dim_customers | 10,000 | Same as `customers`. 76 of these customers belong to the orders without items, so 9,924 appear in the fact table. |
| dim_products | 6,686 | Same as `products`. |
| dim_sellers | 1,641 | Same as `sellers`. |
| dim_date | 1,096 | Generated calendar, 1 January 2016 to 31 December 2018. |
