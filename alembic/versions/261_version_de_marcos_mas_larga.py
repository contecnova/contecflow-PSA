"""Versión de los marcos de Certificaciones hasta 120 caracteres (02-12-2026).

`cert_marcos.version`, `cert_marcos.version_anterior` y `cert_correspondencias.version_marco` nacieron en
`String(40)`, pero la biblioteca sembrada trae versiones más largas («2-1:2024, 3-2:2020, 3-3:2013,
4-1:2018, 4-2:2019» de IEC 62443, 48; la nota de J-SOX, 85). SQLite no comprueba la longitud y nunca falló;
en PostgreSQL el sembrado automático (`asegurar_sembrado`) daba `StringDataRightTruncation` y todas las
pantallas de Certificaciones respondían 500. Se amplían a `String(120)`.

No destructiva: solo amplía columnas con nulos; los valores se conservan (en SQLite, `batch_alter_table`
recrea la tabla con los mismos datos). Deshacer real: vuelve a `String(40)` recortando lo que no quepa
(`left(..., 40)` en PostgreSQL).

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios ni los modelos de la aplicación).
Idempotente.

Revision ID: 261_version_de_marcos_mas_larga
Revises: 260_ip_de_accesos_externos
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "261_version_de_marcos_mas_larga"
down_revision = "260_ip_de_accesos_externos"
branch_labels = None
depends_on = None

COLUMNAS = {"cert_marcos": ("version", "version_anterior"), "cert_correspondencias": ("version_marco",)}
NUEVA, VIEJA = 120, 40


def _longitudes(bind, tabla):
    insp = sa.inspect(bind)
    if tabla not in insp.get_table_names():
        return {}
    return {c["name"]: getattr(c["type"], "length", None) for c in insp.get_columns(tabla)}


def _cambiar(desde: int, hasta: int) -> None:
    bind = op.get_bind()
    for tabla, columnas in COLUMNAS.items():
        actuales = _longitudes(bind, tabla)
        pendientes = [c for c in columnas if c in actuales and actuales[c] != hasta]
        if not pendientes:
            continue
        with op.batch_alter_table(tabla) as batch:
            for col in pendientes:
                batch.alter_column(col, existing_type=sa.String(desde), type_=sa.String(hasta),
                                   existing_nullable=True,
                                   postgresql_using=f"left({col}, {hasta})" if hasta < desde else None)


def upgrade() -> None:
    _cambiar(VIEJA, NUEVA)


def downgrade() -> None:
    _cambiar(NUEVA, VIEJA)
