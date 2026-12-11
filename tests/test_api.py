from decimal import Decimal

import pytest

def make_transfer(client, amount="100.00", customer=1, recipient=1):
    return client.post("/transfers", json={"customerId": customer, "recipientId": recipient, "amount": amount})


# health

def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_errors_when_database_is_down(client, monkeypatch):
    monkeypatch.setenv("POSTGRES_PORT", "1")
    r = client.get("/health")
    assert r.status_code == 503
    assert r.json()["status"] == "error"


# POST /transfers

def test_create_transfer_calculates_fee_and_total(client):
    r = make_transfer(client, amount="100.00")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "PENDING"
    assert body["amount"] == "100.00"
    assert body["fee"] == "3.00"
    assert body["total"] == "103.00"


def test_create_transfer_applies_minimum_fee(client):
    body = make_transfer(client, amount=50).json()
    assert body["fee"] == "2.00"
    assert body["total"] == "52.00"


def test_create_transfer_accepts_float_amount(client):
    r = client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": 66.67})
    assert r.status_code == 201
    assert r.json()["fee"] == "2.00"


@pytest.mark.parametrize("amount", [9.99, 1000.01, 0, -50, "abc", None, True, 10.123])
def test_create_transfer_rejects_bad_amounts(client, amount):
    r = make_transfer(client, amount=amount)
    assert r.status_code == 400
    assert r.json()["error"] == "invalid input"


def test_amount_limits_are_inclusive(client):
    assert make_transfer(client, amount="10.00").status_code == 201
    assert make_transfer(client, amount="1000.00").status_code == 201


def test_create_transfer_rejects_missing_fields(client):
    r = client.post("/transfers", json={"customerId": 1})
    assert r.status_code == 400
    fields = {d["field"] for d in r.json()["details"]}
    assert {"recipientId", "amount"} <= fields


def test_create_transfer_rejects_unknown_customer(client):
    r = make_transfer(client, customer=999)
    assert r.status_code == 400
    assert "does not exist" in r.json()["error"]


def test_create_transfer_rejects_recipient_of_another_customer(client):
    r = make_transfer(client, customer=1, recipient=3)
    assert r.status_code == 400
    assert "does not belong" in r.json()["error"]


# GET /transfers/{id}

def test_get_transfer(client):
    created = make_transfer(client).json()
    r = client.get(f"/transfers/{created['id']}")
    assert r.status_code == 200
    assert r.json() == created


def test_get_transfer_not_found(client):
    assert client.get("/transfers/99999").status_code == 404


# PATCH /transfers/{id}/cancel

def test_cancel_pending_transfer(client):
    created = make_transfer(client).json()
    r = client.patch(f"/transfers/{created['id']}/cancel")
    assert r.status_code == 200
    assert r.json()["status"] == "CANCELLED"


def test_cancel_twice_returns_409(client):
    created = make_transfer(client).json()
    client.patch(f"/transfers/{created['id']}/cancel")
    assert client.patch(f"/transfers/{created['id']}/cancel").status_code == 409


def test_cancel_paid_transfer_returns_409(client):
    r = client.patch("/transfers/1/cancel")
    assert r.status_code == 409
    assert "PAID" in r.json()["error"]


def test_cancel_missing_transfer_returns_404(client):
    assert client.patch("/transfers/99999/cancel").status_code == 404


# GET /customers/{id}/transfers

def test_list_is_newest_first(client):
    new = make_transfer(client).json()
    items = client.get("/customers/1/transfers").json()
    assert items[0]["id"] == new["id"]
    stamps = [i["createdAt"] for i in items]
    assert stamps == sorted(stamps, reverse=True)


def test_list_filters_by_status(client):
    items = client.get("/customers/1/transfers?status=PENDING").json()
    assert items and all(i["status"] == "PENDING" for i in items)
    assert client.get("/customers/1/transfers?status=pending").json() == items


def test_list_rejects_unknown_status(client):
    assert client.get("/customers/1/transfers?status=NOPE").status_code == 400


def test_list_for_customer_without_transfers_is_empty(client):
    r = client.get("/customers/4/transfers")
    assert r.status_code == 200
    assert r.json() == []


def test_list_unknown_customer_returns_404(client):
    assert client.get("/customers/999/transfers").status_code == 404


# web page helpers

def test_recipients_belong_to_customer(client):
    r = client.get("/customers/1/recipients")
    assert r.status_code == 200
    assert {x["id"] for x in r.json()} == {1, 2}


def test_recipients_unknown_customer_returns_404(client):
    assert client.get("/customers/999/recipients").status_code == 404


def test_web_page_is_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "wiremit" in r.text.lower()
