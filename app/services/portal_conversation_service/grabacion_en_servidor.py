"""Grabación y transcripción EN EL SERVIDOR de las llamadas del portal (PENDIENTE 51, 09-12-2026, migración 286).

Docs: docs/portal/CHAT_DEL_PORTAL.md §12.1. Se engancha a `grabacion.py` (consentimiento) sin cambiar sus reglas:

1. **Solo con el consentimiento de todos**: `iniciar` se llama desde `grabacion._iniciar`, que solo corre cuando
   TODOS los clientes de la ronda han dicho que sí. Antes se vuelve a mirar la limitación RGPD de cada cliente
   (`rgpd_tratamiento`, finalidad `grabacion`): limitado → 409 `rgpd_grabacion_limitada` y no se graba nada.
2. **Activable por empresa** (`PORTAL_CHAT_RECORDING_SERVER_ENABLED`, apagado) y **egress de LiveKit de la empresa**
   (`egress.py`: credenciales `livekit_egress`, nunca en código). Sin credenciales, la ronda graba el consentimiento
   como siempre y la fila queda `failed` con `portal_grabacion_servidor_sin_configurar` (visible al operador).
3. **Parar** (`parar`): al retirar un cliente el consentimiento, al parar el operador o al colgar → `StopEgress`.
4. **Aviso firmado de LiveKit** (`procesar_aviso`, ruta anónima `/webhooks/livekit-egress/{empresa}`): JWT HS256
   con la pareja de la empresa y la huella del cuerpo; sin firma buena, 401 y no se toca nada. Reenvíos: una vez
   (`webhooks_entrantes.procesar_de_proveedor`, D-17).
5. **Almacenamiento de la empresa**: el fichero se descarga del almacén intermedio del egress, se guarda como
   documento del gestor del módulo `grabacion_portal` (clasificación `PORTAL_CHAT_RECORDING_CLASSIFICATION`, tipo de
   sistema, retención y bloqueo legal `portal_call_server_recordings`) y se borra del intermedio.
6. **Transcripción** (si la ronda la consintió y la empresa la permite): STT de la empresa
   (`reuniones.transcripcion.transcribir`: locales siempre, externos solo con contrato). D6: si la clasificación
   pasa de `CONOCIMIENTO_MAX_CLASIF_EXTERNA`, solo STT local; sin STT permitido, `no_stt` (se reintenta en la
   pasada `documentos-transcribir`). El texto es otro documento del gestor con la misma clasificación.
7. **GRC**: cada paso en la cadena de auditoría (`portal_recording.server_*`, recurso `portal_call_recording`);
   descargas auditadas con la marca de agua del gestor; copia y supresión RGPD (`copia_rgpd`, `suprimir_rgpd`) con
   el bloqueo legal por delante; retención por días del grupo `portal_chat` (`vencidas`, desde
   `grabacion.purgar_caducadas`).
"""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import ErrorConCodigo, error
from app.models.grabacion_con_clientes import PortalCallRecordingConsent, PortalCallServerRecording
from app.services.portal_conversation_service import ajustes as _ajustes
from app.services.portal_conversation_service import egress

log = logging.getLogger(__name__)

MODULO = "grabacion_portal"
TIPO_LEGAL = "portal_call_server_recordings"
#: Entidad del enlace documento → fila (ficha dueña del documento de módulo).
ENTIDAD = "portal_call_recording"
#: Estados de LiveKit que acaban sin fichero válido.
_ESTADOS_FALLIDOS = ("EGRESS_FAILED", "EGRESS_ABORTED", "4", "5")  # nombre o número del enum de LiveKit
_VIVAS = ("starting", "active")
MB = 1024 * 1024


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _auditar(db: Session, fila: PortalCallServerRecording, accion: str, *, usuario=None,
             datos: Optional[dict] = None) -> None:
    from app.services.audit import audit_log
    meta = {"channel": fila.channel, "call_id": fila.call_id, "conversation_id": fila.conversation_id,
            "round": fila.round, "server_recording_id": fila.id, **(datos or {})}
    entrada = audit_log(db, usuario, f"portal_recording.{accion}", "portal_call_recording", fila.call_id,
                        fila.channel, metadata=meta)
    entrada.organization_id = fila.organization_id


def de_la_ronda(db: Session, llamada, ronda: int) -> Optional[PortalCallServerRecording]:
    M = PortalCallServerRecording
    return db.query(M).filter(M.organization_id == llamada.organization_id, M.channel == llamada.canal,
                              M.call_id == llamada.id, M.round == ronda).first()


