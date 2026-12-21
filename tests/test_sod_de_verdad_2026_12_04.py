"""PENDIENTE 6 (04-12-2026): la separación de funciones deja de ser decorativa.

- Una regla se retira (no se borra): deja de listarse y evaluarse, pero sigue en la base.
- Los roles con conflicto que declara la regla (`roles_conflict`) salen en `/grc/sod-check`.
- La infracción resuelta guarda quién la resolvió.
- El evento de auditoría lleva la gravedad del riesgo de la regla (no siempre «critical»).
"""
from app.db.session import sin_filtro_de_tenant
from app.models.billing_reports import SodRule, SodViolation
from app.services.grc_sod import GRAVEDAD_POR_RIESGO
from tests.conftest import auth


def _regla(client, token, **extra):
    cuerpo = {"name": "Prueba SoD", "description": "Prueba SoD", "module_a": "invoices", "action_a": "crear",
              "module_b": "invoices", "action_b": "aprobar", "risk": "low"}
    cuerpo.update(extra)
    r = client.post("/api/v1/grc/sod-rules", headers=auth(token), json=cuerpo)
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


def test_retirar_una_regla_no_la_borra(client, admin_token, db):
    regla = _regla(client, admin_token)
    assert client.delete(f"/api/v1/grc/sod-rules/{regla['id']}", headers=auth(admin_token)).status_code == 200
    ids = {r["id"] for r in client.get("/api/v1/grc/sod-rules", headers=auth(admin_token)).json()["items"]}
    assert regla["id"] not in ids
    with sin_filtro_de_tenant(db):
        fila = db.get(SodRule, regla["id"])
        assert fila is not None and fila.retired_at is not None and fila.is_active is False


def test_los_roles_declarados_salen_en_la_comprobacion(client, admin_token, db):
    regla = _regla(client, admin_token, roles_conflict=["pm"])
    datos = client.get("/api/v1/grc/sod-check", headers=auth(admin_token)).json()["data"]
    propios = [v for v in datos["violations"] if v["rule_id"] == regla["id"]]
    assert any(v["conflicting_role"] == "pm" for v in propios)
    assert regla["id"] not in datos["not_evaluable_rule_ids"]


def test_resolver_guarda_quien_y_la_gravedad_sigue_al_riesgo(client, admin_token, db):
    from app.services.grc_sod import record_sod_violation
    regla = _regla(client, admin_token)
    with sin_filtro_de_tenant(db):
        record_sod_violation(db, regla["id"], None, "pm", "approval_request", "ctx-1")
        db.commit()
        v = db.query(SodViolation).filter(SodViolation.rule_id == regla["id"]).one()
    r = client.patch(f"/api/v1/grc/violations/{v.id}/resolve", headers=auth(admin_token),
                     json={"resolution_note": "revisado"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["resolved_by_name"]
    assert GRAVEDAD_POR_RIESGO["low"] == "info" and GRAVEDAD_POR_RIESGO["critical"] == "critical"
