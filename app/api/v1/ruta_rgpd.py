"""Respuestas de analítica de personas sin las personas fuera del tratamiento (PENDIENTE 7b, 09-12-2026).

La analítica de BI de siempre (utilización, horas, capacidad, previsión de recursos, productividad, uso de M365…)
no tiene un punto central: cada servicio consulta por su cuenta y devuelve filas por persona. En vez de tocar cada
endpoint, sus routers usan esta clase de ruta: tras responder, quita de las listas JSON las filas cuya persona
(`user_id` / `usuario_id`) tiene el tratamiento limitado o retiró el consentimiento para la analítica
(`app/services/rgpd_tratamiento.py`, finalidad `analitica`).

- Sin exclusiones en la empresa (lo normal) la respuesta sale tal cual: dos consultas pequeñas y nada más.
- Las filas sin persona y los totales no se tocan (los totales de una pantalla de equipo pueden incluir a la persona;
  las métricas del motor analítico la anonimizan en origen, `analitica/sql/politica.py`).
- Si quitó alguna, lo deja en la cadena de auditoría (cuántas y dónde, nunca quiénes).

Solo filtra lecturas (GET): una escritura devuelve lo que se acaba de guardar y no es analítica. En un router de
analítica, una lectura operativa (p. ej. la lista de planes de capacidad que se editan) se marca con `@uso_operativo`
y sale tal cual. En un router mixto (planificación, RACI, reservas, mesa de servicio) se usa `RutaConRgpdSoloMarcadas`
y solo se filtran las lecturas marcadas con `@analitica_de_personas`.

Capa API (como `RutaTraducida` de Certificaciones): el servicio no importa FastAPI.
"""
from __future__ import annotations

import json
from typing import Callable

from fastapi import Request, Response
from fastapi.routing import APIRoute

#: Claves que identifican a la persona de una fila.
CLAVES_DE_PERSONA = ("user_id", "usuario_id")


def _quitar(nodo, fuera: set) -> tuple[object, int]:
    """El JSON sin las filas (dicts dentro de listas) de las personas de `fuera`, y cuántas quitó."""
    if isinstance(nodo, list):
        quedan, n = [], 0
        for x in nodo:
            if isinstance(x, dict) and any(str(x.get(k)) in fuera for k in CLAVES_DE_PERSONA if x.get(k)):
                n += 1
                continue
            y, m = _quitar(x, fuera)
            quedan.append(y)
            n += m
        return quedan, n
    if isinstance(nodo, dict):
        salida, n = {}, 0
        for k, v in nodo.items():
            salida[k], m = _quitar(v, fuera)
            n += m
        return salida, n
    return nodo, 0


def filtrar_cuerpo(cuerpo: bytes, fuera: set) -> tuple[bytes | None, int]:
    """El cuerpo JSON filtrado (None si no cambia)."""
    if not fuera or not cuerpo:
        return None, 0
    try:
        datos = json.loads(cuerpo)
    except ValueError:
        return None, 0
    limpio, n = _quitar(datos, fuera)
    if not n:
        return None, 0
    return json.dumps(limpio, ensure_ascii=False, default=str).encode("utf-8"), n


def analitica_de_personas(funcion):
    """Marca una lectura de un router mixto como analítica por persona (se filtra)."""
    funcion._rgpd_analitica = True
    return funcion


def uso_operativo(funcion):
    """Marca una lectura de un router de analítica como operativa (no se filtra)."""
    funcion._rgpd_analitica = False
    return funcion


def _filtrar_con_sesion(request: Request, org: str, cuerpo: bytes, donde: str) -> bytes | None:
    """El cuerpo sin las personas fuera de la analítica (None si no cambia); deja el rastro si quitó alguna.

    La sesión sale de `get_db` tal como la resuelve la app (sus sustituciones incluidas), con el contexto de la
    empresa; corre en el pool de hilos para no bloquear el bucle de eventos.
    """
    from app.db.contexto_de_tenant import fijar_contexto
    from app.db.session import get_db
    from app.services import rgpd_tratamiento as rt
    fabrica = request.app.dependency_overrides.get(get_db, get_db)
    generador = fabrica()
    db = fijar_contexto(next(generador), org, "rgpd: filtro de analítica")
    try:
        fuera = set(rt.ids_excluidos(db, org, rt.ANALITICA))
        limpio, n = filtrar_cuerpo(cuerpo, fuera)
        if limpio is not None:
            rt.registrar_exclusion(db, org, rt.ANALITICA, donde, n, unidad="filas")
            db.commit()
        return limpio
    finally:
        generador.close()


class RutaConRgpd(APIRoute):
    #: Si una lectura sin marca se filtra (routers de analítica) o no (routers mixtos).
    por_defecto = True

    def _filtra(self) -> bool:
        if "GET" not in (self.methods or set()):
            return False
        return getattr(self.endpoint, "_rgpd_analitica", self.por_defecto)

    def get_route_handler(self) -> Callable:
        original = super().get_route_handler()
        if not self._filtra():
            return original
        donde = self.path

        async def manejador(request: Request) -> Response:
            respuesta = await original(request)
            org = getattr(request.state, "organizacion", None)
            if not org or "application/json" not in (respuesta.headers.get("content-type") or ""):
                return respuesta
            from starlette.concurrency import run_in_threadpool
            cuerpo = await run_in_threadpool(_filtrar_con_sesion, request, org, getattr(respuesta, "body", b""), donde)
            if cuerpo is None:
                return respuesta
            cabeceras = {k: v for k, v in respuesta.headers.items() if k.lower() != "content-length"}
            return Response(content=cuerpo, status_code=respuesta.status_code, headers=cabeceras,
                            media_type="application/json", background=respuesta.background)

        return manejador


class RutaConRgpdSoloMarcadas(RutaConRgpd):
    por_defecto = False
