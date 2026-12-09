"""Greenhouse Recruiting (Harvest API, `https://developers.greenhouse.io/harvest.html`).

Autenticación: clave de Harvest como usuario de HTTP Basic y contraseña vacía, contra
`CONECTOR_GREENHOUSE_API_BASE`. Paginación por la cabecera `Link` (`rel="next"`, solo del mismo
origen) y límite de ritmo con 429 + `Retry-After` (cliente común). Lee:

- `vacante`: `GET /jobs?status=open` (nombre, código de requisición, departamento, oficina).
- `candidato`: `GET /candidates?updated_after=…` (nombre, primer correo, estado de su candidatura y
  vacantes). Sin teléfonos, direcciones ni CV (minimización).
"""
from __future__ import annotations

from app.core.config import settings
from app.core.outbound_url import mismo_origen
from app.services.conectores_marketplace.base import Campo, Contexto, Registro, fecha, texto
from app.services.conectores_marketplace.http import siguiente_de_link

CAMPOS = (Campo("api_key", secreto=True),)
ENTIDADES = ("vacante", "candidato")


def _base() -> str:
    return settings.CONECTOR_GREENHOUSE_API_BASE.rstrip("/")


def _paginas(ctx: Contexto, ruta: str, params: dict):
    url, p, n = f"{_base()}{ruta}", {**params, "per_page": ctx.tam_pagina}, 0
    while url:
        if n >= ctx.max_paginas:
            ctx.avisar("TRUNCATED", entidad=ruta.strip("/"), paginas=ctx.max_paginas)
            return
        resp = ctx.http.peticion("GET", url, auth=(ctx.obligatorio("api_key"), ""), params=p)
        filas = resp.json()
        yield from (filas if isinstance(filas, list) else [])
        siguiente = siguiente_de_link(dict(resp.headers))
        url = siguiente if siguiente and mismo_origen(_base(), siguiente) else None
        p, n = None, n + 1


def probar(ctx: Contexto) -> dict:
    resp = ctx.http.peticion("GET", f"{_base()}/jobs", auth=(ctx.obligatorio("api_key"), ""),
                             params={"per_page": 1})
    return {"ok": True, "verificado": "credencial_y_uso", "vacantes_visibles": len(resp.json() or [])}


def leer(ctx: Contexto, entidad: str):
    if entidad == "vacante":
        for j in _paginas(ctx, "/jobs", {"status": "open"}):
            yield Registro("vacante", str(j.get("id")), codigo=texto(j.get("requisition_id"), 120),
                           nombre=texto(j.get("name")), estado=texto(j.get("status"), 80),
                           inicio=fecha(j.get("opened_at")),
                           datos={"departamentos": [d.get("name") for d in j.get("departments") or []],
                                  "oficinas": [o.get("name") for o in j.get("offices") or []]})
    elif entidad == "candidato":
        desde = f"{ctx.desde.isoformat()}T00:00:00Z"
        for c in _paginas(ctx, "/candidates", {"updated_after": desde}):
            correos = [e.get("value") for e in c.get("email_addresses") or [] if e.get("value")]
            candidaturas = c.get("applications") or []
            nombre = " ".join(x for x in (c.get("first_name"), c.get("last_name")) if x)
            yield Registro("candidato", str(c.get("id")), nombre=texto(nombre), correo=texto(correos[0] if correos else None, 320),
                           estado=texto(candidaturas[0].get("status") if candidaturas else None, 80),
                           inicio=fecha(c.get("created_at")),
                           datos={"vacantes": sorted({j.get("name") for a in candidaturas for j in a.get("jobs") or []
                                                      if j.get("name")})})
