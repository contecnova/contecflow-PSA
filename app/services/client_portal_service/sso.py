"""Entrada al portal de clientes con Entra ID u otro OIDC (PENDIENTE 63 [M4], 09-12-2026).

Antes (medido): el portal solo tenía correo y contraseña; el SSO existía para el personal de la empresa y no para
los usuarios del portal (clientes externos ni unidades internas, p. ej. las plantas que abren tickets).

Ahora una configuración SSO con `ambito = "portal"` (de UNA empresa) deja entrar a sus usuarios del portal:

  · cuenta ya existente en esa empresa (mismo correo) -> entra; queda ligada a la identidad del proveedor (`sub`) y
    otra identidad con el mismo correo (otro inquilino) ya no entra (patrón nOAuth);
  · sin cuenta y con `auto_create_users` -> alta automática (JIT) en el cliente o unidad interna que diga
    `asignacion_de_clientes` (grupo de Entra primero, dominio del correo después); sin asignación, 403;
  · sin cuenta y sin alta automática -> 403 (`sso_sin_autoalta`): solo entran los que ya existen.

Siempre: el correo de un dominio no permitido no entra; la cuenta suspendida o archivada tampoco; la empresa tiene
que estar activa; el alta y cada entrada quedan en la cadena de auditoría.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.client_portal import ClientUser
from app.models.clients import Client
from app.services.auth_service import entra
from app.services.auth_service.sso import _dominio_permitido, resolve_sso_organization_id
from app.db.session import publicar_empresa
from app.services.client_portal_service.clientes import respuesta_de_entrada
from app.services.seguridad_de_cuentas.auditoria import auditar


def _cliente_del_portal(db: Session, config, email: str, claims: dict) -> Client:
    """El cliente (o unidad interna) asignado, de la empresa del proveedor y activo; si no, 403."""
    cid = entra.cliente_asignado(config, email, claims)
    cliente = None
    if cid:
        cliente = db.query(Client).filter(Client.id == cid, Client.organization_id == config.organization_id,
                                          Client.is_active.is_(True)).first()
    if cliente is None:
        raise error(403, "sso_portal_sin_cliente")
    return cliente


def _alta(db: Session, config, email: str, nombre: Optional[str], claims: dict, origen) -> ClientUser:
    if not config.auto_create_users:
        raise error(403, "sso_sin_autoalta", detail="El proveedor SSO no permite autocrear usuarios")
    cliente = _cliente_del_portal(db, config, email, claims)
    cuenta = ClientUser(organization_id=config.organization_id, client_org_id=cliente.id,
                        full_name=(nombre or email.split("@")[0])[:255], email=email, company=cliente.name,
                        hashed_password=None, must_change_password=False, is_active=True,
                        sso_subject=claims.get("sub"), sso_config_id=config.id)
    db.add(cuenta)
    db.flush()
    auditar(db, None, "CREATE", cuenta, org_id=config.organization_id, origen=origen, recurso="client_user",
            despues={"client_org_id": cliente.id, "via": "sso_jit"},
            datos={"sso_config_id": config.id, "identidad": entra.huella_de_identidad(claims)})
    return cuenta


def _exigir_acceso(cuenta: ClientUser, claims: dict) -> None:
    if not cuenta.is_active or cuenta.archived_at is not None:
        raise error(403, "usuario_desactivado")
    sub = claims.get("sub")
    if cuenta.sso_subject and sub and cuenta.sso_subject != sub:
        raise error(403, "sso_identidad_distinta")


def entrar_con_sso(db: Session, config, email: str, nombre: Optional[str], claims: dict, origen=None) -> dict:
    """Busca o da de alta la cuenta del portal y devuelve lo mismo que el login con contraseña (token y cliente)."""

    email = (email or "").strip().lower()
    if not _dominio_permitido(config, email):
        raise error(403, "sso_dominio_no_permitido")
    org = resolve_sso_organization_id(db, config, email)
    # PENDIENTE 106 (22-12-2026): la configuración SSO ya dice la empresa; la búsqueda o el alta de la cuenta, la
    # auditoría y la respuesta van en ella (filtro del ORM y RLS). Corta si está desactivada, como antes.
    publicar_empresa(db, org)
    cuenta = (db.query(ClientUser)
              .filter(ClientUser.organization_id == org, func.lower(ClientUser.email) == email).first())
    if cuenta is None:
        cuenta = _alta(db, config, email, nombre, claims, origen)
    else:
        _exigir_acceso(cuenta, claims)
        if not cuenta.sso_subject:
            cuenta.sso_subject = claims.get("sub")
            cuenta.sso_config_id = config.id
    cuenta.last_login = datetime.now(timezone.utc)
    auditar(db, None, "LOGIN", cuenta, org_id=org, origen=origen, recurso="client_user",
            datos={"metodo": "sso", "sso_config_id": config.id,
                   "proveedor": str(getattr(config.provider, "value", config.provider))})
    db.commit()
    return respuesta_de_entrada(db, cuenta)
