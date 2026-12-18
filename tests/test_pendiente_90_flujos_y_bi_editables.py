"""PENDIENTE 90: los fallos de servidor que salieron al dar pantalla a flujos de automatización, entregas e incrustación de BI.

- Flujo: el estado se guardaba sin validar y los contadores del motor se podían poner a mano; la edición no dejaba rastro.
- Reintentos de un paso: un texto daba 500 y el cambio no dejaba rastro.
- Entregas programadas de BI: la lectura devolvía en claro las URL de Slack/Teams (llevan el secreto del webhook).
- Incrustación de BI: se guardaba cualquier cosa (un origen con `;` metía directivas en el CSP de `/bi/embed/view`)
  y sin rastro.
"""
from __future__ import annotations

from tests.conftest import auth

F = "/api/v1/billing-reports/automation-workflows"


def _datos(r):
    cuerpo = r.json()
    return cuerpo.get("data", cuerpo.get("items")) if isinstance(cuerpo, dict) else cuerpo


def _rastro(db, recurso: str) -> int:
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.resource == recurso, AuditLog.action == "UPDATE").count()


def _flujo(client, token) -> dict:
    r = client.post(F, headers=auth(token), json={
        "name": "Flujo 90", "trigger_type": "manual.provisioning", "is_global": True,
        "steps": [{"step_type": "action", "name": "Paso", "config": {"type": "notify"}}]})
    assert r.status_code == 201, r.text
    return _datos(r)


def test_editar_un_flujo_valida_el_estado_protege_contadores_y_deja_rastro(client, admin_token, db):
    flujo = _flujo(client, admin_token)
    assert client.patch(f"{F}/{flujo['id']}", headers=auth(admin_token), json={"status": "inventado"}).status_code == 422
    r = client.patch(f"{F}/{flujo['id']}", headers=auth(admin_token),
                     json={"name": "Flujo renombrado", "status": "paused", "run_count": 999})
    assert r.status_code == 200, r.text
    assert _datos(r)["name"] == "Flujo renombrado" and _datos(r)["status"] == "paused"
    assert _datos(r)["run_count"] == 0
    assert _rastro(db, "automation_workflows") == 1


def test_reintentos_de_un_paso_texto_da_400_y_el_cambio_deja_rastro(client, admin_token, db):
    flujo = _flujo(client, admin_token)
    ruta = f"{F}/{flujo['id']}/steps/{flujo['steps'][0]['id']}/retries"
    assert client.patch(ruta, headers=auth(admin_token), json={"max_retries": "muchos"}).status_code == 400
    r = client.patch(ruta, headers=auth(admin_token), json={"max_retries": 3, "delay_seconds": 5, "backoff": "exponential"})
    assert r.status_code == 200, r.text
    assert _rastro(db, "automation_workflow_steps") == 1


def test_las_entregas_de_bi_no_devuelven_las_url_de_los_webhooks(client, admin_token, monkeypatch):
    from app.core import outbound_url
    monkeypatch.setattr(outbound_url, "validate_outbound_url", lambda url, field=None: url)
    secreta = "https://hooks.slack.com/services/T000/B000/secreto"
    r = client.post("/api/v1/bi/delivery/schedules", headers=auth(admin_token), json={
        "name": "Entrega 90", "report_preset_id": "finance_revenue_by_client", "channels": ["email", "slack"],
        "recipients": ["admin@contecflow.com"], "frequency": "daily", "slack_webhook_url": secreta})
    assert r.status_code == 201, r.text
    sid = _datos(r)["id"]
    for respuesta in (r, client.get(f"/api/v1/bi/delivery/schedules/{sid}", headers=auth(admin_token)),
                      client.get("/api/v1/bi/delivery/schedules", headers=auth(admin_token))):
        assert "secreto" not in respuesta.text
    # Vacío = se conserva la guardada.
    r = client.put(f"/api/v1/bi/delivery/schedules/{sid}", headers=auth(admin_token),
                   json={"slack_webhook_url": "", "export_format": "pdf", "send_only_on_change": True})
    assert r.status_code == 200, r.text
    assert _datos(r)["slack_webhook_puesto"] is True and _datos(r)["export_format"] == "pdf"
    assert "slack_webhook_url" not in _datos(r)


def test_la_incrustacion_valida_lo_que_guarda_y_deja_rastro(client, admin_token, db):
    ruta = "/api/v1/bi/embed/config"
    for malo in ({"csp_frame_ancestors": ["https://a.com; script-src *"]}, {"sso_enabled": "si"},
                 {"sandbox_flags": ["allow-todo"]}, {"sso_trusted_issuers": [{"issuer": "x", "algorithm": "none"}]}):
        assert client.put(ruta, headers=auth(admin_token), json=malo).status_code == 422, malo
    r = client.put(ruta, headers=auth(admin_token), json={
        "csp_frame_ancestors": ["self", "https://intranet.acme.com"], "sso_enabled": True,
        "sso_trusted_issuers": [{"issuer": "https://idp.acme.com", "algorithm": "HS256", "secret": "muy-secreto"}]})
    assert r.status_code == 200, r.text
    assert "muy-secreto" not in r.text
    # Reenviar sin secreto conserva el guardado.
    r = client.put(ruta, headers=auth(admin_token), json={
        "sso_trusted_issuers": [{"issuer": "https://idp.acme.com", "algorithm": "HS384", "secret": ""}]})
    assert r.status_code == 200, r.text
    from app.services import bi_embed_service as svc
    guardado = svc.get_embed_config(db, "1")["sso_trusted_issuers"][0]
    assert guardado["secret"] == "muy-secreto" and guardado["algorithm"] == "HS384"
    assert _rastro(db, "bi_embed_config") == 2
    from app.models.enterprise import AuditLog
    filas = db.query(AuditLog).filter_by(resource="bi_embed_config").all()
    assert not any("muy-secreto" in f"{f.old_values}{f.new_values}" for f in filas)
