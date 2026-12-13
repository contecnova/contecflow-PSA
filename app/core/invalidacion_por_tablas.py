"""Invalidar entradas de la caché común al confirmar escrituras en unas tablas (PENDIENTE 78, 13-12-2026).

Uso (una vez, al importar el módulo que cachea):

    from app.core.invalidacion_por_tablas import vigilar
    vigilar("fde.cuentas", {"fde_asignaciones", "cliente_despliegues", ...})

Al confirmar (`after_commit`) una sesión que escribió en alguna de esas tablas, se borran de
`app.core.cache_compartida` las claves que empiezan por ese nombre en la empresa de cada fila escrita
(en todas, si la escritura es masiva —`query.update/delete`— o la fila no tiene empresa). Si la sesión
se deshace, no se borra nada. Un fallo al invalidar no rompe la escritura: queda el TTL.
"""
from __future__ import annotations

import logging

from sqlalchemy import event
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

_VIGILADAS: dict[str, set[str]] = {}   # tabla -> nombres de caché
_PENDIENTES = "_invalidacion_por_tablas_pendiente"
_TODAS = "*"


def vigilar(nombre: str, tablas) -> None:
    for t in tablas:
        _VIGILADAS.setdefault(t, set()).add(nombre)
    _registrar()


def _anotar(session, tabla: str, organization_id) -> None:
    for nombre in _VIGILADAS.get(tabla, ()):
        session.info.setdefault(_PENDIENTES, set()).add((nombre, organization_id or _TODAS))


def _tras_escribir(session, flush_context) -> None:
    for obj in (*session.new, *session.dirty, *session.deleted):
        tabla = getattr(obj, "__tablename__", "")
        if tabla in _VIGILADAS:
            _anotar(session, tabla, getattr(obj, "organization_id", None))


def _escritura_masiva(estado) -> None:
    if not (estado.is_update or estado.is_delete):
        return
    mapper = estado.bind_mapper
    tabla = getattr(getattr(mapper, "local_table", None), "name", "") if mapper is not None else ""
    if tabla in _VIGILADAS:
        _anotar(estado.session, tabla, None)


def _tras_confirmar(session) -> None:
    pendientes = session.info.pop(_PENDIENTES, None)
    if not pendientes:
        return
    from app.core import cache_compartida as cache
    for nombre, org in pendientes:
        try:
            cache.invalidar(nombre, None if org == _TODAS else org)
        except Exception:  # noqa: BLE001 — queda el TTL
            logger.warning("invalidación de la caché %s no hecha", nombre, exc_info=True)


def _tras_deshacer(session, previous_transaction=None) -> None:
    if session.in_transaction():
        return
    session.info.pop(_PENDIENTES, None)


def _registrar() -> None:
    if not event.contains(Session, "after_flush", _tras_escribir):
        event.listen(Session, "after_flush", _tras_escribir)
        event.listen(Session, "do_orm_execute", _escritura_masiva)
        event.listen(Session, "after_commit", _tras_confirmar)
        event.listen(Session, "after_soft_rollback", _tras_deshacer)
