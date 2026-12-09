"""Entrada con Entra ID (Azure AD) en la aplicación y en el portal de clientes (PENDIENTE 63 [M4], 09-12-2026).

`sso_configs`:
  - `ambito`: `app` (personal de la empresa) o `portal` (usuarios del portal de clientes, incluidas las unidades
    internas que abren tickets). Por defecto `app`: las configuraciones que ya existían no cambian.
  - `entra_tenant_ids`: inquilinos (`tid`) admitidos, separados por comas. En Entra ID de un solo inquilino, si está
    vacío, vale el GUID de la URL de discovery; en `common`/`organizations` sin lista se rechaza todo inquilino.
  - `oidc_client_certificate`: certificado PÚBLICO (PEM) para autenticar la aplicación con un certificado en lugar de
    un secreto (`private_key_jwt`). La clave privada NO va aquí: vive cifrada en el almacén común
    (`integration_credentials`, proveedor `conexion.sso`, clave `oidc_client_private_key`).
  - `confiar_mfa_del_idp`: si el id_token acredita MFA (`amr` con `mfa`), no se pide el segundo factor local.
  - `asignacion_de_clientes`: JSON `{"grupos": {id_de_grupo: client_id}, "dominios": {dominio: client_id}}` para dar
    de alta en el portal a quien entra por SSO en el cliente (o unidad interna) que le toca.

`client_users`: `sso_subject` y `sso_config_id` (vínculo con la identidad del proveedor: impide que otra cuenta con el
mismo correo de otro inquilino entre como esa persona).

Compatible con SQLite (modo lote) y PostgreSQL. Idempotente. Deshacer real: quita las columnas (la configuración
añadida se pierde; las cuentas siguen pudiendo entrar con contraseña o enlace).

Revision ID: 308_sso_entra_id_app_y_portal
Revises: 306_retirar_rules_json_del_disenador
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "308_sso_entra_id_app_y_portal"
down_revision = "306_retirar_rules_json_del_disenador"
branch_labels = None
depends_on = None

_SSO = "sso_configs"
_PORTAL = "client_users"


def _columnas_sso() -> list[sa.Column]:
    return [
        sa.Column("ambito", sa.String(20), nullable=False, server_default="app"),
        sa.Column("entra_tenant_ids", sa.String(500), nullable=True),
        sa.Column("oidc_client_certificate", sa.Text(), nullable=True),
        sa.Column("confiar_mfa_del_idp", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("asignacion_de_clientes", sa.Text(), nullable=True),
    ]


def _columnas_portal() -> list[sa.Column]:
    return [
        sa.Column("sso_subject", sa.String(255), nullable=True),
        sa.Column("sso_config_id", sa.String(36), nullable=True),
    ]


def _existentes(tabla: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(tabla)}


def _anadir(tabla: str, columnas: list[sa.Column]) -> None:
    faltan = [c for c in columnas if c.name not in _existentes(tabla)]
    if faltan:
        with op.batch_alter_table(tabla) as lote:
            for c in faltan:
                lote.add_column(c)


def _quitar(tabla: str, columnas: list[sa.Column]) -> None:
    sobran = [c.name for c in columnas if c.name in _existentes(tabla)]
    if sobran:
        with op.batch_alter_table(tabla) as lote:
            for nombre in sobran:
                lote.drop_column(nombre)


def upgrade() -> None:
    _anadir(_SSO, _columnas_sso())
    _anadir(_PORTAL, _columnas_portal())


def downgrade() -> None:
    _quitar(_PORTAL, _columnas_portal())
    _quitar(_SSO, _columnas_sso())
