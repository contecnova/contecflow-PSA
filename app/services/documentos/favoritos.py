"""Favoritos de documentos (PENDIENTE 40, 09-12-2026; migración 275).

Cada persona marca sus documentos favoritos (`documentos_favoritos`). Marcar exige poder leer el documento (lo
comprueba la ruta, como la ficha); la lista solo devuelve los que sigue pudiendo leer y no están en la papelera
(`permisos.legibles`). Marcar y quitar dejan rastro en la cadena de auditoría (`FAVORITE` / `UNFAVORITE`). RGPD: es
dato de la persona (`user_id`): sale en su copia (art. 15/20, copia genérica de `rgpd_cobertura`); la supresión
seudonimiza la ficha de la persona y los favoritos quedan unidos al seudónimo; se borran en cascada con el documento,
con la fila de la persona si se purga y con la empresa.
"""
from __future__ import annotations

from app.services.documentos.comun import RECURSO, auditar


def _fila(db, usuario, doc):
    from app.models.documents import DocumentoFavorito
    return db.query(DocumentoFavorito).filter(
        DocumentoFavorito.organization_id == doc.organization_id, DocumentoFavorito.user_id == usuario.id,
        DocumentoFavorito.documento_id == doc.id).first()


def marcar(db, usuario, doc) -> dict:
    """Idempotente: marcar dos veces deja una fila y una entrada de auditoría."""
    from app.models.documents import DocumentoFavorito
    if _fila(db, usuario, doc) is None:
        db.add(DocumentoFavorito(organization_id=doc.organization_id, documento_id=doc.id, user_id=usuario.id))
        db.flush()
        auditar(db, usuario, "FAVORITE", RECURSO, doc.id, doc.title)
        db.commit()
    return {"favorito": True}


def quitar(db, usuario, doc) -> dict:
    fila = _fila(db, usuario, doc)
    if fila is not None:
        db.delete(fila)
        auditar(db, usuario, "UNFAVORITE", RECURSO, doc.id, doc.title)
        db.commit()
    return {"favorito": False}


def mios(db, usuario) -> list[dict]:
    """Mis favoritos que aún puedo leer y no están en la papelera, del más reciente al más antiguo."""
    from app.models.documents import Document, DocumentoFavorito
    from app.services.documentos.permisos import legibles
    filas = (db.query(Document.id, Document.title, DocumentoFavorito.created_at)
             .join(DocumentoFavorito, DocumentoFavorito.documento_id == Document.id)
             .filter(DocumentoFavorito.user_id == usuario.id,
                     DocumentoFavorito.organization_id == usuario.organization_id,
                     Document.organization_id == usuario.organization_id,
                     Document.eliminado_en.is_(None), legibles(db, usuario))
             .order_by(DocumentoFavorito.created_at.desc()).all())
    return [{"id": f[0], "title": f[1], "marcado_en": f[2].isoformat() if f[2] else None} for f in filas]
