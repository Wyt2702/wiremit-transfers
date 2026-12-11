from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import app

ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def fresh_database():
    """Reload the schema and sample data so every run starts the same way."""
    with get_connection() as conn:
        conn.execute((ROOT / "schema.sql").read_text())
        conn.execute((ROOT / "seed.sql").read_text())


def new_transfer(amount=100, customer=1, recipient=1):
    return client.post(
        "/transfers",
        json={"customerId": customer, "recipientId": recipient, "amount": amount},
    )


def test_health_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_returns_error_when_database_is_down(monkeypatch):
    def unreachable():
        raise psycopg.OperationalError("database is down")

    monkeypatch.setattr("app.main.get_connection", unreachable)
    assert client.get("/health").status_code == 503


@pytest.mark.parametrize(
    ("amount", "fee", "total"),
    [
        (10, "2.00", "12.00"),
        (100, "3.00", "103.00"),
        (75.5, "2.27", "77.77"),
        (1000, "30.00", "1030.00"),
    ],
)
def test_create_transfer_calculates_fee_and_total(amount, fee, total):
    response = new_transfer(amount)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "PENDING"
    assert body["fee"] == fee
    assert body["total"] == total
    assert body["customerId"] == 1
    assert body["recipientId"] == 1


@pytest.mark.parametrize("amount", [9.99, 1000.01, 0, -5, "abc", None, 10.001])
def test_create_transfer_rejects_invalid_amount(amount):
    response = new_transfer(amount)
    assert response.status_code == 400
    assert "amount" in response.text


def test_create_transfer_rejects_missing_fields():
    response = client.post("/transfers", json={"amount": 50})
    assert response.status_code == 400


def test_recipient_must_belong_to_customer():
    # Recipient 3 belongs to customer 2, not customer 1.
    response = new_transfer(50, customer=1, recipient=3)
    assert response.status_code == 400
    assert "recipient" in response.json()["detail"].lower()


def test_unknown_customer_is_rejected():
    assert new_transfer(50, customer=9999).status_code == 400


def test_get_transfer():
    created = new_transfer(60).json()
    response = client.get(f"/transfers/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_transfer_returns_404():
    assert client.get("/transfers/999999").status_code == 404


def test_cancel_pending_transfer():
    created = new_transfer(80).json()
    response = client.patch(f"/transfers/{created['id']}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


def test_cancel_twice_returns_409():
    created = new_transfer(80).json()
    client.patch(f"/transfers/{created['id']}/cancel")
    assert client.patch(f"/transfers/{created['id']}/cancel").status_code == 409


def test_cancel_paid_transfer_returns_409():
    # Transfer 1 in the sample data is PAID.
    assert client.patch("/transfers/1/cancel").status_code == 409


def test_cancel_unknown_transfer_returns_404():
    assert client.patch("/transfers/999999/cancel").status_code == 404


def test_customer_transfers_newest_first_with_status_filter():
    # Customer 4 has no transfers in the sample data.
    first = new_transfer(20, customer=4, recipient=5).json()
    second = new_transfer(30, customer=4, recipient=5).json()
    client.patch(f"/transfers/{first['id']}/cancel")

    everything = client.get("/customers/4/transfers").json()
    assert [t["id"] for t in everything] == [second["id"], first["id"]]

    pending = client.get("/customers/4/transfers", params={"status": "PENDING"}).json()
    assert [t["id"] for t in pending] == [second["id"]]


def test_list_rejects_unknown_status():
    response = client.get("/customers/1/transfers", params={"status": "BOGUS"})
    assert response.status_code == 400


def test_list_unknown_customer_returns_404():
    assert client.get("/customers/9999/transfers").status_code == 404
