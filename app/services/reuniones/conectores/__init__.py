"""Conectores «al terminar» (Teams, Zoom, Meet): HTTP común y forma normalizada.

Cada conector devuelve reuniones con la forma de `Importable` y
`servicio.guardar_importada` las convierte en reunión (sin duplicar: única
por empresa + origen + `external_id`). Las pruebas cambian `_transporte` por
un `httpx.MockTransport` (sin red).
"""
from __future__ import annotations
import logging

from dataclasses import dataclass, field
from typing import Optional

import httpx

from app.core.codigos_de_error import ErrorConCodigo
from app.core.errores import ErrorDeDominio
from app.core.reintentos_http import con_reintentos

_transporte: Optional[httpx.BaseTransport] = None


def _plazo() -> float:
    try:
        from app.services.settings_service import outbound_http_timeout
        return outbound_http_timeout(default=20)
    except Exception:
        logging.getLogger(__name__).debug("_plazo: excepcion ignorada", exc_info=True)
        return 20.0


def http(metodo: str, url: str, *, plataforma: str, **kw) -> httpx.Response:
    """Petición con errores con código (credencial, no encontrado, no responde).

    PENDIENTE 47: 429/503 con `Retry-After` se reintentan (`app/core/reintentos_http.py`): Graph,
    Zoom y Meet limitan así; antes el primer 429 era `conector_rechazado`.
    """
    # import tardío: los tests sustituyen `cliente_httpx`
    from app.core.outbound_url import ConexionBloqueada, cliente_httpx, validar_url_o_valueerror
    # PENDIENTE 134 (22-12-2026): por el validador SSRF único. Aquí llegan URLs que vienen en las respuestas
    # (`@odata.nextLink` de Graph, `download_url` de Zoom) y se siguen redirecciones: cada salto y la IP final
    # se comprueban.
    validar_url_o_valueerror(url, field=plataforma)
    opciones: dict = {"timeout": _plazo(), "follow_redirects": True}
    if _transporte is not None:
        opciones["transport"] = _transporte
    try:
        with cliente_httpx(**opciones) as c:
            r = con_reintentos(lambda: c.request(metodo, url, **kw), que=plataforma)
    except ConexionBloqueada as exc:   # el nombre resolvió a una red interna al conectar (DNS rebinding)
        raise ErrorConCodigo("url_red_no_permitida", campo=plataforma) from exc
    except ErrorDeDominio as exc:   # una redirección a una red no permitida
        raise ErrorConCodigo(exc.code or "url_no_valida", detail=str(exc.detail), **(exc.params or {})) from exc
    except httpx.HTTPError as exc:
        raise ErrorConCodigo("conector_no_responde", detail=f"{plataforma}: {exc}") from exc
    if r.status_code in (401, 403):
        raise ErrorConCodigo("credencial_rechazada", detail=f"{plataforma}: {r.text[:200]}")
    if r.status_code == 404:
        raise ErrorConCodigo("reuniones_plataforma_no_encontrada", plataforma=plataforma)
    if r.status_code >= 400:
        raise ErrorConCodigo("conector_rechazado", detail=f"{plataforma}: {r.status_code} {r.text[:200]}")
    return r


@dataclass
class Importable:
    origin: str
    external_id: str
    title: Optional[str] = None
    meeting_date: Optional[str] = None
    ends_at: Optional[str] = None
    join_url: Optional[str] = None
    organizer_email: Optional[str] = None
    participants: list = field(default_factory=list)   # [{name, email, role}]
    segments: list = field(default_factory=list)       # [{speaker, start_ms, end_ms, text, email?}]
    language: Optional[str] = None


def exigir_activo(cfg: dict, bloque: str, plataforma: str) -> None:
    if not cfg[bloque]["enabled"]:
        raise ErrorConCodigo("reuniones_conector_desactivado", plataforma=plataforma)
