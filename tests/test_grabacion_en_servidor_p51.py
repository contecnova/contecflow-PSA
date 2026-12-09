"""PENDIENTE 51 (09-12-2026, migración 286): grabar y transcribir EN EL SERVIDOR las llamadas del portal.

Docs: docs/portal/CHAT_DEL_PORTAL.md §12.1. Con dobles de LiveKit (egress y almacén intermedio) y del STT; la prueba
con un LiveKit real queda para la prueba general (PENDIENTE 62). Se comprueba:

- solo con el consentimiento de todos: nada arranca hasta que el cliente acepta; con la limitación RGPD, 409
  `rgpd_grabacion_limitada` y ninguna grabación;
- el egress sale de las credenciales de la empresa (`livekit_egress`, sin respaldo global); sin ellas, `failed`;
- aviso de LiveKit firmado y verificado (firma, emisor, huella del cuerpo); reenvío una sola vez;
- el fichero queda en el gestor (módulo `grabacion_portal`, clasificación por ajuste) y se borra del intermedio;
- transcripción con el STT de la empresa; D6: lo confidencial solo a un STT local; sin STT local, `no_stt`;
- retirar el consentimiento para el egress; descargas auditadas; cada paso en la cadena de auditoría;
- retención con bloqueo legal y RGPD (copia con la transcripción, supresión, bloqueo);
- migración 286 (cabeza única, ida y vuelta) y cliente Twirp (forma de la petición).
"""
from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import time
from datetime import datetime, timedelta, timezone

import pytest

from tests.conftest import auth
from tests.test_chat_del_portal_2026_11_24 import _ajuste, almacen, livekit  # noqa: F401
from tests.test_chat_en_vivo_completo_2026_11_24 import _cli, _codigo, _escenario, _ope

RAIZ = pathlib.Path(__file__).resolve().parents[1]
R = "/api/v1/portal-call-recording"
W = "/api/v1/webhooks/livekit-egress"
CLAVE, SECRETO = "APIegress", "secreto-del-egress-de-prueba-de-32-caracteres"
AUDIO = b"OggS" + b"\x00" * 200


class EgressDoble:
    """Doble del egress de LiveKit y de su S3 intermedio."""

    def __init__(self, conf):
        self.conf = conf
        self.iniciados, self.parados, self.borrados = [], [], []
        self.objetos: dict[str, bytes] = {}

    def iniciar(self, sala, clave, solo_audio):
        self.iniciados.append((sala, clave, solo_audio))
        self.objetos[clave] = AUDIO
        return f"EG_{len(self.iniciados)}"

    def parar(self, egress_id):
        self.parados.append(egress_id)

    def descargar(self, clave, tope):
        return self.objetos[clave]

    def borrar(self, clave):
        self.borrados.append(clave)
        self.objetos.pop(clave, None)


class SttDoble:
    def __init__(self, nombre, texto):
        self.name, self.texto, self.llamadas = nombre, texto, 0

    def is_available(self):
        return True

    def transcribe(self, datos, nombre, mime, language=None):
        from app.services.stt.base import STTResult
        self.llamadas += 1
        return STTResult(text=self.texto, provider=self.name, language=language)


@pytest.fixture
def egress_doble(monkeypatch):
    from app.services.portal_conversation_service import egress
    conf = egress.ConfigEgress(api_url="https://livekit.ejemplo.test", api_key=CLAVE, api_secret=SECRETO,
                               s3_bucket="intermedio", s3_region="eu", s3_endpoint="", s3_access_key="a",
                               s3_secret_key="b", s3_prefix="grabaciones/", s3_force_path_style=False)
    doble = EgressDoble(conf)
    monkeypatch.setattr(egress, "cliente", lambda db, org: doble)
    monkeypatch.setattr(egress, "config", lambda db, org: conf)
    return doble


