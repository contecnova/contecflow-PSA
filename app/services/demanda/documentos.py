"""Repositorio documental del expediente, etiquetado por fase.

- PENDIENTE 27 (06-12-2026, migración 268): cada documento es un documento del gestor del módulo `demanda`
  (como D-27: `documents` + versión + enlace `demand_request`; docs/DOCUMENTOS.md §28), con su tipo de sistema
  y lo propio en `metadatos` (etiqueta, fase, anexo, datos personales, interno, quién lo subió). No sale en las
  listas ni la búsqueda del gestor; su permiso es el del expediente. Retención y bloqueo legal: tipo
  `demand_documents` (y el expediente entero con `demand_requests`). Marca de agua del gestor al descargar.
- El fichero va al almacén de siempre (`s3_service.file_storage`) tras validar
  tipo real y tamaño (`app.core.uploads.validate_upload`) y pasar el antivirus.
- Desde que la ficha está bloqueada para el cliente, lo que sube el cliente
  queda como **anexo registrado** (`is_annex`), nunca sustituye nada.
- Nada se borra a mano: el repositorio es la historia del expediente (la
  retención del tipo `demand_requests` lo borra entero al vencer, salvo
  bloqueo legal).
- Lo que sube el equipo es interno por defecto (el cliente no lo ve).
- Cada descarga queda en auditoría (RGPD: `personal_data` lo marca quien sube).
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import String
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.services.demanda import definicion as D
from app.services.demanda.acceso import Actor
from app.services.demanda.motor import CERRADOS, flujo_de
from app.services.documentos import adjuntos
from app.services.documentos.adjuntos import Campo, Vista
from app.core.uploads import safe_filename, validate_upload
from app.db.session import sin_filtro_de_tenant
from app.models.documents import Document
from sqlalchemy import or_

MODULO = "demanda"


class DocumentoDeDemanda(Vista):
    """El documento del expediente con los nombres de siempre (`demand_documents`)."""
    MODULO = MODULO
    request_id = Campo("enlace", "demand_request")
    file_key = Campo("version", "file_key")
    file_name = Campo("version", "file_name")
    mime = Campo("version", "file_mime_type")
    size = Campo("version", "file_size")
    tag = Campo("meta", "etiqueta", defecto="other")
    phase_key = Campo("meta", "fase")
    is_annex = Campo("meta", "anexo", "booleano", False)
    personal_data = Campo("meta", "datos_personales", "booleano", False)
    internal = Campo("meta", "interno", "booleano", False)
    uploaded_by_user_id = Campo("doc", "created_by")
    uploaded_by_client_id = Campo("meta", "subido_por_cliente")
    uploaded_by_name = Campo("meta", "subido_por")


def del_expediente(db: Session, req) -> list:
    """Los documentos del expediente, por fecha de subida."""
    q = adjuntos.consulta(db, MODULO, entidad="demand_request", entidad_id=req.id, org=req.organization_id)
    return DocumentoDeDemanda.de(q.order_by(Document.created_at, Document.id).all())


def _crear(db: Session, req, *, nombre: str, mime: str, contenido: bytes, creado_por: Optional[str],
           metadatos: dict):
    """Documento del módulo con su fichero (el id del documento va en la clave, como siempre)."""
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    doc = adjuntos.crear(db, MODULO, org=req.organization_id, titulo=nombre[:255], creado_por=creado_por,
                         enlaces=[("demand_request", req.id)], metadatos=metadatos)
    clave, _tam = file_storage.upload_file(file_content=contenido, file_name=nombre[:255], document_id=doc.id,
                                           version_num=1, content_type=mime or "application/octet-stream",
                                           organization_id=req.organization_id)   # PENDIENTE 52
    adjuntos.anadir_version(db, doc, clave=clave, nombre=nombre[:255], tamano=len(contenido), mime=mime,
                            creado_por=creado_por)
    db.flush()
    return DocumentoDeDemanda(doc)


def subir(db: Session, actor: Actor, req, *, nombre: str, content_type: str, contenido: bytes,
          etiqueta: Optional[str] = None, datos_personales: bool = False, interno: Optional[bool] = None,
          ip: Optional[str] = None):
    from app.core.config import settings
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    # import tardío: los tests sustituyen `scan_with_av`
    from app.services.collaboration._storage import scan_with_av
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    if req.status in CERRADOS and req.status != "approved":
        raise error(409, "dem_estado_no_permite", estado=req.status)
    maximo = (get_runtime_int(db, "MAX_FILE_SIZE_MB", req.organization_id) or settings.MAX_FILE_SIZE_MB) * 1024 * 1024
    if len(contenido) > maximo:
        raise error(413, "fichero_demasiado_grande", max=maximo // (1024 * 1024))
    validate_upload(nombre or "", content_type or "", contenido, antivirus=False)   # 121: escanea aquí, con su auditoría
    av, detalle = scan_with_av(contenido)
    usuario = actor.user if actor.kind == "user" else None
    if av in ("infected", "unavailable"):   # A24: antivirus caído = no se acepta
        audit_log(db, usuario, "UPLOAD_BLOCKED", "demand_request", req.id, nombre, metadata={"antivirus": detalle})
        db.commit()
        raise error(422, "antivirus_bloqueado")
    f = D.fase(flujo_de(req), req.current_phase_key) or {}
    etiqueta = etiqueta if etiqueta in D.ETIQUETAS_DE_DOCUMENTO else (f.get("documents_tag") or "other")
    if actor.kind == "client":
        interno = False
    elif interno is None:
        interno = True
    anexo = actor.kind == "client" and bool(req.client_locked)
    if anexo:
        etiqueta = "annex"
    doc = _crear(db, req, nombre=safe_filename(nombre), mime=content_type, contenido=contenido,
                 creado_por=actor.id if actor.kind == "user" else None,
                 metadatos={"etiqueta": etiqueta, "fase": req.current_phase_key, "anexo": anexo,
                            "datos_personales": bool(datos_personales), "interno": bool(interno),
                            "subido_por_cliente": actor.id if actor.kind == "client" else None,
                            "subido_por": actor.nombre[:255] or None})
    audit_log(db, usuario, "UPLOAD", "demand_request", req.id, doc.file_name, ip_address=ip,
              metadata={"document_id": doc.id, "tag": etiqueta, "phase": req.current_phase_key, "annex": anexo,
                        "personal_data": bool(datos_personales), "actor_kind": actor.kind,
                        "client_user_id": actor.id if actor.kind == "client" else None})
    db.commit()
    return doc


def guardar_generado(db: Session, req, actor: Actor, nombre: str, mime: str, contenido: bytes, etiqueta: str):
    """Documento que genera el sistema (Executive Summary): sin validación de subida."""
    return _crear(db, req, nombre=nombre, mime=mime, contenido=contenido,
                  creado_por=actor.id if actor.kind == "user" else None,
                  metadatos={"etiqueta": etiqueta, "fase": req.current_phase_key, "anexo": False,
                             "datos_personales": False, "interno": True, "subido_por_cliente": None,
                             "subido_por": (actor.nombre or "")[:255] or "Sistema"})


def leer(almacen, clave: str) -> bytes:
    """Bytes del fichero en el almacén local o en S3 (S3Service no tiene `get_file_bytes`)."""
    if hasattr(almacen, "get_file_bytes"):
        return almacen.get_file_bytes(clave)
    respuesta = almacen.client.get_object(Bucket=almacen.bucket, Key=clave)
    return respuesta["Body"].read()


def suprimir(db: Session, empresas, nombres: dict) -> int:
    """Art. 17: su nombre en `metadatos.subido_por` (antes la columna `uploaded_by_name`, que la supresión
    genérica ya cubría; el JSON no lo alcanza). `nombres`: nombre o usuario → seudónimo. No confirma."""

    empresas = sorted(e for e in empresas if e)
    if not empresas or not nombres:
        return 0
    n = 0
    with sin_filtro_de_tenant(db):
        q = (adjuntos.consulta(db, MODULO).filter(Document.organization_id.in_(empresas))
             .filter(or_(*[Document.metadatos.cast(String).contains(v) for v in nombres])))
        for doc in q.all():
            actual = (doc.metadatos or {}).get("subido_por")
            if actual in nombres:
                adjuntos.poner_meta(doc, subido_por=nombres[actual])
                n += 1
    if n:
        db.flush()
    return n


def descargar(db: Session, actor: Actor, req, doc_id: str, ip: Optional[str] = None) -> tuple[bytes, str, str]:
    """(contenido, nombre, mime). Auditado. El cliente solo baja lo no interno. Con la marca de agua del gestor
    si la clasificación del documento llega al umbral de la empresa (docs/DOCUMENTOS.md §26)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    fila = adjuntos.uno(db, MODULO, doc_id, req.organization_id)
    doc = DocumentoDeDemanda.o_nada(fila)
    if doc is None or doc.request_id != req.id or (actor.kind == "client" and doc.internal) or not doc.file_key:
        raise error(404, "dem_documento_no_encontrado")
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    datos = leer(file_storage, doc.file_key)   # también S3 (el almacén de los documentos)
    usuario = actor.user if actor.kind == "user" else None
    contenido, nombre, mime = adjuntos.entregar(db, usuario, fila, datos)
    audit_log(db, usuario, "DOWNLOAD", "demand_request", req.id, doc.file_name,
              ip_address=ip, metadata={"document_id": doc.id, "personal_data": bool(doc.personal_data),
                                       "actor_kind": actor.kind,
                                       "client_user_id": actor.id if actor.kind == "client" else None})
    db.commit()
    return contenido, nombre or doc.file_name, mime or doc.mime or "application/octet-stream"
