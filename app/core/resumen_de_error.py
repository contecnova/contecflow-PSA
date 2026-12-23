"""Un fallo capturado, contado sin filtrar su texto interno (PENDIENTE 112, 22-12-2026).

Antes 38 sitios devolvían en «error» el `str()` de la excepción: el texto crudo de la excepción (en inglés, con URLs, cuerpos de
respuesta de terceros o detalles de la base) llegaba a la API, a la pantalla, a la IA o al historial de una
automatización. Ahora va el texto del catálogo (`app/core/codigos_de_error.py`) con su `code` y `params`, que la
interfaz traduce al idioma de quien lo lee; el detalle técnico queda en el registro.

    except Exception as exc:
        return {"ok": False, **resumen_de_error(exc, codigo="servicio_externo_fallido", servicio="DocuSign")}

Vigilante: `tests/test_sin_hardcode.py::test_sin_error_con_texto_de_excepcion`.
"""
from __future__ import annotations

import logging
from typing import Any

from app.core.codigos_de_error import ErrorConCodigo, _serializables, texto
from app.core.errores import ErrorDeDominio

logger = logging.getLogger(__name__)

_LARGO_EN_EL_REGISTRO = 300


def estado_http(exc: BaseException) -> int | None:
    """El estado HTTP de un fallo de un tercero, si lo trae (httpx, urllib, SDKs con `.status`)."""
    for valor in (getattr(getattr(exc, "response", None), "status_code", None), getattr(exc, "status_code", None),
                  getattr(exc, "status", None), getattr(exc, "code", None)):
        if isinstance(valor, int) and 100 <= valor <= 599:
            return valor
    return None


def descripcion_segura(exc: BaseException) -> str:
    """«Clase (HTTP 403)»: lo que se puede enseñar de un fallo sin su texto (criterio de la CMDB, 09-12-2026)."""
    estado = estado_http(exc)
    return f"{type(exc).__name__} (HTTP {estado})" if estado else type(exc).__name__


def _con_codigo_propio(exc: BaseException) -> BaseException | None:
    """El primer error de la cadena explícita (`raise ... from`, p. ej. envuelto por httpx) que trae su código.

    Solo `__cause__`: el contexto implícito puede ser otro fallo ya atendido que no tiene que ver."""
    vistos: set[int] = set()
    actual: BaseException | None = exc
    while actual is not None and id(actual) not in vistos:
        vistos.add(id(actual))
        if isinstance(actual, ErrorConCodigo) or (isinstance(actual, ErrorDeDominio) and actual.code):
            return actual
        codigo = getattr(actual, "codigo", None)
        if isinstance(codigo, str) and codigo and isinstance(getattr(actual, "params", None), dict):
            return actual
        actual = actual.__cause__
    return None


def resumen_de_error(exc: BaseException, *, codigo: str = "error_interno", **params: Any) -> dict[str, Any]:
    """`{"error", "code", "params"}` de `exc`: el código propio si lo trae, si no `codigo` con `params`.

    Un tercero que responde con un estado HTTP (`servicio_externo_fallido` y la excepción lo trae) sale como
    `servicio_externo_http` con `{estado}`: el estado ayuda a quien administra la integración; el cuerpo de la
    respuesta, no (puede llevar datos internos del tercero) y queda solo en el registro.
    """
    propio = _con_codigo_propio(exc)
    if isinstance(propio, ErrorConCodigo):
        cod, datos = propio.codigo, dict(propio.params or {})
    elif isinstance(propio, ErrorDeDominio) and propio.code:
        cod, datos = propio.code, dict(propio.params or {})
    elif propio is not None:            # p. ej. `outbound_url.ConexionBloqueada`: `codigo` y `params` del catálogo
        cod, datos = propio.codigo, _serializables(dict(propio.params or {}))
        logger.warning("%s (%s): %s", cod, type(exc).__name__, str(exc)[:_LARGO_EN_EL_REGISTRO])
    else:
        cod, datos = codigo, _serializables(params)
        estado = estado_http(exc)
        if cod == "servicio_externo_fallido" and estado:
            cod, datos = "servicio_externo_http", {**datos, "estado": estado}
        logger.warning("%s (%s): %s", cod, type(exc).__name__, str(exc)[:_LARGO_EN_EL_REGISTRO])
    return {"error": texto(cod, datos), "code": cod, "params": datos}
