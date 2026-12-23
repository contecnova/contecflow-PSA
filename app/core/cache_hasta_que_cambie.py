"""Caché que sigue valiendo mientras nadie cambie lo que se leyó para calcularla (PENDIENTE 87, 17-12-2026).

Docs: docs/RENDIMIENTO.md («Caché hasta que cambie»). La usan los paneles pesados (`dashboard_service.con_cache_del_panel`).

Antes un panel se recalculaba a los 60 s aunque nada hubiera cambiado: casi cada apertura pagaba el cálculo entero. Ahora:

- mientras se calcula, se apuntan solas las tablas que lee (todo el SQL pasa por el enganche del motor: ORM, SQL a mano
  y cargas perezosas); nadie mantiene una lista a mano;
- cada transacción que escribe deja en Redis, al confirmar, la marca de sus tablas en su empresa (la de la sesión; sin
  ella, la escritura cuenta para todas);
- los primeros `fresco_s` segundos se sirve lo guardado. Después, solo si ninguna de sus tablas se ha escrito desde que
  se empezó a calcular, y como mucho `maximo_s`. Nunca se ve algo más viejo que con el TTL de antes.

Sin Redis las marcas de otro proceso no se verían: se queda en `fresco_s`.
"""
from __future__ import annotations

import logging
import re
import time
from contextvars import ContextVar
from typing import Any, Callable, Optional

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core import cache_compartida as cache
from app.db.base import Base

logger = logging.getLogger(__name__)

#: Segundos de holgura entre una escritura y un cálculo: la marca se pone justo antes del COMMIT, y la réplica de
#: lectura o el reloj de otra máquina pueden ir algo por detrás.
MARGEN_S = 10.0
_VIDA_DE_LAS_MARCAS_S = 2 * 86400
_PREFIJO = "cf:cambios"
#: Ámbitos de las marcas además de cada empresa: lo escrito sin empresa (cuenta para todas) y lo de cualquiera.
_COMUN, _CUALQUIERA = "comun", "cualquiera"

#: Lo que se calcula con tablas derivadas cambia cuando cambia su origen.
_DERIVADAS = {t: ("imputations", "exchange_rates")
              for t in ("resumen_imputaciones_mes", "resumen_imputaciones_total", "resumen_imputaciones_estado")}
#: Se leen fuera del cálculo (ajustes en la memoria del proceso, la persona de la sesión): cuentan siempre.
_SIEMPRE = frozenset({"app_settings", "organizations", "users"})
#: Columnas que se escriben al entrar y no cambian ninguna cifra.
_SIN_EFECTO = {"users": frozenset({"last_login", "updated_at", "locked_until", "mfa_last_timestep"})}

#: Lo que sigue a FROM, JOIN o una coma (`FROM a, b`): una columna que se llame como una tabla va tras un punto.
_LEIDAS_EN = re.compile(r'(?:\bFROM|\bJOIN|,)\s+(?:"?\w+"?\.)??"?(\w+)', re.IGNORECASE)
_ESCRITURA = re.compile(r'\s*(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+(?:ONLY\s+)?(?:"?\w+"?\.)?"?(\w+)"?', re.IGNORECASE)
_ASIGNADAS = re.compile(r'"?(\w+)"?\s*=')
_PENDIENTES, _SESION = "cambios_sin_confirmar", "sesion_de_los_cambios"

_leidas: ContextVar[Optional[set]] = ContextVar("tablas_leidas", default=None)


# ── Lo que se lee y lo que se escribe ─────────────────────────────────────────

def _escribe(sentencia: str) -> Optional[str]:
    """La tabla que escribe la sentencia, o None si no escribe ninguna (o nada que cambie una cifra)."""
    m = _ESCRITURA.match(sentencia)
    if m is None:
        return None
    tabla = m.group(1).lower()
    sin_efecto = _SIN_EFECTO.get(tabla)
    if sin_efecto and sentencia.lstrip()[:6].upper() == "UPDATE":
        asignadas = re.split(r"\sWHERE\s", sentencia[m.end():], maxsplit=1, flags=re.IGNORECASE)[0]
        if set(_ASIGNADAS.findall(asignadas)) <= sin_efecto:
            return None
    return tabla


def _al_ejecutar(conexion, cursor, sentencia, parametros, contexto, muchas) -> None:
    leidas = _leidas.get()
    if leidas is not None:
        leidas.update(_LEIDAS_EN.findall(sentencia))
    tabla = _escribe(sentencia)
    if tabla:
        conexion.info.setdefault(_PENDIENTES, set()).add((tabla, _empresa(conexion)))


