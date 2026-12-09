"""Grabación con aviso y consentimiento de las llamadas con clientes (24-11-2026, migración 214).

Docs: docs/portal/CHAT_DEL_PORTAL.md §12–13. Se comprueba:

- empresa sin permiso → 409 `portal_grabacion_desactivada` (apagado por defecto);
- consentimiento obligatorio: propuesta del operador, nada se graba hasta que el
  cliente acepta; con consentimiento, «grabando» para los dos lados y evidencia;
- negativa del cliente y retirada del consentimiento (la grabación se para);
- colgar para la grabación;
- aislamiento de empresa y de cliente;
- retención (con bloqueo legal) y RGPD (copia, supresión y bloqueo);
- migración 214, códigos y tipos GRC;
- siembra demo de chats idempotente.

Escenario: el chat en vivo de Soporte de tests/test_chat_en_vivo_completo_2026_11_24.py
(un cliente con sesión del portal y la conversación tomada por el admin).
Escrito sin ejecutar (la prueba general lo corre).
"""
from __future__ import annotations

import pathlib
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from tests.conftest import auth
from tests.test_chat_del_portal_2026_11_24 import _ajuste, almacen, livekit  # noqa: F401
from tests.test_chat_en_vivo_completo_2026_11_24 import _cli, _codigo, _escenario, _ope

RAIZ = pathlib.Path(__file__).resolve().parents[1]
R = "/api/v1/portal-call-recording"


def _llamada_activa(client, token, e):
    r = client.post(f"{_ope(e.conv)}/calls", headers=auth(token), json={"kind": "audio"})
    assert r.status_code == 200, r.text
    call_id = r.json()["data"]["id"]
    assert client.post(f"{_cli(e.conv)}/calls/{call_id}/accept").status_code == 200
    return call_id


def _permitir(db, org, transcripcion=False):
    _ajuste(db, org, "PORTAL_CHAT_RECORDING_ENABLED", "true")
    if transcripcion:
        _ajuste(db, org, "PORTAL_CHAT_TRANSCRIPTION_ENABLED", "true")


def _auditoria(db, accion):
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.action == f"portal_recording.{accion}".upper()).all()


# ── Empresa sin permiso ──────────────────────────────────────────────────────

def test_empresa_sin_permiso_no_deja_proponer(client, admin_token, db, livekit):  # noqa: F811
    e = _escenario(client, admin_token, db, "GR1")
    call_id = _llamada_activa(client, admin_token, e)
    r = client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(admin_token), json={})
    assert r.status_code == 409 and _codigo(r) == "portal_grabacion_desactivada"
    estado = client.get(f"{R}/en_vivo/{call_id}", headers=auth(admin_token)).json()["data"]
    assert estado["recording_enabled"] is False and estado["recording"] is False
    # Transcribir sin el ajuste propio, aunque se permita grabar: 409 propio.
    _permitir(db, e.org)
    r = client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(admin_token), json={"transcribe": True})
    assert r.status_code == 409 and _codigo(r) == "portal_transcripcion_desactivada"


# ── Consentimiento obligatorio ───────────────────────────────────────────────