# ── Inicio y parada (desde `grabacion.py`) ───────────────────────────────────

def iniciar(db: Session, llamada, filas: list) -> Optional[PortalCallServerRecording]:
    """Todos consintieron: pide al egress de la empresa grabar la sala. No confirma.

    409 `rgpd_grabacion_limitada` si algún cliente tiene limitado el tratamiento (no se graba nada). Un fallo de
    LiveKit no deshace el consentimiento: la fila queda `failed` con su código y queda en la auditoría.
    """
    aj = _ajustes.leer(db, llamada.organization_id)
    if not aj.grabacion_en_servidor:
        return None
    from app.services.portal_conversation_service.grabacion import _exigir_clientes_sin_limitacion
    _exigir_clientes_sin_limitacion(db, llamada)
    ronda = filas[0].round
    fila = de_la_ronda(db, llamada, ronda)
    if fila is not None:
        return fila
    fila = PortalCallServerRecording(
        organization_id=llamada.organization_id, channel=llamada.canal, call_id=llamada.id,
        conversation_id=llamada.conversation_id, round=ronda, room=getattr(llamada.obj, "livekit_room", "") or "",
        purpose=filas[0].purpose, requested_by_user_id=filas[0].proposed_by_user_id, status="starting",
        transcript_status="none", transcript_attempts=0)
    db.add(fila)
    db.flush()
    try:
        cliente = egress.cliente(db, llamada.organization_id)
        extension = "ogg" if aj.solo_audio else "mp4"
        clave = f"{cliente.conf.s3_prefix}{llamada.organization_id}/{fila.id}.{extension}"
        fila.egress_id = cliente.iniciar(fila.room, clave, aj.solo_audio)
        fila.status, fila.started_at = "active", _ahora()
        _auditar(db, fila, "server_recording_started", datos={"egress_id": fila.egress_id,
                                                               "audio_only": aj.solo_audio})
    except ErrorConCodigo as exc:
        fila.status, fila.error_code = "failed", exc.codigo[:80]
        _auditar(db, fila, "server_recording_failed", datos={"error": exc.codigo, "step": "start"})
        log.warning("grabación en el servidor: no arrancó %s/%s: %s", llamada.canal, llamada.id, exc.codigo)
    return fila


def parar(db: Session, llamada, ronda: int, *, motivo: str, usuario=None) -> None:
    """Pide al egress parar (retirada del consentimiento, operador o colgar). No confirma; nunca lanza."""
    fila = de_la_ronda(db, llamada, ronda)
    if fila is None or fila.status not in _VIVAS:
        return
    fila.stop_requested_at, fila.stop_reason = _ahora(), motivo[:40]
    datos: dict = {"reason": motivo, "egress_id": fila.egress_id}
    if fila.egress_id:
        try:
            egress.cliente(db, fila.organization_id).parar(fila.egress_id)
        except ErrorConCodigo as exc:
            datos["error"] = exc.codigo
            log.warning("grabación en el servidor: StopEgress falló %s: %s", fila.egress_id, exc.codigo)
    fila.status = "ending"
    _auditar(db, fila, "server_recording_stop_requested", usuario=usuario, datos=datos)


# ── Aviso firmado de LiveKit ─────────────────────────────────────────────────

def _empresa(db: Session, org: str) -> str:
    from app.db.session import sin_filtro_de_tenant
    from app.models.mfa import Organization
    with sin_filtro_de_tenant(db):
        o = db.get(Organization, org)
    if o is None or not o.is_active:
        raise error(404, "no_encontrado", que="empresa", detail="Empresa no encontrada")
    return o.id


def procesar_aviso(db: Session, org: str, cabeceras: dict, cuerpo: bytes) -> dict:
    """Aviso de LiveKit para la empresa de la ruta: se verifica con SUS credenciales y se aplica en su contexto."""
    from app.services.service_desk.ticket_events import como_organizacion
    from app.services.webhooks_entrantes import procesar_de_proveedor
    org = _empresa(db, org)
    with como_organizacion(db, org):
        try:
            aviso = egress.verificar_aviso(egress.config(db, org), cabeceras, cuerpo)
        except egress.EgressFallo:
            raise error(401, "portal_grabacion_firma_no_valida")
        datos = egress.leer_aviso(aviso)
        resultado = procesar_de_proveedor(db, proveedor=egress.PROVEEDOR, organization_id=org, evento=datos["evento"],
                                          id_externo=datos["id"], cuerpo=cuerpo, cabeceras=cabeceras,
                                          funcion=lambda: aplicar(db, org, datos))
    return {"status": "ok", **(resultado or {"duplicate": True})}


