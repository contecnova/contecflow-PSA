"""Tests de rate cards — tarifas, márgenes, jerarquía."""
from app.models.advanced_config import RateEntry
from app.models.advanced_config import RateOverride
from app.models.advanced_config import RateTable
from tests.conftest import auth

def test_create_rate_card(client, admin_token, db):
    res = client.post("/api/v1/rate-cards", json={
        "name": "Tarifas 2025", "applies_to": "role", "is_default": True,
    }, headers=auth(admin_token))
    assert res.status_code in (200, 201)
    data = res.json()["data"]
    assert data["name"] == "Tarifas 2025"
    assert data["is_default"] is True

def test_list_rate_cards(client, admin_token, db):
    client.post("/api/v1/rate-cards", json={"name":"RC1","applies_to":"role","is_default":False}, headers=auth(admin_token))
    res = client.get("/api/v1/rate-cards", headers=auth(admin_token))
    assert res.status_code == 200
    payload = res.json()
    assert isinstance(payload, dict)
    assert isinstance(payload["items"], list)
    assert "meta" in payload

def test_add_entry_to_rate_card(client, admin_token, db):
    rc = client.post("/api/v1/rate-cards", json={"name":"RC","applies_to":"role","is_default":True}, headers=auth(admin_token)).json()["data"]
    res = client.post(f"/api/v1/rate-cards/{rc['id']}/entries", json={
        "label": "Senior Dev", "billing_rate": 120, "cost_rate": 65,
        "escalation_pct": 3,
    }, headers=auth(admin_token))
    assert res.status_code in (200, 201)
    data = res.json()["data"]
    assert data["billing_rate"] == 120
    assert data["cost_rate"] == 65

def test_effective_rate(client, admin_token, db):
    """PENDIENTE 94: nunca da 404; sin tarifa responde `source=not_found` y con la tabla por defecto, su cifra."""
    params = {"role_label": "Senior Dev"}
    res = client.get("/api/v1/rate-cards/effective", params=params, headers=auth(admin_token))
    assert res.status_code == 200, res.text
    assert res.json()["data"]["source"] == "not_found"
    rc = client.post("/api/v1/rate-cards", json={"name": "RC", "applies_to": "role", "is_default": True},
                     headers=auth(admin_token)).json()["data"]
    client.post(f"/api/v1/rate-cards/{rc['id']}/entries", json={"label": "Senior Dev", "billing_rate": 120,
                                                               "cost_rate": 65}, headers=auth(admin_token))
    data = client.get("/api/v1/rate-cards/effective", params=params, headers=auth(admin_token)).json()["data"]
    assert data["billing_rate"] == 120 and data["source"].startswith("table:")

def test_duplicate_rate_card(client, admin_token, db):
    rc = client.post("/api/v1/rate-cards", json={"name":"RC","applies_to":"role","is_default":True}, headers=auth(admin_token)).json()["data"]
    res = client.post(f"/api/v1/rate-cards/{rc['id']}/duplicate", json={"escalation_pct": 5}, headers=auth(admin_token))
    assert res.status_code in (200, 201)

def test_delete_rate_card(client, admin_token, db):
    rc = client.post("/api/v1/rate-cards", json={"name":"RC","applies_to":"role","is_default":False}, headers=auth(admin_token)).json()["data"]
    res = client.delete(f"/api/v1/rate-cards/{rc['id']}", headers=auth(admin_token))
    assert res.status_code == 200
    assert res.json()["data"]["ok"] is True

    listed = client.get("/api/v1/rate-cards", headers=auth(admin_token))
    assert listed.status_code == 200
    # #67: APIListResponse wrapper — items en payload["items"]
    listed_items = listed.json().get("items") if isinstance(listed.json(), dict) else listed.json()
    assert all(t["id"] != rc["id"] for t in listed_items)

    row = db.query(RateTable).filter(RateTable.id == rc["id"]).first()
    assert row is not None
    assert row.is_active is False


def test_delete_rate_card_entry_soft_and_hidden(client, admin_token, db):
    rc = client.post(
        "/api/v1/rate-cards",
        json={"name": "RC entries", "applies_to": "role", "is_default": False},
        headers=auth(admin_token),
    ).json()["data"]
    entry = client.post(
        f"/api/v1/rate-cards/{rc['id']}/entries",
        json={"label": "Senior Dev", "billing_rate": 120, "cost_rate": 65},
        headers=auth(admin_token),
    ).json()["data"]

    res = client.delete(
        f"/api/v1/rate-cards/{rc['id']}/entries/{entry['id']}",
        headers=auth(admin_token),
    )
    assert res.status_code == 200
    assert res.json()["data"]["ok"] is True

    detail = client.get(f"/api/v1/rate-cards/{rc['id']}", headers=auth(admin_token))
    assert detail.status_code == 200
    assert all(e["id"] != entry["id"] for e in detail.json()["data"].get("entries", []))

    row = db.query(RateEntry).filter(RateEntry.id == entry["id"]).first()
    assert row is not None
    assert row.is_active is False


def test_delete_rate_card_override_soft_and_hidden(client, admin_token, db):
    # El cliente de la excepcion tiene que existir en la empresa (claves ajenas activas y
    # validacion del alta, 01-12-2026).
    from app.models.clients import Client
    db.add(Client(id="client-soft-delete", name="Cliente tarifas", organization_id="1"))
    db.commit()
    rc = client.post(
        "/api/v1/rate-cards",
        json={"name": "RC overrides", "applies_to": "role", "is_default": False},
        headers=auth(admin_token),
    ).json()["data"]
    ov = client.post(
        f"/api/v1/rate-cards/{rc['id']}/overrides",
        json={"client_id": "client-soft-delete", "role_label": "Senior Dev", "billing_rate": 150},
        headers=auth(admin_token),
    ).json()["data"]

    res = client.delete(
        f"/api/v1/rate-cards/{rc['id']}/overrides/{ov['id']}",
        headers=auth(admin_token),
    )
    assert res.status_code == 200
    assert res.json()["data"]["ok"] is True

    detail = client.get(f"/api/v1/rate-cards/{rc['id']}", headers=auth(admin_token))
    assert detail.status_code == 200
    assert all(o["id"] != ov["id"] for o in detail.json()["data"].get("overrides", []))

    row = db.query(RateOverride).filter(RateOverride.id == ov["id"]).first()
    assert row is None