def test_sin_consentimiento_no_se_graba_y_con_el_si(client, admin_token, db, livekit):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.models.grabacion_con_clientes import PortalCallRecordingConsent
    from app.services.portal_conversation_service import grabacion
    e = _escenario(client, admin_token, db, "GR2")
    _permitir(db, e.org)
    call_id = _llamada_activa(client, admin_token, e)

    r = client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(admin_token), json={})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["open"] is True and r.json()["data"]["recording"] is False
    # Hasta que el cliente consiente, ninguna vía graba.
    with pytest.raises(ErrorDeDominio) as err:
        grabacion.exigir_consentimiento(db, "en_vivo", call_id, e.org)
    assert err.value.code == "portal_grabacion_sin_consentimiento"
    r = client.post(f"{_ope(e.conv)}/calls/{call_id}/recording", headers=auth(admin_token))
    assert r.status_code == 409 and _codigo(r) == "portal_grabacion_sin_consentimiento"

    mio = client.get(f"{R}/portal/en_vivo/{call_id}").json()["data"]
    assert mio["pending_for_me"] is True and mio["my_consent"] == "pending"
    r = client.post(f"{R}/portal/en_vivo/{call_id}/consent", json={"accept": True, "lang": "es"},
                    headers={"User-Agent": "navegador-de-prueba"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["recording"] is True

    # Los dos lados ven «grabando» (y la lista de llamadas, `is_recorded`).
    assert client.get(f"{R}/en_vivo/{call_id}", headers=auth(admin_token)).json()["data"]["recording"] is True
    llamadas = client.get(f"{_ope(e.conv)}/calls", headers=auth(admin_token)).json()["items"]
    assert next(c for c in llamadas if c["id"] == call_id)["is_recorded"] is True

    # Evidencia completa. `exigir_consentimiento` (arriba) cargó la fila en ESTA sesión cuando estaba
    # pendiente; el consentimiento lo escribió la API en otra: se relee de la base.
    db.expire_all()
    fila = db.query(PortalCallRecordingConsent).filter(PortalCallRecordingConsent.call_id == call_id).one()
    assert fila.status == "granted" and fila.client_user_id == e.cliente.id and fila.organization_id == e.org
    assert fila.decided_at is not None and fila.notice_text and len(fila.notice_sha256) == 64
    assert fila.notice_lang == "es" and fila.user_agent == "navegador-de-prueba" and fila.recording_started_at
    evidencia = client.get(f"{R}/en_vivo/{call_id}/evidence", headers=auth(admin_token)).json()["items"]
    assert evidencia[0]["status"] == "granted"
    for accion in ("proposed", "consent_granted", "recording_started", "evidence_viewed"):
        assert _auditoria(db, accion), accion
    # Un cliente no puede proponer: no hay ruta de cliente para ello (405/404), y la de operador exige sesión de equipo.
    assert client.post(f"{R}/portal/en_vivo/{call_id}/propose", json={}).status_code in (404, 405)


def test_el_cliente_dice_que_no(client, admin_token, db, livekit):  # noqa: F811
    from app.models.grabacion_con_clientes import PortalCallRecordingConsent
    e = _escenario(client, admin_token, db, "GR3")
    _permitir(db, e.org)
    call_id = _llamada_activa(client, admin_token, e)
    assert client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(admin_token), json={}).status_code == 200
    r = client.post(f"{R}/portal/en_vivo/{call_id}/consent", json={"accept": False})
    assert r.status_code == 200 and r.json()["data"]["recording"] is False and r.json()["data"]["open"] is False
    assert db.query(PortalCallRecordingConsent).filter(PortalCallRecordingConsent.call_id == call_id).one().status == "denied"
    assert _auditoria(db, "consent_denied")
    # Responder otra vez sin propuesta: 409.
    r = client.post(f"{R}/portal/en_vivo/{call_id}/consent", json={"accept": True})
    assert r.status_code == 409 and _codigo(r) == "portal_grabacion_sin_propuesta"
    # El operador puede volver a proponer: segunda ronda.
    r = client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(admin_token), json={})
    assert r.status_code == 200 and r.json()["data"]["round"] == 2


def test_retirar_el_consentimiento_para_la_grabacion(client, admin_token, db, livekit):  # noqa: F811
    from app.models.grabacion_con_clientes import PortalCallRecordingConsent
    e = _escenario(client, admin_token, db, "GR4")
    _permitir(db, e.org)
    call_id = _llamada_activa(client, admin_token, e)
    client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(admin_token), json={})
    assert client.post(f"{R}/portal/en_vivo/{call_id}/consent", json={"accept": True}).json()["data"]["recording"]
    r = client.post(f"{R}/portal/en_vivo/{call_id}/withdraw")
    assert r.status_code == 200 and r.json()["data"]["recording"] is False
    fila = db.query(PortalCallRecordingConsent).filter(PortalCallRecordingConsent.call_id == call_id).one()
    db.refresh(fila)
    assert fila.status == "withdrawn" and fila.withdrawn_at is not None and fila.recording_ended_at is not None
    assert _auditoria(db, "consent_withdrawn") and _auditoria(db, "recording_stopped")


def test_colgar_para_la_grabacion(client, admin_token, db, livekit):  # noqa: F811
    from app.models.grabacion_con_clientes import PortalCallRecordingConsent
    e = _escenario(client, admin_token, db, "GR5")
    _permitir(db, e.org)
    call_id = _llamada_activa(client, admin_token, e)
    client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(admin_token), json={})
    client.post(f"{R}/portal/en_vivo/{call_id}/consent", json={"accept": True})
    assert client.post(f"{_ope(e.conv)}/calls/{call_id}/end", headers=auth(admin_token)).status_code == 200
    fila = db.query(PortalCallRecordingConsent).filter(PortalCallRecordingConsent.call_id == call_id).one()
    db.refresh(fila)
    assert fila.recording_ended_at is not None


