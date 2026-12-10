"""Fuente `documento`: la versión vigente (o la última) de cada documento del gestor (F1).

- Qué se indexa: la versión `vigente`; si no hay ninguna, la última (borrador o en aprobación:
  quien puede leer el documento ya ve sus versiones). Una sola versión por documento en el índice.
- Permisos: `documentos.permisos.legibles` (el contrato de F1, el mismo predicado que la lista y la
  carpeta), más fuera la papelera y lo archivado. RLS por empresa debajo.
- Clasificación efectiva (D6): la más alta de la del documento, su carpeta y las de arriba, el
  mínimo de su tipo y la de la empresa por defecto (`Mapa.clasificacion_de`, la misma regla).
- Estado: `documents.estado_indice` (`pendiente` lo pone F1 al subir; aquí `indexado`,
  `sin_texto` o `fallido`).
"""
from __future__ import annotations

from app.db.buscar_texto import empieza_por
from typing import Optional

from sqlalchemy import and_, or_

from app.services.conocimiento.fuentes._base import EN_PAPELERA, Origen

FUENTE = "documento"


def _documento(db, org, documento_id):
    from app.db.session import sin_filtro_de_tenant
    from app.models.documents import Document
    with sin_filtro_de_tenant(db):
        return db.query(Document).filter(Document.id == documento_id, Document.organization_id == org).first()


def version_a_indexar(db, doc):
    from app.models.documents import DocumentVersion
    versiones = (db.query(DocumentVersion).filter(DocumentVersion.document_id == doc.id)
                 .order_by(DocumentVersion.version_num.desc()).all())
    vigente = next((v for v in versiones if (v.estado or "vigente") == "vigente"), None)
    return vigente or (versiones[0] if versiones else None)


def clasificacion_efectiva(db, doc) -> str:
    """Sin usuario (indexado, trabajos): la de F1 (`documentos.servicio.clasificacion_efectiva`), la misma regla."""
    from app.services.documentos.servicio import clasificacion_efectiva as de_f1
    return de_f1(db, doc)


def _con_fotogramas(db, org, version, extraccion):
    """PENDIENTE 50: a un vídeo ya transcrito se le añaden sus fotogramas (visión y vectores de imagen, con su segundo).
    Solo si la visión o los vectores de imagen están activos y el medio no pasa del tamaño de los medios."""
    from app.services.conocimiento import ajustes, vectores, vision
    from app.services.conocimiento.extraer import TRANSCRIPCION_PENDIENTE, es_video
    from app.services.s3_service import file_storage
    if extraccion.aviso == TRANSCRIPCION_PENDIENTE or not es_video(version.file_name or "", version.file_mime_type):
        return extraccion
    if not (ajustes.booleano(db, "CONOCIMIENTO_VISION", org) or vectores.vectores_de_imagen_activos(db, org)):
        return extraccion
    if version.file_size and version.file_size > ajustes.entero(db, "CONOCIMIENTO_MEDIO_MB_MAX", org, 1) * 1024 * 1024:
        return extraccion
    imagenes, aviso = vision.fotogramas(file_storage.get_file_bytes(version.file_key), version.file_name or "",
                                        ajustes.entero(db, "CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS", org, 1),
                                        ajustes.entero(db, "CONOCIMIENTO_IMAGENES_MAX", org))
    extraccion.imagenes.extend(imagenes)
    if aviso and not extraccion.aviso:
        extraccion.aviso = aviso
    return extraccion


