"""Cierres de lo que quedaba abierto en el aislamiento entre empresas (29-11-2026, migración 217).

Docs: docs/seguridad/multitenant.md §6. Un bloque por punto cerrado:

1. Identificadores reclamables: únicos entre empresas al guardarlos (409
   `identificador_ya_reclamado`), prueba de propiedad (correo, bot, proveedor, DNS)
   y enrutado con duplicados («verificado gana»; si no, ninguna) con aviso en pantalla.
2. Bot de Teams: solo por el vínculo `(tenant, aadObjectId)`; nunca por nombre.
3. WebSockets: revalidan cada 30 s que la persona sigue activa y en la empresa del canal.
4. `portal_share`: enlaces con fila, listables y revocables uno a uno, con auditoría.
5. Tokens de BI embebido en tabla (sin recorte a 200), con limpieza por retención.
6. Filas globales antiguas de `app_settings`: asignación idempotente a su empresa.
"""
from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timedelta, timezone

import pytest

from app.core.errores import ErrorDeDominio
from app.db.session import con_empresa
from app.models.enterprise import AuditLog
from app.models.cierres_multitenant import (
    BiEmbedToken, CodigoDeVerificacion, EnlaceDeEstadoDeProyecto, IdentificadorVerificado, VinculoDeBot,
)
from app.models.mfa import Organization
from app.models.settings import AppSetting, IntegrationCredential
from app.models.user import User

ORG_A, ORG_B = "org-a-test", "org-b-test"


def _usuario(db, user_id):
    return db.get(User, user_id)


def _codigo_conocido(db, monkeypatch, codigo="ABCD2345"):
    from app.services import identificadores_reclamables as ident
    monkeypatch.setattr(ident, "nuevo_codigo", lambda longitud=8: codigo)
    return codigo


# ── 1. Identificadores reclamables ───────────────────────────────────────────

def test_EL_HALLAZGO_una_empresa_ya_no_puede_declarar_la_direccion_de_soporte_de_otra(db, seed_multitenant):
    from app.services.settings_service import set_runtime_value
    set_runtime_value(db, "service_desk", "SD_INBOUND_ADDRESS", "soporte@b.example", ORG_B)
    with pytest.raises(ErrorDeDominio) as e:
        set_runtime_value(db, "service_desk", "SD_INBOUND_ADDRESS", "Soporte@B.example ", ORG_A)
    assert e.value.status_code == 409 and e.value.code == "identificador_ya_reclamado"
    # La misma empresa puede volver a guardarlo.
    set_runtime_value(db, "service_desk", "SD_INBOUND_ADDRESS", "soporte@b.example", ORG_B)


@pytest.mark.parametrize("clave,valor_b,valor_a", [
    ("SLACK_TEAM_ID", "T-B", "t-b"),
    ("TEAMS_TENANT_ID", "TEN-B", "ten-b"),
    ("TWILIO_PHONE_NUMBERS", "+34 600 00 00 01, +34600000002", "+34600000002"),
])
def test_los_demas_ajustes_reclamables_tambien_son_unicos(db, seed_multitenant, clave, valor_b, valor_a):
    from app.services.identificadores_reclamables import comprobar_ajuste
    db.add(AppSetting(key=clave, value=valor_b, organization_id=ORG_B))
    db.commit()
    with pytest.raises(ErrorDeDominio) as e:
        comprobar_ajuste(db, clave, valor_a, ORG_A)
    assert e.value.code == "identificador_ya_reclamado"
    comprobar_ajuste(db, clave, valor_a, ORG_B)       # la suya, sí
    comprobar_ajuste(db, clave, valor_a, None)        # una fila global no enruta


def test_numero_de_twilio_en_ajuste_y_en_credencial_es_el_mismo_espacio(db, seed_multitenant):
    from app.services.identificadores_reclamables import comprobar_credencial
    db.add(AppSetting(key="TWILIO_PHONE_NUMBERS", value="+34600000009", organization_id=ORG_B))
    db.commit()
    with pytest.raises(ErrorDeDominio):
        comprobar_credencial(db, "twilio", "from_number", "+34 600 000 009", ORG_A)


