"""FastAPI service: read-only analytical endpoints over the dbt star schema.

Start locally:   uvicorn app.main:app --reload
Start on a host: uvicorn app.main:app --host 0.0.0.0 --port $PORT
"""

import logging
import uuid
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from psycopg_pool import PoolTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import queries
from app.config import Settings
from app.database import Database
from app.schemas import (
    DatabaseHealthResponse,
    ErrorResponse,
    FreightResponse,
    HealthResponse,
    MonthlyTrendResponse,
    SellerMonthlySalesResponse,
    SellerState,
    SortBy,
    SortOrder,
    TopCategoriesResponse,
)

log = logging.getLogger("olist_api")

DESCRIPTION = """
Two domain questions about orders on the Olist marketplace (a 10,000-order subset),
answered by PostgreSQL queries over the dbt star schema `analytics`. Nothing here is
cached or hard-coded: every call runs SQL, so changing a parameter changes the rows.

**1. Where does sales revenue come from, and how is it changing?**
`/sales/top-categories` and `/sales/monthly-trend`.

**2. How much does shipping add to the price, and how much of it crosses state lines?**
`/freight/by-seller-state` and `/sellers/{seller_id}/monthly-sales`.

*Sales* are the item price, in Brazilian reais (BRL), of orders that were not canceled
or unavailable. Freight is reported separately. The API connects with a role that can
only read the five analytical tables, and it has no endpoint that writes.
"""

TAGS = [
    {"name": "Sales", "description": "Question 1: where sales come from and how they change."},
    {"name": "Freight", "description": "Question 2: freight burden and cross-state shipping."},
    {"name": "Service", "description": "Liveness and database checks."},
]

MONTH_PATTERN = r"^(19|20)\d{2}-(0[1-9]|1[0-2])$"
MONTH_HELP = "Month as YYYY-MM."
ERROR_RESPONSES = {
    422: {"model": ErrorResponse, "description": "A parameter is invalid."},
    503: {"model": ErrorResponse, "description": "The database is unavailable."},
    504: {"model": ErrorResponse, "description": "The query exceeded its time limit."},
}

router = APIRouter()


class ParameterError(Exception):
    """A parameter combination that field-level validation cannot reject."""

    def __init__(self, parameter: str, message: str):
        self.parameter = parameter
        self.message = message


def get_db(request: Request) -> Database:
    db = getattr(request.app.state, "db", None)
    if db is None:
        raise HTTPException(status_code=503, detail="database_unavailable")
    return db


Db = Annotated[Database, Depends(get_db)]


def month_to_date(value: str | None) -> date | None:
    return None if value is None else date(int(value[:4]), int(value[5:7]), 1)


def month_range(from_month: str | None, to_month: str | None):
    start, end = month_to_date(from_month), month_to_date(to_month)
    if start and end and end < start:
        raise ParameterError("to_month", "to_month must not be earlier than from_month.")
    return start, end


@router.get("/", include_in_schema=False)
def index():
    return RedirectResponse("/docs")


@router.get("/health", response_model=HealthResponse, tags=["Service"], summary="Liveness")
def health():
    """The process is up. Does not touch the database, so it answers during a cold start."""
    return {"status": "ok"}


@router.get(
    "/health/db",
    response_model=DatabaseHealthResponse,
    responses={k: ERROR_RESPONSES[k] for k in (503, 504)},
    tags=["Service"],
    summary="Database check",
)
def health_db(db: Db):
    """Reads from PostgreSQL as the API's role and reports what that role may do."""
    row = db.fetch_all(queries.DATABASE_STATUS)[0]
    return {"status": "ok", **row}


