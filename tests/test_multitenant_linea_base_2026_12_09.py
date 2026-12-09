"""PENDIENTE 57 (09-12-2026): revisión una a una de la línea base multitenant (`scripts/tenant_audit_baseline.txt`).

Cada consulta de la línea base corre en una sesión de empresa (filtro del ORM y RLS) salvo que algo la
deje en estado `libre`: un bloque `sin_filtro_de_tenant`/`contexto_de_sistema`, una tarea de fondo
declarada de sistema o un **superadmin** publicado fuera de HTTP. Lo que se encontró alcanzable desde
uno de esos contextos y que podía cruzar empresas se arregló; aquí, un caso por arreglo (antes, la
sesión quedaba en `libre` y cada consulta de debajo leía o escribía en todas las empresas).
Detalle en `docs/seguridad/multitenant.md` §9.
"""
from __future__ import annotations

import uuid

import pytest

from app.db import contexto_de_tenant as ctx
from tests.conftest import TestSession

SUPERADMIN = "superadmin-test-id"


def _superadmin(db):
    """El superadmin de pruebas, sin ninguna elección de empresa abierta."""
    from tests.conftest import HASH_DE_PRUEBA
    from app.models.user import User, UserRole, UserStatus
    if db.get(User, SUPERADMIN) is None:
        db.add(User(id=SUPERADMIN, username="superadmin_test", email="superadmin@contecflow.com",
                    full_name="Superadmin Test", role=UserRole.admin, status=UserStatus.active, is_active=True,
                    is_superadmin=True, organization_id="1", hashed_password=HASH_DE_PRUEBA,
                    weekly_capacity_hours=40.0, currency="EUR"))
        db.commit()
    return SUPERADMIN


def _sesion_de_sistema():
    s = TestSession()
    ctx.declarar_sistema(s, "test: ruta anónima o trabajo de fondo")
    return s


# ── Informe de cumplimiento: los controles corren en la empresa del informe ──

def test_el_informe_de_cumplimiento_corre_en_la_empresa_y_no_sin_filtro(db, monkeypatch):
    from app.services import informe_de_cumplimiento
    from app.services.documentos import cumplimiento as controles_documentales
    vistos = []
    original = controles_documentales.controles

    def _espia(sesion, org, control):
        vistos.append((ctx.estado(sesion.info), sesion.info.get("organization_id")))
        return original(sesion, org, control)

    monkeypatch.setattr(controles_documentales, "controles", _espia)
    s = _sesion_de_sistema()
    try:
        informe = informe_de_cumplimiento.generar(s, "1")
        assert vistos == [(ctx.EMPRESA, "1")], "antes: ('libre', ...) y cada control leía todas las empresas"
        assert informe["organization_id"] == "1"
        assert ctx.estado(s.info) == ctx.LIBRE, "al salir, la sesión vuelve a como estaba"
    finally:
        s.close()


# ── Aprobación por correo de un superadmin: en la empresa de la solicitud ────

def test_la_aprobacion_por_correo_de_un_superadmin_queda_en_la_empresa_de_la_solicitud(db):
    from app.models.billing_reports import ApprovalRequest
    from app.services.approval_engine import por_correo
    _superadmin(db)
    req = ApprovalRequest(id=str(uuid.uuid4()), organization_id="1", entity_type="expense",
                          entity_id=str(uuid.uuid4()), requested_by="dev-test-id", status="pending", current_step=1)
    db.add(req)
    db.commit()
    token = por_correo.crear_enlace(db, req, SUPERADMIN).split("token=", 1)[1]
    s = _sesion_de_sistema()
    try:
        leida, usuario = por_correo._leer(s, token)
        assert leida.id == req.id and usuario.id == SUPERADMIN
        assert ctx.estado(s.info) == ctx.EMPRESA, "antes: `libre` (is_superadmin=True) y la decisión corría sin filtro"
        assert s.info["organization_id"] == "1"
    finally:
        s.close()


# ── Agente en segundo plano y bot de Teams de un superadmin ──────────────────

def test_un_superadmin_fuera_de_http_sin_eleccion_no_queda_libre(db):
    from app.db.session import publicar_contexto_de_tenant
    from app.models.user import User
    from app.services.entrada_service import fijar_empresa_fuera_de_peticion
    _superadmin(db)
    s = _sesion_de_sistema()
    try:
        user = s.get(User, SUPERADMIN)
        assert fijar_empresa_fuera_de_peticion(s, user, "1") is None   # sin elección abierta de «1»
        publicar_contexto_de_tenant(s, user)
        assert ctx.estado(s.info) == ctx.EMPRESA, "antes: `libre`, el agente leía y escribía en todas"
        assert s.info["organization_id"] is None                       # ninguna empresa: cero filas
    finally:
        s.close()