@pytest.fixture
def stt(monkeypatch):
    """Dos STT: uno externo (openai) y uno local (whisper_local); la empresa permite los dos."""
    from app.services import stt as fabrica
    from app.services.reuniones import transcripcion
    dobles = {"openai": SttDoble("openai", "texto externo"), "whisper_local": SttDoble("whisper_local", "Hola, soy el cliente.")}
    monkeypatch.setattr(transcripcion, "proveedores_permitidos", lambda db, org: list(dobles))
    monkeypatch.setattr(fabrica, "get_stt_provider", lambda nombre, db=None, org_id=None: dobles[nombre])
    return dobles


def _permitir(db, org, *, servidor=True, transcribir=True, clasificacion=None):
    _ajuste(db, org, "PORTAL_CHAT_RECORDING_ENABLED", "true")
    if transcribir:
        _ajuste(db, org, "PORTAL_CHAT_TRANSCRIPTION_ENABLED", "true")
    if servidor:
        _ajuste(db, org, "PORTAL_CHAT_RECORDING_SERVER_ENABLED", "true")
    if clasificacion:
        _ajuste(db, org, "PORTAL_CHAT_RECORDING_CLASSIFICATION", clasificacion)


def _llamada_activa(client, token, e):
    r = client.post(f"{_ope(e.conv)}/calls", headers=auth(token), json={"kind": "audio"})
    assert r.status_code == 200, r.text
    call_id = r.json()["data"]["id"]
    assert client.post(f"{_cli(e.conv)}/calls/{call_id}/accept").status_code == 200
    return call_id


def _grabando(client, token, e, transcribir=True):
    call_id = _llamada_activa(client, token, e)
    r = client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(token), json={"transcribe": transcribir})
    assert r.status_code == 200, r.text
    r = client.post(f"{R}/portal/en_vivo/{call_id}/consent", json={"accept": True, "lang": "es"})
    assert r.status_code == 200, r.text
    return call_id


def _fila(db, call_id):
    from app.models.grabacion_con_clientes import PortalCallServerRecording as M
    db.expire_all()
    return db.query(M).filter(M.call_id == call_id).one_or_none()


def _firma(cuerpo: bytes, *, clave=CLAVE, secreto=SECRETO, sha=None, exp=None) -> str:
    from app.services.portal_conversation_service import egress
    huella = sha or base64.b64encode(hashlib.sha256(cuerpo).digest()).decode()
    token = egress.firmar(clave, secreto, {"sha256": huella})
    if exp is not None:
        cab, carga, _ = token.split(".")
        datos = json.loads(egress._de_b64url(carga))
        datos["exp"] = exp
        import hmac
        p = egress._b64url(json.dumps(datos).encode())
        s = egress._b64url(hmac.new(secreto.encode(), f"{cab}.{p}".encode(), hashlib.sha256).digest())
        token = f"{cab}.{p}.{s}"
    return token


def _aviso(egress_id, clave, *, evento="egress_ended", estado="EGRESS_COMPLETE", id_aviso=None) -> bytes:
    return json.dumps({"event": evento, "id": id_aviso or f"EV_{egress_id}_{evento}",
                       "egressInfo": {"egressId": egress_id, "roomName": "sala", "status": estado,
                                      "fileResults": [{"filename": clave, "size": len(AUDIO)}]}}).encode()


def _auditoria(db, accion):
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.action == f"portal_recording.{accion}".upper()).all()


# ── Consentimiento de todos y limitación RGPD ────────────────────────────────

def test_sin_consentimiento_no_arranca_y_con_el_graba_en_el_servidor(client, admin_token, db, livekit, egress_doble):  # noqa: F811
    e = _escenario(client, admin_token, db, "SV1")
    _permitir(db, e.org)
    call_id = _llamada_activa(client, admin_token, e)
    client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(admin_token), json={"transcribe": True})
    assert egress_doble.iniciados == [] and _fila(db, call_id) is None
    r = client.post(f"{R}/portal/en_vivo/{call_id}/consent", json={"accept": True, "lang": "es"})
    assert r.status_code == 200 and r.json()["data"]["recording"] is True
    # El cliente ve «grabando» pero no el estado técnico; el operador, sí.
    assert r.json()["data"]["server_recording"] is None
    fila = _fila(db, call_id)
    assert fila.status == "active" and fila.egress_id == "EG_1" and fila.organization_id == e.org
    sala, clave, solo_audio = egress_doble.iniciados[0]
    assert sala.endswith(call_id) and clave == f"grabaciones/{e.org}/{fila.id}.ogg" and solo_audio is True
    estado = client.get(f"{R}/en_vivo/{call_id}", headers=auth(admin_token)).json()["data"]
    assert estado["server_recording_enabled"] is True and estado["server_recording"]["status"] == "active"
    assert _auditoria(db, "server_recording_started")


