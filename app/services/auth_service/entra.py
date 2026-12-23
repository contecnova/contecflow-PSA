"""Entra ID (Azure AD) por OIDC: inquilino, emisor, certificado de la aplicación, MFA y asignación al portal.

PENDIENTE 63 [M4] (09-12-2026). Lo común de OIDC (state, PKCE, nonce, firma con JWKS, `aud`, `exp`) está en
`app/api/v1/routers/auth_sso.py`; aquí va lo que Entra ID añade y que antes faltaba (medido):

  · `tid`: el id_token de Entra trae el inquilino. Un proveedor `common`/`organizations` acepta cuentas de CUALQUIER
    empresa con Microsoft 365, y el `iss` publicado lleva `{tenantid}` sin rellenar, así que antes no se comprobaba
    ni el emisor ni el inquilino. Ahora el `tid` tiene que estar en `entra_tenant_ids` (o, en un proveedor de un solo
    inquilino, ser el GUID de su URL de discovery) y el `iss` se compara con el del discovery con ese `tid`.
  · Certificado: la aplicación puede autenticarse con un certificado (`private_key_jwt`, aserción firmada con la
    clave privada; Microsoft lo recomienda frente al secreto). La clave privada se guarda cifrada en el almacén
    común (`conexion.sso` / `oidc_client_private_key`), nunca en claro ni en la API.
  · MFA delegada: si el proveedor lo permite por ajuste (`confiar_mfa_del_idp`) y el id_token trae `amr` con `mfa`,
    el segundo factor ya lo hizo Entra (acceso condicional) y no se pide otra vez.
  · Portal: a quién da de alta el SSO del portal y en qué cliente (o unidad interna), por grupo de Entra o por
    dominio de correo (`asignacion_de_clientes`).
"""
from __future__ import annotations

import logging
import base64
import hashlib
import json
import re
import time
import uuid
from typing import Optional
from urllib.parse import urlparse

from app.core.codigos_de_error import error
import jwt
from app.core.encryption import decrypt_value
from app.services.auth_service.saml import certificado_pem

_GUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
#: Ámbitos de una configuración SSO.
AMBITOS = ("app", "portal")
#: Segmentos de Entra que NO son un inquilino concreto (aceptan cuentas de cualquier empresa).
_MULTIINQUILINO = ("common", "organizations", "consumers")


def es_entra(config) -> bool:
    return str(getattr(config.provider, "value", config.provider)) == "azure_ad"


def lista(valor: Optional[str]) -> list[str]:
    """Texto separado por comas, espacios o punto y coma -> lista sin vacíos ni repetidos (minúsculas)."""
    return list(dict.fromkeys(p.strip().lower() for p in re.split(r"[,;\s]+", valor or "") if p.strip()))


def inquilino_de_la_url(config) -> Optional[str]:
    """El segmento de inquilino de la URL de discovery de Entra (`<base>/<inquilino>/v2.0/...`)."""
    ruta = urlparse(config.oidc_discovery_url or "").path.strip("/").split("/")
    return ruta[0].lower() if ruta and ruta[0] else None


def inquilinos_permitidos(config) -> set[str]:
    """`tid` admitidos: la lista del proveedor o, si está vacía y es Entra de un solo inquilino, el de la URL."""
    propios = set(lista(getattr(config, "entra_tenant_ids", None)))
    if propios:
        return propios
    if es_entra(config):
        del_path = inquilino_de_la_url(config)
        if del_path and _GUID.fullmatch(del_path):
            return {del_path}
    return set()


def exige_inquilino(config) -> bool:
    """Entra siempre; cualquier otro OIDC solo si se le fijó una lista de inquilinos."""
    return es_entra(config) or bool(lista(getattr(config, "entra_tenant_ids", None)))


def validar_inquilino_y_emisor(config, descubrimiento: dict, claims: dict) -> None:
    """403 si el `tid` no es de la empresa; 403 si el `iss` no es el del discovery con ese `tid`.

    En `common`/`organizations` sin lista de inquilinos no se admite NINGUNO: es la puerta a cualquier
    empresa con Microsoft 365 (rechazo seguro por defecto).
    """
    if not exige_inquilino(config):
        return
    tid = str(claims.get("tid") or "").lower()
    permitidos = inquilinos_permitidos(config)
    if not tid or tid not in permitidos:
        raise error(403, "sso_inquilino_no_permitido")
    emisor = str(descubrimiento.get("issuer") or "")
    if "{tenantid}" in emisor.lower():
        esperado = re.sub(r"\{tenantid\}", tid, emisor, flags=re.IGNORECASE)
        if str(claims.get("iss") or "").lower() != esperado.lower():
            raise error(403, "sso_emisor_no_valido")


# ── MFA delegada ─────────────────────────────────────────────────────────────

