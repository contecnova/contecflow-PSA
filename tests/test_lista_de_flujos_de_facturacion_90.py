"""PENDIENTE 90 (18-12-2026): lista de todos los flujos de automatización de la empresa (Enterprise → Webhooks).

- La lista trae el nombre de los webhooks entrantes que disparan cada flujo (sin N+1).
- Historial, ejecutar y borrar un flujo de otra empresa: 404 con código (antes el historial daba lista vacía).
- Ejecutar y borrar dejan rastro en la cadena de auditoría (antes no).
"""
from __future__ import annotations

from tests.conftest import auth

F = "/api/v1/billing-reports/automation-workflows"


def _datos(r):
    cuerpo = r.json()
    return cuerpo.get("data", cuerpo.get("items")) if isinstance(cuerpo, dict) else cuerpo


def _rastro(db, accion: str) -> int:
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.resource == "automation_workflows", AuditLog.action == accion).count()


def _flujo(client, token, nombre="Flujo lista 90") -> dict:
    r = client.post(F, headers=auth(token), json={
        "name": nombre, "trigger_type": "manual.provisioning", "is_global": True,
        "steps": [{"step_type": "action", "name": "Paso", "config": {"type": "notify"}}]})
    assert r.status_code == 201, r.text
    return _datos(r)


def _flujo_de_otra_empresa(db) -> str:
    from app.models.billing_reports import AutomationWorkflow
    from app.models.mfa import Organization
    if not db.get(Organization, "org-b"):
        db.add(Organization(id="org-b", name="Empresa B", slug="empresa-b", is_active=True))
        db.commit()  # la empresa antes que el flujo: sin relación declarada, el orden de inserción no está garantizado
    wf = AutomationWorkflow(organization_id="org-b", name="Ajeno", trigger_type="manual.provisioning")
    db.add(wf)
    db.commit()
    return wf.id


def test_la_lista_trae_todos_los_flujos_con_el_webhook_que_los_dispara(client, admin_token):
    enlazado = _flujo(client, admin_token, "Con webhook")
    suelto = _flujo(client, admin_token, "Sin webhook")
    r = client.post("/api/v1/webhooks", headers=auth(admin_token),
                    json={"name": "Alta de pedidos", "slug": "alta-pedidos-90", "workflow_id": enlazado["id"]})
    assert r.status_code in (200, 201), r.text
    r = client.get(F, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    por_id = {f["id"]: f for f in _datos(r)}
    assert por_id[enlazado["id"]]["webhooks"] == ["Alta de pedidos"]
    assert por_id[suelto["id"]]["webhooks"] == []
    assert len(por_id[suelto["id"]]["steps"]) == 1


def test_un_flujo_de_otra_empresa_da_404(client, admin_token, db):
    ajeno = _flujo_de_otra_empresa(db)
    assert ajeno not in {f["id"] for f in _datos(client.get(F, headers=auth(admin_token)))}
    for r in (client.get(f"{F}/{ajeno}/executions", headers=auth(admin_token)),
              client.post(f"{F}/{ajeno}/run", headers=auth(admin_token), json={}),
              client.delete(f"{F}/{ajeno}", headers=auth(admin_token))):
        assert r.status_code == 404, r.text
    assert _rastro(db, "DELETE") == 0 and _rastro(db, "EXECUTE") == 0


def test_ejecutar_y_borrar_dejan_rastro(client, admin_token, db):
    flujo = _flujo(client, admin_token)
    r = client.post(f"{F}/{flujo['id']}/run", headers=auth(admin_token), json={})
    assert r.status_code == 200, r.text
    assert _rastro(db, "EXECUTE") == 1
    assert client.get(f"{F}/{flujo['id']}/executions", headers=auth(admin_token)).status_code == 200
    r = client.delete(f"{F}/{flujo['id']}", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert _rastro(db, "DELETE") == 1
    assert client.get(f"{F}/{flujo['id']}/executions", headers=auth(admin_token)).status_code == 404