def test_cliente_con_el_tratamiento_limitado_no_se_graba(client, admin_token, db, livekit, egress_doble):  # noqa: F811
    from app.models.cab import RgpdLimitacion
    from app.models.grabacion_con_clientes import PortalCallRecordingConsent
    e = _escenario(client, admin_token, db, "SV2")
    _permitir(db, e.org)
    call_id = _llamada_activa(client, admin_token, e)
    assert client.post(f"{R}/en_vivo/{call_id}/propose", headers=auth(admin_token), json={}).status_code == 200
    db.add(RgpdLimitacion(organization_id=e.org, subject_email=e.cliente.email, motivo="art. 18"))
    db.commit()
    r = client.post(f"{R}/portal/en_vivo/{call_id}/consent", json={"accept": True})
    assert r.status_code == 409 and _codigo(r) == "rgpd_grabacion_limitada"
    assert egress_doble.iniciados == [] and _fila(db, call_id) is None
    db.expire_all()
    assert db.query(PortalCallRecordingConsent).filter(PortalCallRecordingConsent.call_id == call_id).one().status \
        == "pending"


def test_sin_credenciales_la_fila_queda_fallida_y_el_consentimiento_vale(client, admin_token, db, livekit):  # noqa: F811
    e = _escenario(client, admin_token, db, "SV3")
    _permitir(db, e.org)
    call_id = _grabando(client, admin_token, e)
    fila = _fila(db, call_id)
    assert fila.status == "failed" and fila.error_code == "portal_grabacion_servidor_sin_configurar"
    assert _auditoria(db, "server_recording_failed")


def test_apagado_por_defecto_no_toca_el_servidor(client, admin_token, db, livekit, egress_doble):  # noqa: F811
    e = _escenario(client, admin_token, db, "SV4")
    _permitir(db, e.org, servidor=False)
    call_id = _grabando(client, admin_token, e)
    assert egress_doble.iniciados == [] and _fila(db, call_id) is None


# ── Aviso firmado, gestor documental y transcripción (D6) ────────────────────