def aplicar(db: Session, org: str, datos: dict) -> dict:
    """Aplica un aviso ya verificado: arrancado, terminado con fichero (se guarda) o fallido. Confirma."""
    M = PortalCallServerRecording
    fila = db.query(M).filter(M.organization_id == org, M.egress_id == datos.get("egress_id")).first() \
        if datos.get("egress_id") else None
    if fila is None:
        return {"applied": False}
    evento = datos.get("evento")
    if evento in ("egress_started", "egress_updated") and fila.status == "starting":
        fila.status = "active"
        db.commit()
        return {"applied": True}
    if evento != "egress_ended" or fila.status in ("stored", "failed"):
        return {"applied": False}
    fila.ended_at = _ahora()
    if datos.get("estado") in _ESTADOS_FALLIDOS or not datos.get("ficheros"):
        fila.status, fila.error_code = "failed", "portal_grabacion_egress_fallo"
        _auditar(db, fila, "server_recording_failed", datos={"step": "egress", "egress_status": datos.get("estado"),
                                                              "egress_error": (datos.get("error") or "")[:200]})
        db.commit()
        return {"applied": True, "status": "failed"}
    guardar(db, fila, datos["ficheros"][0])
    db.commit()
    if fila.transcript_status == "pending":
        _encolar_transcripcion(db, fila)
    return {"applied": True, "status": fila.status}


# ── Guardar en el gestor documental de la empresa ────────────────────────────

def _titulo(db: Session, fila: PortalCallServerRecording, clave: str) -> str:
    from app.services.textos_de_salida import texto_para
    fecha = (fila.started_at or fila.created_at or _ahora()).strftime("%Y-%m-%d %H:%M")
    return texto_para(db, f"documentos.grabacion_portal.{clave}", org_id=fila.organization_id, fecha=fecha,
                      ronda=fila.round)


def _documento(db: Session, fila: PortalCallServerRecording, *, rol: str, titulo: str, nombre: str, mime: str,
               contenido: bytes, aj, extra: Optional[dict] = None):
    from app.services.documentos import adjuntos
    from app.services.s3_service import file_storage
    huella = hashlib.sha256(contenido).hexdigest()
    doc = adjuntos.crear(db, MODULO, org=fila.organization_id, titulo=titulo, creado_por=fila.requested_by_user_id,
                         enlaces=[(ENTIDAD, fila.id, rol)],
                         metadatos={"canal": fila.channel, "llamada": fila.call_id, "ronda": fila.round, "rol": rol,
                                    **(extra or {})})
    doc.clasificacion = aj.clasificacion_grabaciones
    clave, tamano = file_storage.upload_file(file_content=contenido, file_name=nombre, document_id=doc.id,
                                             version_num=1, content_type=mime,
                                             organization_id=fila.organization_id)   # PENDIENTE 52/99
    adjuntos.anadir_version(db, doc, clave=clave, nombre=nombre, tamano=tamano, mime=mime, huella=huella,
                            almacen=adjuntos.ALMACEN_DOCUMENTOS, creado_por=fila.requested_by_user_id)
    db.flush()
    return doc, huella, tamano


def guardar(db: Session, fila: PortalCallServerRecording, fichero: dict) -> None:
    """Descarga el fichero del egress, lo guarda en el gestor y lo borra del almacén intermedio. No confirma."""
    aj = _ajustes.leer(db, fila.organization_id)
    clave = str(fichero["clave"])
    try:
        cliente = egress.cliente(db, fila.organization_id)
        contenido = cliente.descargar(clave, aj.max_mb_grabacion * MB)
    except ErrorConCodigo as exc:
        fila.status, fila.error_code = "failed", exc.codigo[:80]
        _auditar(db, fila, "server_recording_failed", datos={"step": "download", "error": exc.codigo})
        return
    mime = "audio/ogg" if clave.lower().endswith(".ogg") else "video/mp4"
    nombre = f"grabacion-r{fila.round}.{clave.rsplit('.', 1)[-1].lower()}"
    doc, huella, tamano = _documento(db, fila, rol="audio", titulo=_titulo(db, fila, "audio"), nombre=nombre,
                                     mime=mime, contenido=contenido, aj=aj)
    fila.recording_document_id, fila.status, fila.error_code = doc.id, "stored", None
    borrado = True
    try:
        cliente.borrar(clave)
    except Exception:  # noqa: BLE001 - el intermedio caduca por su ciclo de vida; queda anotado
        borrado = False
        log.warning("grabación en el servidor: no se borró el intermedio de %s", fila.id, exc_info=True)
    _auditar(db, fila, "server_recording_stored", datos={"document_id": doc.id, "bytes": tamano, "sha256": huella,
                                                          "classification": aj.clasificacion_grabaciones,
                                                          "staging_deleted": borrado})
    if fila.purpose == "recording_transcript" and aj.transcripcion:
        fila.transcript_status = "pending"


