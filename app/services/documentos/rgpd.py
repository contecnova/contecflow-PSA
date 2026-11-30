"""RGPD del gestor documental (acceso y portabilidad; la supresión es la genérica).

- **Copia** (`copia`, la llama `cab_service/gdpr._gdpr_portability_export`): los documentos que
  creó la persona (metadatos, no el contenido: el contenido es de la empresa), las versiones que
  subió, las concesiones que tiene (de documento y de carpeta) y sus accesos registrados.
- **Supresión**: `supresion_service` seudonimiza nombre y correo en columnas de identidad; los
  documentos son registros de la empresa y se conservan (art. 17.3.b/e). Sus concesiones
  personales se quitan (`suprimir_concesiones`), para que un usuario seudonimizado no conserve
  accesos. Un bloqueo legal sobre la persona lo impide antes (`exigir_sin_bloqueo_legal`).
"""
from __future__ import annotations


def copia(db, user_id: str) -> dict:
    from app.models.documents import (
        Document, DocumentAccessLog, DocumentPermission, DocumentVersion, DocumentoPermisoCarpeta,
    )
    creados = db.query(Document).filter(Document.created_by == user_id).order_by(Document.created_at).all()
    versiones = (db.query(DocumentVersion).filter(DocumentVersion.created_by == user_id)
                 .order_by(DocumentVersion.created_at).all())
    de_documento = db.query(DocumentPermission).filter(DocumentPermission.user_id == user_id).all()
    de_carpeta = db.query(DocumentoPermisoCarpeta).filter(DocumentoPermisoCarpeta.user_id == user_id).all()
    accesos = (db.query(DocumentAccessLog).filter(DocumentAccessLog.user_id == user_id)
               .order_by(DocumentAccessLog.accessed_at).all())
    return {
        "documents_created": [{"id": d.id, "title": d.title, "carpeta_id": d.carpeta_id, "tipo_id": d.tipo_id,
                               "clasificacion": d.clasificacion,
                               "created_at": str(d.created_at)[:19] if d.created_at else None} for d in creados],
        "document_versions_uploaded": [{"document_id": v.document_id, "version": v.version_num,
                                        "file_name": v.file_name, "estado": v.estado,
                                        "created_at": str(v.created_at)[:19] if v.created_at else None}
                                       for v in versiones],
        "document_grants": [{"document_id": p.document_id, "access_level": getattr(p.access_level, "value", p.access_level),
                             "denegar": bool(p.denegar)} for p in de_documento],
        "folder_grants": [{"carpeta_id": p.carpeta_id, "access_level": getattr(p.access_level, "value", p.access_level),
                           "denegar": bool(p.denegar)} for p in de_carpeta],
        "document_access_log": [{"document_id": a.document_id, "action": a.action,
                                 "at": str(a.accessed_at)[:19] if a.accessed_at else None} for a in accesos],
    }


def suprimir_concesiones(db, user_id: str) -> int:
    """Quita las concesiones personales (de documento y de carpeta) de una persona suprimida."""
    from app.models.documents import DocumentPermission, DocumentoPermisoCarpeta
    n = 0
    for M in (DocumentPermission, DocumentoPermisoCarpeta):
        for fila in db.query(M).filter(M.user_id == user_id).all():
            db.delete(fila)
            n += 1
    return n
