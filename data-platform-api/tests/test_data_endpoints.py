from datetime import date, timedelta


def test_customers_pagination(client, analyst_headers):
    page1 = client.get("/api/v1/customers?limit=2&offset=0", headers=analyst_headers).json()
    page2 = client.get("/api/v1/customers?limit=2&offset=2", headers=analyst_headers).json()
    assert page1["total"] == 3
    assert [c["customer_id"] for c in page1["items"]] == ["C1", "C2"]
    assert [c["customer_id"] for c in page2["items"]] == ["C3"]


def test_customers_filters(client, analyst_headers):
    body = client.get("/api/v1/customers?tier=gold&country=us", headers=analyst_headers).json()
    assert [c["customer_id"] for c in body["items"]] == ["C1"]


def test_customers_search(client, analyst_headers):
    body = client.get("/api/v1/customers?q=pat", headers=analyst_headers).json()
    assert [c["customer_id"] for c in body["items"]] == ["C2"]


def test_invalid_filter_is_422(client, analyst_headers):
    assert client.get("/api/v1/customers?tier=diamond", headers=analyst_headers).status_code == 422
    assert client.get("/api/v1/customers?limit=10000", headers=analyst_headers).status_code == 422


def test_unknown_customer_is_404(client, analyst_headers):
    assert client.get("/api/v1/customers/NOPE", headers=analyst_headers).status_code == 404


def test_customer_orders_date_filter(client, analyst_headers):
    since = (date.today() - timedelta(days=1)).isoformat()
    body = client.get(f"/api/v1/customers/C1/orders?start={since}", headers=analyst_headers).json()
    assert body["total"] == 1
    assert body["items"][0]["order_id"] == "O1"


def test_daily_sales_by_country(client, viewer_headers):
    rows = client.get("/api/v1/metrics/daily-sales?country=US", headers=viewer_headers).json()
    assert len(rows) == 2
    assert all(r["country"] == "US" for r in rows)


def test_summary_totals(client, viewer_headers):
    body = client.get("/api/v1/metrics/summary", headers=viewer_headers).json()
    assert body["orders"] == 19
    assert body["revenue"] == "800.00"
    assert body["avg_order_value"] == "42.11"
    assert body["top_countries"][0]["country"] == "US"


def test_bad_date_range_is_422(client, viewer_headers):
    today = date.today()
    resp = client.get(
        f"/api/v1/metrics/daily-sales?start={today}&end={today - timedelta(days=5)}", headers=viewer_headers
    )
    assert resp.status_code == 422


def test_health_endpoints(client):
    assert client.get("/health/live").json()["status"] == "ok"
    ready = client.get("/health/ready").json()
    assert ready["checks"] == {"database": "ok", "cache": "disabled"}


def test_prometheus_metrics_exposed(client, viewer_headers):
    client.get("/api/v1/metrics/summary", headers=viewer_headers)
    text = client.get("/metrics").text
    assert "http_requests_total" in text


def test_request_id_and_security_headers(client):
    resp = client.get("/health/live", headers={"X-Request-ID": "abc123"})
    assert resp.headers["X-Request-ID"] == "abc123"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
