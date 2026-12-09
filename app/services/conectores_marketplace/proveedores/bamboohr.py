"""BambooHR (API REST oficial, `https://documentation.bamboohr.com/reference`).

Autenticación: clave de API como usuario de HTTP Basic y cualquier contraseña («x»), contra
`{CONECTOR_BAMBOOHR_API_BASE}/{subdominio}/v1`. Lee:

- `persona`: `GET /employees/directory` (nombre, correo de trabajo, puesto, departamento).
- `ausencia`: `GET /time_off/requests/?start&end&status=approved` en la ventana
  `hoy - CONECTOR_DIAS_ATRAS … hoy + CONECTOR_DIAS_ADELANTE`; el correo sale del directorio.
"""
from __future__ import annotations

from urllib.parse import quote

from app.core.config import settings
from app.services.conectores_marketplace.base import Campo, Contexto, ErrorDeConector, Registro, fecha, numero, texto

CAMPOS = (Campo("subdominio"), Campo("api_key", secreto=True))
ENTIDADES = ("persona", "ausencia")
_JSON = {"Accept": "application/json"}


def _base(ctx: Contexto) -> str:
    return f"{settings.CONECTOR_BAMBOOHR_API_BASE.rstrip('/')}/{quote(ctx.obligatorio('subdominio'), safe='')}/v1"


def _auth(ctx: Contexto) -> tuple:
    return (ctx.obligatorio("api_key"), "x")


def _directorio(ctx: Contexto) -> list:
    if "bamboohr.directorio" not in ctx.cache:
        cuerpo = ctx.http.get(f"{_base(ctx)}/employees/directory", auth=_auth(ctx), headers=_JSON)
        if not isinstance(cuerpo, dict) or not isinstance(cuerpo.get("employees"), list):
            raise ErrorDeConector("BAD_RESPONSE", "BambooHR no devolvió el directorio")
        ctx.cache["bamboohr.directorio"] = cuerpo["employees"]
    return ctx.cache["bamboohr.directorio"]


def probar(ctx: Contexto) -> dict:
    ctx.http.get(f"{_base(ctx)}/meta/fields", auth=_auth(ctx), headers=_JSON)
    personas = len(_directorio(ctx))
    return {"ok": True, "verificado": "credencial_y_uso", "personas": personas}


def leer(ctx: Contexto, entidad: str):
    if entidad == "persona":
        for e in _directorio(ctx):
            yield Registro("persona", str(e.get("id")), nombre=texto(e.get("displayName")),
                           correo=texto(e.get("workEmail"), 320), estado=texto(e.get("jobTitle"), 80),
                           datos={"departamento": e.get("department"), "puesto": e.get("jobTitle")})
    elif entidad == "ausencia":
        correos = {str(e.get("id")): e.get("workEmail") for e in _directorio(ctx)}
        filas = ctx.http.get(f"{_base(ctx)}/time_off/requests/", auth=_auth(ctx), headers=_JSON,
                             params={"start": ctx.desde.isoformat(), "end": ctx.hasta.isoformat(),
                                     "status": "approved"})
        for a in filas if isinstance(filas, list) else []:
            cantidad = a.get("amount") or {}
            yield Registro("ausencia", str(a.get("id")), nombre=texto(a.get("name")),
                           correo=texto(correos.get(str(a.get("employeeId"))), 320),
                           inicio=fecha(a.get("start")), fin=fecha(a.get("end")),
                           estado=texto((a.get("status") or {}).get("status"), 80),
                           datos={"tipo": (a.get("type") or {}).get("name"), "cantidad": numero(cantidad.get("amount")),
                                  "unidad": cantidad.get("unit")})
