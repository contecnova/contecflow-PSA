"""Atributo de solo lectura: el secreto de una fila, en el almacén cifrado común (D-16, 01-12-2026).

D-16 resto completo (migración 258). `ai_providers.api_key`, `sso_configs.oidc_client_secret`,
`webhooks.secret` y `cmdb_discovery_providers.config_json` ya no son columnas: el secreto es una
fila de `integration_credentials` con `conexion_id` = id de la fila (proveedor `conexion.*`).

El atributo conserva su nombre y lo que devolvía (el texto CIFRADO con `encrypt_value`, que es el
formato del almacén común), así que quien lo leía y lo descifraba (`decrypt_value(p.api_key)`)
sigue igual. Escribirlo es un error a propósito: se guarda con
`integration_credentials_service.guardar_secreto_de_conexion` (auditoría común y misma
transacción). Un modelo no importa servicios: aquí solo se lee la fila con el ORM.
"""
from __future__ import annotations

from typing import Optional
from app.db.contexto_de_tenant import declarar_sistema
from sqlalchemy.orm import object_session


def secreto_cifrado(instancia, proveedor: str, clave: str) -> Optional[str]:
    """El valor cifrado de `proveedor`/`clave` de la fila `instancia` (None si no hay)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.db.session import sin_filtro_de_tenant
    ident = getattr(instancia, "id", None)
    if not ident:
        return None

    # import tardío: ciclo con app.models.settings
    from app.models.settings import IntegrationCredential

    db = object_session(instancia)
    propia = None
    if db is None:
        # Fila suelta (sesión ya cerrada): se lee con una sesión propia de sistema.
        # import tardío: los tests sustituyen `SessionLocal`
        from app.db.session import SessionLocal
        propia = db = SessionLocal()
        declarar_sistema(db, "lectura del secreto de una conexión (D-16)")
    try:
        with db.no_autoflush, sin_filtro_de_tenant(db):
            fila = (db.query(IntegrationCredential.value_encrypted)
                    .filter(IntegrationCredential.provider == proveedor,
                            IntegrationCredential.conexion_id == str(ident),
                            IntegrationCredential.key == clave)
                    .first())
        return (fila[0] or None) if fila else None
    finally:
        if propia is not None:
            propia.close()


class SecretoDeConexion:
    """Descriptor: `Modelo.campo` devuelve el secreto cifrado de la fila desde el almacén común."""

    def __init__(self, proveedor: str, clave: str):
        self.proveedor = proveedor
        self.clave = clave
        self.nombre = clave

    def __set_name__(self, dueno, nombre) -> None:
        self.nombre = nombre

    def __get__(self, instancia, dueno=None):
        if instancia is None:
            return self
        return secreto_cifrado(instancia, self.proveedor, self.clave)

    def __set__(self, instancia, valor) -> None:
        raise AttributeError(
            f"{type(instancia).__name__}.{self.nombre} vive en el almacén común de credenciales (D-16): "
            "guárdalo con integration_credentials_service.guardar_secreto_de_conexion")
