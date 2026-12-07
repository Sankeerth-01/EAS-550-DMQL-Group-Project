"""The endpoints against a real PostgreSQL database.

Expected values come from independent SQL on the loading user's connection: the
saved queries in sql/analytical_queries.sql and the source tables in public.
"""

import re
from pathlib import Path

import pytest

SALES = "o.order_status NOT IN ('canceled', 'unavailable')"
STATES = (
    "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO"
).split()


def get(client, path, **params):
    return client.get(path, params={k: v for k, v in params.items() if v is not None})


def saved_queries(owner):
    """Q1, Q2 and Q3 of the Phase 2 file, run as they are saved there."""
    text = (Path(__file__).parent.parent / "sql" / "analytical_queries.sql").read_text()
    text = re.sub(r"^\s*--.*$", "", text, flags=re.M)
    statements = [s for s in text.split(";") if "SELECT" in s]
    assert len(statements) == 3
    return [owner.execute(s).fetchall() for s in statements]


def approx(value):
    return None if value is None else pytest.approx(float(value), abs=0.011)


# ------------------------------------------------------------------ service
def test_health_db_reads_postgres_as_the_read_only_role(client, owner):
    body = client.get("/health/db").json()
    expected = owner.execute("SELECT COUNT(*) AS n FROM analytics.fct_order_items").fetchone()["n"]
    assert body["fact_rows"] == expected > 0
    assert body["connected_as"] == "analytics_reader"
    assert body["can_modify_data"] is False


def test_openapi_lists_at_least_three_documented_analytical_get_endpoints(client):
    spec = client.get("/openapi.json").json()
    analytical = {
        path: item
        for path, item in spec["paths"].items()
        if not path.startswith("/health") and "get" in item
    }
    assert len(analytical) >= 3
    assert all(set(item) == {"get"} for item in spec["paths"].values())  # nothing writes
    for item in analytical.values():
        operation = item["get"]
        assert operation["summary"] and operation["parameters"]
        assert all(p.get("description") for p in operation["parameters"])
    assert client.get("/docs").status_code == 200


# ------------------------------------------------------- Q1: top categories
def test_top_categories_equals_saved_query_q1(client, owner):
    q1, _, _ = saved_queries(owner)
    data = get(client, "/sales/top-categories").json()["data"]
    assert len(data) == len(q1) > 0
    for api, sql in zip(data, q1, strict=True):
        assert api["month"] == sql["month_start"].strftime("%Y-%m")
        assert api["sales_rank"] == sql["sales_rank"]
        assert api["product_category"] == (sql["product_category_name"] or "uncategorized")
        assert api["sales"] == approx(sql["sales"])
        assert api["pct_of_month_sales"] == approx(sql["pct_of_month_sales"])


def test_top_n_and_month_change_the_rows(client, owner):
    top1 = get(client, "/sales/top-categories", top_n=1).json()
    top3 = get(client, "/sales/top-categories", top_n=3).json()
    assert 0 < top1["row_count"] < top3["row_count"]
    assert all(row["sales_rank"] == 1 for row in top1["data"])

    month = top3["data"][0]["month"]
    one_month = get(client, "/sales/top-categories", month=month, top_n=3).json()
    assert {row["month"] for row in one_month["data"]} == {month}
    assert one_month["row_count"] < top3["row_count"]
    assert one_month["parameters"] == {"month": month, "top_n": 3}


def test_month_share_never_exceeds_one_hundred_percent(client):
    data = get(client, "/sales/top-categories", top_n=10).json()["data"]
    by_month = {}
    for row in data:
        by_month[row["month"]] = by_month.get(row["month"], 0) + row["pct_of_month_sales"]
    assert all(total <= 100.5 for total in by_month.values())


# -------------------------------------------------------- Q3: monthly trend
def test_monthly_trend_equals_saved_query_q3(client, owner):
    _, _, q3 = saved_queries(owner)
    data = get(client, "/sales/monthly-trend").json()["data"]
    assert len(data) == len(q3) > 0
    for api, sql in zip(data, q3, strict=True):
        assert api["month"] == sql["month_start"].strftime("%Y-%m")
        assert (api["orders"], api["items"]) == (sql["orders"], sql["items"])
        assert api["sales"] == approx(sql["sales"])
        assert api["avg_sales_per_order"] == approx(sql["avg_sales_per_order"])
        assert api["pct_change_vs_previous_month"] == approx(sql["pct_change_vs_previous_month"])
        assert api["sales_3_month_moving_avg"] == approx(sql["sales_3_month_moving_avg"])


def test_monthly_trend_reconciles_to_the_source_tables(client, owner):
    source = owner.execute(
        f"""SELECT SUM(i.price) AS sales, COUNT(*) AS items, COUNT(DISTINCT i.order_id) AS orders
            FROM public.order_items AS i JOIN public.orders AS o ON o.order_id = i.order_id
            WHERE {SALES}"""
    ).fetchone()
    data = get(client, "/sales/monthly-trend").json()["data"]
    assert sum(r["sales"] for r in data) == pytest.approx(float(source["sales"]), abs=0.05)
    assert sum(r["items"] for r in data) == source["items"]
    assert sum(r["orders"] for r in data) == source["orders"]


