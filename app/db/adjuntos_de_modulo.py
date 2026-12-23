"""Documentos propiedad de un módulo: cascada y ficheros al borrar (D-27, 01-12-2026).

Sustituye a `app/db/portal_chat_borrado.py` (adjuntos del chat del portal y del chat en vivo) y a la
parte de ficheros de `app/db/cuaderno_borrado.py`, y hace lo que antes hacían las claves ajenas en
cascada de las siete tablas de adjuntos (docs/DOCUMENTOS.md §28):

- `before_flush`: si se borra por el ORM una ficha dueña (gasto, página del cuaderno, persona dueña
  del cuaderno, conversación o mensaje de un chat, proyecto, proveedor), sus documentos de módulo
  (`app/services/documentos/adjuntos.MODULOS[...].cascada`) se borran en el mismo vaciado; el
  bloqueo legal se comprueba también para ellos (`bloqueo_legal.comprobar_borrados`).
- `after_flush`: de cada documento de módulo borrado (y de cada versión suelta de uno) se apuntan
  sus ficheros (versiones y miniatura) con su almacén.
- `after_commit`: se quitan del almacén. Si la transacción se deshace, no se toca nada.

Lo que se borra fuera del ORM (en bloque, o la cascada de la base) lo recoge el barrido diario
`adjuntos.purgar_huerfanos` (`app/worker.py::documentos_purgar_adjuntos_huerfanos`).

Lo registra `app/models/__init__.py` con todos los modelos ya cargados (un modelo no importa
servicios; esto los importa en diferido).
"""
from __future__ import annotations

import logging

from sqlalchemy import event
from sqlalchemy.orm import Session
from app.db.bloqueo_legal import comprobar_borrados

log = logging.getLogger(__name__)

_CLAVE = "adjuntos_de_modulo_ficheros_a_borrar"
_CLASES: dict = {}


def _clases_duenas() -> dict:
    """{clase: [(módulo, entidad)]} de las fichas cuyo borrado arrastra documentos de módulo."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.documentos.adjuntos import MODULOS
    from app.services.documentos.adjuntos import _clase  # import tardío: ídem
    if not _CLASES:
        for m in MODULOS.values():
            for entidad, ruta in m.cascada.items():
                _CLASES.setdefault(_clase(ruta), []).append((m.clave, entidad))
    return _CLASES


def _cascada(session, flush_context, instances) -> None:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.documentos.adjuntos import enlazado
    if not session.deleted:
        return
    clases = _clases_duenas()
    por_borrar: dict[tuple, list] = {}
    for obj in list(session.deleted):
        for clave_modulo, entidad in clases.get(type(obj), ()):
            por_borrar.setdefault((clave_modulo, entidad), []).append(str(obj.id))
    if not por_borrar:
        return
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document
    anadidos = False
    with session.no_autoflush:
        for (clave_modulo, entidad), ids in por_borrar.items():
            for doc in session.query(Document).filter(Document.modulo == clave_modulo,
                                                      enlazado(entidad, ids)).all():
                if doc not in session.deleted:
                    session.delete(doc)
                    anadidos = True
    if anadidos:
        comprobar_borrados(session)


def _apuntar(session, flush_context) -> None:
    # import tardío: ciclo con app.models.documents
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.documentos.adjuntos import ALMACEN_DOCUMENTOS
    from app.services.documentos.adjuntos import ficheros_de  # import tardío: ídem
    from app.models.documents import Document, DocumentVersion  # import tardío: ídem
    pares = []
    for obj in session.deleted:
        if isinstance(obj, Document) and obj.modulo:
            pares.extend(ficheros_de(obj))
        elif isinstance(obj, DocumentVersion) and obj.file_key:
            doc = obj.__dict__.get("document")
            if doc is not None and getattr(doc, "modulo", None):
                pares.append((obj.almacen or ALMACEN_DOCUMENTOS, obj.file_key))
    if pares:
        session.info.setdefault(_CLAVE, []).extend(pares)


def apuntar_fichero(session, almacen: str, clave: str) -> None:
    """Quita ese fichero de su almacén cuando la transacción se confirme (nada si se deshace). Lo usan las
    retiradas que dejan el documento (p. ej. el adjunto de un mensaje borrado del chat del portal)."""
    if clave:
        session.info.setdefault(_CLAVE, []).append((almacen, clave))


def _tras_confirmar(session) -> None:
    pares = session.info.pop(_CLAVE, None)
    if not pares:
        return
    # import tardío: los tests sustituyen `borrar_fichero`
    from app.services.documentos.adjuntos import borrar_fichero
    for almacen, clave in dict.fromkeys(pares):
        try:
            borrar_fichero(almacen, clave)
        except Exception:  # un fichero que no está no impide el resto
            log.warning("documentos de módulo: no se pudo borrar el fichero %s (%s)", clave, almacen, exc_info=True)


def _descartar(session, previous_transaction) -> None:
    session.info.pop(_CLAVE, None)


def registrar() -> None:
    if not event.contains(Session, "before_flush", _cascada):
        event.listen(Session, "before_flush", _cascada)
        event.listen(Session, "after_flush", _apuntar)
        event.listen(Session, "after_commit", _tras_confirmar)
        event.listen(Session, "after_soft_rollback", _descartar)