def test_el_numero_de_whatsapp_se_comprueba_al_guardar_la_credencial(db, seed_multitenant):
    from app.services.integration_credentials_service import set_credential
    db.add(IntegrationCredential(provider="whatsapp", key="phone_number_id", value="1234567890",
                                 organization_id=ORG_B))
    db.commit()
    with pytest.raises(ErrorDeDominio) as e:
        set_credential(db, "whatsapp", "phone_number_id", "1234567890", ORG_A)
    assert e.value.code == "identificador_ya_reclamado"


def test_el_dominio_propio_del_portal_es_unico(db, seed_multitenant):
    from app.models.white_label import OrgBranding
    from app.services.identificadores_reclamables import comprobar_dominio
    db.add(OrgBranding(organization_id=ORG_B, custom_domain="portal.b.example"))
    db.commit()
    with pytest.raises(ErrorDeDominio):
        comprobar_dominio(db, "PORTAL.b.example.", ORG_A)


def test_verificado_gana_al_guardar_y_al_enrutar(db, seed_multitenant):
    """A ocupó la dirección de B antes de este cambio; B prueba la propiedad: se la queda."""
    from app.services.identificadores_reclamables import comprobar_ajuste
    from app.services.service_desk.inbound_mail import organizacion_por_direccion
    db.add(AppSetting(key="SD_INBOUND_ADDRESS", value="soporte@b.example", organization_id=ORG_A))
    db.commit()
    with pytest.raises(ErrorDeDominio):
        comprobar_ajuste(db, "SD_INBOUND_ADDRESS", "soporte@b.example", ORG_B)
    db.add(IdentificadorVerificado(organization_id=ORG_B, clave="correo_soporte", valor="soporte@b.example",
                                   metodo="correo"))
    db.commit()
    comprobar_ajuste(db, "SD_INBOUND_ADDRESS", "soporte@b.example", ORG_B)   # ya no 409
    db.add(AppSetting(key="SD_INBOUND_ADDRESS", value="soporte@b.example", organization_id=ORG_B))
    db.commit()
    assert organizacion_por_direccion(db, ["soporte@b.example"]) == ORG_B


def test_duplicados_sin_verificar_no_se_entregan_y_la_pantalla_avisa(db, seed_multitenant):
    from app.services.identificadores_reclamables import estado
    from app.services.service_desk.canal_whatsapp import organizacion_del_numero
    from app.services.service_desk.sms_service import organizacion_del_numero_de_twilio
    for org in (ORG_A, ORG_B):
        db.add(IntegrationCredential(provider="whatsapp", key="phone_number_id", value="555", organization_id=org))
        db.add(AppSetting(key="TWILIO_PHONE_NUMBERS", value="+34611111111", organization_id=org))
    db.commit()
    assert organizacion_del_numero(db, "555") is None
    assert organizacion_del_numero_de_twilio(db, "+34611111111") is None
    filas = {e["espacio"]: e for e in estado(db, ORG_A)}
    assert filas["whatsapp_numero"]["en_conflicto"] and filas["whatsapp_numero"]["entrega"] == "ninguna"
    assert filas["twilio_numero"]["en_conflicto"]
    # La pantalla no dice qué otra empresa es.
    assert ORG_B not in str(filas)
    db.add(IdentificadorVerificado(organization_id=ORG_A, clave="whatsapp_numero", valor="555", metodo="proveedor"))
    db.commit()
    assert organizacion_del_numero(db, "555") == ORG_A
    assert {e["espacio"]: e for e in estado(db, ORG_B)}["whatsapp_numero"]["entrega"] == "otra"


def test_workspace_de_slack_duplicado_lo_resuelve_la_verificacion(db, seed_multitenant):
    from app.services.integrations import VinculoAmbiguo, organizacion_del_workspace_de_slack
    for org in (ORG_A, ORG_B):
        db.add(AppSetting(key="SLACK_TEAM_ID", value="T-DOS", organization_id=org))
    db.commit()
    with pytest.raises(VinculoAmbiguo):
        organizacion_del_workspace_de_slack(db, "T-DOS")
    db.add(IdentificadorVerificado(organization_id=ORG_B, clave="slack_workspace", valor="T-DOS", metodo="bot"))
    db.commit()
    assert organizacion_del_workspace_de_slack(db, "T-DOS") == ORG_B


