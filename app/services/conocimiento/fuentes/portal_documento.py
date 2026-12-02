"""Fuente `portal_documento`: los documentos publicados al portal de clientes (F5, D10; docs/DOCUMENTOS.md §27.1).

Son los documentos del portal (entregables, contratos, actas que el equipo comparte con el cliente,
`client_portal_service/documentos.py`). D-27 (01-12-2026, migración 257): ya no son filas de
`client_documents` sino documentos del gestor propiedad del módulo `portal_cliente` (mismo id), enlazados
con su proyecto y con lo suyo en metadatos; este índice es el de SU módulo (el del gestor no los ve). El
portal **nunca** ve documentos internos.

- Qué se indexa: título y descripción y, si `file_url` es un fichero del gestor guardado aquí
  (`/api/v1/documents/file/<clave>` o la clave de una versión de la misma empresa), su contenido
  leído del almacenamiento propio. **Nunca se descarga una URL externa** (SSRF): lo demás se indexa
  solo con título y descripción.
- Permisos: SOLO para el portal (`alcance["cliente_portal"]`): visible al cliente y de uno de SUS
  proyectos (el mismo filtro que `get_client_documents`). El personal tiene el gestor: aquí no ve
  nada (no se duplican resultados).
- Clasificación (D6): `publico` (se publicó al cliente). El CONTENIDO de un fichero del gestor solo
  entra si la clasificación efectiva de su documento es `publico`; si es mayor, solo título y
  descripción: el cliente no puede abrir ese fichero (la ruta pide sesión de personal) y el índice no
  debe dárselo a trozos.
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import unquote, urlparse

from sqlalchemy import and_, false, true

from app.services.conocimiento.fuentes import _texto
from app.services.conocimiento.fuentes._base import Origen

FUENTE = "portal_documento"
_PREFIJO_LOCAL = "/api/v1/documents/file/"
MODULO = "portal_cliente"


def _visible(Document):
    """Predicado SQL: documento del portal visible para el cliente (metadato `visible_para_el_cliente`)."""
    return and_(Document.modulo == MODULO, Document.metadatos["visible_para_el_cliente"].as_boolean() == true())


def _fila(db, org, doc_id):
    from app.db.session import sin_filtro_de_tenant
    from app.services.client_portal_service.documentos import DocumentoDelPortal
    from app.services.documentos import adjuntos as _gestor
    with sin_filtro_de_tenant(db):
        return DocumentoDelPortal.o_nada(_gestor.uno(db, MODULO, doc_id, org))


def version_del_gestor(db, org, file_url: Optional[str]):
    """La versión del gestor a la que apunta `file_url` (misma empresa), o `None` (externa o desconocida)."""
    if not file_url:
        return None
    from app.db.session import sin_filtro_de_tenant
    from app.models.documents import Document, DocumentVersion
    ruta = unquote(urlparse(file_url).path or "")
    # D-27: solo versiones de documentos del gestor (nunca las de un documento de otro módulo).
    clave = ruta[len(_PREFIJO_LOCAL):] if ruta.startswith(_PREFIJO_LOCAL) else (
        ruta.lstrip("/") if "://" not in file_url else None)
    if not clave:
        return None
    with sin_filtro_de_tenant(db):
        return (db.query(DocumentVersion).join(Document, Document.id == DocumentVersion.document_id)
                .filter(DocumentVersion.file_key == clave, Document.organization_id == org,
                        Document.modulo.is_(None)).first())


def _clasificacion(db, org, d) -> str:
    return "publico"


def _contenido_publico(db, org, d):
    """La versión del gestor cuyo contenido puede entrar (documento `publico`), o `None`."""
    version = version_del_gestor(db, org, d.file_url)
    if version is None:
        return None
    from app.models.documents import Document
    from app.services.documentos.servicio import clasificacion_efectiva
    doc = db.get(Document, version.document_id)
    if doc is None or doc.eliminado_en is not None or clasificacion_efectiva(db, doc) != "publico":
        return None
    return version


def cargar(db, org, doc_id):
    d = _fila(db, org, doc_id)
    if d is None or d.is_visible_to_client is not True:
        return None
    clasificacion = _clasificacion(db, org, d)
    cabecera = "\n\n".join(t for t in (d.title, d.description) if t)
    version = _contenido_publico(db, org, d)
    if version is None:
        return _texto.origen(FUENTE, d.id, d.title or "", d.description or "", clasificacion)

    def extraer():
        from app.services.conocimiento import ajustes
        from app.services.conocimiento.extraer import Bloque, Extraccion, extraer as _extraer
        from app.services.s3_service import file_storage
        aj = ajustes.de_indice(db, org)
        if version.file_size and version.file_size > aj.fichero_mb_max * 1024 * 1024:
            return _texto.extraccion(cabecera)
        hecho = _extraer(file_storage.get_file_bytes(version.file_key), version.file_name or "",
                         version.file_mime_type, paginas_max=aj.paginas_max, ocr_paginas_max=aj.ocr_paginas_max)
        bloques = [Bloque(texto=cabecera, parrafo=0)] + hecho.bloques if cabecera else hecho.bloques
        return Extraccion(bloques=bloques, extractor=hecho.extractor, paginas=hecho.paginas, aviso=hecho.aviso)

    from app.services.conocimiento.trocear import huella
    return Origen(fuente=FUENTE, fuente_id=d.id, titulo=(d.title or "")[:255], clasificacion=clasificacion,
                  extraer=extraer, version_id=None, huella=huella(f"{clasificacion}\n{cabecera}\n{version.huella}"))


def filtro(db, user, F, mapa=None, alcance: Optional[dict] = None):
    from app.models.documents import Document
    from app.services.documentos.adjuntos import enlazado
    union = and_(F.fuente == FUENTE, F.fuente_id == Document.id, Document.organization_id == F.organization_id)
    cliente = (alcance or {}).get("cliente_portal") if user is None else None
    if cliente is None:
        return Document, union, false()
    proyectos = list(cliente.get_project_ids() or [])
    if not proyectos:
        return Document, union, false()
    return Document, union, and_(_visible(Document), enlazado("project", proyectos),
                                 Document.organization_id == cliente.organization_id)


def clasificaciones(db, user, ids, mapa=None) -> dict:
    from app.models.documents import Document
    if not ids:
        return {}
    return {d.id: _clasificacion(db, d.organization_id, d)
            for d in db.query(Document).filter(Document.id.in_(list(ids)), Document.modulo == MODULO)}


def al_indexar(db, org, fuente_id, estado: str) -> None:
    """El estado vive en `conocimiento_indexados`."""


def pendientes(db, org, limite: int) -> list[str]:
    """Visibles sin indexar (la fila no tiene `updated_at`: un cambio llega por el evento al guardar)."""
    from app.models.conocimiento import ConocimientoIndexado as E
    from app.models.documents import Document
    q = (db.query(Document.id)
         .outerjoin(E, and_(E.organization_id == Document.organization_id, E.fuente == FUENTE,
                            E.fuente_id == Document.id))
         .filter(Document.organization_id == org, _visible(Document), E.id.is_(None))
         .limit(limite))
    return [i for (i,) in q]


def todos(db, org) -> list[str]:
    from app.models.documents import Document
    return [i for (i,) in db.query(Document.id).filter(Document.organization_id == org, _visible(Document))]


def enlace(fuente_id: str, pagina: Optional[int] = None) -> str:
    """Para el personal no hay pantalla propia (no se le devuelve); el portal la abre por `fuente`."""
    return f"/portal?documento={fuente_id}"
