"""PENDIENTE 55 [A2]: ningún GET con efectos de negocio (un GET no pasa por la comprobación CSRF)."""
from __future__ import annotations

from tests.conftest import auth


def test_escaneo_predictivo_es_post_y_pide_capacidad(client, dev_token, admin_token):
    assert client.get("/api/v1/sd/predictive/scan", headers=auth(admin_token)).status_code == 405
    assert client.post("/api/v1/sd/predictive/scan", headers=auth(dev_token)).status_code == 403
    r = client.post("/api/v1/sd/predictive/scan", headers=auth(admin_token))
    assert r.status_code == 200, r.text


def test_importar_de_xero_solo_por_post_y_auditado(client, db, admin_token, monkeypatch):
    from app.api.v1.endpoints import accounting_hub
    from app.models.clients import Client
    from app.models.enterprise import AuditLog
    import app.services.integrations as integraciones
    monkeypatch.setattr(accounting_hub, "_get_cfg", lambda tipo, db: {"x": 1})
    monkeypatch.setattr(integraciones, "pull_contacts_from_xero",
                        lambda cfg: {"ok": True, "contacts": [{"name": "Xero SL", "xero_id": "X1"}]})
    r = client.get("/api/v1/accounting/xero/contacts?import_to_contecflow=true", headers=auth(admin_token))
    assert r.status_code == 200 and "imported_to_contecflow" not in r.json()["data"]
    assert db.query(Client).filter(Client.name == "Xero SL").count() == 0
    r = client.post("/api/v1/accounting/xero/contacts/import", headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["imported_to_contecflow"] == 1
    c = db.query(Client).filter(Client.name == "Xero SL").one()
    assert db.query(AuditLog).filter(AuditLog.resource_id == c.id, AuditLog.action == "CREATE").count() == 1