@router.get(
    "/sales/top-categories",
    response_model=TopCategoriesResponse,
    responses=ERROR_RESPONSES,
    tags=["Sales"],
    summary="Leading product categories by sales",
)
def top_categories(
    db: Db,
    month: Annotated[
        str | None,
        Query(
            pattern=MONTH_PATTERN,
            description=MONTH_HELP + " Leave out for every month.",
            examples=["2017-11"],
        ),
    ] = None,
    top_n: Annotated[
        int, Query(ge=1, le=10, description="How many top ranks to return per month.", examples=[3])
    ] = 3,
):
    """Which product categories lead sales each month, and what share of the month's
    sales does each take? Ranks use `RANK()`, so tied categories share a rank and can
    return more than `top_n` rows."""
    rows = db.fetch_all(
        queries.TOP_CATEGORIES, {"month_start": month_to_date(month), "top_n": top_n}
    )
    return {
        "question": "Which product categories lead sales, and what share of the month do they take?",
        "parameters": {"month": month, "top_n": top_n},
        "row_count": len(rows),
        "note": None if rows else "No sales matched these parameters.",
        "data": rows,
    }


@router.get(
    "/sales/monthly-trend",
    response_model=MonthlyTrendResponse,
    responses=ERROR_RESPONSES,
    tags=["Sales"],
    summary="Monthly orders and sales, with month-on-month change",
)
def monthly_trend(
    db: Db,
    seller_state: Annotated[
        SellerState | None,
        Query(description="Only items sold by sellers in this state. Leave out for all."),
    ] = None,
    from_month: Annotated[
        str | None, Query(pattern=MONTH_PATTERN, description=MONTH_HELP, examples=["2017-01"])
    ] = None,
    to_month: Annotated[
        str | None, Query(pattern=MONTH_PATTERN, description=MONTH_HELP, examples=["2017-12"])
    ] = None,
):
    """How did monthly orders and sales change from one calendar month to the next?
    Months without sales appear as zeros, so each change is against the calendar month
    before. With `seller_state`, an order is counted if any of its items comes from a
    seller in that state."""
    start, end = month_range(from_month, to_month)
    state = seller_state.value if seller_state else None
    rows = db.fetch_all(
        queries.MONTHLY_TREND, {"seller_state": state, "from_month": start, "to_month": end}
    )
    return {
        "question": "How did monthly orders and sales change from one calendar month to the next?",
        "parameters": {"seller_state": state, "from_month": from_month, "to_month": to_month},
        "row_count": len(rows),
        "note": None if rows else "No sales matched these parameters.",
        "data": rows,
    }


@router.get(
    "/freight/by-seller-state",
    response_model=FreightResponse,
    responses=ERROR_RESPONSES,
    tags=["Freight"],
    summary="Freight burden and cross-state shipping by seller state",
)
def freight_by_seller_state(
    db: Db,
    min_items: Annotated[
        int,
        Query(
            ge=1,
            le=10000,
            description="Only states with at least this many items, so small states do not distort the ranking.",
            examples=[30],
        ),
    ] = 30,
    sort_by: Annotated[SortBy, Query(description="Column to sort by.")] = SortBy.freight_pct_of_price,
    order: Annotated[SortOrder, Query(description="Sort direction.")] = SortOrder.desc,
):
    """How heavy is freight relative to price for each seller state, and how much of each
    state's volume ships to buyers in another state?"""
    rows = db.fetch_all(
        queries.FREIGHT_BY_STATE[(sort_by.value, order.value)], {"min_items": min_items}
    )
    return {
        "question": "How heavy is freight relative to price by seller state, and how much ships out of state?",
        "parameters": {"min_items": min_items, "sort_by": sort_by.value, "order": order.value},
        "row_count": len(rows),
        "note": None if rows else "No seller state has that many items. Lower min_items.",
        "data": rows,
    }


