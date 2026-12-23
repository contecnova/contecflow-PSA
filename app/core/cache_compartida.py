"""Caché común con TTL por empresa: Redis si está, memoria del proceso si no (PENDIENTE 78, 13-12-2026).

Antes cada servicio que cacheaba se hacía la suya (analítica en `analytics_service`, políticas en
`cache_de_politicas`...). Esta es la común para lo que venga: API documentada en docs/RENDIMIENTO.md §5.

    from app.core import cache_compartida as cache

    datos = cache.obtener_o_calcular("dashboard.kpis", org_id, lambda: calcular(...), ttl_s=60,
                                     partes={"desde": desde, "hasta": hasta, "idioma": idioma})
    cache.invalidar("dashboard", org_id)       # todo lo que empiece por «dashboard» de esa empresa
    cache.invalidar("dashboard")               # de todas las empresas (p. ej. tras cambiar un catálogo global)

Reglas (multitenant y RGPD):

- La clave lleva SIEMPRE la empresa (`organization_id`); `None` solo para datos de plataforma (ámbito `plataforma`).
  Lo que dependa de la persona (permisos, idioma) va en `partes`: la caché no lo adivina.
- Los valores se guardan como JSON: solo datos serializables, sin objetos de la sesión.
- Con TTL siempre (`CACHE_COMPARTIDA_TTL_S` por defecto): nada vive para siempre; Redis va con `noeviction` y las
  claves sin TTL lo llenarían.
- Sin Redis (o caído) funciona igual con un diccionario por proceso con tope (`CACHE_COMPARTIDA_MAX_MEMORIA`); la
  invalidación entonces solo alcanza al proceso que la lanza (el TTL limita el desfase en los demás).
- `CACHE_COMPARTIDA_ACTIVA=0` la apaga: `obtener` devuelve siempre `None` y `obtener_o_calcular` calcula.
"""
from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from collections import OrderedDict
from typing import Any, Callable

from app.core.config import settings
import fnmatch

logger = logging.getLogger(__name__)

PREFIJO = "cf:cache"
PLATAFORMA = "plataforma"
_REINTENTO_REDIS_S = 30.0

_memoria: "OrderedDict[str, tuple[float, str]]" = OrderedDict()
_cerrojo = threading.Lock()
_redis = None
_redis_fallo_en = 0.0


def cliente():
    """Cliente de Redis o `None` (sin URL, o caído: se reintenta cada 30 s, sin tormenta de conexiones)."""
    global _redis, _redis_fallo_en
    if _redis is not None:
        return _redis
    url = settings.REDIS_CACHE_URL or settings.REDIS_URL   # PENDIENTE 130: el Redis de caché si lo hay
    if not url:
        return None
    if _redis_fallo_en and time.monotonic() - _redis_fallo_en < _REINTENTO_REDIS_S:
        return None
    try:
        import redis
        cliente = redis.from_url(url, socket_connect_timeout=1, socket_timeout=1,
                                 decode_responses=True)
        cliente.ping()
        _redis = cliente
        return _redis
    except Exception as exc:  # sin Redis la caché sigue en memoria
        _redis_fallo_en = time.monotonic()
        logger.info("Caché común sin Redis (%s): en memoria del proceso", exc)
        return None


def _fallo_redis(exc: Exception) -> None:
    global _redis, _redis_fallo_en
    _redis, _redis_fallo_en = None, time.monotonic()
    logger.warning("Caché común: Redis falló (%s); sigo en memoria", exc)


def clave(nombre: str, organization_id: Any, partes: Any = None) -> str:
    """`cf:cache:<empresa>:<nombre>[:<huella de partes>]`. La empresa va antes del nombre para invalidar por empresa."""
    ambito = str(organization_id) if organization_id else PLATAFORMA
    base = f"{PREFIJO}:{ambito}:{nombre}"
    if partes is None:
        return base
    huella = hashlib.sha256(json.dumps(partes, sort_keys=True, default=str, separators=(",", ":")).encode())
    return f"{base}:{huella.hexdigest()[:24]}"


def obtener(nombre: str, organization_id: Any, partes: Any = None) -> Any | None:
    if not settings.CACHE_COMPARTIDA_ACTIVA:
        return None
    k = clave(nombre, organization_id, partes)
    r = cliente()
    if r is not None:
        try:
            valor = r.get(k)
            return None if valor is None else json.loads(valor)
        except Exception as exc:
            _fallo_redis(exc)
    with _cerrojo:
        hit = _memoria.get(k)
        if hit is None:
            return None
        caduca, valor = hit
        if caduca < time.monotonic():
            _memoria.pop(k, None)
            return None
        _memoria.move_to_end(k)
    return json.loads(valor)


def guardar(nombre: str, organization_id: Any, valor: Any, ttl_s: int | None = None, partes: Any = None) -> None:
    if not settings.CACHE_COMPARTIDA_ACTIVA:
        return
    ttl = max(1, int(ttl_s or settings.CACHE_COMPARTIDA_TTL_S))
    k = clave(nombre, organization_id, partes)
    texto = json.dumps(valor, default=str, separators=(",", ":"))
    r = cliente()
    if r is not None:
        try:
            r.set(k, texto, ex=ttl)
            return
        except Exception as exc:
            _fallo_redis(exc)
    with _cerrojo:
        _memoria[k] = (time.monotonic() + ttl, texto)
        _memoria.move_to_end(k)
        while len(_memoria) > max(1, settings.CACHE_COMPARTIDA_MAX_MEMORIA):
            _memoria.popitem(last=False)


def obtener_o_calcular(nombre: str, organization_id: Any, calcular: Callable[[], Any], ttl_s: int | None = None,
                       partes: Any = None) -> Any:
    """El valor en caché o, si no está, `calcular()` guardado con su TTL. Devuelve siempre lo que se serializó
    (tras un acierto, lo leído del JSON: fechas como texto), igual en el primer y en el segundo uso."""
    valor = obtener(nombre, organization_id, partes)
    if valor is not None:
        return valor
    valor = calcular()
    guardar(nombre, organization_id, valor, ttl_s, partes)
    return como_json(valor)


def como_json(valor: Any) -> Any:
    """El valor tal como se leería de la caché (fechas como texto)."""
    return json.loads(json.dumps(valor, default=str))


def invalidar(prefijo: str, organization_id: Any = None) -> int:
    """Borra las claves cuyo nombre empieza por `prefijo`: de una empresa, o de todas si `organization_id` es None.
    Devuelve cuántas borró (en Redis, por SCAN: no bloquea el servidor como KEYS)."""
    patron = f"{PREFIJO}:{organization_id if organization_id else '*'}:{prefijo}"
    borradas = 0
    r = cliente()
    if r is not None:
        try:
            lote = []
            for k in r.scan_iter(match=patron + "*", count=500):
                lote.append(k)
                if len(lote) >= 500:
                    borradas += r.unlink(*lote)
                    lote = []
            if lote:
                borradas += r.unlink(*lote)
        except Exception as exc:
            _fallo_redis(exc)
    with _cerrojo:
        for k in [k for k in _memoria if fnmatch.fnmatchcase(k, patron + "*")]:
            _memoria.pop(k, None)
            borradas += 1
    return borradas


def vaciar_memoria() -> None:
    """Solo para pruebas: vacía la copia en memoria del proceso."""
    with _cerrojo:
        _memoria.clear()
