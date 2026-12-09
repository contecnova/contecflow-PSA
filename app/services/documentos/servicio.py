"""Operaciones del gestor sobre un documento: mover, clasificar, tipo y metadatos, ver mi acceso.

Manual: docs/DOCUMENTOS.md. Lo de siempre (crear, subir versión, permisos del documento,
aprobación, reserva, resumen) sigue en `app/services/documents_service.py`, que llama aquí para
la carpeta, el tipo, los enlaces y los estados de versión.
"""
from __future__ import annotations

from typing import Optional

from app.core.codigos_de_error import error
from app.services.documentos import eventos
from app.services.documentos.comun import (
    RECURSO, auditar, clasificacion_por_defecto, maxima, por_encima, tope_ia_externa, validar_clasificacion,
)


def obtener(db, doc_id: str, usuario, *, en_papelera: bool = False):
    from app.services.documents_service import get_document_or_404
    return get_document_or_404(db, doc_id, usuario, incluir_papelera=en_papelera)


def clasificacion_efectiva(db, doc, m=None) -> str:
    from app.services.documentos.permisos import mapa
    if m is None:
        from types import SimpleNamespace
        m = mapa(db, SimpleNamespace(id="__sistema__", role="", department=None, team=None, is_superadmin=False),
                 org=doc.organization_id)
    return m.clasificacion_de(doc)


def exigir_ia_externa(db, doc) -> None:
    """D6: un documento por encima del tope (`CONOCIMIENTO_MAX_CLASIF_EXTERNA`) no sale a un
    proveedor de IA externo. 409 con el nivel y el tope (la pantalla lo explica)."""
    nivel = clasificacion_efectiva(db, doc)
    tope = tope_ia_externa(db, doc.organization_id)
    if por_encima(nivel, tope):
        raise error(409, "documento_clasificacion_impide_ia", nivel=nivel, tope=tope)


def ia_para_documento(db, doc, capacidad: str = "chat"):
    """PENDIENTE 50 (09-12-2026, D6): a qué IA puede ir el documento (`proveedores.Eleccion`). Hasta el tope, la de la
    empresa; por encima, solo un proveedor LOCAL con la capacidad (antes, siempre 409); sin local, 409 como antes."""
    from app.services.conocimiento.proveedores import para_clasificacion
    nivel = clasificacion_efectiva(db, doc)
    eleccion = para_clasificacion(db, doc.organization_id, nivel, capacidad)
    if not eleccion.permitido:
        raise error(409, "documento_clasificacion_impide_ia", nivel=nivel, tope=tope_ia_externa(db, doc.organization_id))
    return eleccion


def mover(db, usuario, doc, carpeta_id: str) -> None:
    from app.services.documentos.carpetas import obtener as carpeta
    from app.services.documentos.permisos import exigir_carpeta, exigir_documento
    from app.services.documentos.comun import tiene_capacidad
    destino = carpeta(db, carpeta_id)
    exigir_documento(db, usuario, doc, "editor")
    if not tiene_capacidad(db, usuario, "documentos.administrar"):
        exigir_carpeta(db, usuario, destino.id, "editor")
    antes = doc.carpeta_id
    if antes == destino.id:
        return
    doc.carpeta_id = destino.id
    doc.updated_by = usuario.id
    auditar(db, usuario, "MOVE", RECURSO, doc.id, doc.title, antes={"carpeta_id": antes},
            despues={"carpeta_id": destino.id})
    eventos.emitir(db, "documento_movido", doc.organization_id, documento_id=doc.id, carpeta_id=destino.id)
    db.commit()