def test_aviso_firmado_guarda_en_el_gestor_y_transcribe_en_local(client, admin_token, db, livekit, egress_doble, stt):  # noqa: F811
    from app.services.documentos import adjuntos
    from app.services.documentos.servicio import clasificacion_efectiva
    e = _escenario(client, admin_token, db, "SV5")
    _permitir(db, e.org)
    call_id = _grabando(client, admin_token, e)
    fila = _fila(db, call_id)
    clave = egress_doble.iniciados[0][1]
    cuerpo = _aviso(fila.egress_id, clave)

    # Sin firma, con firma de otra clave o con el cuerpo cambiado: 401 y nada cambia.
    assert client.post(f"{W}/{e.org}", content=cuerpo).status_code == 401
    assert client.post(f"{W}/{e.org}", content=cuerpo,
                       headers={"Authorization": _firma(cuerpo, secreto="otro-secreto")}).status_code == 401
    assert client.post(f"{W}/{e.org}", content=cuerpo + b" ",
                       headers={"Authorization": _firma(cuerpo)}).status_code == 401
    assert client.post(f"{W}/{e.org}", content=cuerpo,
                       headers={"Authorization": _firma(cuerpo, exp=int(time.time()) - 3600)}).status_code == 401
    assert _fila(db, call_id).status == "active"

    r = client.post(f"{W}/{e.org}", content=cuerpo, headers={"Authorization": _firma(cuerpo)})
    assert r.status_code == 200, r.text
    fila = _fila(db, call_id)
    assert fila.status == "stored" and egress_doble.borrados == [clave]
    doc = adjuntos.uno(db, "grabacion_portal", fila.recording_document_id, e.org)
    assert doc is not None and doc.modulo == "grabacion_portal" and clasificacion_efectiva(db, doc) == "confidencial"
    assert adjuntos.leer(adjuntos.cabeza(doc)) == AUDIO
    assert adjuntos.cabeza(doc).huella == hashlib.sha256(AUDIO).hexdigest()
    # D6: confidencial por encima del tope de IA externa («interno») → solo el STT local.
    assert fila.transcript_status == "done" and fila.transcript_local is True
    assert stt["openai"].llamadas == 0 and stt["whisper_local"].llamadas == 1
    tdoc = adjuntos.uno(db, "grabacion_portal", fila.transcript_document_id, e.org)
    assert adjuntos.leer(adjuntos.cabeza(tdoc)).decode() == "Hola, soy el cliente."
    for accion in ("server_recording_stored", "server_transcript_done"):
        assert _auditoria(db, accion), accion

    # Reenvío del mismo aviso: no se procesa otra vez.
    r = client.post(f"{W}/{e.org}", content=cuerpo, headers={"Authorization": _firma(cuerpo)})
    assert r.status_code == 200 and r.json().get("duplicate") is True

    # Descargas del operador (auditadas) y la transcripción por la ruta de siempre.
    lista = client.get(f"{R}/en_vivo/{call_id}/server-recordings", headers=auth(admin_token)).json()["items"]
    assert lista[0]["has_audio"] and lista[0]["has_transcript"] and "egress_id" not in lista[0]
    r = client.get(f"{R}/en_vivo/{call_id}/server-recordings/{fila.id}/audio", headers=auth(admin_token))
    assert r.status_code == 200 and r.content == AUDIO
    r = client.get(f"{R}/en_vivo/{call_id}/server-recordings/{fila.id}/transcript", headers=auth(admin_token))
    assert r.status_code == 200 and r.content.decode() == "Hola, soy el cliente."
    r = client.get(f"{R}/en_vivo/{call_id}/transcript", headers=auth(admin_token))
    assert r.status_code == 200 and "Hola" in r.text
    assert _auditoria(db, "server_recording_downloaded") and _auditoria(db, "server_transcript_downloaded")
    # Otra empresa no ve la grabación.
    assert client.get(f"{W}/otra-empresa").status_code in (404, 405)
    r = client.post(f"{W}/no-existe", content=cuerpo, headers={"Authorization": _firma(cuerpo)})
    assert r.status_code == 404


def test_interno_puede_ir_al_stt_externo_permitido(client, admin_token, db, livekit, egress_doble, stt):  # noqa: F811
    e = _escenario(client, admin_token, db, "SV6")
    _permitir(db, e.org, clasificacion="interno")
    call_id = _grabando(client, admin_token, e)
    fila = _fila(db, call_id)
    cuerpo = _aviso(fila.egress_id, egress_doble.iniciados[0][1])
    assert client.post(f"{W}/{e.org}", content=cuerpo, headers={"Authorization": _firma(cuerpo)}).status_code == 200
    fila = _fila(db, call_id)
    assert fila.transcript_status == "done" and fila.transcript_local is False and stt["openai"].llamadas == 1


def test_confidencial_sin_stt_local_no_sale_fuera(client, admin_token, db, livekit, egress_doble, stt, monkeypatch):  # noqa: F811
    from app.services.reuniones import transcripcion
    from app.services.portal_conversation_service import grabacion_en_servidor
    monkeypatch.setattr(transcripcion, "proveedores_permitidos", lambda db, org: ["openai"])
    e = _escenario(client, admin_token, db, "SV7")
    _permitir(db, e.org)
    call_id = _grabando(client, admin_token, e)
    fila = _fila(db, call_id)
    cuerpo = _aviso(fila.egress_id, egress_doble.iniciados[0][1])
    assert client.post(f"{W}/{e.org}", content=cuerpo, headers={"Authorization": _firma(cuerpo)}).status_code == 200
    fila = _fila(db, call_id)
    assert fila.status == "stored" and fila.transcript_status == "no_stt" and stt["openai"].llamadas == 0
    assert _auditoria(db, "server_transcript_no_stt")
    # La pasada periódica lo reintenta cuando hay STT local.
    monkeypatch.setattr(transcripcion, "proveedores_permitidos", lambda db, org: ["openai", "whisper_local"])
    assert grabacion_en_servidor.transcribir_pendientes(db, e.org) == {"done": 1}
    assert _fila(db, call_id).transcript_local is True


