"""Logotipo de cada empresa (PENDIENTE 96, decisión del 21-12-2026, docs/DECISIONES.md §14).

- `org_brandings.logo_clave` (String(500), NULL): la clave del almacén de la empresa donde está el logotipo subido
  en Ajustes › Marca (`documents/<empresa>/marca/v1/<uuid>.<ext>`, `s3_service.clave_de_documento`). La aplicación
  lo sirve por la API a quien es de la empresa y lo pone en la cabecera, los PDF y el portal de clientes.
- `logo_url` (el enlace externo de antes) no cambia. Sin relleno: ninguna empresa tiene aún logotipo subido.
- No escribe en `audit_logs` (no hace falta `encadenar_existentes`): la subida y la retirada se auditan al hacerlas.

SQLite (batch) y PostgreSQL; autónoma (no importa la aplicación). Idempotente en los dos sentidos.

Revision ID: 380_logotipo_de_empresa
Revises: 379_reglas_sod_con_codigo_y_nombre
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "380_logotipo_de_empresa"
down_revision = "379_reglas_sod_con_codigo_y_nombre"
branch_labels = None
depends_on = None

_TABLA = "org_brandings"
_COLUMNA = "logo_clave"


def _columnas() -> set:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(_TABLA)}


def upgrade() -> None:
    if _COLUMNA in _columnas():
        return
    with op.batch_alter_table(_TABLA) as tabla:
        tabla.add_column(sa.Column(_COLUMNA, sa.String(length=500), nullable=True))


def downgrade() -> None:
    # Bajar deja los ficheros en el almacén (no se borran datos de un sitio que la migración no conoce); al volver a
    # subir, las empresas vuelven a la marca sin logotipo subido y lo pueden subir de nuevo.
    if _COLUMNA not in _columnas():
        return
    with op.batch_alter_table(_TABLA) as tabla:
        tabla.drop_column(_COLUMNA)
