"""Google Workspace (Admin SDK Directory, Calendar y Drive; `https://developers.google.com/workspace`).

Autenticación como el conector de uso de Google (`app/services/alm_uso/proveedores/google.py`): clave
JSON de una cuenta de servicio con delegación de todo el dominio, que suplanta a `admin_email`;
aserción JWT (RS256) contra su `token_uri` (`GOOGLE_TOKEN_URL` si no trae). Solo lectura:
`admin.directory.user.readonly`, `calendar.readonly` y `drive.metadata.readonly` (metadatos, nunca el
contenido de los archivos). Token guardado cifrado y renovado al caducar o con 401. Lee, como el de
Microsoft 365:

- `usuario`: Directory `users.list` (nombre, correo principal, suspendido, unidad organizativa).
- `evento`: eventos del calendario `calendario` (por defecto el de `admin_email`) en la ventana de
  fechas; sin asistentes ni descripción (minimización).
- `archivo`: Drive `files.list` del usuario suplantado (nombre, tipo, enlace, modificado), sin papelera.
"""
from __future__ import annotations

import json
import time
from urllib.parse import quote

from app.core.config import settings
from app.core.outbound_url import validate_outbound_url
from app.services.conectores_marketplace import oauth
from app.services.conectores_marketplace.base import Campo, Contexto, ErrorDeConector, Registro, fecha, texto

CAMPOS = (Campo("service_account_json", secreto=True, tipo="json"), Campo("admin_email"),
          Campo("customer_id", obligatorio=False, defecto="my_customer"), Campo("calendario", obligatorio=False))
ENTIDADES = ("usuario", "evento", "archivo")
ALCANCES = (
    "https://www.googleapis.com/auth/admin.directory.user.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
)


def _token(ctx: Contexto, forzar: bool = False) -> str:
    import jwt
    if not forzar:
        vigente = oauth.token_vigente(ctx)
        if vigente:
            return vigente
    try:
        cuenta = json.loads(ctx.obligatorio("service_account_json"))
    except (TypeError, ValueError) as exc:
        raise ErrorDeConector("BAD_CREDENTIALS", "La clave de la cuenta de servicio no es un JSON válido") from exc
    if not cuenta.get("client_email") or not cuenta.get("private_key"):
        raise ErrorDeConector("BAD_CREDENTIALS", "A la clave de la cuenta de servicio le falta client_email o private_key")
    uri = cuenta.get("token_uri") or settings.GOOGLE_TOKEN_URL
    validate_outbound_url(uri, field="token_uri", require_https=True)
    ahora = int(time.time())
    try:
        asercion = jwt.encode({"iss": cuenta["client_email"], "sub": ctx.obligatorio("admin_email"),
                               "scope": " ".join(ALCANCES), "aud": uri, "iat": ahora, "exp": ahora + 3600},
                              cuenta["private_key"], algorithm="RS256")
    except Exception as exc:  # noqa: BLE001 - clave privada ilegible
        raise ErrorDeConector("BAD_CREDENTIALS", "No se pudo firmar con la clave de la cuenta de servicio") from exc
    return oauth.renovar(ctx, uri, {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": asercion})


def _paginas(ctx: Contexto, url: str, clave: str, params: dict):
    pagina = None
    for _ in range(ctx.max_paginas):
        p = {**params, **({"pageToken": pagina} if pagina else {})}
        r = oauth.con_renovacion(ctx, lambda f: _token(ctx, f),
                                 lambda t, p=p: ctx.http.get(url, headers={"Authorization": f"Bearer {t}"}, params=p))
        yield from (r or {}).get(clave) or []
        pagina = (r or {}).get("nextPageToken")
        if not pagina:
            return
    ctx.avisar("TRUNCATED", entidad=clave, paginas=ctx.max_paginas)


def _usuarios_url() -> str:
    return f"{settings.CONECTOR_GOOGLE_DIRECTORY_BASE.rstrip('/')}/users"


def probar(ctx: Contexto) -> dict:
    r = oauth.con_renovacion(ctx, lambda f: _token(ctx, f), lambda t: ctx.http.get(
        _usuarios_url(), headers={"Authorization": f"Bearer {t}"},
        params={"customer": ctx.opcional("customer_id", "my_customer"), "maxResults": 1}))
    return {"ok": True, "verificado": "credencial_y_uso", "usuarios_visibles": len((r or {}).get("users") or [])}


def _dia(valor) -> object:
    return fecha((valor or {}).get("date") or (valor or {}).get("dateTime"))


def leer(ctx: Contexto, entidad: str):
    if entidad == "usuario":
        for u in _paginas(ctx, _usuarios_url(), "users",
                          {"customer": ctx.opcional("customer_id", "my_customer"), "maxResults": ctx.tam_pagina}):
            yield Registro("usuario", str(u.get("id")), nombre=texto((u.get("name") or {}).get("fullName")),
                           correo=texto(u.get("primaryEmail"), 320),
                           estado="suspendido" if u.get("suspended") else "activo",
                           datos={"unidad": u.get("orgUnitPath")})
    elif entidad == "evento":
        cal = quote(str(ctx.opcional("calendario") or ctx.obligatorio("admin_email")), safe="@.")
        url = f"{settings.CONECTOR_GOOGLE_CALENDAR_BASE.rstrip('/')}/calendars/{cal}/events"
        for e in _paginas(ctx, url, "items", {"timeMin": f"{ctx.desde.isoformat()}T00:00:00Z",
                                              "timeMax": f"{ctx.hasta.isoformat()}T00:00:00Z",
                                              "singleEvents": "true", "orderBy": "startTime",
                                              "maxResults": ctx.tam_pagina}):
            yield Registro("evento", str(e.get("id")), nombre=texto(e.get("summary")), inicio=_dia(e.get("start")),
                           fin=_dia(e.get("end")), estado=texto(e.get("status"), 80), datos={"url": e.get("htmlLink")})
    elif entidad == "archivo":
        url = f"{settings.CONECTOR_GOOGLE_DRIVE_BASE.rstrip('/')}/files"
        for f in _paginas(ctx, url, "files", {"pageSize": ctx.tam_pagina, "q": "trashed = false",
                                              "orderBy": "modifiedTime desc",
                                              "fields": "nextPageToken,files(id,name,mimeType,modifiedTime,webViewLink)"}):
            yield Registro("archivo", str(f.get("id")), nombre=texto(f.get("name")), inicio=fecha(f.get("modifiedTime")),
                           estado=texto(f.get("mimeType"), 80), datos={"url": f.get("webViewLink")})