def test_egress_fallido_queda_anotado(client, admin_token, db, livekit, egress_doble):  # noqa: F811
    e = _escenario(client, admin_token, db, "SV8")
    _permitir(db, e.org, transcribir=False)
    call_id = _grabando(client, admin_token, e, transcribir=False)
    fila = _fila(db, call_id)
    cuerpo = _aviso(fila.egress_id, egress_doble.iniciados[0][1], estado="EGRESS_FAILED")
    assert client.post(f"{W}/{e.org}", content=cuerpo, headers={"Authorization": _firma(cuerpo)}).status_code == 200
    fila = _fila(db, call_id)
    assert fila.status == "failed" and fila.error_code == "portal_grabacion_egress_fallo"
    assert fila.recording_document_id is None


# ── Parar al retirar el consentimiento ───────────────────────────────────────

def test_retirar_el_consentimiento_para_el_egress(client, admin_token, db, livekit, egress_doble):  # noqa: F811
    e = _escenario(client, admin_token, db, "SV9")
    _permitir(db, e.org)
    call_id = _grabando(client, admin_token, e)
    r = client.post(f"{R}/portal/en_vivo/{call_id}/withdraw")
    assert r.status_code == 200 and r.json()["data"]["recording"] is False
    fila = _fila(db, call_id)
    assert egress_doble.parados == ["EG_1"] and fila.status == "ending" and fila.stop_reason == "consent_withdrawn"
    assert _auditoria(db, "server_recording_stop_requested")


def test_colgar_para_el_egress(client, admin_token, db, livekit, egress_doble):  # noqa: F811
    e = _escenario(client, admin_token, db, "SV10")
    _permitir(db, e.org)
    call_id = _grabando(client, admin_token, e)
    assert client.post(f"{_ope(e.conv)}/calls/{call_id}/end", headers=auth(admin_token)).status_code == 200
    assert egress_doble.parados == ["EG_1"] and _fila(db, call_id).stop_reason == "call_ended"


# ── Retención y RGPD ─────────────────────────────────────────────────────────

def _guardada(client, token, db, e, egress_doble):
    call_id = _grabando(client, token, e)
    fila = _fila(db, call_id)
    cuerpo = _aviso(fila.egress_id, egress_doble.iniciados[-1][1])
    assert client.post(f"{W}/{e.org}", content=cuerpo, headers={"Authorization": _firma(cuerpo)}).status_code == 200
    return call_id, _fila(db, call_id)


def test_rgpd_copia_supresion_y_bloqueo(client, admin_token, db, livekit, egress_doble, stt):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.models.documents import Document
    from app.models.governance import LegalHold
    from app.models.grabacion_con_clientes import PortalCallServerRecording
    from app.services.portal_conversation_service import grabacion
    e = _escenario(client, admin_token, db, "SV11")
    _permitir(db, e.org)
    _, fila = _guardada(client, admin_token, db, e, egress_doble)
    copia = grabacion.copia_rgpd(db, [e.cliente.id], e.org)["portal_call_recordings"]["server_recordings"]
    assert len(copia) == 1 and copia[0]["transcript"] == "Hola, soy el cliente."
    assert copia[0]["audio"]["sha256"] == hashlib.sha256(AUDIO).hexdigest()
    db.add(LegalHold(organization_id=e.org, case_reference="LIT-51", entity="portal_call_server_recordings",
                     field="server_recording_id", value=fila.id, is_active=True))
    db.commit()
    with pytest.raises(ErrorDeDominio) as err:
        grabacion.suprimir_rgpd(db, [e.cliente.id], e.org)
    assert err.value.code == "bloqueo_legal_no_suprimible"
    db.rollback()
    db.query(LegalHold).filter(LegalHold.case_reference == "LIT-51").update({"is_active": False})
    db.commit()
    hecho = grabacion.suprimir_rgpd(db, [e.cliente.id], e.org)
    db.commit()
    assert hecho["server_recordings"] == 1 and hecho["server_documents"] == 2
    assert db.get(PortalCallServerRecording, fila.id) is None
    assert db.query(Document).filter(Document.modulo == "grabacion_portal", Document.organization_id == e.org).count() == 0


