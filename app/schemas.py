"""Response models. They also drive the OpenAPI documentation at /docs."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

STATES = (
    "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO"
).split()

# Brazilian state codes as an enumeration, so /docs shows a drop-down and anything
# else is rejected before a query runs.
SellerState = StrEnum("SellerState", {code: code for code in STATES})


class SortBy(StrEnum):
    freight_pct_of_price = "freight_pct_of_price"
    avg_freight_per_item = "avg_freight_per_item"
    pct_items_shipped_out_of_state = "pct_items_shipped_out_of_state"
    items = "items"
    sales = "sales"


class SortOrder(StrEnum):
    desc = "desc"
    asc = "asc"


class ResultBase(BaseModel):
    question: str = Field(description="The domain question this endpoint answers.")
    parameters: dict[str, str | int | None] = Field(
        description="The parameters the query ran with, after validation. null means no filter."
    )
    row_count: int = Field(description="Number of rows in data.")
    note: str | None = Field(
        default=None, description="Set when data is empty, to say why that is not an error."
    )


class TopCategoryRow(BaseModel):
    month: str = Field(description="Purchase month, YYYY-MM.")
    sales_rank: int = Field(description="Rank within the month by sales; ties share a rank.")
    product_category: str = Field(
        description="Category name as in the source (Portuguese); 'uncategorized' if missing."
    )
    sales: float = Field(description="Item price summed over the category and month, BRL.")
    pct_of_month_sales: float = Field(description="Share of the month's sales, percent.")


class TopCategoriesResponse(ResultBase):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "question": "Which product categories lead sales, and what share of the month do they take?",
        "parameters": {"month": "2017-11", "top_n": 2},
        "row_count": 2,
        "note": None,
        "data": [
            {"month": "2017-11", "sales_rank": 1, "product_category": "cama_mesa_banho",
             "sales": 8959.51, "pct_of_month_sales": 9.9},
            {"month": "2017-11", "sales_rank": 2, "product_category": "relogios_presentes",
             "sales": 7685.28, "pct_of_month_sales": 8.5},
        ],
    }]})
    data: list[TopCategoryRow]


class MonthlyTrendRow(BaseModel):
    month: str = Field(description="Purchase month, YYYY-MM. Months without sales show zeros.")
    orders: int = Field(description="Distinct orders with at least one counted item.")
    items: int
    sales: float = Field(description="Item price, BRL.")
    avg_sales_per_order: float | None = Field(description="null in a month without orders.")
    pct_change_vs_previous_month: float | None = Field(
        description="Sales change from the previous calendar month, percent; null if undefined."
    )
    sales_3_month_moving_avg: float = Field(
        description="Average sales of this and the two previous months, BRL."
    )


class MonthlyTrendResponse(ResultBase):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "question": "How did monthly orders and sales change from one calendar month to the next?",
        "parameters": {"seller_state": None, "from_month": "2017-10", "to_month": "2017-11"},
        "row_count": 2,
        "note": None,
        "data": [
            {"month": "2017-10", "orders": 450, "items": 521, "sales": 67304.97,
             "avg_sales_per_order": 149.57, "pct_change_vs_previous_month": -5.6,
             "sales_3_month_moving_avg": 65954.72},
            {"month": "2017-11", "orders": 722, "items": 829, "sales": 90441.5,
             "avg_sales_per_order": 125.27, "pct_change_vs_previous_month": 34.4,
             "sales_3_month_moving_avg": 76350.87},
        ],
    }]})
    data: list[MonthlyTrendRow]


class FreightRow(BaseModel):
    seller_state: str
    sellers: int
    items: int
    sales: float = Field(description="Item price, BRL.")
    avg_freight_per_item: float = Field(description="BRL.")
    freight_pct_of_price: float = Field(description="Freight as a percentage of item price.")
    pct_items_shipped_out_of_state: float = Field(
        description="Percentage of items whose buyer is in another state than the seller."
    )


class FreightResponse(ResultBase):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "question": "How heavy is freight relative to price by seller state, and how much ships out of state?",
        "parameters": {"min_items": 500, "sort_by": "freight_pct_of_price", "order": "desc"},
        "row_count": 2,
        "note": None,
        "data": [
            {"seller_state": "MG", "sellers": 144, "items": 888, "sales": 100249.98,
             "avg_freight_per_item": 25.28, "freight_pct_of_price": 22.4,
             "pct_items_shipped_out_of_state": 80.0},
            {"seller_state": "SP", "sellers": 994, "items": 7968, "sales": 868246.0,
             "avg_freight_per_item": 18.41, "freight_pct_of_price": 16.9,
             "pct_items_shipped_out_of_state": 54.7},
        ],
    }]})
    data: list[FreightRow]


class SellerInfo(BaseModel):
    seller_id: str
    seller_city: str
    seller_state: str


class SellerMonthRow(BaseModel):
    month: str
    items: int
    sales: float = Field(description="Item price, BRL.")
    freight: float = Field(description="Freight charged, BRL.")


class SellerMonthlySalesResponse(ResultBase):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "question": "What are this seller's monthly sales and freight?",
        "parameters": {"from_month": "2017-01", "to_month": "2017-03"},
        "row_count": 2,
        "note": None,
        "seller": {"seller_id": "6560211a19b47992c3666cc44a7e94c0",
                   "seller_city": "sao paulo", "seller_state": "SP"},
        "data": [
            {"month": "2017-02", "items": 2, "sales": 98.0, "freight": 33.69},
            {"month": "2017-03", "items": 5, "sales": 395.0, "freight": 69.35},
        ],
    }]})
    seller: SellerInfo
    data: list[SellerMonthRow]


class HealthResponse(BaseModel):
    status: str


class DatabaseHealthResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "status": "ok", "fact_rows": 11310,
        "connected_as": "analytics_reader", "can_modify_data": False,
    }]})
    status: str
    fact_rows: int = Field(description="Rows in analytics.fct_order_items, read from PostgreSQL.")
    connected_as: str = Field(description="The database role the API connects as.")
    can_modify_data: bool = Field(description="False: the role cannot insert, update or delete.")


class ErrorDetail(BaseModel):
    parameter: str
    message: str


class ErrorResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "error": "invalid_parameters",
        "message": "One or more parameters are invalid.",
        "request_id": "586e65f38266",
        "details": [{"parameter": "top_n", "message": "Input should be less than or equal to 10"}],
    }]})
    error: str = Field(description="Stable machine-readable code.")
    message: str
    request_id: str | None = Field(default=None, description="Also sent as X-Request-ID.")
    details: list[ErrorDetail] | None = None
