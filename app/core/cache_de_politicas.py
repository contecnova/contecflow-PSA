"""Caché corta de lo que se evalúa en cada petición: rol, matriz GRC y políticas ABAC (PENDIENTE 14, 06-12-2026).

Cada petición autenticada leía de la base el rol personalizado (módulos cerrados), la casilla de la matriz GRC y si
la empresa tiene políticas ABAC activas: tres consultas fijas por petición, también en los sondeos. Aquí se guardan
como valores simples (nunca objetos del ORM) durante `POLICY_CACHE_TTL_SECONDS` (0 la apaga).

Que un cambio se vea en el acto:
- en este proceso, al escribir `CustomRole`, `RolePermission` o `ABACPolicy` (también los `UPDATE`/`DELETE`
  masivos) se vacía su espacio, y otra vez al confirmar o deshacer (lo leído entre medias pudo ser provisional);
- en los demás workers, por el canal de Redis de `app/core/settings_pubsub.py` (ámbito `politicas`); sin Redis, como
  mucho tarda el TTL.

Las claves llevan siempre la empresa: nada se comparte entre empresas (docs/seguridad/multitenant.md).
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Optional

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.config import settings

logger = logging.getLogger(__name__)

#: Espacios de la caché y el modelo cuya escritura los vacía.
ROLES, GRC, ABAC = "roles", "grc", "abac"
_TABLAS = {"custom_roles": ROLES, "grc_role_permissions": GRC, "abac_policies": ABAC}
_MAX_ENTRADAS = 10_000
_PENDIENTES = "_cache_de_politicas_pendientes"

_datos: dict[tuple, tuple[float, object]] = {}
_lock = threading.Lock()
ESTADISTICAS = {"aciertos": 0, "fallos": 0}


def _ttl() -> float:
    return float(getattr(settings, "POLICY_CACHE_TTL_SECONDS", 0) or 0)


def obtener(espacio: str, clave: tuple, calcular: Callable[[], object]) -> object:
    """El valor de (`espacio`, `clave`); si no está o ha caducado, `calcular()` (y se guarda)."""
    ttl = _ttl()
    if ttl <= 0:
        return calcular()
    ahora = time.monotonic()
    entrada = _datos.get((espacio, clave))
    if entrada is not None and entrada[0] > ahora:
        ESTADISTICAS["aciertos"] += 1
        return entrada[1]
    ESTADISTICAS["fallos"] += 1
    valor = calcular()
    with _lock:
        if len(_datos) >= _MAX_ENTRADAS:
            _datos.clear()
        _datos[(espacio, clave)] = (ahora + ttl, valor)
    return valor


def invalidar_local(espacio: Optional[str] = None) -> None:
    """Vacía un espacio (o todo) en este proceso."""
    with _lock:
        if espacio is None:
            _datos.clear()
            return
        for k in [k for k in _datos if k[0] == espacio]:
            _datos.pop(k, None)


def invalidar(espacio: Optional[str] = None) -> None:
    """Vacía un espacio aquí y avisa a los demás workers."""
    invalidar_local(espacio)
    try:
        from app.core.settings_pubsub import publish_invalidation
        publish_invalidation("politicas", espacio)
    except Exception:  # noqa: BLE001 — sin Redis queda el TTL
        logger.debug("cache_de_politicas: aviso a otros workers no enviado", exc_info=True)


# ── Invalidación al confirmar ────────────────────────────────────────────────

def _anotar(session, espacio: Optional[str]) -> None:
    if espacio:
        invalidar_local(espacio)
        session.info.setdefault(_PENDIENTES, set()).add(espacio)


@event.listens_for(Session, "after_flush")
def _tras_escribir(session, flush_context) -> None:
    for obj in list(session.new) + list(session.dirty) + list(session.deleted):
        _anotar(session, _TABLAS.get(getattr(obj, "__tablename__", "")))


@event.listens_for(Session, "do_orm_execute")
def _escritura_masiva(estado) -> None:
    if not (estado.is_update or estado.is_delete):
        return
    mapper = estado.bind_mapper
    tabla = getattr(getattr(mapper, "local_table", None), "name", "") if mapper is not None else ""
    _anotar(estado.session, _TABLAS.get(tabla))


@event.listens_for(Session, "after_commit")
def _tras_confirmar(session) -> None:
    for espacio in session.info.pop(_PENDIENTES, None) or ():
        invalidar(espacio)


@event.listens_for(Session, "after_rollback")
def _tras_deshacer(session) -> None:
    for espacio in session.info.pop(_PENDIENTES, None) or ():
        invalidar_local(espacio)