# ── Transcripción (STT de la empresa; D6: lo confidencial, solo local) ───────

def _encolar_transcripcion(db: Session, fila: PortalCallServerRecording) -> None:
    """A la cola (la de documentos si la hay); sin cola, en esta misma sesión."""
    try:
        from app.core.segundo_plano import encolar
        encolar(transcribir_en_fondo, fila.id, _organizacion=fila.organization_id, _sesion=db)
    except Exception:  # noqa: BLE001 - lo recoge la pasada `documentos-transcribir`
        log.warning("grabación en el servidor: no se pudo encolar la transcripción %s", fila.id, exc_info=True)


def transcribir_en_fondo(db: Session, fila_id: str) -> dict:
    org = (getattr(db, "info", None) or {}).get("organization_id")
    if not org:
        return {"estado": "sin_empresa"}
    return transcribir(db, org, fila_id)


def _idioma(db: Session, fila: PortalCallServerRecording) -> Optional[str]:
    M = PortalCallRecordingConsent
    fila_c = db.query(M.notice_lang).filter(M.organization_id == fila.organization_id, M.channel == fila.channel,
                                            M.call_id == fila.call_id, M.round == fila.round,
                                            M.notice_lang.isnot(None)).first()
    return (fila_c[0] or "").split("-")[0] or None if fila_c else None


def transcribir(db: Session, org: str, fila_id: str) -> dict:
    """Transcribe el audio guardado. Solo avanza desde `pending`/`no_stt` (idempotente). Confirma."""
    from app.services.documentos import adjuntos
    from app.services.documentos.comun import CLASIFICACIONES, por_encima, tope_ia_externa
    from app.services.documentos.servicio import clasificacion_efectiva
    from app.services.reuniones import transcripcion as stt
    M = PortalCallServerRecording
    fila = db.query(M).filter(M.id == fila_id, M.organization_id == org).first()
    if fila is None or fila.transcript_status not in ("pending", "no_stt") or not fila.recording_document_id:
        return {"estado": getattr(fila, "transcript_status", "no_existe")}
    aj = _ajustes.leer(db, org)
    doc = adjuntos.uno(db, MODULO, fila.recording_document_id, org)
    version = adjuntos.cabeza(doc) if doc is not None else None
    if version is None:
        return {"estado": "sin_documento"}
    clasificacion = clasificacion_efectiva(db, doc)
    solo_local = clasificacion in CLASIFICACIONES and por_encima(clasificacion, tope_ia_externa(db, org))
    fila.transcript_attempts = (fila.transcript_attempts or 0) + 1
    try:
        r = stt.transcribir(db, org, adjuntos.leer(version), version.file_name or "audio",
                            version.file_mime_type or "audio/ogg", _idioma(db, fila), solo_locales=solo_local)
    except ErrorConCodigo as exc:
        if exc.codigo != "reuniones_sin_stt_permitido":
            raise
        fila.transcript_status = "no_stt"
        _auditar(db, fila, "server_transcript_no_stt", datos={"classification": clasificacion,
                                                               "local_only": solo_local})
        db.commit()
        return {"estado": "no_stt"}
    except Exception as exc:  # noqa: BLE001 - proveedor caído o audio roto: se reintenta hasta el tope
        db.rollback()
        fila = db.get(M, fila_id)
        fila.transcript_attempts = (fila.transcript_attempts or 0) + 1
        fila.transcript_status = "failed" if fila.transcript_attempts >= aj.intentos_transcripcion else "pending"
        _auditar(db, fila, "server_transcript_failed", datos={"error": type(exc).__name__,
                                                               "attempts": fila.transcript_attempts})
        db.commit()
        log.warning("grabación en el servidor: transcripción %s falló", fila_id, exc_info=True)
        return {"estado": fila.transcript_status}
    texto = (r.text or "").strip()
    local = stt.es_local(db, org, r.provider or "")
    tdoc, huella, tamano = _documento(db, fila, rol="transcripcion", titulo=_titulo(db, fila, "transcripcion"),
                                      nombre=f"transcripcion-r{fila.round}.txt", mime="text/plain",
                                      contenido=texto.encode("utf-8"), aj=aj,
                                      extra={"proveedor_stt": (r.provider or "")[:100], "local": local})
    fila.transcript_document_id, fila.transcript_status = tdoc.id, "done"
    fila.transcript_provider, fila.transcript_local = (r.provider or "")[:100], local
    _auditar(db, fila, "server_transcript_done", datos={"document_id": tdoc.id, "provider": fila.transcript_provider,
                                                         "local": local, "classification": clasificacion,
                                                         "bytes": tamano, "sha256": huella})
    db.commit()
    return {"estado": "done", "local": local}


