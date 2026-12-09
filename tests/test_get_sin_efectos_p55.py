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


def test_estado_de_sms_mira_la_credencial_de_la_empresa(db, monkeypatch):
    """PENDIENTE 55 [A2]: «configurado» salía solo del `TWILIO_ACCOUNT_SID` global."""
    from app.services.service_desk import multichannel_service, sms_service
    monkeypatch.setattr(sms_service, "_get_twilio_config", lambda db, org: ("AC1", "tok", "+34600000000"))
    (sms,) = [c for c in multichannel_service.get_channel_status(db, "1") if c["channel"] == "sms"]
    assert sms["configured"] is True
    monkeypatch.setattr(sms_service, "_get_twilio_config", lambda db, org: ("AC1", None, None))
    (sms,) = [c for c in multichannel_service.get_channel_status(db, "1") if c["channel"] == "sms"]
    assert sms["configured"] is False


def test_guardas_de_lecturas_de_plataforma_y_divisas(client, dev_token, admin_token):
    ruta = "/api/v1/collaboration/integrations/security/rotation-status"
    assert client.get(ruta, headers=auth(dev_token)).status_code == 403
    assert client.get(ruta, headers=auth(admin_token)).status_code == 200


def test_la_narrativa_por_get_no_regenera(client, admin_token, monkeypatch):
    import app.services.bi_storytelling as bi
    vistos = []
    monkeypatch.setattr(bi, "generate_narrative", lambda **kw: vistos.append(kw["force_refresh"]) or {"narrative": "x"})
    client.get("/api/v1/analytics/narrative?force_refresh=true", headers=auth(admin_token))
    client.post("/api/v1/analytics/narrative/refresh", headers=auth(admin_token))
    assert vistos == [False, True]


def test_caducar_una_solicitud_de_seguridad_deja_rastro(db, admin_token):
    from datetime import datetime, timedelta, timezone
    from app.models.enterprise import AuditLog
    from app.models.seguridad_de_cuentas import SecurityChangeRequest
    from app.services.seguridad_de_cuentas import separacion
    s = SecurityChangeRequest(organization_id="1", kind="mfa_reset", target_user_id="dev-test-id", payload="{}",
                              requested_by="admin-test-id", status="pending",
                              requested_at=datetime.now(timezone.utc) - timedelta(days=separacion.CADUCIDAD_DIAS + 1))
    db.add(s)
    db.commit()
    separacion._caducar(db, "1")
    db.commit()
    assert s.status == "expired"
    assert db.query(AuditLog).filter(AuditLog.resource_id == s.id).count() == 1
