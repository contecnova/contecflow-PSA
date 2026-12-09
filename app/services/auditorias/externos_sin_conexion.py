"""Auditorías en campo: sin conexión para quien ejecuta desde fuera (09-12-2026, PENDIENTE 37; docs/AUDITORIAS.md
§17.3).

El auditor externo por enlace y las personas del proveedor o del cliente en sus portales trabajan con la MISMA cola
local cifrada y la MISMA sincronización que dentro (`frontend/src/lib/auditorias/`): lo hecho sin red sube, al
volver, por las rutas de siempre de su canal (empezar, respuestas idempotentes, evidencias y firma por huella,
enviar), que aceptan el bloque `sin_conexion` y lo dejan en la auditoría encadenada (`SYNC_OFFLINE`,
`externos.registrar_sincronizacion_externa`). Aquí está lo único propio de fuera: si al sincronizar la auditoría ya
no se puede escribir (otra persona de la entidad la envió, la empresa la anuló o cambió de estado), lo hecho se
**deposita como copia** en `aud_copias_sin_conexion` (columna `externo`, migración 274) con sus ficheros en
Documentos, como dentro: no se pierde nada. Dentro la ve quien gestiona y la **descarta** con motivo (queda como
registro, retención `auditoria_copias_sin_conexion`); aplicarla la haría la propia persona de fuera, que ya no puede
escribir en esa auditoría, así que no se aplica desde dentro.

Multitenant y alcance: la auditoría sale siempre del canal (alcance del enlace o entidad del portal); la copia es de
la empresa de la auditoría.
"""
from __future__ import annotations

import hashlib

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.auditorias import MOTIVOS_DE_COPIA, AudAuditoria, AudCopiaSinConexion
from app.services.auditorias.externos import Actor, _exigir_escritura, _usuario_de_documentos, auditar_externo
from app.services.auditorias.nucleo import ahora, fecha_hora, iso
from app.services.auditorias.sincronizacion import _meta_de_sincronizacion


def _ser(c: AudCopiaSinConexion, a: AudAuditoria) -> dict:
    """Lo que vuelve a quien la deposita: lo justo para subir los ficheros y saber que llegó."""
    return {"id": c.id, "codigo": a.codigo, "estado": c.estado, "recibida_en": iso(c.recibida_en),
            "evidencias": [{"local_id": x.get("local_id"), "con_fichero": bool(x.get("document_id"))}
                           for x in (c.evidencias or [])]}


def depositar(db: Session, actor: Actor, a: AudAuditoria, datos: dict) -> dict:
    """Guarda lo hecho sin conexión que no se pudo aplicar. Idempotente por `clave` (la pone el dispositivo)."""
    from app.services.auditorias.ejecucion import ubicacion_permitida
    from app.services.auditorias.sin_conexion import _evidencias_de_la_copia, _respuestas_de_la_copia
    _exigir_escritura(actor)
    clave = str(datos.get("clave") or "").strip()[:80]
    if not clave:
        raise error(422, "aud_campo_no_valido", campo="clave")
    previa = db.query(AudCopiaSinConexion).filter(AudCopiaSinConexion.organization_id == a.organization_id,
                                                  AudCopiaSinConexion.clave == clave).first()
    if previa is not None:
        if previa.externo != actor.clave or previa.auditoria_id != a.id:
            raise error(409, "aud_copia_repetida")
        return _ser(previa, a)
    motivo = datos.get("motivo") if datos.get("motivo") in MOTIVOS_DE_COPIA else "error"
    meta = _meta_de_sincronizacion(datos.get("sin_conexion")) or {}
    c = AudCopiaSinConexion(
        organization_id=a.organization_id, auditoria_id=a.id, clave=clave, user_id=actor.user_id,
        externo=actor.clave, dispositivo=meta.get("dispositivo"), motivo=motivo, estado_auditoria=a.estado,
        bloqueada_por=a.bloqueada_por, respuestas=_respuestas_de_la_copia(datos.get("respuestas") or []),
        evidencias=_evidencias_de_la_copia(datos.get("evidencias"), ubicacion_permitida(db, a)),
        capturado_desde=fecha_hora(meta.get("capturado_desde"), "capturado_desde"),
        capturado_hasta=fecha_hora(meta.get("capturado_hasta"), "capturado_hasta"), estado="pendiente")
    db.add(c)
    db.flush()
    auditar_externo(db, actor, "CONFLICT_OFFLINE", "copia_sin_conexion", c.id, a.codigo,
                    despues={"motivo": motivo, "respuestas": len(c.respuestas or []),
                             "evidencias": len(c.evidencias or []), "estado_auditoria": a.estado},
                    meta={**meta, "auditoria_id": a.id, "sincronizado_en": iso(ahora())})
    from app.services.auditorias.comun import avisar
    from app.services.auditorias.ejecucion import URL
    for uid in {a.responsable_id, a.creado_por} - {None, actor.user_id}:
        avisar(db, uid, "copia_sin_conexion", a.codigo, a.id, URL.format(id=a.id))
    db.commit()
    return _ser(c, a)


def subir_fichero(db: Session, actor: Actor, a: AudAuditoria, copia_id: str, local_id: str, fichero,
                  contenido: bytes) -> dict:
    """El fichero de una evidencia de la copia, a Documentos con la clasificación de una evidencia (idempotente por
    huella). Solo la persona que la depositó y mientras está pendiente."""
    from app.services.auditorias.evidencias import _clasificacion, _guardar_documento, _limite_kb
    c = db.get(AudCopiaSinConexion, copia_id) if copia_id else None
    if c is None or c.organization_id != a.organization_id or c.auditoria_id != a.id or c.externo != actor.clave:
        raise error(404, "no_encontrado", que="aud_copia_sin_conexion")
    _exigir_escritura(actor)
    if c.estado != "pendiente":
        raise error(409, "aud_copia_resuelta")
    if not contenido:
        raise error(422, "aud_campo_no_valido", campo="fichero")
    lista = [dict(x) for x in (c.evidencias or [])]
    item = next((x for x in lista if x.get("local_id") == local_id), None)
    if item is None:
        raise error(422, "aud_campo_no_valido", campo="local_id")
    huella = hashlib.sha256(contenido).hexdigest()
    if item.get("document_id") and item.get("huella") == huella:
        return _ser(c, a)
    _limite_kb(db, a.organization_id, item["tipo"], contenido)
    usuario_doc = _usuario_de_documentos(db, a, actor)
    from app.services.textos_de_salida import texto_para
    titulo = texto_para(db, "auditoria.copia_sin_conexion", user_id=usuario_doc.id, codigo=a.codigo,
                        que=item["pregunta"] or item["tipo"])
    doc_id = _guardar_documento(db, usuario_doc, fichero, contenido, titulo,
                                _clasificacion(db, a.organization_id, item["tipo"]), "auditoria,evidencia,sin_conexion")
    item["document_id"], item["huella"] = doc_id, huella
    c.evidencias = lista
    auditar_externo(db, actor, "CREATE", "copia_sin_conexion_fichero", c.id, a.codigo,
                    despues={"local_id": local_id, "tipo": item["tipo"], "huella": huella, "document_id": doc_id})
    db.commit()
    return _ser(c, a)