# ── Aislamiento ──────────────────────────────────────────────────────────────

def test_aislamiento_de_empresa_y_de_cliente(client, admin_token, db, livekit):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.services.portal_conversation_service import grabacion
    e = _escenario(client, admin_token, db, "GR6")
    _permitir(db, e.org)
    call_id = _llamada_activa(client, admin_token, e)
    # Otra empresa: la llamada no existe para ella.
    with pytest.raises(ErrorDeDominio) as err:
        grabacion.cargar(db, "en_vivo", call_id, "otra-empresa")
    assert err.value.status_code == 404
    # Otro cliente de la misma empresa: tampoco.
    llamada = grabacion.cargar(db, "en_vivo", call_id, e.org)
    with pytest.raises(ErrorDeDominio) as err:
        grabacion.exigir_acceso_del_cliente(SimpleNamespace(id="otro-cliente", organization_id=e.org), llamada)
    assert err.value.status_code == 404
    # Canal desconocido: 404.
    assert client.get(f"{R}/whatsapp/{call_id}", headers=auth(admin_token)).status_code == 404


# ── Retención y RGPD ─────────────────────────────────────────────────────────

def _consentimiento_antiguo(db, e, call_id, dias=400):
    from app.models.grabacion_con_clientes import PortalCallRecordingConsent
    hace = datetime.now(timezone.utc) - timedelta(days=dias)
    fila = PortalCallRecordingConsent(
        organization_id=e.org, channel="en_vivo", call_id=call_id, conversation_id=e.conv, round=9,
        client_user_id=e.cliente.id, proposed_at=hace, purpose="recording", notice_text="aviso",
        notice_sha256="0" * 64, status="granted", decided_at=hace, recording_started_at=hace, recording_ended_at=hace)
    db.add(fila)
    db.commit()
    return fila.id


def test_retencion_respeta_el_bloqueo_legal(client, admin_token, db, livekit):  # noqa: F811
    from app.models.governance import LegalHold
    from app.models.grabacion_con_clientes import PortalCallRecordingConsent
    from app.services.portal_conversation_service import grabacion
    e = _escenario(client, admin_token, db, "GR7")
    call_id = _llamada_activa(client, admin_token, e)
    retenida = _consentimiento_antiguo(db, e, call_id)
    db.add(LegalHold(organization_id=e.org, case_reference="LIT-214", entity="portal_call_recording_consents",
                     field="call_id", value=call_id, is_active=True))
    db.commit()
    assert grabacion.purgar_caducadas(db, e.org)["consents"] == 0
    assert db.get(PortalCallRecordingConsent, retenida) is not None
    db.query(LegalHold).filter(LegalHold.case_reference == "LIT-214").update({"is_active": False})
    db.commit()
    assert grabacion.purgar_caducadas(db, e.org)["consents"] == 1
    assert db.get(PortalCallRecordingConsent, retenida) is None


def test_rgpd_copia_supresion_y_bloqueo(client, admin_token, db, livekit):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.models.governance import LegalHold
    from app.models.grabacion_con_clientes import PortalCallRecordingConsent
    from app.services.portal_conversation_service import grabacion
    e = _escenario(client, admin_token, db, "GR8")
    call_id = _llamada_activa(client, admin_token, e)
    _consentimiento_antiguo(db, e, call_id, dias=1)
    copia = grabacion.copia_rgpd(db, [e.cliente.id], e.org)["portal_call_recordings"]["consents"]
    assert len(copia) == 1 and copia[0]["call_id"] == call_id
    db.add(LegalHold(organization_id=e.org, case_reference="LIT-RGPD", entity="*", field="client_user_id",
                     value=e.cliente.id, is_active=True))
    db.commit()
    with pytest.raises(ErrorDeDominio) as err:
        grabacion.suprimir_rgpd(db, [e.cliente.id], e.org)
    assert err.value.code == "bloqueo_legal_no_suprimible"
    db.query(LegalHold).filter(LegalHold.case_reference == "LIT-RGPD").update({"is_active": False})
    db.commit()
    assert grabacion.suprimir_rgpd(db, [e.cliente.id], e.org)["consents"] == 1
    db.commit()
    assert db.query(PortalCallRecordingConsent).filter(
        PortalCallRecordingConsent.client_user_id == e.cliente.id).count() == 0