def test_retencion_respeta_el_bloqueo_legal(client, admin_token, db, livekit, egress_doble, stt):  # noqa: F811
    from app.models.governance import LegalHold
    from app.models.grabacion_con_clientes import PortalCallServerRecording
    from app.services.portal_conversation_service import grabacion
    e = _escenario(client, admin_token, db, "SV12")
    _permitir(db, e.org)
    call_id, fila = _guardada(client, admin_token, db, e, egress_doble)
    db.query(PortalCallServerRecording).filter(PortalCallServerRecording.id == fila.id).update(
        {"ended_at": datetime.now(timezone.utc) - timedelta(days=400)})
    db.add(LegalHold(organization_id=e.org, case_reference="LIT-51R", entity="portal_call_server_recordings",
                     field="call_id", value=call_id, is_active=True))
    db.commit()
    informe = grabacion.purgar_caducadas(db, e.org)
    assert informe["server_audio"] == 0 and informe["server_transcripts"] == 0
    db.query(LegalHold).filter(LegalHold.case_reference == "LIT-51R").update({"is_active": False})
    db.commit()
    informe = grabacion.purgar_caducadas(db, e.org)
    assert informe["server_audio"] == 1 and informe["server_transcripts"] == 1
    fila = _fila(db, call_id)
    assert fila.recording_document_id is None and fila.transcript_document_id is None


# ── Credenciales, firma, cliente Twirp y migración ───────────────────────────

def test_credenciales_por_empresa_sin_respaldo_global(db):
    from app.models.mfa import Organization
    from app.services import integration_credentials_service as cred
    from app.services.portal_conversation_service import egress
    assert "livekit_egress" in cred.PROVIDER_REGISTRY and cred._sin_respaldo_global("livekit_egress")
    assert cred.es_campo_secreto("livekit_egress", "api_secret") and cred.es_campo_secreto("livekit_egress",
                                                                                          "s3_secret_key")
    org = db.query(Organization).first().id
    cred.set_credential(db, "livekit_egress", "s3_bucket", "global", None)
    assert egress.config(db, org).s3_bucket == ""          # la fila global no vale para una empresa
    for clave, valor in (("api_url", "https://lk.ejemplo.test"), ("api_key", "K"), ("api_secret", "S"),
                         ("s3_bucket", "b"), ("s3_access_key", "a"), ("s3_secret_key", "s")):
        cred.set_credential(db, "livekit_egress", clave, valor, org)
    cred.invalidate_cache("livekit_egress")
    conf = egress.config(db, org)
    assert conf.completa and conf.api_url == "https://lk.ejemplo.test" and conf.s3_bucket == "b"


def test_verificar_aviso():
    from app.services.portal_conversation_service import egress
    conf = egress.ConfigEgress("https://x", CLAVE, SECRETO, "b", "", "", "a", "s", "", False)
    cuerpo = _aviso("EG_9", "k")
    assert egress.leer_aviso(egress.verificar_aviso(conf, {"Authorization": _firma(cuerpo)}, cuerpo))["egress_id"] \
        == "EG_9"
    for malas in ({"Authorization": _firma(cuerpo, clave="otra")}, {"Authorization": _firma(cuerpo, sha="x")}, {}):
        with pytest.raises(egress.EgressFallo):
            egress.verificar_aviso(conf, malas, cuerpo)