def test_dominio_del_portal_duplicado_no_lleva_a_ninguna(db, seed_multitenant):
    from app.models.white_label import OrgBranding
    from app.services.client_portal_service.autenticacion import empresa_por_codigo_o_host
    for org in (ORG_A, ORG_B):
        db.add(OrgBranding(organization_id=org, custom_domain="pm.compartido.example", is_active=True,
                           enable_portal=True))
    db.commit()
    assert empresa_por_codigo_o_host(db, host="pm.compartido.example") == (None, None)


def test_verificacion_por_correo_con_codigo_de_un_solo_uso(db, seed_multitenant, monkeypatch):
    from app.services import identificadores_reclamables as ident
    enviados = []
    monkeypatch.setattr(ident, "_enviar_codigo_por_correo", lambda d, c: enviados.append((d, c)) or True)
    codigo = _codigo_conocido(db, monkeypatch)
    outsider = _usuario(db, "outsider-test-id")
    with con_empresa(db, ORG_B):
        r = ident.iniciar_verificacion(db, outsider, "correo_soporte", "Soporte@B.example")
        assert r["metodo"] == "correo" and enviados == [("soporte@b.example", codigo)]
        fila = db.query(CodigoDeVerificacion).filter(CodigoDeVerificacion.organization_id == ORG_B).one()
        assert fila.huella == hashlib.sha256(codigo.encode()).hexdigest() and codigo not in (fila.valor or "")
        with pytest.raises(ErrorDeDominio) as e:
            ident.confirmar_codigo(db, outsider, "correo_soporte", "MAL00000")
        assert e.value.code == "codigo_de_verificacion_incorrecto"
        assert ident.confirmar_codigo(db, outsider, "correo_soporte", codigo.lower())["verificado"]
        with pytest.raises(ErrorDeDominio):
            ident.confirmar_codigo(db, outsider, "correo_soporte", codigo)          # ya usado
    assert db.query(IdentificadorVerificado).filter_by(organization_id=ORG_B, clave="correo_soporte",
                                                       valor="soporte@b.example").count() == 1
    acciones = {a for (a,) in db.query(AuditLog.action).filter(AuditLog.resource == "identificador_reclamable")}
    assert {"IDENTIFICADOR_VERIFICACION_INICIADA", "IDENTIFICADOR_VERIFICACION_FALLIDA",
            "IDENTIFICADOR_VERIFICADO"} <= acciones


def test_el_codigo_por_correo_nunca_se_convierte_en_ticket():
    from app.services.service_desk.inbound_mail import CorreoEntrante, es_automatico
    correo = CorreoEntrante(remitente="noreply-no@plataforma.example", nombre="", asunto="x", texto="código",
                            cabeceras={"x-contecflow-verificacion": "1"})
    assert es_automatico(correo)


def test_verificacion_desde_el_bot_exige_el_mismo_valor_firmado(db, seed_multitenant, monkeypatch):
    from app.services import identificadores_reclamables as ident
    codigo = _codigo_conocido(db, monkeypatch, "BOTC0DE2".replace("0", "Q"))
    outsider = _usuario(db, "outsider-test-id")
    with con_empresa(db, ORG_B):
        r = ident.iniciar_verificacion(db, outsider, "slack_workspace", "t-b")
    assert r["orden"] == f"verificar {codigo}"
    # Otro workspace (firmado) con el código robado: no.
    assert ident.confirmar_desde_el_bot(db, "slack_workspace", "T-OTRO", codigo) is None
    assert ident.confirmar_desde_el_bot(db, "slack_workspace", "T-B", codigo) == ORG_B
    assert ident.confirmar_desde_el_bot(db, "slack_workspace", "T-B", codigo) is None   # un solo uso