def mfa_acreditada(config, claims: dict) -> bool:
    """True si el proveedor lo permite por ajuste y el id_token dice que hubo MFA (`amr` con `mfa`)."""
    if not getattr(config, "confiar_mfa_del_idp", False):
        return False
    amr = claims.get("amr") or []
    if isinstance(amr, str):
        amr = [amr]
    return "mfa" in {str(a).lower() for a in amr}


# ── Certificado de la aplicación (private_key_jwt) ───────────────────────────

def _b64url(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).decode().rstrip("=")


def cargar_certificado(pem: str):
    # import tardío: cryptography no se carga al arrancar
    from cryptography import x509
    return x509.load_pem_x509_certificate(certificado_pem(pem).encode())


def cargar_clave_privada(pem: str):
    # import tardío: cryptography.hazmat.primitives.serialization no se carga al arrancar
    from cryptography.hazmat.primitives.serialization import load_pem_private_key
    return load_pem_private_key(pem.strip().encode(), password=None)


def validar_par_de_certificado(cert_pem: Optional[str], clave_pem: Optional[str]) -> None:
    """422 si el certificado o la clave no se leen, o si la clave no es la del certificado."""
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import serialization
    try:
        cert = cargar_certificado(cert_pem) if cert_pem else None
        clave = cargar_clave_privada(clave_pem) if clave_pem else None
    except Exception:
        raise error(422, "sso_certificado_no_valido") from None
    if cert is not None and clave is not None:
        formato = (serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        if cert.public_key().public_bytes(*formato) != clave.public_key().public_bytes(*formato):
            raise error(422, "sso_clave_no_casa_con_certificado")


def usa_certificado(config) -> bool:
    return bool(getattr(config, "oidc_client_certificate", None) and getattr(config, "oidc_client_private_key", None))


def asercion_de_cliente(config, token_url: str) -> str:
    """JWT `client_assertion` (RFC 7523) firmado con la clave del certificado, como lo pide Entra ID.

    Cabecera con `x5t` (huella SHA-1) y `x5t#S256`; `aud` = endpoint de token; vida corta (5 min).
    """
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import hashes

    cert = cargar_certificado(config.oidc_client_certificate)
    clave = cargar_clave_privada(decrypt_value(config.oidc_client_private_key))
    ahora = int(time.time())
    cabecera = {"alg": "RS256", "typ": "JWT",
                "x5t": _b64url(cert.fingerprint(hashes.SHA1())),  # noqa: S303 — lo exige el estándar (x5t)
                "x5t#S256": _b64url(cert.fingerprint(hashes.SHA256()))}
    cuerpo = {"aud": token_url, "iss": config.oidc_client_id, "sub": config.oidc_client_id,
              "jti": uuid.uuid4().hex, "nbf": ahora, "iat": ahora, "exp": ahora + 300}
    return jwt.encode(cuerpo, clave, algorithm="RS256", headers=cabecera)


def huella_del_certificado(pem: Optional[str]) -> Optional[str]:
    """Huella SHA-1 en hexadecimal (la que enseña Entra en «Certificados y secretos»)."""
    if not pem:
        return None
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import hashes
    try:
        return cargar_certificado(pem).fingerprint(hashes.SHA1()).hex().upper()  # noqa: S303
    except Exception:
        logging.getLogger(__name__).info("entra: certificado ilegible; sin huella", exc_info=True)
        return None


# ── Asignación de cliente (portal) ───────────────────────────────────────────

def asignacion(config) -> dict:
    try:
        datos = json.loads(config.asignacion_de_clientes) if config.asignacion_de_clientes else {}
    except ValueError:
        datos = {}
    return {"grupos": dict(datos.get("grupos") or {}), "dominios": dict(datos.get("dominios") or {})}


def grupos_de(config, claims: dict) -> list[str]:
    grupos = claims.get(config.groups_claim or "groups") or []
    return [grupos] if isinstance(grupos, str) else [str(g) for g in grupos]


def cliente_asignado(config, email: str, claims: dict) -> Optional[str]:
    """Id del cliente (o unidad interna) que le toca: primero por grupo, luego por dominio del correo."""
    mapa = asignacion(config)
    for g in grupos_de(config, claims):
        if g in mapa["grupos"]:
            return mapa["grupos"][g]
    dominio = (email or "").rsplit("@", 1)[-1].lower()
    return mapa["dominios"].get(dominio)


def huella_de_identidad(claims: dict) -> str:
    """Huella (no reversible) de `tid`+`oid` para el registro de auditoría, sin guardar el identificador."""
    base = f"{claims.get('tid') or ''}:{claims.get('oid') or claims.get('sub') or ''}"
    return hashlib.sha256(base.encode()).hexdigest()[:16]
