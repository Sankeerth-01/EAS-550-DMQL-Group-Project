"""Parameter validation. No database is needed: bad input is rejected before a query."""

import pytest

BAD_REQUESTS = [
    ("/sales/top-categories?top_n=0", "top_n"),
    ("/sales/top-categories?top_n=11", "top_n"),
    ("/sales/top-categories?top_n=three", "top_n"),
    ("/sales/top-categories?top_n=2.5", "top_n"),
    ("/sales/top-categories?month=2017-13", "month"),
    ("/sales/top-categories?month=2017-1", "month"),
    ("/sales/top-categories?month=Nov-2017", "month"),
    ("/sales/top-categories?month=2017-11'%3B%20DROP%20TABLE%20x%3B--", "month"),
    ("/sales/monthly-trend?seller_state=XX", "seller_state"),
    ("/sales/monthly-trend?seller_state=sp", "seller_state"),
    ("/sales/monthly-trend?seller_state=SP'%20OR%20'1'%3D'1", "seller_state"),
    ("/sales/monthly-trend?from_month=2017-00", "from_month"),
    ("/sales/monthly-trend?to_month=17-01", "to_month"),
    ("/freight/by-seller-state?min_items=0", "min_items"),
    ("/freight/by-seller-state?min_items=10001", "min_items"),
    ("/freight/by-seller-state?min_items=x", "min_items"),
    ("/freight/by-seller-state?sort_by=price;DROP", "sort_by"),
    ("/freight/by-seller-state?order=sideways", "order"),
    ("/sellers/not-a-valid-id/monthly-sales", "seller_id"),
    ("/sellers/6560211A19B47992C3666CC44A7E94C0/monthly-sales", "seller_id"),
    ("/sellers/6560211a19b47992c3666cc44a7e94c0'%20OR%201%3D1--/monthly-sales", "seller_id"),
    ("/sellers/6560211a19b47992c3666cc44a7e94c0/monthly-sales?from_month=abc", "from_month"),
]


@pytest.mark.parametrize(("url", "parameter"), BAD_REQUESTS)
def test_invalid_parameter_gets_422_naming_the_parameter(offline_client, url, parameter):
    response = offline_client.get(url)
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "invalid_parameters"
    assert parameter in [d["parameter"] for d in body["details"]]
    assert body["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.parametrize(
    "url",
    [
        "/sales/monthly-trend?from_month=2017-06&to_month=2017-01",
        "/sellers/6560211a19b47992c3666cc44a7e94c0/monthly-sales?from_month=2018-01&to_month=2017-01",
    ],
)
def test_reversed_month_range_is_rejected(offline_client, url):
    response = offline_client.get(url)
    assert response.status_code == 422
    assert response.json()["details"][0]["parameter"] == "to_month"


def test_error_bodies_never_echo_input_or_trace(offline_client):
    response = offline_client.get("/sales/top-categories?top_n=zz-canary")
    assert "zz-canary" not in response.text
    assert "Traceback" not in response.text


def test_unknown_path_and_wrong_method_are_json(offline_client):
    missing = offline_client.get("/no/such/path")
    assert missing.status_code == 404 and missing.json()["error"] == "not_found"
    wrong = offline_client.post("/sales/top-categories")
    assert wrong.status_code == 405 and wrong.json()["error"] == "method_not_allowed"


def test_root_redirects_to_the_documentation(offline_client):
    response = offline_client.get("/", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert response.headers["location"] == "/docs"


def test_health_needs_no_database(offline_client):
    assert offline_client.get("/health").json() == {"status": "ok"}
