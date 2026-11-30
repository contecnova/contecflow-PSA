"""Restos del superadmin con empresa elegida y de NexusAssist (30-11-2026).

Docs: docs/seguridad/multitenant.md §7.5 (WebSocket del superadmin, catálogos de fábrica) y
docs/DOCUMENTOS.md §27.4.1 (citas guardadas en el mensaje). Escritos en la ronda; se ejecutan
en la prueba general.
"""
import json

import pytest

from tests.conftest import TestSession, auth

ORG_B = "org-b-restos"
SUPERADMIN = "superadmin-test-id"


@pytest.fixture
def empresa_b(db):
    from app.models.mfa import Organization
    db.add(Organization(id=ORG_B, name="Empresa B (restos)", slug="empresa-b-restos", is_active=True))
    db.commit()
    return ORG_B


def _sesion_de_conexion():
    """Una sesión como la de un WebSocket: creada a mano, con contexto de sistema declarado."""
    from app.db.contexto_de_tenant import declarar_sistema
    s = TestSession()
    declarar_sistema(s, "test: identidad por ticket")
    return s


# ── 1a. WebSocket del superadmin: la empresa elegida o ninguna ───────────────

def test_ws_superadmin_con_empresa_elegida_queda_en_esa_empresa(superadmin_token, empresa_b):
    from app.api.v1.endpoints.ws import usuario_en_su_organizacion_activa
    from app.db.session import publicar_contexto_de_tenant
    from app.models.user import User
    s = _sesion_de_conexion()
    try:
        user = s.get(User, SUPERADMIN)
        usuario_en_su_organizacion_activa(s, user, "1")   # la del ticket, con elección abierta
        publicar_contexto_de_tenant(s, user)
        assert s.info["is_superadmin"] is False
        assert str(s.info["organization_id"]) == "1"
    finally:
        s.close()


def test_ws_superadmin_sin_eleccion_de_esa_empresa_no_ve_nada(superadmin_token, empresa_b):
    from app.api.v1.endpoints.ws import usuario_en_su_organizacion_activa
    from app.db.session import publicar_contexto_de_tenant
    from app.models.user import User
    for org in (ORG_B, None):   # otra empresa sin elección, o sin empresa en el ticket
        s = _sesion_de_conexion()
        try:
            user = s.get(User, SUPERADMIN)
            usuario_en_su_organizacion_activa(s, user, org)
            publicar_contexto_de_tenant(s, user)
            assert s.info["is_superadmin"] is False, "nunca `libre`"
            assert s.info["organization_id"] is None, "ninguna empresa: no devuelve filas"
        finally:
            s.close()


def test_ws_revalidacion_del_superadmin_sigue_la_eleccion(client, superadmin_token, empresa_b):
    from app.services.conexiones_vivas import comprobar_usuario
    s = _sesion_de_conexion()
    try:
        assert comprobar_usuario(s, SUPERADMIN, "1")
        assert not comprobar_usuario(s, SUPERADMIN, ORG_B)
        assert not comprobar_usuario(s, SUPERADMIN, None)
    finally:
        s.close()
    assert client.delete("/api/v1/plataforma/acceso-empresa", headers=auth(superadmin_token)).status_code == 200
    s = _sesion_de_conexion()
    try:
        assert not comprobar_usuario(s, SUPERADMIN, "1"), "al salir, la conexión abierta se cierra"
    finally:
        s.close()


def test_el_token_de_websocket_del_superadmin_lleva_la_empresa_elegida(client, superadmin_token):
    from app.core.security import decode_token
    res = client.get("/api/v1/ws/token", headers=auth(superadmin_token))
    assert res.status_code == 200, res.text
    assert str(decode_token(res.json()["token"]).get("org")) == "1"


def test_el_ticket_de_websocket_sin_empresa_elegida_da_409(client, superadmin_sin_empresa_token):
    res = client.get("/api/v1/ws/ticket", headers=auth(superadmin_sin_empresa_token))
    assert res.status_code == 409 and res.json().get("code") == "empresa_requerida"


# ── 1b. Catálogos de fábrica: globales; los de empresa, en la empresa ────────