def transcribir_pendientes(db: Session, org: str) -> dict:
    """Pasada `documentos-transcribir`: las pendientes y las que no tenían STT permitido, por lotes."""
    from app.services.settings_service import get_runtime_int
    M = PortalCallServerRecording
    lote = get_runtime_int(db, "CONOCIMIENTO_LOTE_TRANSCRIPCION", org) or 5
    ids = [i for (i,) in db.query(M.id).filter(M.organization_id == org, M.transcript_status.in_(("pending", "no_stt")))
           .order_by(M.created_at).limit(max(1, int(lote)))]
    informe: dict = {}
    for i in ids:
        try:
            r = transcribir(db, org, i)
        except Exception:  # noqa: BLE001 - una rota no frena al resto
            db.rollback()
            log.warning("grabación en el servidor: transcripción %s rota", i, exc_info=True)
            r = {"estado": "error"}
        informe[r.get("estado", "?")] = informe.get(r.get("estado", "?"), 0) + 1
    return informe


# ── Lo que ve y descarga el operador ─────────────────────────────────────────

def _iso(v) -> Optional[str]:
    return v.isoformat() if v else None


def resumen(fila: PortalCallServerRecording) -> dict:
    return {"id": fila.id, "round": fila.round, "status": fila.status, "error_code": fila.error_code,
            "purpose": fila.purpose, "started_at": _iso(fila.started_at), "ended_at": _iso(fila.ended_at),
            "stop_reason": fila.stop_reason, "has_audio": bool(fila.recording_document_id),
            "transcript_status": fila.transcript_status, "has_transcript": bool(fila.transcript_document_id),
            "transcript_local": fila.transcript_local}


def de_la_llamada(db: Session, llamada) -> list[PortalCallServerRecording]:
    M = PortalCallServerRecording
    return db.query(M).filter(M.organization_id == llamada.organization_id, M.channel == llamada.canal,
                              M.call_id == llamada.id).order_by(M.round).all()


def estado(db: Session, llamada, ronda: int) -> Optional[dict]:
    fila = de_la_ronda(db, llamada, ronda) if ronda else None
    return resumen(fila) if fila is not None else None


def descargar(db: Session, usuario, llamada, fila_id: str, que: str) -> tuple[bytes, str, str]:
    """Audio o transcripción de una ronda (marca de agua del gestor si toca). Auditado."""
    from app.services.documentos import adjuntos
    M = PortalCallServerRecording
    fila = db.query(M).filter(M.id == fila_id, M.organization_id == llamada.organization_id,
                              M.channel == llamada.canal, M.call_id == llamada.id).first()
    doc_id = None if fila is None else (fila.recording_document_id if que == "audio" else fila.transcript_document_id)
    doc = adjuntos.uno(db, MODULO, doc_id, llamada.organization_id) if doc_id else None
    version = adjuntos.cabeza(doc) if doc is not None else None
    if version is None:
        raise error(404, "no_encontrado", detail="Grabación no encontrada", que="grabacion")
    contenido, nombre, mime = adjuntos.entregar(db, usuario, doc, adjuntos.leer(version))
    _auditar(db, fila, "server_recording_downloaded" if que == "audio" else "server_transcript_downloaded",
             usuario=usuario, datos={"document_id": doc.id, "bytes": len(contenido)})
    db.commit()
    return contenido, nombre, mime


# ── Retención y RGPD ─────────────────────────────────────────────────────────

