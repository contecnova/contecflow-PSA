"""Configuraciones de SSO: validacion, alta, edicion y borrado.

Parte de `app.services.enterprise_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations


from sqlalchemy.orm import Session
from app.models.enterprise import SSOConfig
from app.services.audit import audit_log
from typing import TYPE_CHECKING
from app.core.codigos_de_error import error
if TYPE_CHECKING:
    from app.models.enterprise import (
        SSOConfig,
    )


def _huella(pem):
    from app.services.auth_service.entra import huella_del_certificado
    return huella_del_certificado(pem)


def serialize_sso(s) -> dict:
    import json
    return {
        "id": s.id, "provider": s.provider, "name": s.name, "groups_claim": s.groups_claim,
        "is_active": s.is_active, "is_default": s.is_default,
        "saml_entity_id": s.saml_entity_id,
        "saml_sso_url": s.saml_sso_url,
        "saml_slo_url": s.saml_slo_url,
        "has_certificate": bool(s.saml_certificate),
        "saml_attribute_email": s.saml_attribute_email,
        "saml_attribute_name": s.saml_attribute_name,
        "saml_attribute_role": s.saml_attribute_role,
        "oidc_client_id": s.oidc_client_id,
        "has_oidc_secret": bool(s.oidc_client_secret),
        "oidc_discovery_url": s.oidc_discovery_url,
        "oidc_scopes": s.oidc_scopes,
        "role_mapping": json.loads(s.role_mapping) if s.role_mapping else {},
        "organization_id": s.organization_id,
        "auto_create_users": s.auto_create_users,
        "default_role": s.default_role,
        "allowed_domains": s.allowed_domains,
        # PENDIENTE 63 [M4]: Entra ID en la aplicación y el portal (la clave privada nunca vuelve).
        "ambito": s.ambito or "app",
        "entra_tenant_ids": s.entra_tenant_ids,
        "has_oidc_certificate": bool(s.oidc_client_certificate),
        "oidc_certificate_thumbprint": _huella(s.oidc_client_certificate),
        "has_oidc_private_key": bool(s.oidc_client_private_key),
        "confiar_mfa_del_idp": bool(s.confiar_mfa_del_idp),
        "asignacion_de_clientes": json.loads(s.asignacion_de_clientes) if s.asignacion_de_clientes else {},
        "created_at": str(s.created_at)[:10] if s.created_at else None,
        # Auditoria 2026-11: se anunciaban URL de SAML (ACS, SLO) que no existen.
    }


def validate_sso_config(config) -> dict:
    """Validate SSO configuration fields without authenticating."""
    issues = []
    if config.provider == "saml":
        if not config.saml_entity_id: issues.append(texto("sso.falta.entity_id"))
        if not config.saml_sso_url:   issues.append(texto("sso.falta.sso_url"))
        if not config.saml_certificate: issues.append(texto("sso.falta.certificado"))
    elif config.provider in ["oidc", "google", "azure_ad", "okta"]:
        if not config.oidc_client_id:     issues.append(texto("sso.falta.client_id"))
        from app.services.auth_service.entra import usa_certificado
        if not (config.oidc_client_secret or usa_certificado(config)):
            issues.append(texto("sso.falta.client_secret"))
        if config.provider == "oidc" and not config.oidc_discovery_url:
            issues.append(texto("sso.falta.discovery"))
    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "provider": config.provider,
        # El redirect URI que hay que registrar en el IdP es el login de la app.
        "redirect_uri_hint": "<origen de la aplicación>/login",
    }


# ── Validación de la entrada (incidencia 9 de usuarios, 23-11-2026) ──────────
#
# Guardar un proveedor «Azure AD / Entra ID» daba 500: la columna `provider` es
# `Enum(SSOProvider)`, que guarda el NOMBRE del miembro (`azure`), y el alta le
# pasaba el texto `azure_ad` (el VALOR): SQLAlchemy no lo encontraba entre los
# nombres y lanzaba `LookupError`. Con oidc, okta y google no fallaba porque
# nombre y valor coinciden. Ahora el proveedor se convierte al miembro y el
# resto de la entrada se valida con códigos (nunca un 500).

import re as _re
from urllib.parse import urlparse

from app.core.config import settings
from app.services.textos_de_salida import texto

_GUID = _re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_DOMINIO = _re.compile(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
_CLAIM = _re.compile(r"[A-Za-z0-9_:./-]{1,100}")
#: Hosts de Microsoft Entra ID (nube pública, administración de EE. UU. y China).
#: La pública sale de `MICROSOFT_OAUTH_BASE` (hosts solo en `Settings`).
_HOSTS_DE_ENTRA = (urlparse(settings.MICROSOFT_OAUTH_BASE).hostname or "",
                   "login.microsoftonline.us", "login.partner.microsoftonline.cn")
_MAX_GRUPOS = 200
# Lo que nunca va en claro a la auditoría (PENDIENTE 63: también la clave privada y el certificado de la app).
_SECRETOS = ("oidc_client_secret", "oidc_client_private_key")
_CERTIFICADOS = ("saml_certificate", "oidc_client_certificate")


def _proveedor(valor):
    """El miembro de `SSOProvider` (acepta el miembro, su valor `azure_ad` o su nombre `azure`)."""
    from app.models.enterprise import SSOProvider
    if isinstance(valor, SSOProvider):
        return valor
    texto = str(valor or "").strip()
    try:
        return SSOProvider(texto)
    except ValueError:
        if texto in SSOProvider.__members__:
            return SSOProvider[texto]
        raise error(422, "sso_proveedor_no_soportado", proveedor=texto[:30]) from None


def _roles_validos() -> set:
    from app.models.user import UserRole
    return {r.value for r in UserRole}


_CAMPOS_DE_TEXTO_SSO = ("oidc_client_id", "oidc_discovery_url", "name", "allowed_domains", "groups_claim",
                        "oidc_scopes", "default_role", "saml_entity_id", "saml_sso_url", "saml_slo_url",
                        "saml_certificate", "saml_attribute_email", "saml_attribute_name", "saml_attribute_role")


def _validar_discovery(data: dict, proveedor) -> None:
    """HTTPS, sin marcadores por rellenar y, en Entra ID, host de Microsoft con el inquilino en la ruta."""
    from urllib.parse import urlparse
    from app.models.enterprise import SSOProvider
    url = data.get("oidc_discovery_url")
    if not url:
        if "oidc_discovery_url" in data:
            data["oidc_discovery_url"] = None
        return
    partes = urlparse(url)
    if partes.scheme != "https" or not partes.hostname or "{" in url or "}" in url or " " in url:
        raise error(422, "sso_discovery_no_valida")
    if proveedor == SSOProvider.azure:
        inquilino = (partes.path.strip("/").split("/") or [""])[0]
        if partes.hostname.lower() not in _HOSTS_DE_ENTRA or not inquilino or inquilino.startswith("."):
            raise error(422, "sso_discovery_entra_no_valida", base=settings.MICROSOFT_OAUTH_BASE.rstrip("/"))


def _validar_cliente(data: dict, proveedor) -> None:
    """Client id (GUID en Entra ID) y longitud del secreto."""
    from app.models.enterprise import SSOProvider
    client_id = data.get("oidc_client_id")
    if client_id and (len(client_id) > 500 or (proveedor == SSOProvider.azure and not _GUID.fullmatch(client_id))):
        raise error(422, "sso_client_id_no_valido")
    secreto = data.get("oidc_client_secret")
    if secreto is not None and len(str(secreto)) > 300:
        raise error(422, "sso_secreto_no_valido")


def _validar_dominios(data: dict) -> None:
    """Dominios válidos, en minúsculas, sin `@` ni repetidos."""
    if data.get("allowed_domains") is None:
        return
    dominios = [d.strip().lower().lstrip("@") for d in _re.split(r"[,;\s]+", data["allowed_domains"]) if d.strip()]
    for d in dominios:
        if not _DOMINIO.fullmatch(d):
            raise error(422, "sso_dominio_no_valido", dominio=d[:80])
    unidos = ",".join(dict.fromkeys(dominios))
    if len(unidos) > 500:
        raise error(422, "sso_dominio_no_valido", dominio=unidos[:80])
    data["allowed_domains"] = unidos or None


def _mapeo_de_roles(mapa, roles) -> dict:
    """Grupo → rol, solo con roles que existen."""
    if not isinstance(mapa, dict) or len(mapa) > _MAX_GRUPOS:
        raise error(422, "sso_mapeo_no_valido")
    limpio = {}
    for grupo, rol in mapa.items():
        grupo, rol = str(grupo).strip(), str(rol).strip()
        if not grupo or len(grupo) > 200:
            raise error(422, "sso_mapeo_no_valido")
        if rol not in roles:
            raise error(422, "sso_rol_no_valido", rol=rol[:50])
        limpio[grupo] = rol
    return limpio


def _validar_roles(data: dict) -> None:
    """Rol por defecto, mapeo de grupos y la claim de grupos."""
    roles = _roles_validos()
    if data.get("default_role") is not None and data["default_role"] not in roles:
        raise error(422, "sso_rol_no_valido", rol=str(data["default_role"])[:50])
    if data.get("role_mapping") is not None:
        data["role_mapping"] = _mapeo_de_roles(data["role_mapping"], roles)
    if data.get("groups_claim") and not _CLAIM.fullmatch(data["groups_claim"]):
        raise error(422, "sso_claim_no_valido")


def _validar_saml(data: dict) -> None:
    """SAML (23-11-2026): URLs HTTPS y un certificado X.509 que se pueda leer."""
    from urllib.parse import urlparse
    for campo in ("saml_sso_url", "saml_slo_url"):
        if data.get(campo):
            partes = urlparse(data[campo])
            if partes.scheme != "https" or not partes.hostname or " " in data[campo]:
                raise error(422, "sso_url_saml_no_valida", campo=campo)
        elif campo in data:
            data[campo] = None
    if data.get("saml_certificate"):
        from cryptography import x509
        from app.services.auth_service.saml import ErrorSaml, certificado_pem
        try:
            x509.load_pem_x509_certificate(certificado_pem(data["saml_certificate"]).encode())
        except (ValueError, ErrorSaml):
            raise error(422, "sso_certificado_no_valido") from None
    if data.get("saml_entity_id") and len(data["saml_entity_id"]) > 500:
        raise error(422, "sso_falta_dato", campo="saml_entity_id")


def _dato(data: dict, actual, campo: str):
    """El valor que quedará: el que llega o, si no llega, el que ya tenía."""
    return data.get(campo) if campo in data else getattr(actual, campo, None)


def _exigir_minimo_para_activar(data: dict, proveedor, actual) -> None:
    """Activo = usable en el login: tiene que tener lo mínimo."""
    from app.models.enterprise import SSOProvider
    activo = data.get("is_active") if "is_active" in data else getattr(actual, "is_active", False)
    if not activo:
        return
    if proveedor == SSOProvider.saml:
        for campo in ("saml_entity_id", "saml_sso_url", "saml_certificate"):
            if not _dato(data, actual, campo):
                raise error(422, "sso_falta_dato", campo=campo)
        return
    if not _dato(data, actual, "oidc_client_id"):
        raise error(422, "sso_falta_dato", campo="oidc_client_id")
    con_certificado = bool(_dato(data, actual, "oidc_client_certificate")
                           and (data.get("oidc_client_private_key") or getattr(actual, "oidc_client_private_key", None)))
    if not (data.get("oidc_client_secret") or getattr(actual, "oidc_client_secret", None) or con_certificado):
        raise error(422, "sso_falta_dato", campo="oidc_client_secret")
    if proveedor in (SSOProvider.oidc, SSOProvider.azure) and not _dato(data, actual, "oidc_discovery_url"):
        raise error(422, "sso_falta_dato", campo="oidc_discovery_url")


def validar_entrada_sso(data: dict, proveedor, *, actual=None) -> dict:
    """Normaliza y valida `data` (alta o edición parcial). Devuelve `data` listo para el modelo.

    - discovery: HTTPS, sin marcadores por rellenar (`{tenant-id}`) y, para
      Entra ID, en un host de Microsoft con el inquilino en la ruta;
    - client id: obligatorio para activar; en Entra ID, un GUID;
    - secreto: obligatorio para activar (se cifra al guardar, nunca vuelve);
    - dominios: lista de dominios válidos, en minúsculas y sin `@`;
    - mapeo de grupos y rol por defecto: solo roles que existen.
    """
    proveedor = _proveedor(proveedor)
    for campo in _CAMPOS_DE_TEXTO_SSO:
        if isinstance(data.get(campo), str):
            data[campo] = data[campo].strip()
    _validar_discovery(data, proveedor)
    _validar_cliente(data, proveedor)
    _validar_dominios(data)
    _validar_roles(data)
    _validar_saml(data)
    _validar_entra(data, actual)
    _exigir_minimo_para_activar(data, proveedor, actual)
    return data


def _validar_asignacion(mapa) -> dict:
    """`{"grupos": {grupo: id_cliente}, "dominios": {dominio: id_cliente}}` con forma válida (máx. 200 cada uno)."""
    if not isinstance(mapa, dict) or set(mapa) - {"grupos", "dominios"}:
        raise error(422, "sso_asignacion_no_valida")
    limpio = {}
    for clave in ("grupos", "dominios"):
        parte = mapa.get(clave) or {}
        if not isinstance(parte, dict) or len(parte) > _MAX_GRUPOS:
            raise error(422, "sso_asignacion_no_valida")
        salida = {}
        for k, v in parte.items():
            k, v = str(k).strip(), str(v or "").strip()
            if clave == "dominios":
                k = k.lower().lstrip("@")
                if not _DOMINIO.fullmatch(k):
                    raise error(422, "sso_dominio_no_valido", dominio=k[:80])
            if not k or len(k) > 200 or not v or len(v) > 36:
                raise error(422, "sso_asignacion_no_valida")
            salida[k] = v
        limpio[clave] = salida
    return limpio


def _validar_entra(data: dict, actual) -> None:
    """PENDIENTE 63 [M4]: ámbito, inquilinos (GUID), certificado y su clave, y asignación del portal."""
    from app.services.auth_service.entra import AMBITOS, lista, validar_par_de_certificado
    if data.get("ambito") is not None and data["ambito"] not in AMBITOS:
        raise error(422, "sso_ambito_no_valido")
    if data.get("entra_tenant_ids") is not None:
        ids = lista(data["entra_tenant_ids"])
        if any(not _GUID.fullmatch(i) for i in ids):
            raise error(422, "sso_inquilino_no_valido")
        data["entra_tenant_ids"] = ",".join(ids) or None
    for campo in ("oidc_client_certificate", "oidc_client_private_key"):
        if isinstance(data.get(campo), str):
            data[campo] = data[campo].strip() or None
    if data.get("oidc_client_certificate") or data.get("oidc_client_private_key"):
        from app.core.encryption import decrypt_value
        cert = _dato(data, actual, "oidc_client_certificate")
        clave = data.get("oidc_client_private_key")
        if clave is None and getattr(actual, "oidc_client_private_key", None):
            clave = decrypt_value(actual.oidc_client_private_key)
        validar_par_de_certificado(cert, clave)
    if data.get("asignacion_de_clientes") is not None:
        data["asignacion_de_clientes"] = _validar_asignacion(data["asignacion_de_clientes"])


def _comprobar_clientes_asignados(db: Session, config) -> None:
    """Cada cliente de la asignación del portal es de la empresa del proveedor (si no, 422)."""
    import json as _json
    from app.models.clients import Client
    mapa = _json.loads(config.asignacion_de_clientes) if config.asignacion_de_clientes else {}
    ids = set((mapa.get("grupos") or {}).values()) | set((mapa.get("dominios") or {}).values())
    if not ids:
        return
    validos = {c for (c,) in db.query(Client.id).filter(Client.id.in_(ids),
                                                          Client.organization_id == config.organization_id)}
    if ids - validos:
        raise error(422, "sso_asignacion_no_valida")


# ── SSO ───────────────────────────────────────────────────────────────────────

def _guardar_secreto(db: Session, config, secreto, *, actor_id=None, clave: str = "oidc_client_secret") -> None:
    """El secreto OIDC (o la clave privada del certificado), en el almacén común cifrado (D-16). No confirma."""
    if not secreto:
        return
    from app.services.integration_credentials_service import CONEXION_SSO, guardar_secreto_de_conexion
    guardar_secreto_de_conexion(db, proveedor=CONEXION_SSO, conexion_id=config.id, clave=clave,
                                valor=str(secreto), organization_id=config.organization_id, actor_id=actor_id)


def list_sso_configs(db: Session) -> list:
    return [serialize_sso(c) for c in db.query(SSOConfig).filter(SSOConfig.is_deleted == False).all()]


def create_sso_config(payload, current_user, db: Session) -> dict:
    import json as _json
    data = payload.model_dump()
    # Incidencia 9 (23-11-2026): el proveedor como miembro del enum (`azure_ad` -> `azure`).
    data["provider"] = _proveedor(data.get("provider"))
    data = validar_entrada_sso(data, data["provider"])
    data["role_mapping"] = _json.dumps(data["role_mapping"]) if data.get("role_mapping") else None
    if current_user.organization_id and not data.get("organization_id"):
        data["organization_id"] = current_user.organization_id
    # Auditoria 2026-11 (critico): el alta aceptaba cualquier organization_id del
    # cuerpo (la edicion ya lo comprobaba). El admin de A creaba un SSO de B con
    # su propio IdP y entraba como cualquier usuario de B.
    if not getattr(current_user, "is_superadmin", False) and data.get("organization_id") != current_user.organization_id:
        raise error(403, "sso_otra_empresa", detail="No puedes configurar SSO para otra organización")
    # M84 (auditoría 22-11-2026): un admin sin empresa (None == None) creaba un
    # SSO GLOBAL, válido para todas. Solo un superadmin puede crear uno sin empresa.
    if not data.get("organization_id") and not getattr(current_user, "is_superadmin", False):
        raise error(403, "sso_otra_empresa", detail="Un SSO sin empresa solo lo crea la plataforma")
    secreto = data.pop("oidc_client_secret", None)
    clave_privada = data.pop("oidc_client_private_key", None)
    if data.get("asignacion_de_clientes") is not None:
        data["asignacion_de_clientes"] = _json.dumps(data["asignacion_de_clientes"]) if data["asignacion_de_clientes"] else None
    config = SSOConfig(created_by=current_user.id, **data)
    db.add(config)
    db.flush()  # el id existe antes de auditarlo (y antes de colgarle su secreto)
    _comprobar_clientes_asignados(db, config)
    _guardar_secreto(db, config, secreto, actor_id=current_user.id)
    _guardar_secreto(db, config, clave_privada, actor_id=current_user.id, clave="oidc_client_private_key")
    if secreto:
        data["oidc_client_secret"] = secreto   # solo para la auditoría de abajo, que lo enmascara
    if clave_privada:
        data["oidc_client_private_key"] = clave_privada
    # GRC: del secreto solo consta que se puso; nunca su valor.
    audit_log(db, current_user, "CREATE", "sso_configs", config.id, payload.provider,
              new_values={k: ("***" if k in _SECRETOS and v else
                              "(certificado)" if k in _CERTIFICADOS and v else getattr(v, "value", v))
                          for k, v in data.items()})
    db.commit()
    return serialize_sso(config)


def _guardar_secretos_de_edicion(db: Session, config, data: dict, actor_id) -> list:
    """Saca de `data` el secreto y la clave privada; guarda los que llegan con valor (vacío = se queda el que hay)."""
    cambiados = []
    for campo in _SECRETOS:
        valor = data.pop(campo, None)
        if valor:
            _guardar_secreto(db, config, valor, actor_id=actor_id, clave=campo)
            cambiados.append(campo)
    return cambiados


def update_sso_config(config_id: str, payload, current_user, db: Session) -> dict:
    import json as _json
    config = db.query(SSOConfig).filter(SSOConfig.id == config_id, SSOConfig.is_deleted == False).first()
    if not config:
        raise ValueError("not_found")
    data = payload.model_dump(exclude_unset=True)
    if current_user.organization_id and data.get("organization_id") not in (None, current_user.organization_id):
        raise ValueError("org_mismatch")
    data = validar_entrada_sso(data, config.provider, actual=config)  # incidencia 9 (23-11-2026)
    if "role_mapping" in data and data["role_mapping"] is not None:
        data["role_mapping"] = _json.dumps(data["role_mapping"])
    if "asignacion_de_clientes" in data:
        data["asignacion_de_clientes"] = _json.dumps(data["asignacion_de_clientes"]) if data["asignacion_de_clientes"] else None
    cambiados = _guardar_secretos_de_edicion(db, config, data, getattr(current_user, "id", None))
    for k, v in data.items():
        setattr(config, k, v)
    if "organization_id" in data:
        from app.services.integration_credentials_service import CONEXION_SSO, mover_secretos_de_conexion
        mover_secretos_de_conexion(db, CONEXION_SSO, config.id, config.organization_id)
    _comprobar_clientes_asignados(db, config)
    data.update({k: "***" for k in cambiados})   # solo para la auditoría de abajo
    # Revisión GRC 2026-11b: crear SSO se auditaba; cambiarlo (o rotar su
    # secreto) y borrarlo, no. Del secreto sólo consta que cambió.
    audit_log(db, current_user, "UPDATE", "sso_configs", config.id, config.provider,
              new_values={k: ("***" if k in _SECRETOS else
                              "(certificado)" if k in _CERTIFICADOS and v else v) for k, v in data.items()})
    db.commit()
    return serialize_sso(config)


def delete_sso_config(config_id: str, db: Session, current_user=None) -> dict:
    config = db.query(SSOConfig).filter(SSOConfig.id == config_id, SSOConfig.is_deleted == False).first()
    if not config:
        raise ValueError("not_found")
    config.is_active = False
    config.is_deleted = True
    # D-16 (migración 258): el borrado no tiene vuelta atrás; su secreto no se guarda más.
    from app.services.integration_credentials_service import CONEXION_SSO, borrar_secretos_de_conexion
    borrar_secretos_de_conexion(db, CONEXION_SSO, config.id, organization_id=config.organization_id,
                                actor_id=getattr(current_user, "id", None))
    audit_log(db, current_user, "DELETE", "sso_configs", config.id, config.provider)
    db.commit()
    return {"ok": True, "message": texto("ok.sso_eliminado")}


def get_sso_config_for_test(config_id: str, db: Session):
    return db.query(SSOConfig).filter(SSOConfig.id == config_id, SSOConfig.is_deleted == False).first()