def test_verificacion_por_dns_y_por_proveedor(db, seed_multitenant, monkeypatch):
    from app.services import identificadores_reclamables as ident
    outsider = _usuario(db, "outsider-test-id")
    with con_empresa(db, ORG_B):
        r = ident.iniciar_verificacion(db, outsider, "dominio_portal", "pm.b.example")
        assert r["registro"] == "_contecflow-verificacion.pm.b.example" and r["valor"].startswith("contecflow-")
        # El testigo depende de la empresa: el de A no vale para B.
        assert ident.testigo_dns(ORG_A, "pm.b.example") != r["valor"]
        monkeypatch.setattr(ident, "_comprobar_con_el_proveedor", lambda db, e, v, o: False)
        with pytest.raises(ErrorDeDominio) as e:
            ident.iniciar_verificacion(db, outsider, "whatsapp_numero", "777")
        assert e.value.code == "identificador_no_es_de_la_cuenta"
        monkeypatch.setattr(ident, "_comprobar_con_el_proveedor", lambda db, e, v, o: True)
        assert ident.iniciar_verificacion(db, outsider, "whatsapp_numero", "777")["verificado"]


def test_la_api_de_identificadores_es_de_quien_administra_integraciones(client, db, seed_multitenant, admin_token):
    from tests.conftest import auth
    r = client.get("/api/v1/identidad-externa/identificadores", headers=auth(admin_token))
    assert r.status_code == 200 and isinstance(r.json()["items"], list)


# ── 2. Bot de Teams: vínculo por persona ─────────────────────────────────────

def _vincular(db, monkeypatch, user_id, org, tenant="ten-b", aad="aad-1", codigo="VINCULA2"):
    from app.services import vinculos_de_bot
    _codigo_conocido(db, monkeypatch, codigo)
    with con_empresa(db, org):
        vinculos_de_bot.generar_codigo(db, _usuario(db, user_id))
    return vinculos_de_bot.vincular_desde_teams(db, tenant, aad, "Nombre Cualquiera", codigo)


def test_EL_HALLAZGO_teams_no_identifica_por_nombre_sino_por_vinculo(db, seed_multitenant, monkeypatch):
    from app.services.vinculos_de_bot import usuario_de_teams
    assert usuario_de_teams(db, "ten-b", "aad-1") is None                       # sin vínculo, nadie
    assert _vincular(db, monkeypatch, "outsider-test-id", ORG_B) == (True, "hecho")
    u = usuario_de_teams(db, "TEN-B", "aad-1")
    assert u is not None and u.id == "outsider-test-id" and u.organization_id == ORG_B
    assert usuario_de_teams(db, "ten-b", "aad-otro") is None                    # otra persona, aunque se llame igual
    assert usuario_de_teams(db, "ten-otro", "aad-1") is None                    # otro tenant
    acciones = {a for (a,) in db.query(AuditLog.action).filter(AuditLog.resource == "vinculo_de_bot")}
    assert {"BOT_VINCULO_CODIGO", "BOT_VINCULO_CREADO"} <= acciones


def test_el_tenant_declarado_por_la_empresa_manda(db, seed_multitenant, monkeypatch):
    db.add(AppSetting(key="TEAMS_TENANT_ID", value="ten-b", organization_id=ORG_B))
    db.commit()
    # 10-12-2026 (PENDIENTE 62): desde el 02-12 los ajustes se leen de una foto por empresa (settings_service/runtime);
    # el alta de empresas de `seed_multitenant` ya la tomó, y escribir la fila a mano no la invalida (el servicio sí).
    from app.services.settings_service import invalidate_cache
    invalidate_cache()
    assert _vincular(db, monkeypatch, "outsider-test-id", ORG_B, tenant="ten-ajeno") == (False, "tenant")
    assert db.query(VinculoDeBot).count() == 0


def test_codigo_caducado_o_reutilizado_no_vincula(db, seed_multitenant, monkeypatch):
    from app.services import vinculos_de_bot
    assert _vincular(db, monkeypatch, "outsider-test-id", ORG_B) == (True, "hecho")
    assert vinculos_de_bot.vincular_desde_teams(db, "ten-b", "aad-2", "x", "VINCULA2") == (False, "codigo")
    _codigo_conocido(db, monkeypatch, "CADUCAD2")
    with con_empresa(db, ORG_B):
        vinculos_de_bot.generar_codigo(db, _usuario(db, "outsider-test-id"))
        fila = db.query(CodigoDeVerificacion).filter(CodigoDeVerificacion.consumed_at.is_(None)).one()
        fila.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    assert vinculos_de_bot.vincular_desde_teams(db, "ten-b", "aad-2", "x", "CADUCAD2") == (False, "codigo")