def test_seller_state_filter_changes_the_sql_result(client, owner):
    everything = get(client, "/sales/monthly-trend").json()
    state = owner.execute(
        """SELECT s.seller_state FROM public.order_items i JOIN public.sellers s USING (seller_id)
           GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"""
    ).fetchone()["seller_state"]
    one_state = get(client, "/sales/monthly-trend", seller_state=state).json()
    expected = owner.execute(
        f"""SELECT SUM(i.price) AS sales
            FROM public.order_items i JOIN public.orders o USING (order_id)
            JOIN public.sellers s USING (seller_id)
            WHERE {SALES} AND s.seller_state = %s""",
        (state,),
    ).fetchone()["sales"]
    total = sum(r["sales"] for r in one_state["data"])
    assert total == pytest.approx(float(expected), abs=0.05)
    assert total < sum(r["sales"] for r in everything["data"])
    assert one_state["parameters"]["seller_state"] == state


def test_month_window_keeps_comparison_with_the_month_before(client):
    full = {r["month"]: r for r in get(client, "/sales/monthly-trend").json()["data"]}
    month = sorted(full)[3]
    windowed = get(client, "/sales/monthly-trend", from_month=month, to_month=month).json()
    assert windowed["row_count"] == 1
    assert windowed["data"][0] == full[month]  # same change figure, computed before the cut


# --------------------------------------------------------- Q2: freight
def test_freight_equals_saved_query_q2(client, owner):
    _, q2, _ = saved_queries(owner)
    data = get(client, "/freight/by-seller-state").json()["data"]
    assert len(data) == len(q2) > 0
    for api, sql in zip(data, q2, strict=True):
        assert api["seller_state"] == sql["seller_state"]
        assert (api["sellers"], api["items"]) == (sql["sellers"], sql["items"])
        assert api["sales"] == approx(sql["sales"])
        assert api["freight_pct_of_price"] == approx(sql["freight_pct_of_price"])
        assert api["pct_items_shipped_out_of_state"] == approx(sql["pct_items_shipped_out_of_state"])


def test_min_items_changes_the_rows_and_can_empty_them(client):
    lenient = get(client, "/freight/by-seller-state", min_items=1).json()
    strict = get(client, "/freight/by-seller-state", min_items=30).json()
    assert lenient["row_count"] > strict["row_count"] >= 0
    assert all(r["items"] >= 30 for r in strict["data"])
    empty = get(client, "/freight/by-seller-state", min_items=10000).json()
    assert empty["row_count"] == 0 and empty["data"] == [] and empty["note"]


@pytest.mark.parametrize("sort_by", ["freight_pct_of_price", "items", "sales", "avg_freight_per_item"])
@pytest.mark.parametrize("order", ["asc", "desc"])
def test_sort_by_and_order_sort_the_rows(client, sort_by, order):
    data = get(client, "/freight/by-seller-state", min_items=1, sort_by=sort_by, order=order).json()["data"]
    values = [row[sort_by] for row in data]
    assert len(values) > 1
    assert values == sorted(values, reverse=(order == "desc"))


# ------------------------------------------------------- seller monthly sales
@pytest.fixture(scope="module")
def busiest_seller(owner):
    return owner.execute(
        "SELECT seller_id, COUNT(*) FROM public.order_items GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 1"
    ).fetchone()["seller_id"]


def test_seller_monthly_sales_matches_the_source(client, owner, busiest_seller):
    body = client.get(f"/sellers/{busiest_seller}/monthly-sales").json()
    expected = owner.execute(
        f"""SELECT SUM(i.price) AS sales, SUM(i.freight_value) AS freight, COUNT(*) AS items
            FROM public.order_items i JOIN public.orders o USING (order_id)
            WHERE i.seller_id = %s AND {SALES}""",
        (busiest_seller,),
    ).fetchone()
    assert body["seller"]["seller_id"] == busiest_seller
    assert sum(r["sales"] for r in body["data"]) == pytest.approx(float(expected["sales"]), abs=0.05)
    assert sum(r["freight"] for r in body["data"]) == pytest.approx(float(expected["freight"]), abs=0.05)
    assert sum(r["items"] for r in body["data"]) == expected["items"]


def test_seller_window_changes_the_rows(client, busiest_seller):
    everything = client.get(f"/sellers/{busiest_seller}/monthly-sales").json()
    first = everything["data"][0]["month"]
    one = client.get(f"/sellers/{busiest_seller}/monthly-sales", params={"from_month": first, "to_month": first})
    assert [r["month"] for r in one.json()["data"]] == [first]
    assert everything["row_count"] > 1


def test_unknown_seller_is_404_and_known_seller_without_sales_is_200_empty(client, busiest_seller):
    missing = client.get("/sellers/" + "0" * 32 + "/monthly-sales")
    assert missing.status_code == 404 and missing.json()["error"] == "not_found"
    empty = client.get(
        f"/sellers/{busiest_seller}/monthly-sales", params={"from_month": "1999-01", "to_month": "1999-12"}
    )
    assert empty.status_code == 200
    assert empty.json()["data"] == [] and empty.json()["note"]


# --------------------------------------------------------------- empty results
def test_empty_results_are_200_with_a_note(client, owner):
    nothing = get(client, "/sales/top-categories", month="2030-01").json()
    assert nothing["row_count"] == 0 and nothing["data"] == [] and nothing["note"]

    with_sales = {r["seller_state"] for r in owner.execute("SELECT DISTINCT seller_state FROM public.sellers")}
    absent = [s for s in STATES if s not in with_sales]
    if absent:
        trend = get(client, "/sales/monthly-trend", seller_state=absent[0])
        assert trend.status_code == 200 and trend.json()["data"] == []
