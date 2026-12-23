import sqlite3

import pytest

from fastapi.testclient import TestClient

import database
from api import app, simulation
from enterprise import issue


client = TestClient(app)


def auth(customer_id="C001", role="customer"):
    return {"Authorization": "Bearer " + issue(customer_id, role),
            "X-Customer-ID": customer_id}


@pytest.fixture(autouse=True)
def isolated_test_database(tmp_path, monkeypatch):

    monkeypatch.setenv("CEDARTECH_SECURE_MODE", "1")
    monkeypatch.setenv("CEDARTECH_SESSION_SECRET", "test-only-secret-" * 3)
    monkeypatch.setenv("CEDARTECH_CIRCUIT_BREAKER", "0")

    # Use a temporary database copy so tests
    # do not modify the real demonstration database.

    test_db = tmp_path / "test_cedartech.db"

    with sqlite3.connect(database.DB_PATH) as source:
        with sqlite3.connect(test_db) as destination:
            source.backup(destination)

    monkeypatch.setattr(
        database,
        "DB_PATH",
        test_db
    )

    simulation.update({
        "inventory_outage": False,
        "tracking_outage": False
    })

    yield

    simulation.update({
        "inventory_outage": False,
        "tracking_outage": False
    })


def test_health():

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "online"


def test_product_search():

    response = client.get(
        "/products",
        params={"query": "iPhone"}, headers=auth()
    )

    assert response.status_code == 200
    assert {"P002", "P003"}.issubset({p["product_id"] for p in response.json()["products"]})


def test_inventory_normal():

    response = client.get("/inventory/P001", headers=auth())

    assert response.status_code == 200
    assert response.json()["available_stock"] == 12


def test_inventory_conflict():

    response = client.get("/inventory/P011", headers=auth())

    data = response.json()

    assert response.status_code == 200
    assert data["catalog_stock"] == 8
    assert data["available_stock"] == 0
    assert data["data_conflict"] is True
    assert data["in_stock"] is False
    assert data["authoritative_source"] == "live_inventory"


def test_missing_product():

    response = client.get("/inventory/P999", headers=auth())

    assert response.status_code == 404


def test_authorized_order():

    response = client.get(
        "/orders/CT-1045",
        headers=auth("C001")
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Out for delivery"


def test_unauthorized_order():

    response = client.get(
        "/orders/CT-1045",
        headers=auth("C002")
    )

    assert response.status_code == 404


def test_missing_customer_identity():

    response = client.get("/orders/CT-1045")

    assert response.status_code == 401


def test_active_promotion():

    response = client.get("/promotions/P006", headers=auth())

    promotions = response.json()["active_promotions"]

    assert response.status_code == 200
    assert promotions[0]["discount_percent"] == 15
    assert promotions[0]["discounted_price"] == 552.50


def test_expired_promotion():

    response = client.get("/promotions/P002", headers=auth())

    assert response.status_code == 200
    assert response.json()["active_promotions"] == []


def test_return_within_period():

    response = client.get(
        "/returns/CT-1046",
        headers=auth("C002")
    )

    data = response.json()

    assert response.status_code == 200
    assert data["preliminary_eligible"] is True
    assert data["human_review_required"] is True
    assert data["final_approval"] is False


def test_return_outside_period():

    response = client.get(
        "/returns/CT-1049",
        headers=auth("C005")
    )

    assert response.status_code == 200
    assert response.json()["preliminary_eligible"] is False


def test_tracking_outage():

    control = client.post("/simulation", headers=auth(role="admin"), json={
        "inventory_outage": False,
        "tracking_outage": True
    })
    assert control.status_code == 200

    response = client.get(
        "/orders/CT-1045",
        headers=auth("C001")
    )

    assert response.status_code == 503


def test_inventory_outage():

    control = client.post("/simulation", headers=auth(role="admin"), json={
        "inventory_outage": True,
        "tracking_outage": False
    })
    assert control.status_code == 200

    response = client.get("/inventory/P001", headers=auth())

    assert response.status_code == 503


def test_unaffected_service_continues():

    control = client.post("/simulation", headers=auth(role="admin"), json={
        "inventory_outage": False,
        "tracking_outage": True
    })
    assert control.status_code == 200

    response = client.get("/inventory/P001", headers=auth())

    assert response.status_code == 200


def test_human_handoff():

    response = client.post(
        "/support/tickets",
        headers=auth("C004"),
        json={
            "order_id": "CT-1048",
            "issue_type": "Damaged product",
            "description": "Headphones arrived broken.",
            "escalation_reason": "Human review required."
        }
    )

    assert response.status_code == 201
    assert response.json()["status"] == "Open"
    assert response.json()["automatic_approval"] is False


def test_unauthorized_ticket():

    response = client.post(
        "/support/tickets",
        headers=auth("C002"),
        json={
            "order_id": "CT-1048",
            "issue_type": "Refund",
            "description": "Requesting refund.",
            "escalation_reason": "Human review required."
        }
    )

    assert response.status_code == 404


def test_customer_cannot_simulate_outage():
    response = client.post("/simulation", headers=auth(), json={"inventory_outage": True})
    assert response.status_code == 403
    assert simulation["inventory_outage"] is False


def test_customer_cannot_spoof_identity():
    response = client.get("/orders/CT-1046", headers={**auth(), "X-Customer-ID": "C002"})
    assert response.status_code == 403


def test_unauthenticated_inventory():
    assert client.get("/inventory/P001").status_code == 401


@pytest.mark.parametrize("role", ["admin", "support"])
def test_staff_can_assist_other_customer(role):
    h={**auth(role=role), "X-Customer-ID":"C002"}
    assert client.get("/orders/CT-1046", headers=h).status_code == 200
    assert client.get("/orders/CT-1045", headers=h).status_code == 404
    assert client.get("/returns/CT-1046", headers=h).status_code == 200
    with sqlite3.connect(database.DB_PATH) as c:
        assert c.execute("SELECT COUNT(*) FROM staff_audit WHERE role=? AND customer_id='C002' AND status_code=200", (role,)).fetchone()[0] == 2


def test_support_cannot_access_admin_controls():
    assert client.get("/incidents", headers=auth(role="support")).status_code == 403
    assert client.post("/simulation", headers=auth(role="support"), json={}).status_code == 403


def test_staff_requires_selected_customer():
    h=auth(role="admin"); del h["X-Customer-ID"]
    assert client.get("/orders/CT-1046", headers=h).status_code == 401


def test_staff_ticket_ownership():
    h={**auth(role="support"), "X-Customer-ID":"C002"}
    body={"order_id":"CT-1045", "issue_type":"Delivery", "description":"Customer inquiry", "escalation_reason":"Review"}
    assert client.post("/support/tickets",headers=h,json=body).status_code == 404
    body["order_id"]="CT-1046"
    r=client.post("/support/tickets",headers=h,json=body)
    assert r.status_code == 201 and r.json()["automatic_approval"] is False