def _empresa(conexion) -> Optional[str]:
    """La empresa de la sesión que escribe; None si no tiene una (cuenta para todas)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.db.rls import NINGUNA
    from app.db.rls import tenant_de  # import tardío: ídem
    info = conexion.info.get(_SESION)
    empresa = tenant_de(info) if info is not None else ""
    return None if empresa in ("", NINGUNA) else empresa


def _al_empezar(sesion, transaccion, conexion) -> None:
    conexion.info[_SESION] = sesion.info


def _al_confirmar(conexion) -> None:
    conexion.info.pop(_SESION, None)
    cambios = conexion.info.pop(_PENDIENTES, None)
    if cambios:
        marcar(cambios)


def _al_deshacer(conexion) -> None:
    conexion.info.pop(_SESION, None)
    conexion.info.pop(_PENDIENTES, None)


def registrar() -> None:
    if not event.contains(Engine, "before_cursor_execute", _al_ejecutar):
        event.listen(Engine, "before_cursor_execute", _al_ejecutar)
        event.listen(Engine, "commit", _al_confirmar)
        event.listen(Engine, "rollback", _al_deshacer)
        event.listen(Session, "after_begin", _al_empezar)


# ── Las marcas ────────────────────────────────────────────────────────────────

def marcar(cambios: set) -> None:
    """Deja la marca de `{(tabla, empresa o None)}`. Un fallo no rompe la escritura."""
    r = cache.cliente()
    if r is None:
        return
    ahora = time.time()
    marcas: dict[str, dict] = {_CUALQUIERA: {}}
    for tabla, org in cambios:
        marcas[_CUALQUIERA][tabla] = ahora
        marcas.setdefault(str(org or _COMUN), {})[tabla] = ahora
    try:
        tuberia = r.pipeline(transaction=False)
        for ambito, tablas in marcas.items():
            tuberia.hset(f"{_PREFIJO}:{ambito}", mapping=tablas)
            tuberia.expire(f"{_PREFIJO}:{ambito}", _VIDA_DE_LAS_MARCAS_S)
        tuberia.execute()
    except Exception:  # la entrada caduca igual
        logger.warning("marcas de cambios no guardadas", exc_info=True)


def _sin_cambios(org: Any, tablas: list, desde: float) -> bool:
    """Nadie ha escrito en `tablas` desde `desde` (en la empresa; sin empresa, en ninguna)."""
    r = cache.cliente()
    if r is None or not tablas:
        return False
    try:
        tuberia = r.pipeline(transaction=False)
        for ambito in ((str(org), _COMUN) if org else (_CUALQUIERA,)):
            tuberia.hmget(f"{_PREFIJO}:{ambito}", tablas)
        marcas = [float(m) for fila in tuberia.execute() for m in fila if m is not None]
    except Exception:  # ante la duda, se recalcula
        logger.warning("marcas de cambios no leídas", exc_info=True)
        return False
    return max(marcas, default=0.0) < desde - MARGEN_S


# ── La caché ──────────────────────────────────────────────────────────────────

def _tablas(palabras: set) -> list:
    tablas = {p for p in palabras if p in Base.metadata.tables} | _SIEMPRE
    return sorted(tablas.union(*(_DERIVADAS.get(t, ()) for t in tablas)))


def calcular_anotando(calcular: Callable[[], Any]) -> tuple[Any, list, float]:
    """(valor de `calcular()`, tablas que leyó —con sus derivadas y las de siempre—, hora de inicio).

    Para los resúmenes guardados en la base (PENDIENTE 147, `app/services/resumenes_precalculados.py`).
    """
    desde, leidas = time.time(), set()
    ficha = _leidas.set(leidas)
    try:
        valor = calcular()
    finally:
        _leidas.reset(ficha)
    tablas = _tablas(leidas)
    de_fuera = _leidas.get()
    if de_fuera is not None:
        de_fuera.update(tablas)
    return valor, tablas, desde


def sin_cambios_desde(org: Any, tablas: list, desde: float) -> bool:
    """Nadie ha escrito en `tablas` desde `desde` (epoch) en la empresa. Sin Redis o sin tablas: False."""
    return _sin_cambios(org, list(tablas), desde)


def _vigente(entrada: Any, org: Any, fresco_s: int) -> bool:
    if not isinstance(entrada, dict) or "tablas" not in entrada:
        return False
    return time.time() - entrada["desde"] < fresco_s or _sin_cambios(org, entrada["tablas"], entrada["desde"])


def obtener_o_calcular(nombre: str, organization_id: Any, calcular: Callable[[], Any], *, fresco_s: int,
                       maximo_s: int, partes: Any = None) -> Any:
    """Lo guardado si vale (ver la cabecera); si no, `calcular()`, guardado con las tablas que ha leído."""
    entrada = cache.obtener(nombre, organization_id, partes)
    if not _vigente(entrada, organization_id, fresco_s):
        desde, leidas = time.time(), set()
        ficha = _leidas.set(leidas)
        try:
            valor = calcular()
        finally:
            _leidas.reset(ficha)
        entrada = {"valor": valor, "desde": desde, "tablas": _tablas(leidas)}
        vida = max(fresco_s, maximo_s) if cache.cliente() is not None else fresco_s
        cache.guardar(nombre, organization_id, entrada, vida, partes)
    de_fuera = _leidas.get()
    if de_fuera is not None:      # una caché dentro de otra: la de fuera depende también de lo de dentro
        de_fuera.update(entrada["tablas"])
    return cache.como_json(entrada["valor"])