def clasificar(db, usuario, doc, nivel: Optional[str]) -> dict:
    """Clasificación propia del documento. La efectiva es la más alta de la propia, la de su
    carpeta, la mínima de su tipo y la de la empresa: bajar la propia no baja la efectiva."""
    from app.services.documentos.permisos import exigir_documento
    exigir_documento(db, usuario, doc, "admin")
    nivel = validar_clasificacion(nivel)
    antes = doc.clasificacion
    doc.clasificacion = nivel
    efectiva = clasificacion_efectiva(db, doc)
    auditar(db, usuario, "CLASSIFY", RECURSO, doc.id, doc.title, antes={"clasificacion": antes},
            despues={"clasificacion": nivel, "efectiva": efectiva})
    eventos.emitir(db, "clasificacion", doc.organization_id, documento_id=doc.id, nivel=efectiva)
    db.commit()
    return {"clasificacion": nivel, "clasificacion_efectiva": efectiva}


def tipo_y_metadatos(db, usuario, doc, datos: dict) -> dict:
    """Cambiar el tipo y/o los metadatos (validados contra el tipo). Pide editar el documento."""
    from app.services import reserva_de_documentos as reserva
    from app.services.documentos import tipos
    from app.services.documentos.permisos import exigir_documento
    exigir_documento(db, usuario, doc, "editor")
    reserva.exigir_libre(doc, usuario)
    tipo = tipos.obtener(db, datos["tipo_id"]) if datos.get("tipo_id") else doc.tipo
    metadatos = tipos.validar_metadatos(db, tipo, datos.get("metadatos", doc.metadatos))
    antes = {"tipo_id": doc.tipo_id, "metadatos": doc.metadatos}
    doc.tipo_id = tipo.id if tipo is not None else None
    doc.tipo = tipo
    doc.metadatos = metadatos or None
    # F4 (migración 226): ya no hay columna `category`; la categoría que se lee es la clave del tipo.
    doc.updated_by = usuario.id
    auditar(db, usuario, "UPDATE", RECURSO, doc.id, doc.title, antes=antes,
            despues={"tipo_id": doc.tipo_id, "metadatos": doc.metadatos})
    db.commit()
    return {"tipo_id": doc.tipo_id, "metadatos": doc.metadatos or {}}


def mi_acceso(db, usuario, doc) -> dict:
    from app.services.documentos.permisos import mapa, nivel_en_documento
    from app.services.documentos.trabajos import retencion_efectiva
    from app.services.documentos.versiones import vigente
    from app.services.conocimiento.proveedores import proveedor_local
    m = mapa(db, usuario, org=doc.organization_id)
    d = nivel_en_documento(db, usuario, doc, m)
    v = vigente(doc)
    externa = not por_encima(m.clasificacion_de(doc), tope_ia_externa(db, doc.organization_id))
    return {"acceso": d.a_publico(), "clasificacion": doc.clasificacion,
            "clasificacion_efectiva": m.clasificacion_de(doc),
            "ia_externa_permitida": externa,
            # PENDIENTE 50: por encima del tope, el resumen con IA va a la IA local si la empresa tiene una.
            "ia_local_disponible": (not externa) and proveedor_local(db, doc.organization_id) is not None,
            "retencion_dias": retencion_efectiva(doc, m),
            "version_vigente": v.version_num if v is not None else None,
            "proxima_revision": doc.proxima_revision.isoformat() if doc.proxima_revision else None}


def resumen_para_lista(doc, m) -> dict:
    """Campos del gestor que se añaden al listado y a la ficha (compatibles con la API de siempre)."""
    from app.services.documentos.versiones import vigente
    v = vigente(doc)
    return {"carpeta_id": doc.carpeta_id, "tipo_id": doc.tipo_id, "clasificacion": doc.clasificacion,
            "clasificacion_efectiva": m.clasificacion_de(doc) if m is not None else maxima([doc.clasificacion]),
            "metadatos": doc.metadatos or {}, "version_vigente": v.version_num if v is not None else None,
            "eliminado_en": doc.eliminado_en.isoformat() if doc.eliminado_en else None,
            "estado_indice": doc.estado_indice,
            "proxima_revision": doc.proxima_revision.isoformat() if doc.proxima_revision else None}


__all__ = ["obtener", "mover", "clasificar", "tipo_y_metadatos", "mi_acceso", "exigir_ia_externa", "ia_para_documento",
           "clasificacion_efectiva", "clasificacion_por_defecto", "resumen_para_lista"]
