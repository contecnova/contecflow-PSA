"""Motor analítico: `ana_v_personas` incluye a las personas dadas de baja (30-11-2026).

Docs: docs/MOTOR_ANALITICO.md §18.7. Las horas de una persona dada de baja cuentan (la vista de
imputaciones no filtra por la persona), pero al agrupar por persona su nombre salía vacío: la vista
de personas solo tenía a las activas. Ahora las tiene a todas con la columna `activa`
(`COALESCE(is_active, TRUE)`) y su `estado`; «personas activas» lo filtra la métrica
(`personas_activas`, `filtros_defecto: {activa: true}`, semilla de métricas v5), no la vista.

Las filas `analitica_columnas` (etiqueta «Activa» es/en/zh) las pone la semilla
(`app/data/analitica/entidades.yaml` v3) en el arranque, como siempre. El almacén DuckDB rehace la
tabla de personas solo porque cambian sus columnas.

Autónoma (no importa los servicios ni los modelos de la aplicación): el DDL va escrito aquí, igual al que genera
`catalogo/vistas.py` desde la semilla v3 (lo comprueba un test). En PostgreSQL: `security_barrier`,
filtro por la empresa de la transacción (`app.tenant`) y SELECT para el rol `contecflow_analitica`
si existe (el DROP lo quita). En SQLite, vista simple. Vale desde cero (la 215 crea las vistas con
la semilla vigente, la 235 rehace la de personas y aquí queda como la semilla) y se puede deshacer
(vuelve la de la 235: solo activas y sin `activa`).

GRC: no expone datos nuevos de quien sigue en la empresa; de las dadas de baja, solo lo que ya
salía de ellas en sus horas (el nombre es `personal`: solo con `analitica.datos_personales`; sin
ella, seudónimo). Retención y RGPD: los de `users` (la vista no guarda nada).

Revision ID: 237_analitica_personas_con_bajas
Revises: 236_auditorias_f5
"""
from __future__ import annotations

from alembic import op
from sqlalchemy import text

revision = "237_analitica_personas_con_bajas"
down_revision = "236_auditorias_f5"
branch_labels = None
depends_on = None

_VISTA = "ana_v_personas"
_ROL = "contecflow_analitica"
_FILTRO_PG = "t.organization_id::text = NULLIF(current_setting('app.tenant', true), '')"
_ACTIVAS = "(COALESCE(t.is_active, TRUE) = TRUE)"

_INICIO = [
    "t.organization_id AS organization_id", "t.id AS id", "t.full_name AS nombre", "t.department AS departamento",
    "t.team AS equipo", "t.job_title AS puesto", "t.role AS rol",
    "CASE WHEN t.role = 'subcontractor' OR EXISTS (SELECT 1 FROM subcontractor_workers w "
    "WHERE w.user_id = t.id AND w.organization_id = t.organization_id) THEN 'externo' ELSE 'interno' END "
    "AS tipo_personal",
    "CAST(t.status AS VARCHAR(40)) AS estado",
]
_ACTIVA = "COALESCE(t.is_active, TRUE) AS activa"
_FINAL = ["t.weekly_capacity_hours AS capacidad_semanal", "t.hourly_rate AS tarifa_coste",
          "t.hire_date AS fecha_alta", "t.manager_id AS responsable_id"]


def _ddl(dialecto: str, con_bajas: bool) -> str:
    columnas = [*_INICIO, *([_ACTIVA] if con_bajas else []), *_FINAL]
    condiciones = [] if con_bajas else [_ACTIVAS]
    if dialecto == "postgresql":
        condiciones.append(_FILTRO_PG)
    where = f"\nWHERE {' AND '.join(condiciones)}" if condiciones else ""
    select = "SELECT\n  " + ",\n  ".join(columnas) + f"\nFROM users t{where}"
    if dialecto == "postgresql":
        return f"CREATE VIEW {_VISTA} WITH (security_barrier = true) AS\n{select}"
    return f"CREATE VIEW {_VISTA} AS\n{select}"


def _rehacer(con_bajas: bool) -> None:
    conexion = op.get_bind()
    dialecto = conexion.dialect.name
    conexion.execute(text(f"DROP VIEW IF EXISTS {_VISTA}"))
    conexion.execute(text(_ddl(dialecto, con_bajas)))
    if dialecto == "postgresql":
        # Solo constantes de este fichero (nada que venga de fuera).
        sentencia = f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{_ROL}') THEN "  # noqa: S608
        sentencia += f"EXECUTE 'GRANT SELECT ON {_VISTA} TO {_ROL}'; END IF; END $$"
        conexion.execute(text(sentencia))


def upgrade() -> None:
    _rehacer(con_bajas=True)


def downgrade() -> None:
    _rehacer(con_bajas=False)
