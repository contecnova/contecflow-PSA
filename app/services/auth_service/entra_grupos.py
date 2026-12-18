"""Grupos de Entra ID de la empresa, para elegirlos por su nombre (PENDIENTE 84, 17-12-2026).

Al configurar el SSO había que pegar a mano el identificador de cada grupo, que es lo que Entra manda en la claim
`groups`. Aquí se leen de Microsoft Graph con las mismas credenciales del proveedor SSO (secreto o certificado); la
aplicación necesita en Entra el permiso de aplicación `GroupMember.Read.All` con el consentimiento del administrador.
Solo se leen el identificador y el nombre de cada grupo, nunca sus miembros, y no se guarda nada.
"""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

from app.core.codigos_de_error import error
from app.core.config import settings
from app.core.encryption import decrypt_value
from app.core.outbound_url import abrir
from app.services.auth_service import entra
from app.services.settings_service.runtime import outbound_http_timeout

logger = logging.getLogger(__name__)

#: Graph da como mucho 999 por página; con cinco hay para unas 5.000 (más allá se avisa de que faltan).
_POR_PAGINA = 999
_MAX_PAGINAS = 5


def _inquilino(config) -> Optional[str]:
    """Inquilino al que se le piden los grupos: el de la URL o, en un proveedor multiinquilino, el primero admitido."""
    de_la_url = entra.inquilino_de_la_url(config)
    if de_la_url and de_la_url not in entra._MULTIINQUILINO:
        return de_la_url
    return next(iter(entra.lista(config.entra_tenant_ids)), None)


def _leer(peticion) -> dict:
    with abrir(peticion, timeout=outbound_http_timeout(default=15)) as resp:
        return json.loads(resp.read())


def _token(config, inquilino: str) -> str:
    partes = urllib.parse.urlparse(config.oidc_discovery_url)
    url = f"https://{partes.netloc}/{urllib.parse.quote(inquilino, safe='')}/oauth2/v2.0/token"
    datos = {"grant_type": "client_credentials", "client_id": config.oidc_client_id,
             "scope": f"{settings.MICROSOFT_GRAPH_BASE}/.default"}
    if entra.usa_certificado(config):
        datos["client_assertion_type"] = "urn:ietf:params:oauth:client-assertion-type:jwt-bearer"
        datos["client_assertion"] = entra.asercion_de_cliente(config, url)
    else:
        datos["client_secret"] = decrypt_value(config.oidc_client_secret)
    return _leer(urllib.request.Request(url, data=urllib.parse.urlencode(datos).encode()))["access_token"]  # noqa: S310 — https fijo; `abrir` valida la URL y cada redirección


def grupos(config) -> dict:
    """`{"items": [{"id", "name"}], "truncated": bool}` ordenados por nombre; un fallo dice qué hay que arreglar."""
    inquilino = _inquilino(config) if entra.es_entra(config) else None
    if not (inquilino and config.oidc_client_id and (config.oidc_client_secret or entra.usa_certificado(config))):
        raise error(409, "sso_grupos_sin_configurar")
    siguiente = (f"{settings.MICROSOFT_GRAPH_BASE}/v1.0/groups?"
                 + urllib.parse.urlencode({"$select": "id,displayName", "$top": _POR_PAGINA}))
    filas: list[dict] = []
    try:
        cabeceras = {"Authorization": f"Bearer {_token(config, inquilino)}"}
        for _ in range(_MAX_PAGINAS):
            cuerpo = _leer(urllib.request.Request(siguiente, headers=cabeceras))  # noqa: S310 — host de Graph de los ajustes; `abrir` lo valida
            filas += cuerpo.get("value") or []
            siguiente = cuerpo.get("@odata.nextLink")
            if not siguiente:
                break
    except urllib.error.HTTPError as exc:
        logger.warning("entra: no se han podido leer los grupos (HTTP %s)", exc.code)
        raise error(409 if exc.code == 403 else 502,
                    "sso_grupos_sin_permiso" if exc.code == 403 else "sso_grupos_no_disponibles") from None
    except (OSError, ValueError, KeyError) as exc:
        logger.warning("entra: no se han podido leer los grupos: %s", type(exc).__name__)
        raise error(502, "sso_grupos_no_disponibles") from None
    items = [{"id": g["id"], "name": g.get("displayName") or g["id"]} for g in filas if g.get("id")]
    return {"items": sorted(items, key=lambda g: g["name"].casefold()), "truncated": bool(siguiente)}
