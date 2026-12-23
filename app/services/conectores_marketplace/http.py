"""Cliente HTTP de los conectores del marketplace: reintentos, límites de ritmo y errores con código.

Una sola puerta de salida (09-12-2026, PENDIENTE 42), sobre la guardia SSRF central
(`app.core.outbound_url.cliente_httpx`, también en redirecciones) y las métricas por proveedor:

- **Reintentos** ante 429, 502, 503, 504 y fallos de red o de tiempo (`CONECTOR_REINTENTOS`).
- **Límite de ritmo**: con 429 (o 503) se respeta `Retry-After` (segundos) hasta
  `CONECTOR_ESPERA_MAXIMA_SEGUNDOS`; sin cabecera, espera exponencial 1, 2, 4… s con el mismo tope.
- **Errores con código** (`ErrorDeConector`): nunca el token ni la cabecera de autorización; solo el
  estado HTTP y el mensaje de la fuente, recortado.

Los tests sustituyen `_enviar` (una petición, sin reintentos) por un doble.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Callable, Optional

from app.services.conectores_marketplace.base import ErrorDeConector
import httpx
from app.core.metrics import track_external_call
from app.services.alm_uso.proveedores.http import siguiente_de_link as _de_alm
from app.services.settings_service import outbound_http_timeout

logger = logging.getLogger(__name__)

_CODIGOS = {400: "BAD_REQUEST", 401: "AUTH_FAILED", 403: "FORBIDDEN", 404: "NOT_FOUND", 409: "CONFLICT",
            429: "RATE_LIMITED"}
_REINTENTABLES = frozenset({429, 502, 503, 504})


def mensaje_de_fuente(resp) -> str:
    try:
        cuerpo = resp.json()
    except Exception:  # cuerpo que no es JSON
        logging.getLogger(__name__).debug("conector: el cuerpo de la respuesta no es JSON", exc_info=True)
        return str(getattr(resp, "text", "") or "")[:300]
    if isinstance(cuerpo, list) and cuerpo and isinstance(cuerpo[0], dict):
        cuerpo = cuerpo[0]                       # Salesforce: [{"message", "errorCode"}]
    if isinstance(cuerpo, dict):
        err = cuerpo.get("error")
        if isinstance(err, dict):
            msg = err.get("message")
            if isinstance(msg, dict):            # OData v2 (SAP): {"error": {"message": {"value"}}}
                msg = msg.get("value")
            return str(msg or err.get("code") or "")[:300]
        detalle = cuerpo.get("o:errorDetails")   # NetSuite REST
        if isinstance(detalle, list) and detalle:
            return str(detalle[0].get("detail") or "")[:300]
        return str(cuerpo.get("error_description") or err or cuerpo.get("message")
                   or cuerpo.get("errorSummary") or cuerpo.get("title") or "")[:300]
    return ""


def _espera(resp, intento: int, tope: float) -> float:
    crudo = None
    if resp is not None:
        crudo = (getattr(resp, "headers", None) or {}).get("Retry-After") \
            or (getattr(resp, "headers", None) or {}).get("retry-after")
    try:
        segundos = float(crudo) if crudo is not None else float(2 ** intento)
    except (TypeError, ValueError):
        segundos = float(2 ** intento)
    return max(0.0, min(segundos, tope))


class ClienteConReintentos:
    def __init__(self, *, timeout: float, metrica: str, reintentos: int = 3, espera_maxima: float = 30.0,
                 dormir: Callable[[float], None] = time.sleep):
        self.timeout = timeout
        self.metrica = metrica
        self.reintentos = max(0, int(reintentos))
        self.espera_maxima = float(espera_maxima)
        self.dormir = dormir
        #: Peticiones hechas (incluidos reintentos): lo dice la prueba y la sincronización.
        self.llamadas = 0

    # Una petición, sin reintentos. Los tests la sustituyen.
    def _enviar(self, metodo: str, url: str, **kw):
        # import tardío: los tests sustituyen `cliente_httpx`
        from app.core.outbound_url import cliente_httpx, validate_outbound_url

        validate_outbound_url(url, field="conector", require_https=True)
        with track_external_call(self.metrica):
            with cliente_httpx(timeout=self.timeout, follow_redirects=True) as c:
                return c.request(metodo, url, **kw)

    def peticion(self, metodo: str, url: str, **kw):

        intento = 0
        while True:
            self.llamadas += 1
            try:
                resp = self._enviar(metodo, url, **kw)
            except PermissionError as exc:
                raise ErrorDeConector("URL_NOT_ALLOWED", "La dirección de la fuente no está permitida") from exc
            except (httpx.TimeoutException, httpx.HTTPError) as exc:
                codigo = "TIMEOUT" if isinstance(exc, httpx.TimeoutException) else "NETWORK"
                if intento < self.reintentos:
                    self.dormir(_espera(None, intento, self.espera_maxima))
                    intento += 1
                    continue
                raise ErrorDeConector(codigo, f"No se pudo hablar con la fuente: {type(exc).__name__}") from exc
            if resp.status_code in _REINTENTABLES and intento < self.reintentos:
                espera = _espera(resp, intento, self.espera_maxima)
                logger.info("conector %s: HTTP %s, reintento %s en %.1f s", self.metrica, resp.status_code,
                            intento + 1, espera)
                self.dormir(espera)
                intento += 1
                continue
            if resp.status_code >= 400:
                codigo = _CODIGOS.get(resp.status_code, "SERVER_ERROR" if resp.status_code >= 500 else "BAD_REQUEST")
                raise ErrorDeConector(codigo, f"HTTP {resp.status_code}: {mensaje_de_fuente(resp)}",
                                      estado_http=resp.status_code)
            return resp

    def json(self, metodo: str, url: str, **kw) -> Any:
        resp = self.peticion(metodo, url, **kw)
        if resp.status_code == 204 or not (getattr(resp, "content", b"") or getattr(resp, "text", "")):
            return {}
        try:
            return resp.json()
        except Exception as exc:
            raise ErrorDeConector("BAD_RESPONSE", "La fuente no devolvió JSON") from exc

    def get(self, url: str, **kw) -> Any:
        return self.json("GET", url, **kw)


def cliente_para(db, metrica: str) -> ClienteConReintentos:
    from app.core.config import settings
    return ClienteConReintentos(timeout=outbound_http_timeout(db, default=30), metrica=metrica,
                                reintentos=settings.CONECTOR_REINTENTOS,
                                espera_maxima=settings.CONECTOR_ESPERA_MAXIMA_SEGUNDOS)


def siguiente_de_link(cabeceras: Optional[dict]) -> Optional[str]:
    """La URL `rel="next"` de una cabecera Link (Greenhouse)."""
    return _de_alm(dict(cabeceras or {}))