def test_persona_desactivada_o_fuera_de_la_empresa_deja_de_ser_reconocida(db, seed_multitenant, monkeypatch):
    from app.services.vinculos_de_bot import usuario_de_teams
    _vincular(db, monkeypatch, "outsider-test-id", ORG_B)
    db.get(User, "outsider-test-id").is_active = False
    db.commit()
    assert usuario_de_teams(db, "ten-b", "aad-1") is None


def test_el_receptor_de_teams_pide_vincular_y_vincula(client, db, seed_multitenant, monkeypatch):
    import app.api.v1.endpoints.integrations_hub as hub
    from app.core.config import settings
    monkeypatch.setattr(hub, "_verificar_token_de_teams", lambda request: {})
    monkeypatch.setattr(settings, "TEAMS_BOT_APP_ID", "app-bot", raising=False)
    actividad = {"type": "message", "text": "estado X", "from": {"name": "Outsider User", "aadObjectId": "aad-9"},
                 "channelData": {"tenant": {"id": "ten-b"}}, "conversation": {"id": "c"}}
    r = client.post("/api/v1/integrations-hub/teams/commands", json=actividad)
    assert "vincular" in r.json()["text"]                     # por nombre ya no basta
    _codigo_conocido(db, monkeypatch, "RECEPT2R")
    from app.services import vinculos_de_bot
    with con_empresa(db, ORG_B):
        vinculos_de_bot.generar_codigo(db, _usuario(db, "outsider-test-id"))
    r = client.post("/api/v1/integrations-hub/teams/commands", json={**actividad, "text": "vincular RECEPT2R"})
    assert r.json()["text"].startswith("✅")
    assert db.query(VinculoDeBot).filter_by(external_id="aad-9", organization_id=ORG_B).count() == 1


