"""Reintentos comunes de las llamadas salientes a APIs de terceros (PENDIENTE 47, 09-12-2026).

Antes solo los conectores del marketplace (`ClienteConReintentos`) respetaban los límites de
los proveedores; NVD, OSV, EPSS, KEV, Jira, Graph, Xero, QuickBooks y OpenExchangeRates
fallaban al primer 429. `con_reintentos` repite la llamada ante 429, 502, 503 y 504 (y fallo
de red) respetando `Retry-After` en segundos o como fecha HTTP, hasta `CONECTOR_REINTENTOS`
reintentos y con espera máxima `CONECTOR_ESPERA_MAXIMA_SEGUNDOS`; sin cabecera, 1, 2, 4… s.
La última respuesta se devuelve tal cual: quien llama decide (normalmente `raise_for_status`).
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Callable, Optional

import httpx

logger = logging.getLogger(__name__)

REINTENTABLES = frozenset({429, 502, 503, 504})

#: Sustituible en tests (no se duerme de verdad).
dormir: Callable[[float], None] = time.sleep


def espera_de(cabecera: Optional[str], intento: int, tope: float) -> float:
    """Segundos a esperar: `Retry-After` (segundos o fecha HTTP) o exponencial; nunca más de `tope`."""
    segundos: Optional[float] = None
    if cabecera:
        try:
            segundos = float(cabecera)
        except ValueError:
            try:
                fecha = parsedate_to_datetime(cabecera)
                segundos = (fecha - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError):
                segundos = None
    if segundos is None:
        segundos = float(2 ** intento)
    return max(0.0, min(segundos, tope))


def con_reintentos(enviar: Callable[[], httpx.Response], *, reintentos: Optional[int] = None,
                   tope: Optional[float] = None, que: str = "") -> httpx.Response:
    """Llama a `enviar()` y repite ante 429/5xx transitorio o fallo de red."""
    from app.core.config import settings
    n = int(settings.CONECTOR_REINTENTOS if reintentos is None else reintentos)
    tope = float(settings.CONECTOR_ESPERA_MAXIMA_SEGUNDOS if tope is None else tope)
    for intento in range(n + 1):
        try:
            r = enviar()
        except (httpx.TransportError,) as exc:
            if intento >= n:
                raise
            espera = espera_de(None, intento, tope)
            logger.info("reintento %s/%s de %s tras %s (%.1fs)", intento + 1, n, que, type(exc).__name__, espera)
            dormir(espera)
            continue
        if r.status_code not in REINTENTABLES or intento >= n:
            return r
        espera = espera_de(r.headers.get("Retry-After"), intento, tope)
        logger.info("reintento %s/%s de %s tras HTTP %s (%.1fs)", intento + 1, n, que, r.status_code, espera)
        dormir(espera)
    raise AssertionError("inalcanzable")  # pragma: no cover


async def _dormir_async(segundos: float) -> None:
    import asyncio
    await asyncio.sleep(segundos)

#: Sustituible en tests.
dormir_async = _dormir_async


async def con_reintentos_async(enviar, *, reintentos: Optional[int] = None, tope: Optional[float] = None,
                               que: str = "") -> httpx.Response:
    """Lo mismo que `con_reintentos` para llamadas asíncronas (`enviar` devuelve un awaitable)."""
    from app.core.config import settings
    n = int(settings.CONECTOR_REINTENTOS if reintentos is None else reintentos)
    tope = float(settings.CONECTOR_ESPERA_MAXIMA_SEGUNDOS if tope is None else tope)
    for intento in range(n + 1):
        try:
            r = await enviar()
        except httpx.TransportError as exc:
            if intento >= n:
                raise
            logger.info("reintento %s/%s de %s tras %s", intento + 1, n, que, type(exc).__name__)
            await dormir_async(espera_de(None, intento, tope))
            continue
        if r.status_code not in REINTENTABLES or intento >= n:
            return r
        logger.info("reintento %s/%s de %s tras HTTP %s", intento + 1, n, que, r.status_code)
        await dormir_async(espera_de(r.headers.get("Retry-After"), intento, tope))
    raise AssertionError("inalcanzable")  # pragma: no cover
