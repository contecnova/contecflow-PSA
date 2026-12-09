"""Tipos de aviso que el código usa y el enum `notificationtype` de PostgreSQL no tenía (PENDIENTE 55 [A1], 09-12-2026).

Encontrado midiendo el rendimiento contra PostgreSQL en Docker: el primer login de una persona desde una IP nueva
daba **500**. La alerta de seguridad (`app/services/seguridad_de_cuentas/alertas.py`, tipo `security_alert`)
insertaba un aviso con un tipo que el enum no admite; el INSERT fallaba en el flush y dejaba la sesión del login
inservible (`PendingRollbackError`). En SQLite (los tests) el enum es texto y no fallaba nunca. Lo mismo pasaba con
otros seis tipos: `alm_onboarding`, `alm_offboarding`, `aviso_seguridad`, `cierre_reapertura`, `info` y
`pam_elevacion`. El vigilante `tests/test_tipos_de_aviso_en_el_enum.py` comprueba que todo tipo que se manda está en
`NotificationType`.

Bajada: PostgreSQL no quita valores de un enum; se recrea el tipo sin ellos y los avisos que los usaban pasan a
`system` (no se pierde ninguno).
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "304_tipos_de_aviso_que_faltaban"
down_revision = "289_cierre_de_periodos_y_zonas"
branch_labels = None
depends_on = None

NUEVOS = ("security_alert", "alm_onboarding", "alm_offboarding", "aviso_seguridad", "cierre_reapertura", "info",
          "pam_elevacion")


def upgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name != "postgresql":
        return   # SQLite: el enum es texto
    # ADD VALUE no puede ir en la misma transacción que usa el valor.
    with op.get_context().autocommit_block():
        for valor in NUEVOS:
            op.execute(f"ALTER TYPE notificationtype ADD VALUE IF NOT EXISTS '{valor}'")


def downgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name != "postgresql":
        return
    actuales = [v for (v,) in conn.execute(sa.text("SELECT unnest(enum_range(NULL::notificationtype))::text"))]
    quedan = [v for v in actuales if v not in NUEVOS]
    lista = ", ".join(f"'{v}'" for v in NUEVOS)
    op.execute(f"UPDATE notifications SET type = 'system' WHERE type::text IN ({lista})")
    op.execute("ALTER TYPE notificationtype RENAME TO notificationtype_304")
    op.execute("CREATE TYPE notificationtype AS ENUM (" + ", ".join(f"'{v}'" for v in quedan) + ")")
    op.execute("ALTER TABLE notifications ALTER COLUMN type TYPE notificationtype USING type::text::notificationtype")
    op.execute("DROP TYPE notificationtype_304")
