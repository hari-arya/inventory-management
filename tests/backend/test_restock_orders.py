"""Tests for the restocking endpoints (POST/GET /api/restock-orders)."""
import main


def _reset():
    main.restock_orders.clear()


def test_create_order_uses_server_prices_and_max_lead_time(client):
    _reset()
    forecasts = {f["item_sku"]: f for f in client.get("/api/demand").json()}
    a, b = forecasts["WDG-001"], forecasts["MTR-304"]
    resp = client.post("/api/restock-orders", json={
        "items": [{"sku": "WDG-001", "quantity": 10}, {"sku": "MTR-304", "quantity": 2}],
        "budget": 100000,
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "Submitted"
    assert body["total_cost"] == round(10 * a["unit_cost"] + 2 * b["unit_cost"], 2)
    assert body["lead_time_days"] == max(a["lead_time_days"], b["lead_time_days"])


def test_over_budget_rejected(client):
    _reset()
    resp = client.post("/api/restock-orders", json={"items": [{"sku": "WDG-001", "quantity": 100}], "budget": 1})
    assert resp.status_code == 400


def test_unknown_sku_rejected(client):
    _reset()
    resp = client.post("/api/restock-orders", json={"items": [{"sku": "NOPE", "quantity": 1}], "budget": 1000})
    assert resp.status_code == 400


def test_empty_and_nonpositive_rejected(client):
    _reset()
    assert client.post("/api/restock-orders", json={"items": [], "budget": 1000}).status_code == 400
    assert client.post("/api/restock-orders", json={"items": [{"sku": "WDG-001", "quantity": 0}], "budget": 1000}).status_code == 400


def test_list_newest_first(client):
    _reset()
    for q in (1, 2):
        client.post("/api/restock-orders", json={"items": [{"sku": "WDG-001", "quantity": q}], "budget": 10000})
    orders = client.get("/api/restock-orders").json()
    assert [o["items"][0]["quantity"] for o in orders] == [2, 1]