def test_un_superadmin_fuera_de_http_con_eleccion_vigente_queda_en_esa_empresa(superadmin_token):
    from app.db.session import publicar_contexto_de_tenant
    from app.models.user import User
    from app.services.entrada_service import fijar_empresa_fuera_de_peticion
    s = _sesion_de_sistema()
    try:
        user = s.get(User, SUPERADMIN)
        assert fijar_empresa_fuera_de_peticion(s, user, "1") == "1"
        publicar_contexto_de_tenant(s, user)
        assert ctx.estado(s.info) == ctx.EMPRESA and str(s.info["organization_id"]) == "1"
    finally:
        s.close()


def test_el_agente_en_segundo_plano_usa_la_regla_del_superadmin():
    import inspect
    from app.services import vinculos_de_bot
    from app.services.ai_chat import agente_en_segundo_plano
    for modulo in (agente_en_segundo_plano, vinculos_de_bot):
        fuente = inspect.getsource(modulo)
        assert "fijar_empresa_fuera_de_peticion(" in fuente
        assert "fijar_organizacion_activa(" not in fuente


# ── Botón de Slack de un superadmin: en la empresa del workspace ─────────────

def test_el_boton_de_slack_de_un_superadmin_no_queda_libre(db):
    from app.models.user import User
    from app.services.service_desk import canal_slack
    _superadmin(db)
    s = _sesion_de_sistema()
    try:
        user = s.get(User, SUPERADMIN)
        assert canal_slack.procesar_interaccion(s, {"actions": [{"action_id": "sd_open"}]}, user) == {}
        assert ctx.estado(s.info) == ctx.EMPRESA, "antes: `libre`, el botón abría tickets de cualquier empresa"
        assert s.info["organization_id"] == "1"
    finally:
        s.close()


@pytest.mark.parametrize("ruta", ["scripts/audit_tenant_isolation.py", "scripts/alcance_sin_filtro.py"])
def test_las_herramientas_de_la_revision_existen(ruta):
    from pathlib import Path
    assert (Path(__file__).resolve().parents[1] / ruta).exists()


# ── Login del portal: solo proyectos de la empresa de la cuenta ──────────────

def test_el_login_del_portal_no_devuelve_proyectos_de_otra_empresa(db, seed_multitenant):
    from app.core.security import get_password_hash
    from app.db.session import sin_filtro_de_tenant
    from app.models.client_portal import ClientUser
    from app.services.client_portal_service.clientes import client_login
    with sin_filtro_de_tenant(db):
        db.add(ClientUser(id="cu-57", full_name="C", email="c57@portal.com", is_active=True,
                          organization_id="org-a-test", project_id="project-b-test",   # dato mal enlazado
                          hashed_password=get_password_hash("Clave-123!")))
        db.commit()
    s = _sesion_de_sistema()
    try:
        r = client_login("c57@portal.com", "Clave-123!", s)
        assert r["token"] and [p["id"] for p in r["client"]["projects"]] == [], "antes: salía «Tenant Project B» de org-b"
    finally:
        s.close()


# ── Lectura una a una (09-12-2026): reentreno predictivo lanzado por el superadmin ──

def _ticket_predicho(idx: str, org: str):
    from datetime import datetime, timezone
    from app.models.service_desk import Ticket, TicketPriority, TicketStatus, TicketType
    ahora = datetime.now(tz=timezone.utc)
    return Ticket(id=f"t57-{idx}", number=f"T57-{idx}", ticket_type=TicketType.incident, title="t",
                  description="d", status=TicketStatus.resolved, priority=TicketPriority.p2_high,
                  requester_user_id="admin-test-id", created_by_user_id="admin-test-id",
                  predicted_severity="high", predicted_resolution_minutes=60, prediction_generated_at=ahora,
                  resolution_minutes=50, resolved_at=ahora, organization_id=org)


def test_el_ciclo_predictivo_del_superadmin_evalua_cada_empresa_en_su_empresa(db, seed_multitenant, monkeypatch):
    """Antes: `modo_plataforma` (libre) y la evaluación de «1» contaba los tickets de otra empresa
    de las personas con ficha en ella (aquí, el admin de org-a con un ticket en org-b)."""
    from app.services import predictive_retraining_service as svc
    from app.services.service_desk import predictive_analytics_service as pas
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        db.add_all([_ticket_predicho("a", "org-a-test"), _ticket_predicho("b", "org-b-test")])
        db.commit()
    estados = []
    original = svc.evaluar_y_reentrenar_organizacion

    def _espia(sesion, org):
        estados.append((org, ctx.estado(sesion.info), sesion.info.get("organization_id")))
        return original(sesion, org)

    monkeypatch.setattr(svc, "evaluar_y_reentrenar_organizacion", _espia)
    s = _sesion_de_sistema()
    try:
        assert svc.evaluate_itsm_model_health(s, organization_id="org-a-test")["samples"] == 1, "antes: 2 (el de org-b)"
        r = svc.run_periodic_evaluation_and_retraining(s)
        assert estados and all(e == ctx.EMPRESA and o == org for org, e, o in estados), estados
        assert next(x for x in r["results"] if x["organization_id"] == "org-a-test")["itsm"]["evaluation"]["samples"] == 1
        assert pas.recompute_predictive_baselines(s, organization_id="org-a-test")["samples"] == 1
    finally:
        s.close()