# ── Estructura: migración, códigos, GRC ──────────────────────────────────────

def test_migracion_codigos_y_tipos_grc():
    from app.core import codigos_de_error as cde
    from app.db.bloqueo_legal import TIPOS
    fuente = (RAIZ / "alembic/versions/214_grabacion_con_consentimiento.py").read_text(encoding="utf-8")
    assert 'down_revision = "213_certificaciones_id_semilla"' in fuente
    assert "def downgrade" in fuente and "uq_portal_rec_consent_round" in fuente
    assert "portal_llamada_no_se_graba" not in cde.MENSAJES
    for codigo in ("portal_grabacion_desactivada", "portal_grabacion_sin_consentimiento",
                   "portal_transcripcion_desactivada", "portal_grabacion_sin_propuesta"):
        assert codigo in cde.MENSAJES
        for idioma in ("es", "en", "de", "fr", "it", "pl", "pt", "zh"):
            assert f'"err_srv.{codigo}"' in (RAIZ / f"frontend/src/i18n/portal/{idioma}.ts").read_text(encoding="utf-8")
    for clave in ("portal_call_recording_consents", "collaboration_recordings", "collaboration_transcripts"):
        assert clave in TIPOS
    for idioma in ("es", "en", "zh"):
        texto = (RAIZ / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf-8")
        assert "PORTAL_CHAT_RECORDING_ENABLED:" in texto and "grabacion_acepto:" in texto


# ── Siembra demo ─────────────────────────────────────────────────────────────

def test_siembra_demo_de_chats_idempotente(db, almacen):  # noqa: F811
    import zlib
    from app.db.seed_parts.chats_demo import png_demo, sembrar_chats
    from app.models.collaboration import CollaborationGroupConversation, CollaborationMessage
    from app.models.mfa import Organization
    from app.models.portal_conversations import PortalConversation, PortalConversationMessage
    from app.models.service_desk import ChannelConversation, ChannelMessage
    png = png_demo()
    assert png.startswith(b"\x89PNG\r\n\x1a\n") and b"IHDR" in png and b"IEND" in png
    zlib.decompress(png[png.index(b"IDAT") + 4:png.index(b"IEND") - 8])  # IDAT válido

    org = db.query(Organization).first().id
    primera = sembrar_chats(db, org)
    assert all(primera.values()), primera

    def contar():
        return (db.query(CollaborationGroupConversation).filter_by(organization_id=org).count(),
                db.query(CollaborationMessage).filter_by(organization_id=org).count(),
                db.query(PortalConversation).filter_by(organization_id=org).count(),
                db.query(PortalConversationMessage).filter_by(organization_id=org).count(),
                db.query(ChannelConversation).filter_by(organization_id=org).count(),
                db.query(ChannelMessage).filter_by(organization_id=org).count())

    antes = contar()
    segunda = sembrar_chats(db, org)
    assert not any(segunda.values()) and contar() == antes
    # La formal tiene un mensaje pendiente de aprobación; el chat en vivo, su ticket.
    formal = db.query(PortalConversation).filter_by(organization_id=org, title="Demo · Cambio de alcance (con supervisión)").one()
    assert any(getattr(m.grc_status, "value", m.grc_status) == "pending_review" for m in formal.messages)
    vivo = db.query(ChannelConversation).filter_by(organization_id=org, external_id="demo-livechat-1").one()
    assert vivo.ticket_id and vivo.status == "agent"


def test_resumen_de_la_siembra_de_chats_no_parece_un_fallo():
    """09-12-2026 (PENDIENTE 48): una segunda siembra imprimía cuatro `False`; ahora dice «ya existía»."""
    from app.db.seed_parts.chats_demo import resumen_de_siembra
    claves = ("chat_interno", "chat_del_portal", "conversacion_formal", "chat_en_vivo")
    assert resumen_de_siembra(dict.fromkeys(claves, True)).count("creado") == 4
    segunda = resumen_de_siembra(dict.fromkeys(claves, False))
    assert "False" not in segunda and segunda.startswith("interno: ya existía")
    assert resumen_de_siembra({"omitido": "sin usuarios en la empresa"}) == "omitidos (sin usuarios en la empresa)"