def cargar(db, org, documento_id) -> Optional[object]:
    doc = _documento(db, org, documento_id)
    if doc is None:
        return None
    if doc.eliminado_en is not None:
        return EN_PAPELERA
    version = version_a_indexar(db, doc)
    if version is None:
        return None

    def extraer():
        from app.services.conocimiento import ajustes, medios
        from app.services.conocimiento.extraer import Extraccion, extraer as _extraer
        from app.services.s3_service import file_storage
        if medios.es_medio_de(version):
            # F5 (D11): vídeo y audio van por su transcripción (segmentos con segundos).
            hecha = medios.extraccion_de(db, org, doc, version)
            return _con_fotogramas(db, org, version, hecha)
        aj = ajustes.de_indice(db, org)
        if version.file_size and version.file_size > aj.fichero_mb_max * 1024 * 1024:
            return Extraccion(aviso="fichero_demasiado_grande")
        raw = file_storage.get_file_bytes(version.file_key)
        return _extraer(raw, version.file_name or "", version.file_mime_type, paginas_max=aj.paginas_max,
                        ocr_paginas_max=aj.ocr_paginas_max,
                        docling=ajustes.booleano(db, "CONOCIMIENTO_DOCLING", org),
                        tablas=ajustes.booleano(db, "CONOCIMIENTO_TABLAS_PDF", org))

    return Origen(fuente=FUENTE, fuente_id=doc.id, titulo=(doc.title or "")[:255],
                  clasificacion=clasificacion_efectiva(db, doc), extraer=extraer, version_id=version.id,
                  version_num=version.version_num, huella=version.huella)


def filtro(db, user, F, mapa=None, alcance=None):
    """`(Document, unión, predicado)`: lo legible por `user` (F1), fuera papelera y archivados.

    Sin persona (portal o trabajo de sistema): nada. F5: el portal nunca ve documentos internos del
    gestor; lo que se publica al cliente es la fuente `portal_documento`."""
    from sqlalchemy import false
    from app.models.documents import Document
    from app.services.documentos.permisos import legibles
    # La misma empresa en los dos lados (además de la RLS): un fragmento no puede «apuntar» a un
    # documento de otra empresa y heredar sus permisos.
    union = and_(F.fuente == FUENTE, F.fuente_id == Document.id, Document.organization_id == F.organization_id)
    if user is None:
        return Document, union, false()
    predicado = and_(Document.eliminado_en.is_(None), Document.is_archived.isnot(True),
                     legibles(db, user, mapa))
    return Document, union, predicado


def clasificaciones(db, user, ids, mapa) -> dict:
    from app.models.documents import Document
    if not ids or mapa is None:
        return {}
    return {d.id: mapa.clasificacion_de(d) for d in db.query(Document).filter(Document.id.in_(list(ids))).all()}


def al_indexar(db, org, fuente_id, estado: str) -> None:
    doc = _documento(db, org, fuente_id)
    if doc is not None:
        doc.estado_indice = estado


def pendientes(db, org, limite: int) -> list[str]:
    from app.models.documents import Document
    # D-27 (docs/DOCUMENTOS.md §28): lo que es propiedad de un módulo no entra en el índice del gestor.
    return [i for (i,) in db.query(Document.id).filter(
        Document.organization_id == org, Document.eliminado_en.is_(None), Document.modulo.is_(None),
        or_(Document.estado_indice.is_(None), Document.estado_indice == "pendiente"),
    ).order_by(Document.created_at).limit(limite)]


def todos(db, org) -> list[str]:
    from app.models.documents import Document
    return [i for (i,) in db.query(Document.id).filter(Document.organization_id == org,
                                                       Document.eliminado_en.is_(None),
                                                       Document.modulo.is_(None))]


def de_la_carpeta(db, org, carpeta_id) -> list[str]:
    """Documentos de la carpeta y de toda su rama (para refrescar su clasificación)."""
    from app.models.documents import Document, DocumentoCarpeta
    carpeta = db.get(DocumentoCarpeta, carpeta_id)
    if carpeta is None:
        return []
    # `ruta` materializada `/id/id/…/id/` (F1): la rama es todo lo que empieza por la suya.
    ramas = [i for (i,) in db.query(DocumentoCarpeta.id).filter(
        DocumentoCarpeta.organization_id == org, empieza_por(DocumentoCarpeta.ruta, carpeta.ruta))]
    return [i for (i,) in db.query(Document.id).filter(Document.carpeta_id.in_(ramas))] if ramas else []


def enlace(fuente_id: str, pagina: Optional[int] = None, segundo: Optional[float] = None) -> str:
    """F5: con `segundo` (medios), la ficha abre el reproductor en ese segundo."""
    return (f"/documents?doc={fuente_id}" + (f"&pagina={int(pagina)}" if pagina else "")
            + (f"&segundo={int(segundo)}" if segundo is not None else ""))