def test_cliente_twirp_forma_de_la_peticion(monkeypatch, db):
    from app.core import outbound_url
    from app.services.portal_conversation_service import egress
    vistas = []

    class Resp:
        status_code = 200

        def json(self):
            return {"egressId": "EG_T"}

    class Http:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json=None, headers=None):
            vistas.append((url, json, headers))
            return Resp()

    monkeypatch.setattr(outbound_url, "cliente_httpx", lambda **kw: Http())
    conf = egress.ConfigEgress("https://lk.ejemplo.test", CLAVE, SECRETO, "b", "eu", "", "a", "s", "p/", True)
    assert egress.ClienteEgress(db, conf).iniciar("contec-1", "p/x.ogg", True) == "EG_T"
    url, cuerpo, cabeceras = vistas[0]
    assert url == "https://lk.ejemplo.test/twirp/livekit.Egress/StartRoomCompositeEgress"
    assert cuerpo["room_name"] == "contec-1" and cuerpo["audio_only"] is True
    salida = cuerpo["file_outputs"][0]
    assert salida["file_type"] == "OGG" and salida["filepath"] == "p/x.ogg" and salida["s3"]["bucket"] == "b"
    carga = json.loads(egress._de_b64url(cabeceras["Authorization"].split()[1].split(".")[1]))
    assert carga["iss"] == CLAVE and carga["video"] == {"roomRecord": True}


def test_migracion_286_cabeza_unica_y_estructura():
    import re
    fuente = (RAIZ / "alembic/versions/286_grabacion_de_llamadas_en_el_servidor.py").read_text(encoding="utf-8")
    assert "def downgrade" in fuente and "portal_call_server_recordings" in fuente
    revisiones, bajadas = set(), set()
    for p in (RAIZ / "alembic/versions").glob("*.py"):
        s = p.read_text(encoding="utf-8")
        r = re.search(r'^revision\s*(?::\s*str)?\s*=\s*["\']([^"\']+)', s, re.M)
        d = re.search(r"^down_revision[^=]*=\s*(.+)$", s, re.M)
        if r:
            revisiones.add(r.group(1))
        if d:
            bajadas.update(re.findall(r"[\"']([^\"']+)[\"']", d.group(1)))
    assert len(revisiones - bajadas) == 1, revisiones - bajadas      # una sola cabeza
    assert re.search(r'^down_revision = "([^"]+)"', fuente, re.M).group(1) in revisiones


def test_migracion_286_ida_y_vuelta(tmp_path, monkeypatch):
    import importlib.util
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    with motor.begin() as c:
        c.exec_driver_sql("CREATE TABLE organizations (id VARCHAR(36) PRIMARY KEY)")
        c.exec_driver_sql("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)")
        c.exec_driver_sql("CREATE TABLE documents (id VARCHAR(36) PRIMARY KEY)")
    spec = importlib.util.spec_from_file_location(
        "m286", RAIZ / "alembic/versions/286_grabacion_de_llamadas_en_el_servidor.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for paso in (m.upgrade, m.upgrade, m.downgrade, m.downgrade, m.upgrade):
        with motor.begin() as c:
            ctx = MigrationContext.configure(c)
            monkeypatch.setattr(m, "op", Operations(ctx))
            paso()
        tablas = sa.inspect(motor).get_table_names()
        assert ("portal_call_server_recordings" in tablas) == (paso is m.upgrade)


def test_codigos_textos_y_modulo_declarados():
    from app.core import codigos_de_error as cde
    from app.db.bloqueo_legal import TIPOS
    from app.services.documentos.adjuntos import MODULOS
    from app.services.textos_de_salida import TEXTOS
    for codigo in ("portal_grabacion_servidor_sin_configurar", "portal_grabacion_egress_fallo",
                   "portal_grabacion_firma_no_valida", "portal_grabacion_demasiado_grande"):
        assert codigo in cde.MENSAJES_DEL_OPERADOR
        for idioma in ("es", "en", "zh"):
            assert f"{codigo}:" in (RAIZ / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf-8")
    assert TIPOS["portal_call_server_recordings"].modulo == "grabacion_portal" == MODULOS["grabacion_portal"].clave
    assert MODULOS["grabacion_portal"].tipo_legal == "portal_call_server_recordings"
    for clave in ("documentos.grabacion_portal.audio", "documentos.grabacion_portal.transcripcion"):
        assert set(TEXTOS[clave]) == {"es", "en", "zh"}
