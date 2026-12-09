"""Workday (API REST, `https://community.workday.com/sites/default/files/file-hosting/restapi/`).

Autenticación: OAuth 2.0 con el cliente de API para integraciones que registra la empresa en su
tenant («Register API Client for Integrations»): `refresh_token` + `client_id`/`client_secret` contra
`{host}/ccx/oauth2/{tenant}/token`. El token se guarda cifrado y se renueva al caducar o con 401;
si Workday rota el `refresh_token`, se guarda el nuevo. Lee:

- `persona`: `GET /ccx/api/v1/{tenant}/workers` (nombre, correo de trabajo, puesto, organización).
- `ausencia`: `GET /ccx/api/absenceManagement/v1/{tenant}/workers/{id}/timeOffDetails` en la ventana
  de fechas, una llamada por persona hasta `CONECTOR_WORKDAY_MAX_PERSONAS_AUSENCIAS`.
"""
from __future__ import annotations

from urllib.parse import quote

from app.services.conectores_marketplace import oauth
from app.services.conectores_marketplace.base import Campo, Contexto, Registro, fecha, numero, texto

CAMPOS = (Campo("host", tipo="url"), Campo("tenant"), Campo("client_id"), Campo("client_secret", secreto=True),
          Campo("refresh_token", secreto=True))
ENTIDADES = ("persona", "ausencia")


def _host(ctx: Contexto) -> str:
    return ctx.obligatorio("host").rstrip("/")


def _tenant(ctx: Contexto) -> str:
    return quote(ctx.obligatorio("tenant"), safe="")


def _token(ctx: Contexto, forzar: bool = False) -> str:
    return oauth.token(ctx, f"{_host(ctx)}/ccx/oauth2/{_tenant(ctx)}/token",
                       {"grant_type": "refresh_token", "refresh_token": ctx.obligatorio("refresh_token")},
                       auth=(ctx.obligatorio("client_id"), ctx.obligatorio("client_secret")), forzar=forzar)


def _get(ctx: Contexto, url: str, params: dict) -> dict:
    return oauth.con_renovacion(ctx, lambda f: _token(ctx, f),
                                lambda t: ctx.http.get(url, headers={"Authorization": f"Bearer {t}"}, params=params))


def _trabajadores(ctx: Contexto) -> list:
    if "workday.trabajadores" in ctx.cache:
        return ctx.cache["workday.trabajadores"]
    url, salida, offset = f"{_host(ctx)}/ccx/api/v1/{_tenant(ctx)}/workers", [], 0
    for n in range(ctx.max_paginas + 1):
        if n == ctx.max_paginas:
            ctx.avisar("TRUNCATED", entidad="persona", paginas=ctx.max_paginas)
            break
        r = _get(ctx, url, {"limit": ctx.tam_pagina, "offset": offset})
        filas = (r or {}).get("data") or []
        salida.extend(filas)
        offset += len(filas)
        if not filas or offset >= int((r or {}).get("total") or 0):
            break
    ctx.cache["workday.trabajadores"] = salida
    return salida


def probar(ctx: Contexto) -> dict:
    r = _get(ctx, f"{_host(ctx)}/ccx/api/v1/{_tenant(ctx)}/workers", {"limit": 1})
    return {"ok": True, "verificado": "credencial_y_uso", "personas": int((r or {}).get("total") or 0)}


def leer(ctx: Contexto, entidad: str):
    if entidad == "persona":
        for w in _trabajadores(ctx):
            org = w.get("primarySupervisoryOrganization") or {}
            yield Registro("persona", str(w.get("id")), nombre=texto(w.get("descriptor")),
                           correo=texto(w.get("primaryWorkEmail"), 320), estado=texto(w.get("businessTitle"), 80),
                           datos={"organizacion": org.get("descriptor")})
    elif entidad == "ausencia":
        trabajadores = _trabajadores(ctx)
        if len(trabajadores) > ctx.max_personas_ausencias:
            ctx.avisar("TRUNCATED", entidad="ausencia", personas=ctx.max_personas_ausencias)
        base = f"{_host(ctx)}/ccx/api/absenceManagement/v1/{_tenant(ctx)}/workers"
        for w in trabajadores[:ctx.max_personas_ausencias]:
            wid = str(w.get("id"))
            r = _get(ctx, f"{base}/{quote(wid, safe='')}/timeOffDetails",
                     {"fromDate": ctx.desde.isoformat(), "toDate": ctx.hasta.isoformat(), "limit": ctx.tam_pagina})
            for d in (r or {}).get("data") or []:
                tipo = (d.get("timeOffType") or d.get("timeOff") or {}).get("descriptor")
                dia = fecha(d.get("date"))
                yield Registro("ausencia", str(d.get("id") or f"{wid}:{d.get('date')}:{tipo}"),
                               nombre=texto(w.get("descriptor")), correo=texto(w.get("primaryWorkEmail"), 320),
                               inicio=dia, fin=dia, estado=texto((d.get("status") or {}).get("descriptor"), 80),
                               datos={"tipo": tipo, "cantidad": numero(d.get("quantity")),
                                      "unidad": (d.get("unit") or {}).get("descriptor")})