def test_los_valores_de_fabrica_de_un_catalogo_comun_son_globales(db, empresa_b):
    from app.models.settings import CustomClientIndustry
    from app.services.settings_service import catalogos_de_clave
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        db.query(CustomClientIndustry).delete()
    db.commit()
    s = TestSession()
    try:
        s.info.update({"organization_id": "1", "is_superadmin": False})   # una empresa (o el superadmin con ella)
        vistos = catalogos_de_clave.listar(s, "client_industries")
        assert vistos and all(v.organization_id is None for v in vistos)
    finally:
        s.close()
    s = TestSession()
    try:
        s.info.update({"organization_id": ORG_B, "is_superadmin": False})
        assert {v.id for v in catalogos_de_clave.listar(s, "client_industries")} == {v.id for v in vistos}
    finally:
        s.close()
    with sin_filtro_de_tenant(db):
        db.expire_all()
        assert db.query(CustomClientIndustry).filter(CustomClientIndustry.organization_id.isnot(None)).count() == 0


def test_los_presets_de_pais_se_siembran_en_la_empresa_y_no_se_duplican(db):
    from app.models.user_cost import CountryEmployerCost
    from app.services.cost_service import cargar_presets_de_pais, seed_country_presets
    if not cargar_presets_de_pais():
        pytest.skip("sin presets de país configurados")
    s = TestSession()
    try:
        s.info.update({"organization_id": "1", "is_superadmin": False})
        primero = seed_country_presets(s, organization_id="1")
        segundo = seed_country_presets(s, organization_id="1")
        assert primero["created"] == primero["total"] and segundo["created"] == 0
        filas = s.query(CountryEmployerCost).all()
        assert filas and all(str(f.organization_id) == "1" for f in filas)
    finally:
        s.close()


# ── 2. NexusAssist: citas guardadas en el mensaje ─────────────────────────────

def test_las_citas_se_guardan_sin_extracto_y_salen_del_historial(db):
    from app.models.ai_chat import AIConversation
    from app.services.ai_chat.conversation_service import get_conversation
    from app.services.ai_chat.core_service import citas_para_guardar, persist_chat_response
    cita = {"n": 1, "fuente": "documento", "fuente_id": "doc-1", "documento_id": "doc-1", "titulo": "Manual",
            "version_id": None, "version": 2, "pagina": 3, "parrafo": None, "hoja": None, "fragmento_id": "f-1",
            "clasificacion": "interno", "enlace": "/documents?doc=doc-1&pagina=3",
            "extracto": "Juan Pérez, DNI 12345678Z", "extracto_retenido": False, "puntuacion": 0.9}
    guardado = json.loads(citas_para_guardar([cita]))
    assert "extracto" not in guardado[0] and guardado[0]["enlace"] == cita["enlace"]
    assert citas_para_guardar([]) is None

    conv = AIConversation(organization_id="1", user_id="admin-test-id", title="t")
    db.add(conv)
    db.commit()
    persist_chat_response(db, conv.id, "admin-test-id", "¿y el manual?", "Mira [1].", 10, citas=[cita])
    mensajes = get_conversation(db, conv.id, "admin-test-id")["messages"]
    respuesta = [m for m in mensajes if m["role"] == "assistant"][0]
    assert respuesta["citas"][0]["n"] == 1 and respuesta["citas"][0]["extracto"] is None
    assert respuesta["citas"][0]["titulo"] == "Manual"


# ── 3. KB del Service Desk: filtro explícito por empresa ─────────────────────

def test_la_semejanza_con_la_kb_solo_mira_la_empresa_indicada(db, empresa_b, monkeypatch):
    from app.models.service_desk import KBArticle, KBStatus
    from app.services.service_desk import incident_intelligence_service as ii
    monkeypatch.setattr(ii, "_EMBEDDINGS_DE_KB", {})
    monkeypatch.setattr(ii, "_embed_text", lambda texto: [1.0, 0.0])
    monkeypatch.setattr(ii, "embedding_de_articulo", lambda articulo: [1.0, 0.0])
    a1 = KBArticle(organization_id="1", number="KB-R1", title="VPN", body="x", status=KBStatus.published)
    ab = KBArticle(organization_id=ORG_B, number="KB-RB", title="VPN", body="x", status=KBStatus.published)
    db.add_all([a1, ab])
    db.commit()
    # La sesión del test es `libre` (sin filtro): el filtro tiene que venir de la función.
    assert ii._get_top_kb_similarity(db, "vpn", organization_id=ORG_B)[1] == ab.id
    assert ii._get_top_kb_similarity(db, "vpn", organization_id="1")[1] == a1.id
    s = _sesion_de_conexion()   # sistema, sin empresa: no compara con la KB de nadie
    try:
        assert ii._get_top_kb_similarity(s, "vpn") == (0.0, None)
    finally:
        s.close()