@router.get(
    "/sellers/{seller_id}/monthly-sales",
    response_model=SellerMonthlySalesResponse,
    responses={404: {"model": ErrorResponse, "description": "No such seller."}, **ERROR_RESPONSES},
    tags=["Freight"],
    summary="One seller's monthly sales and freight",
)
def seller_monthly_sales(
    db: Db,
    seller_id: Annotated[
        str,
        Path(
            pattern=r"^[0-9a-f]{32}$",
            description="Seller id: 32 lowercase hexadecimal characters.",
            examples=["6560211a19b47992c3666cc44a7e94c0"],
        ),
    ],
    from_month: Annotated[
        str | None, Query(pattern=MONTH_PATTERN, description=MONTH_HELP, examples=["2017-01"])
    ] = None,
    to_month: Annotated[
        str | None, Query(pattern=MONTH_PATTERN, description=MONTH_HELP, examples=["2017-12"])
    ] = None,
):
    """Monthly items, sales and freight of one seller: the query studied in
    `sql/performance_analysis.sql`, with the shared sales definition added. An unknown
    seller returns 404; a known seller with no sales in the window returns an empty list."""
    start, end = month_range(from_month, to_month)
    seller = db.fetch_all(queries.SELLER_BY_ID, {"seller_id": seller_id})
    if not seller:
        raise HTTPException(status_code=404, detail="No seller has this id.")
    rows = db.fetch_all(
        queries.SELLER_MONTHLY_SALES,
        {"seller_id": seller_id, "from_month": start, "to_month": end},
    )
    return {
        "question": "What are this seller's monthly sales and freight?",
        "parameters": {"from_month": from_month, "to_month": to_month},
        "row_count": len(rows),
        "note": None if rows else "This seller has no counted sales in that window.",
        "seller": seller[0],
        "data": rows,
    }


# ---------------------------------------------------------------- error handling
# Responses carry a stable code, a short message and a request id. Details such as
# exception text, SQL, hosts or tracebacks go to the server log only.

def _request_id(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None)
    if request_id is None:
        request_id = request.state.request_id = uuid.uuid4().hex[:12]
    return request_id


def _error(request: Request, status: int, code: str, message: str, details=None) -> JSONResponse:
    request_id = _request_id(request)
    body = {"error": code, "message": message, "request_id": request_id}
    if details:
        body["details"] = details
    return JSONResponse(body, status_code=status, headers={"X-Request-ID": request_id})


HTTP_CODES = {
    404: ("not_found", None),
    405: ("method_not_allowed", "This endpoint only accepts GET."),
    503: ("database_unavailable", "The database is not available. Try again shortly."),
}


async def http_error(request: Request, exc: StarletteHTTPException):
    code, fixed_message = HTTP_CODES.get(exc.status_code, ("http_error", None))
    return _error(request, exc.status_code, code, fixed_message or str(exc.detail))


async def validation_error(request: Request, exc: RequestValidationError):
    details = [
        {"parameter": str(err["loc"][-1]), "message": err["msg"]}
        for err in exc.errors()
        if err["loc"] and err["loc"][0] in ("query", "path")
    ]
    return _error(request, 422, "invalid_parameters", "One or more parameters are invalid.", details)


async def parameter_error(request: Request, exc: ParameterError):
    return _error(
        request, 422, "invalid_parameters", "One or more parameters are invalid.",
        [{"parameter": exc.parameter, "message": exc.message}],
    )


async def query_timeout(request: Request, exc: psycopg.errors.QueryCanceled):
    log.warning("request %s: query exceeded its time limit", _request_id(request))
    return _error(request, 504, "query_timeout", "The query took too long and was stopped.")


async def database_unavailable(request: Request, exc: Exception):
    log.warning(
        "request %s: database unavailable (%s)", _request_id(request), type(exc).__name__
    )
    return _error(request, 503, *HTTP_CODES[503])


async def unexpected_error(request: Request, exc: Exception):
    log.error("request %s: unexpected error", _request_id(request), exc_info=exc)
    return _error(request, 500, "internal_error", "Something went wrong on the server.")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Settings are read from the environment at startup
    unless given, which is how the tests point the app at a specific database."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = Database(settings or Settings.from_env())
        db.open()
        app.state.db = db
        yield
        db.close()

    app = FastAPI(
        title="Olist analytics API",
        version="1.0.0",
        description=DESCRIPTION,
        openapi_tags=TAGS,
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request_id = _request_id(request)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    app.include_router(router)
    app.add_exception_handler(StarletteHTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(ParameterError, parameter_error)
    app.add_exception_handler(psycopg.errors.QueryCanceled, query_timeout)
    app.add_exception_handler(psycopg.OperationalError, database_unavailable)
    app.add_exception_handler(PoolTimeout, database_unavailable)
    app.add_exception_handler(Exception, unexpected_error)
    return app


if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = create_app()