def _de_clientes(db: Session, client_ids: list[str], org: str) -> list[PortalCallServerRecording]:
    """Las grabaciones en el servidor de las rondas que esos clientes consintieron."""
    C, M = PortalCallRecordingConsent, PortalCallServerRecording
    rondas = {(c, k, r) for (c, k, r) in db.query(C.channel, C.call_id, C.round).filter(
        C.organization_id == org, C.client_user_id.in_(client_ids), C.recording_started_at.isnot(None))}
    if not rondas:
        return []
    filas = db.query(M).filter(M.organization_id == org, M.call_id.in_({k for _, k, _ in rondas})).all()
    return [f for f in filas if (f.channel, f.call_id, f.round) in rondas]


def _documentos(db: Session, filas: list[PortalCallServerRecording], org: str) -> list:
    from app.services.documentos import adjuntos
    ids = [i for f in filas for i in (f.recording_document_id, f.transcript_document_id) if i]
    if not ids:
        return []
    from app.models.documents import Document
    return adjuntos.consulta(db, MODULO, org=org).filter(Document.id.in_(ids)).all()


def copia_rgpd(db: Session, client_ids: list[str], org: str) -> list[dict]:
    """Por grabación: sus datos, el audio (nombre, tamaño y huella) y el texto de la transcripción."""
    from app.services.documentos import adjuntos
    if not client_ids:
        return []
    salida = []
    filas = _de_clientes(db, client_ids, org)
    docs = {d.id: d for d in _documentos(db, filas, org)}
    for f in filas:
        item = resumen(f)
        audio = docs.get(f.recording_document_id)
        v = adjuntos.cabeza(audio) if audio is not None else None
        item["audio"] = {"file_name": v.file_name, "bytes": v.file_size, "sha256": v.huella} if v else None
        trans = docs.get(f.transcript_document_id)
        vt = adjuntos.cabeza(trans) if trans is not None else None
        item["transcript"] = adjuntos.leer(vt).decode("utf-8", "replace") if vt else None
        salida.append(item)
    return salida


def exigir_sin_bloqueo_legal(db: Session, client_ids: list[str], org: str) -> None:
    from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
    from app.models.documents import Document
    bloqueos = bloqueos_activos(db, org)
    if not client_ids or not bloqueos:
        return
    ids = [d.id for d in _documentos(db, _de_clientes(db, client_ids, org), org)]
    if ids and db.query(Document.id).filter(Document.organization_id == org, Document.id.in_(ids),
                                            _condicion_bloqueada(TIPO_LEGAL, Document, bloqueos)).first():
        raise error(409, "bloqueo_legal_no_suprimible", casos=TIPO_LEGAL)


def suprimir_rgpd(db: Session, client_ids: list[str], org: str) -> dict:
    """Borra audio, transcripción y la fila de las rondas que consintieron. No confirma."""
    from app.services.documentos import adjuntos
    if not client_ids:
        return {"server_recordings": 0, "server_documents": 0}
    exigir_sin_bloqueo_legal(db, client_ids, org)
    filas = _de_clientes(db, client_ids, org)
    docs = _documentos(db, filas, org)
    for d in docs:
        adjuntos.borrar(db, d)
    for f in filas:
        f.recording_document_id = f.transcript_document_id = None
        db.delete(f)
    db.flush()
    return {"server_recordings": len(filas), "server_documents": len(docs)}


def vencidas(db: Session, org: str, aj, bloqueos: list) -> dict:
    """Audio vencido (`dias_grabaciones` desde que acabó) y transcripción (`dias_transcripciones`), sin bloqueo."""
    from app.db.bloqueo_legal import _condicion_bloqueada
    from app.models.documents import Document
    from app.services.documentos import adjuntos
    M = PortalCallServerRecording
    ahora = _ahora()
    informe = {"server_audio": 0, "server_transcripts": 0}
    for campo, dias, clave in (("recording_document_id", aj.dias_grabaciones, "server_audio"),
                               ("transcript_document_id", aj.dias_transcripciones, "server_transcripts")):
        filas = {getattr(f, campo): f for f in db.query(M).filter(
            M.organization_id == org, getattr(M, campo).isnot(None), M.ended_at.isnot(None),
            M.ended_at < ahora - timedelta(days=dias))}
        if not filas:
            continue
        q = adjuntos.consulta(db, MODULO, org=org).filter(Document.id.in_(list(filas)),
                                                          ~_condicion_bloqueada(TIPO_LEGAL, Document, bloqueos))
        for d in q.all():
            adjuntos.borrar(db, d)
            setattr(filas[d.id], campo, None)
            informe[clave] += 1
    return informe
