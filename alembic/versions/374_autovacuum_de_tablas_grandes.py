"""Autovacuum ajustado por tabla grande (PENDIENTE 79, pieza 7 de docs/propuestas/ESCALA_20_ANIOS.md, 14-12-2026).

Con los factores por defecto de PostgreSQL (`autovacuum_vacuum_scale_factor` 0,2 y `autovacuum_analyze_scale_factor`
0,1), `imputations` a ×10 (3,3 millones de filas) espera ~660 000 filas muertas para limpiarse y ~330 000 cambios para
tener estadísticas nuevas: el planificador trabaja semanas con cifras viejas. Las tablas de
`AUTOVACUUM_TABLAS_GRANDES` pasan a `AUTOVACUUM_VACUUM_SCALE_FACTOR`, `AUTOVACUUM_ANALYZE_SCALE_FACTOR` y
`AUTOVACUUM_INSERT_SCALE_FACTOR` (medidas y motivo en docs/RENDIMIENTO.md «Mantenimiento de la base»).

Solo PostgreSQL (en SQLite no hace nada). `ALTER TABLE ... SET (...)` es de catálogo (no reescribe ni recorre la
tabla) y toma `SHARE UPDATE EXCLUSIVE`, que no para lecturas ni escrituras; con el `lock_timeout` de
`scripts/migrar.py`. Las tablas que no existen o están particionadas (no admiten estos parámetros) se saltan. Si se
cambian los ajustes después: `python -m app.db.mantenimiento autovacuum`.

`downgrade`: `RESET` de los tres parámetros en esas tablas (vuelven a los de la instalación).

Revision ID: 374_autovacuum_de_tablas_grandes
Revises: 373_indices_parciales_de_lo_activo
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "374_autovacuum_de_tablas_grandes"
down_revision = "373_indices_parciales_de_lo_activo"
branch_labels = None
depends_on = None

#: Las del valor por defecto de `AUTOVACUUM_TABLAS_GRANDES` el 14-12-2026: la vuelta atrás las limpia también aunque
#: el ajuste haya cambiado desde la subida.
TABLAS_DE_FABRICA = ("imputations", "exchange_rates", "notifications", "timesheets", "tasks", "audit_logs",
                     "approval_request_steps", "approval_decisions", "sd_ticket_comments",
                     "resource_utilization_snapshots", "burnout_risk_snapshots")
PARAMETROS = ("autovacuum_vacuum_scale_factor", "autovacuum_analyze_scale_factor",
              "autovacuum_vacuum_insert_scale_factor")


def _tablas_normales(cx, tablas) -> list[str]:
    return sorted(cx.execute(sa.text(
        "SELECT relname FROM pg_class WHERE relnamespace = current_schema()::regnamespace AND relkind = 'r' "
        "AND relname = ANY(:t)"), {"t": list(tablas)}).scalars())


def _del_ajuste() -> list[str]:
    from app.core.config import settings
    return [t.strip() for t in (settings.AUTOVACUUM_TABLAS_GRANDES or "").split(",") if t.strip()]


def upgrade() -> None:
    cx = op.get_bind()
    if cx.dialect.name != "postgresql":
        return
    from app.core.config import settings
    valores = (float(settings.AUTOVACUUM_VACUUM_SCALE_FACTOR), float(settings.AUTOVACUUM_ANALYZE_SCALE_FACTOR),
               float(settings.AUTOVACUUM_INSERT_SCALE_FACTOR))
    if not all(0 < v <= 1 for v in valores):
        raise ValueError(f"AUTOVACUUM_*_SCALE_FACTOR fuera de (0, 1]: {valores}")
    sql = ", ".join(f"{p} = {v}" for p, v in zip(PARAMETROS, valores))
    for tabla in _tablas_normales(cx, _del_ajuste()):
        cx.execute(sa.text(f'ALTER TABLE "{tabla}" SET ({sql})'))


def downgrade() -> None:
    cx = op.get_bind()
    if cx.dialect.name != "postgresql":
        return
    for tabla in _tablas_normales(cx, set(TABLAS_DE_FABRICA) | set(_del_ajuste())):
        cx.execute(sa.text(f'ALTER TABLE "{tabla}" RESET ({", ".join(PARAMETROS)})'))
