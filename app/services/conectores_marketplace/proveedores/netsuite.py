"""Oracle NetSuite (SuiteTalk REST: SuiteQL, `https://docs.oracle.com/en/cloud/saas/netsuite/`).

Autenticación, según la instalación (`autenticacion`):

- `tba` (Token-Based Authentication, OAuth 1.0a con HMAC-SHA256): `consumer_key`/`consumer_secret`
  de la integración y `token_id`/`token_secret` del token de acceso; `realm` = id de cuenta.
- `oauth2`: `refresh_token` + `client_id`/`client_secret` contra
  `https://{cuenta}.{CONECTOR_NETSUITE_DOMINIO}/services/rest/auth/oauth2/v1/token`, token guardado
  cifrado y renovado (NetSuite rota el refresh token: se guarda el nuevo).

Lee con SuiteQL (`POST /services/rest/query/v1/suiteql`, `Prefer: transient`, `limit`/`offset`):

- `cliente`: `customer` (número, nombre, NIF/IVA); se concilia con los clientes de contecflow.
- `factura`: transacciones `CustInvc` desde `hoy - CONECTOR_DIAS_ATRAS`.
- `asiento`: transacciones `Journal` en la misma ventana.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from urllib.parse import quote

from app.core.config import settings
from app.services.conectores_marketplace import oauth
from app.services.conectores_marketplace.base import Campo, Contexto, ErrorDeConector, Registro, fecha, numero, texto

CAMPOS = (
    Campo("cuenta"),
    Campo("autenticacion", tipo="opcion", opciones=("tba", "oauth2"), defecto="tba"),
    Campo("consumer_key", obligatorio=False), Campo("consumer_secret", obligatorio=False, secreto=True),
    Campo("token_id", obligatorio=False), Campo("token_secret", obligatorio=False, secreto=True),
    Campo("client_id", obligatorio=False), Campo("client_secret", obligatorio=False, secreto=True),
    Campo("refresh_token", obligatorio=False, secreto=True),
)
ENTIDADES = ("cliente", "factura", "asiento")

_CONSULTAS = {
    "cliente": "SELECT id, entityid, companyname, vatregnumber, isinactive FROM customer ORDER BY id",
    "factura": ("SELECT t.id, t.tranid, TO_CHAR(t.trandate, 'YYYY-MM-DD') AS trandate, t.foreigntotal, "
                "c.symbol AS moneda, BUILTIN.DF(t.status) AS estado, BUILTIN.DF(t.entity) AS cliente "
                "FROM transaction t LEFT JOIN currency c ON c.id = t.currency "
                "WHERE t.type = 'CustInvc' AND t.trandate >= TO_DATE('{desde}', 'YYYY-MM-DD') ORDER BY t.id"),
    "asiento": ("SELECT t.id, t.tranid, TO_CHAR(t.trandate, 'YYYY-MM-DD') AS trandate, t.memo, c.symbol AS moneda "
                "FROM transaction t LEFT JOIN currency c ON c.id = t.currency "
                "WHERE t.type = 'Journal' AND t.trandate >= TO_DATE('{desde}', 'YYYY-MM-DD') ORDER BY t.id"),
}


def _realm(ctx: Contexto) -> str:
    return ctx.obligatorio("cuenta").upper().replace("-", "_")


def _host(ctx: Contexto) -> str:
    return f"https://{ctx.obligatorio('cuenta').lower().replace('_', '-')}.{settings.CONECTOR_NETSUITE_DOMINIO}"


def _pct(v) -> str:
    return quote(str(v), safe="~")


def cabecera_tba(ctx: Contexto, metodo: str, url: str, params: dict, *, nonce: str = "", marca: str = "") -> str:
    """Cabecera `Authorization: OAuth …` de TBA (OAuth 1.0a, HMAC-SHA256), firmando también la query."""
    oauth_p = {"oauth_consumer_key": ctx.obligatorio("consumer_key"), "oauth_token": ctx.obligatorio("token_id"),
               "oauth_signature_method": "HMAC-SHA256", "oauth_timestamp": marca or str(int(time.time())),
               "oauth_nonce": nonce or secrets.token_hex(16), "oauth_version": "1.0"}
    todos = sorted((_pct(k), _pct(v)) for k, v in {**params, **oauth_p}.items())
    normal = "&".join(f"{k}={v}" for k, v in todos)
    base = "&".join((metodo.upper(), _pct(url), _pct(normal)))
    clave = f"{_pct(ctx.obligatorio('consumer_secret'))}&{_pct(ctx.obligatorio('token_secret'))}"
    firma = base64.b64encode(hmac.new(clave.encode(), base.encode(), hashlib.sha256).digest()).decode()
    partes = [f'realm="{_realm(ctx)}"'] + [f'{k}="{_pct(v)}"' for k, v in oauth_p.items()] + \
        [f'oauth_signature="{_pct(firma)}"']
    return "OAuth " + ", ".join(partes)


def _autorizacion(ctx: Contexto, metodo: str, url: str, params: dict, forzar: bool) -> str:
    if (ctx.opcional("autenticacion") or "tba") == "oauth2":
        t = oauth.token(ctx, f"{_host(ctx)}/services/rest/auth/oauth2/v1/token",
                        {"grant_type": "refresh_token", "refresh_token": ctx.obligatorio("refresh_token")},
                        auth=(ctx.obligatorio("client_id"), ctx.obligatorio("client_secret")), forzar=forzar)
        return f"Bearer {t}"
    return cabecera_tba(ctx, metodo, url, params)


def _suiteql(ctx: Contexto, consulta: str, limite: int, desplazamiento: int) -> dict:
    url = f"{_host(ctx)}/services/rest/query/v1/suiteql"
    params = {"limit": limite, "offset": desplazamiento}

    def llamar(forzar):
        return ctx.http.json("POST", url, params=params, json={"q": consulta},
                             headers={"Authorization": _autorizacion(ctx, "POST", url, params, forzar),
                                      "Prefer": "transient", "Content-Type": "application/json"})
    return oauth.con_renovacion(ctx, lambda f: f, llamar)


def _paginas(ctx: Contexto, entidad: str):
    consulta = _CONSULTAS[entidad].format(desde=ctx.desde.isoformat())
    for n in range(ctx.max_paginas):
        r = _suiteql(ctx, consulta, ctx.tam_pagina, n * ctx.tam_pagina)
        if not isinstance(r, dict) or not isinstance(r.get("items"), list):
            raise ErrorDeConector("BAD_RESPONSE", "NetSuite no devolvió resultados de SuiteQL")
        yield from r["items"]
        if not r.get("hasMore"):
            return
    ctx.avisar("TRUNCATED", entidad=entidad, paginas=ctx.max_paginas)


def probar(ctx: Contexto) -> dict:
    r = _suiteql(ctx, "SELECT id FROM customer", 1, 0)
    if not isinstance(r, dict) or "items" not in r:
        raise ErrorDeConector("BAD_RESPONSE", "NetSuite no devolvió resultados de SuiteQL")
    return {"ok": True, "verificado": "credencial_y_uso", "autenticacion": ctx.opcional("autenticacion") or "tba"}


def leer(ctx: Contexto, entidad: str):
    for f in _paginas(ctx, entidad):
        if entidad == "cliente":
            yield Registro("cliente", str(f.get("id")), codigo=texto(f.get("entityid"), 120),
                           nombre=texto(f.get("companyname") or f.get("entityid")), nif=texto(f.get("vatregnumber"), 50),
                           estado="inactivo" if str(f.get("isinactive")).upper() == "T" else "activo")
        elif entidad == "factura":
            yield Registro("factura", str(f.get("id")), codigo=texto(f.get("tranid"), 120), nombre=texto(f.get("cliente")),
                           inicio=fecha(f.get("trandate")), importe=numero(f.get("foreigntotal")),
                           moneda=texto(f.get("moneda"), 3), estado=texto(f.get("estado"), 80))
        elif entidad == "asiento":
            yield Registro("asiento", str(f.get("id")), codigo=texto(f.get("tranid"), 120), nombre=texto(f.get("memo")),
                           inicio=fecha(f.get("trandate")), moneda=texto(f.get("moneda"), 3))
