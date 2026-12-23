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

from app.core import timeutil
from app.db import contexto_de_tenant as ctx
from tests.conftest import TestSession

pytestmark = pytest.mark.usefixtures("reloj_fijo")

SUPERADMIN = "superadmin-test-id"


def _superadmin(db):
    """El superadmin de pruebas, sin ninguna elección de empresa abierta."""
    from app.models.user import User, UserRole, UserStatus
    from tests.conftest import HASH_DE_PRUEBA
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
    from app.db.session import sin_filtro_de_tenant
    from app.services import predictive_retraining_service as svc
    from app.services.service_desk import predictive_analytics_service as pas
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


# ── Lectura una a una (09-12-2026): ALM no salta a la empresa de la ficha de la persona ──

def test_proponer_un_kit_desde_una_empresa_no_pasa_a_la_empresa_de_la_ficha(db, seed_multitenant):
    """Antes: `en_organizacion(user.organization_id)` cambiaba la sesión de org-a a org-b (ficha del
    outsider): un gestor de A leía los kits de B y creaba la propuesta en B."""
    from app.db.session import sin_filtro_de_tenant
    from app.models.alm_integracion import ALMKit, ALMKitElemento, ALMPropuestaDeKit
    from app.models.user import User
    from app.services.alm_integracion import kits
    with sin_filtro_de_tenant(db):
        db.add(ALMKit(id="kit57-b", organization_id="org-b-test", nombre="Kit de B", criterio="todos"))
        db.flush()
        db.add(ALMKitElemento(organization_id="org-b-test", kit_id="kit57-b", tipo="equipo",
                              asset_type="laptop", cantidad=1))
        db.commit()
    s = TestSession()
    try:
        with ctx.con_empresa(s, "org-a-test"):
            with sin_filtro_de_tenant(s):
                persona = s.get(User, "outsider-test-id")   # ficha en org-b (miembro de A por pertenencia)
            assert persona.organization_id == "org-b-test"
            assert kits.proponer(s, persona, forzar=True) is None, "en A no hay kits: nada que proponer"
            assert s.info.get("organization_id") == "org-a-test"
            s.commit()
        with sin_filtro_de_tenant(db):
            assert db.query(ALMPropuestaDeKit).filter(ALMPropuestaDeKit.user_id == "outsider-test-id").count() == 0, \
                "antes: propuesta creada en org-b con el kit de B"
    finally:
        s.close()


# ── Lectura una a una (09-12-2026): mensajes programados de colaboración, todo en su empresa ──

def test_el_programador_de_mensajes_serializa_y_avisa_dentro_de_la_empresa(client, admin_token, db, monkeypatch):
    """Antes: la conversación, `_serialize_message` (autor, cita, reacciones) y los avisos se leían
    en la sesión libre del programador, acotados solo por las claves del mensaje."""
    import asyncio
    from datetime import timedelta

    from app.db import session as modulo_sesion
    from app.db.session import sin_filtro_de_tenant
    from app.models.collaboration import CollaborationMessage
    from app.services.collaboration import _scheduler, messages
    h = {"Authorization": f"Bearer {admin_token}"}
    client.get("/api/v1/collaboration/workspace", headers=h)
    canales = client.get("/api/v1/collaboration/channels", headers=h).json()
    cid = (canales.get("items") if isinstance(canales, dict) else canales)[0]["conversation_id"]
    futuro = (timeutil.utcnow() + timedelta(hours=1)).isoformat()
    mid = client.post("/api/v1/collaboration/messages", headers=h,
                      json={"conversation_id": cid, "body": "programado", "scheduled_for": futuro}).json()["data"]["id"]
    with sin_filtro_de_tenant(db):
        db.get(CollaborationMessage, mid).scheduled_for = timeutil.utcnow() - timedelta(minutes=1)
        db.commit()
    vistos = []
    original = messages._serialize_message

    def _espia(sesion, msg, *a, **k):
        vistos.append((ctx.estado(sesion.info), sesion.info.get("organization_id")))
        return original(sesion, msg, *a, **k)

    monkeypatch.setattr(messages, "_serialize_message", _espia)
    monkeypatch.setattr(modulo_sesion, "SessionLocal", TestSession)
    asyncio.run(_scheduler._tick())
    with sin_filtro_de_tenant(db):
        db.expire_all()
        msg = db.get(CollaborationMessage, mid)
        assert (msg.metadata_json or {}).get("_scheduled_delivered") is True
        org = msg.organization_id
    assert vistos and vistos[0] == (ctx.EMPRESA, org), vistos


# ── Lectura una a una (09-12-2026): salud SAML en `/auth` (ruta de plataforma) ──

def test_la_salud_saml_solo_lista_la_empresa_pedida_aunque_la_sesion_este_libre(db, seed_multitenant):
    """Antes: `get_saml_health` sin filtro; un superadmin en `/auth/saml/health` (sesión libre) veía
    las configuraciones SAML de todas las empresas."""
    from app.db.session import sin_filtro_de_tenant
    from app.models.enterprise import SSOConfig
    from app.services.auth_service.sso import get_saml_health
    with sin_filtro_de_tenant(db):
        db.add_all([SSOConfig(id="sso57-a", organization_id="org-a-test", provider="saml"),
                    SSOConfig(id="sso57-b", organization_id="org-b-test", provider="saml")])
        db.commit()
    s = _sesion_de_sistema()
    try:
        assert [c["id"] for c in get_saml_health(s, "org-a-test")] == ["sso57-a"]
    finally:
        s.close()