def test_la_api_de_vinculos_solo_ve_y_quita_lo_suyo(client, db, seed_multitenant, admin_token, monkeypatch):
    from tests.conftest import auth
    _vincular(db, monkeypatch, "outsider-test-id", ORG_B)
    vinculo = db.query(VinculoDeBot).one()
    # El admin es de la empresa A: el vínculo de B no existe para él.
    assert client.delete(f"/api/v1/identidad-externa/teams/vinculos/{vinculo.id}",
                         headers=auth(admin_token)).status_code == 404
    assert client.get("/api/v1/identidad-externa/teams/vinculos", headers=auth(admin_token)).json()["items"] == []
    r = client.post("/api/v1/identidad-externa/teams/codigo", headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["orden"].startswith("vincular ")


def test_la_supresion_rgpd_borra_el_vinculo():
    from app.services.supresion_service import _CREDENCIALES
    assert _CREDENCIALES.search("vinculos_de_bot") and _CREDENCIALES.search("codigos_de_verificacion")


# ── 3. Conexiones abiertas ───────────────────────────────────────────────────

def test_la_revalidacion_corta_al_desactivado_y_al_que_sale_de_la_empresa(db, seed_multitenant):
    from app.services.conexiones_vivas import comprobar_cliente, comprobar_usuario
    assert comprobar_usuario(db, "outsider-test-id", ORG_B)
    assert not comprobar_usuario(db, "outsider-test-id", ORG_A)          # no es de A
    db.get(Organization, ORG_B).is_active = False
    db.commit()
    assert not comprobar_usuario(db, "outsider-test-id", ORG_B)          # empresa desactivada
    db.get(Organization, ORG_B).is_active = True
    db.get(User, "outsider-test-id").is_active = False
    db.commit()
    assert not comprobar_usuario(db, "outsider-test-id", ORG_B)          # persona desactivada
    assert not comprobar_usuario(db, None, ORG_B) and not comprobar_cliente(db, None, ORG_B)


def test_el_vigilante_cierra_el_socket_y_cancela_el_bucle():
    from app.services.conexiones_vivas import CIERRE_SIN_ACCESO, correr_vigilado

    class _Socket:
        cerrado = None

        async def close(self, code=1000, reason=""):
            self.cerrado = code

    socket, vueltas = _Socket(), []

    async def bucle():
        while True:
            vueltas.append(1)
            await asyncio.sleep(0.01)

    async def sin_acceso():
        return False

    asyncio.run(correr_vigilado(socket, bucle(), sin_acceso, segundos=0.03))
    assert socket.cerrado == CIERRE_SIN_ACCESO and vueltas


def test_todos_los_websockets_revalidan():
    """Guardián: cada WebSocket con sesión larga usa el vigilante (o es el chat de colaboración)."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1] / "app" / "api" / "v1" / "endpoints"
    for fichero, minimo in (("ws.py", 4), ("bi_collaboration.py", 1), ("bi_intelligence.py", 1)):
        texto = (raiz / fichero).read_text(encoding="utf-8")
        assert texto.count("usuario_sigue_dentro") + texto.count("cliente_sigue_dentro") >= minimo, fichero


# ── 4. Enlaces públicos de estado de proyecto ────────────────────────────────

def test_EL_HALLAZGO_un_enlace_publico_se_revoca_uno_a_uno(client, db, seed_multitenant):
    from app.services.client_portal_service.facturas import (
        create_public_share_link, list_public_share_links, revoke_public_share_link,
    )
    outsider = _usuario(db, "outsider-test-id")
    with con_empresa(db, ORG_B):
        uno = create_public_share_link("project-b-test", db, outsider)
        dos = create_public_share_link("project-b-test", db, outsider)
        assert {e["id"] for e in list_public_share_links(db)} == {uno["id"], dos["id"]}
    assert client.get(f"/api/v1/portal/view/{uno['token']}").status_code == 200
    with con_empresa(db, ORG_B):
        revoke_public_share_link(db, outsider, uno["id"])
        assert [e["id"] for e in list_public_share_links(db)] == [dos["id"]]
    assert client.get(f"/api/v1/portal/view/{uno['token']}").status_code == 401
    assert client.get(f"/api/v1/portal/view/{dos['token']}").status_code == 200
    acciones = [a for (a,) in db.query(AuditLog.action).filter(AuditLog.resource == "portal_share")]
    assert acciones.count("PORTAL_SHARE_CREATED") == 2 and "PORTAL_SHARE_REVOKED" in acciones


def test_un_token_sin_fila_ya_no_vale(client, db, seed_multitenant):
    from app.services.client_portal_service.autenticacion import create_portal_share_token
    assert client.get(f"/api/v1/portal/view/{create_portal_share_token('project-b-test')}").status_code == 401
    assert client.get(f"/api/v1/portal/view/{create_portal_share_token('project-b-test', jti='no-existe')}"
                      ).status_code == 401


def test_otra_empresa_no_revoca_ni_ve_los_enlaces(db, seed_multitenant):
    from app.services.client_portal_service.facturas import (
        create_public_share_link, list_public_share_links, revoke_public_share_link,
    )
    with con_empresa(db, ORG_B):
        uno = create_public_share_link("project-b-test", db)
    with con_empresa(db, ORG_A):
        assert list_public_share_links(db) == []
        with pytest.raises(ValueError):
            revoke_public_share_link(db, _usuario(db, "admin-test-id"), uno["id"])


# ── 5. Tokens de BI embebido ─────────────────────────────────────────────────

def test_EL_HALLAZGO_revocar_vale_aunque_haya_mas_de_200_tokens(db, seed_multitenant):
    from app.services import bi_embed_service as svc
    with con_empresa(db, ORG_B):
        primero = svc.create_embed_token(db, ORG_B, "u", "panel")
        for _ in range(205):
            svc.create_embed_token(db, ORG_B, "u", "panel")
        assert svc.revoke_embed_token(db, ORG_B, primero["jti"])
        with pytest.raises(ErrorDeDominio) as e:
            svc.validate_embed_token(db, ORG_B, primero["token"])
        assert e.value.code == "oauth_token_revocado"
        assert len(svc.list_embed_tokens(db, ORG_B)) == 205
    assert db.query(BiEmbedToken).filter_by(organization_id=ORG_B).count() == 206


def test_un_token_de_otra_empresa_ni_se_revoca_ni_se_valida(db, seed_multitenant):
    from app.services import bi_embed_service as svc
    with con_empresa(db, ORG_B):
        t = svc.create_embed_token(db, ORG_B, "u", "panel")
    with con_empresa(db, ORG_A):
        assert svc.revoke_embed_token(db, ORG_A, t["jti"]) is False
        with pytest.raises(ErrorDeDominio):
            svc.validate_embed_token(db, ORG_A, t["token"])


def test_la_limpieza_borra_lo_caducado_hace_mas_de_30_dias_y_solo_de_su_empresa(db, seed_multitenant):
    from app.services.caducados_de_seguridad import purgar
    viejo = datetime.now(timezone.utc) - timedelta(days=31)
    reciente = datetime.now(timezone.utc) - timedelta(days=1)
    for org in (ORG_A, ORG_B):
        db.add(BiEmbedToken(organization_id=org, dashboard_id="d", expires_at=viejo))
        db.add(BiEmbedToken(organization_id=org, dashboard_id="d", expires_at=reciente))
        db.add(EnlaceDeEstadoDeProyecto(organization_id=org, project_id="project-b-test", expires_at=viejo))
    db.commit()
    with con_empresa(db, ORG_B):
        r = purgar(db, ORG_B)
        db.commit()
    assert r["bi_embed_tokens"] == 1 and r["enlaces_de_estado_de_proyecto"] == 1
    assert db.query(BiEmbedToken).filter_by(organization_id=ORG_A).count() == 2
    assert db.query(BiEmbedToken).filter_by(organization_id=ORG_B).count() == 1


def test_la_tarea_de_limpieza_esta_programada_y_clasificada():
    from app.worker import celery_app
    tareas = {e["task"] for e in celery_app.conf.beat_schedule.values()}
    assert "app.worker.purgar_caducados_de_seguridad" in tareas


# ── 6. Filas globales antiguas ───────────────────────────────────────────────

def test_las_filas_globales_se_asignan_a_su_empresa_de_forma_idempotente(db, seed_multitenant):
    from tests.conftest import fila_global
    from app.services.filas_globales import asignar, resumen
    with fila_global(db):
        db.add_all([
            AppSetting(key=f"bi.embed.config.{ORG_B}", value="{}"),
            AppSetting(key="report_templates:outsider-test-id", value="[]"),
            AppSetting(key="sd.auto_resolution.config", value="{}"),
            AppSetting(key="sd.auto_resolution.config::global", value="{}"),
            AppSetting(key="bi.embed.config.no-existe", value="{}"),
            AppSetting(key=f"bi.etl.sync_data.ventas.{ORG_A}", value="{}"),
        ])
        db.commit()
    db.add(AppSetting(key=f"bi.etl.sync_data.ventas.{ORG_A}", value="{}", organization_id=ORG_A))
    db.commit()
    informe = asignar(db, aplicar=False)
    por_clave = {f["clave"]: f for f in informe}
    assert por_clave[f"bi.embed.config.{ORG_B}"]["accion"] == "asignada"
    assert por_clave["report_templates:outsider-test-id"]["empresa"] == ORG_B
    assert por_clave["sd.auto_resolution.config"]["accion"] == "no_deducible"
    assert por_clave["sd.auto_resolution.config::global"]["accion"] == "no_deducible"
    assert por_clave["bi.embed.config.no-existe"]["accion"] == "org_inexistente"
    assert por_clave[f"bi.etl.sync_data.ventas.{ORG_A}"]["accion"] == "conflicto"
    # Sin aplicar no cambia nada.
    assert db.query(AppSetting).filter(AppSetting.key == f"bi.embed.config.{ORG_B}",
                                       AppSetting.organization_id.is_(None)).count() == 1
    asignar(db, aplicar=True)
    assert db.query(AppSetting).filter(AppSetting.key == f"bi.embed.config.{ORG_B}").one().organization_id == ORG_B
    segunda = resumen(asignar(db, aplicar=True))
    assert "asignada" not in segunda                     # idempotente
