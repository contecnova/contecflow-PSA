"""«Mi cuaderno»: instantáneas al borrar páginas (antes al final de `app/models/cuaderno.py`).

Las páginas se borran por el ORM (pantalla, papelera, retención, RGPD): antes de
confirmar se apuntan; después de confirmar se borran sus instantáneas de
`document_collab_snapshots`. Si la transacción se deshace, no se toca nada.

D-27 (01-12-2026, migración 257): los adjuntos del cuaderno son documentos del gestor con
módulo `cuaderno`; se borran con su página y sus ficheros al confirmar en
`app/db/adjuntos_de_modulo.py` (antes, aquí).

23-11-2026 (prueba global): sale del modelo porque un modelo no importa servicios
(`file_storage`) y para no cerrar el ciclo modelo -> app/db -> modelo. Lo registra
`app/models/__init__.py` cuando ya están cargados todos los modelos.
"""
from __future__ import annotations

import logging

from sqlalchemy import event
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)

_CLAVE = "cuaderno_pendiente_de_borrar"


def _apuntar(session, flush_context) -> None:
    # import tardío: ciclo con app.models.cuaderno
    from app.models.cuaderno import NotebookPage
    paginas = [obj.id for obj in session.deleted if isinstance(obj, NotebookPage)]
    if paginas:
        p = session.info.setdefault(_CLAVE, {"paginas": []})
        p["paginas"].extend(paginas)


def _tras_borrar(session) -> None:
    pendiente = session.info.pop(_CLAVE, None)
    if not pendiente:
        return
    if pendiente["paginas"]:
        try:
            from app.db.contexto_de_tenant import declarar_sistema
            from app.db.session import SessionLocal, sin_filtro_de_tenant
            from app.models.document_collab import DocumentCollabSnapshot
            with SessionLocal() as s:
                declarar_sistema(s, "cuaderno: borrar instantáneas de páginas borradas")
                with sin_filtro_de_tenant(s):
                    s.query(DocumentCollabSnapshot).filter(
                        DocumentCollabSnapshot.document_id.in_(pendiente["paginas"])).delete(synchronize_session=False)
                s.commit()
        except Exception:
            log.warning("cuaderno: no se pudieron borrar las instantáneas", exc_info=True)


def _descartar(session) -> None:
    session.info.pop(_CLAVE, None)


def registrar() -> None:
    if not event.contains(Session, "after_flush", _apuntar):
        event.listen(Session, "after_flush", _apuntar)
        event.listen(Session, "after_commit", _tras_borrar)
        event.listen(Session, "after_rollback", _descartar)
