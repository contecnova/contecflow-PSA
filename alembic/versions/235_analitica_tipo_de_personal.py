"""Motor analítico: «tipo de personal» (interno / externo) en las vistas semánticas (30-11-2026).

Docs: docs/MOTOR_ANALITICO.md §3.3. La pregunta «qué personal interno y externo tengo y sus horas
por proyecto» acababa en una aclaración con nombres técnicos: el dato existe (rol base
`subcontractor` o ficha de persona de un proveedor en `subcontractor_workers`) pero la capa
semántica no lo exponía. Rehace dos vistas con la columna `tipo_personal` (`interno` | `externo`):

- `ana_v_personas`: de la propia persona;
- `ana_v_imputaciones`: de quien imputó, sin unir con `ana_v_personas` (que solo tiene a las
  activas: las horas de un externo dado de baja siguen contando).

Las filas `analitica_columnas` (etiquetas es/en/zh, sinónimos, códigos) las pone la semilla
(`app/data/analitica/entidades.yaml` v2) en el arranque, como siempre.

Autónoma (no importa los servicios ni los modelos de la aplicación): el DDL va escrito aquí, igual al que genera
`catalogo/vistas.py` desde la semilla v2. En PostgreSQL: `security_barrier`, filtro por la empresa
de la transacción (`app.tenant`) y SELECT para el rol `contecflow_analitica` si existe (el DROP lo
quita). En SQLite, vistas simples. Vale desde cero (la 215 ya las crea con la semilla vigente y
aquí se rehacen iguales) y se puede deshacer (vuelven sin la columna).

Revision ID: 235_analitica_tipo_de_personal
Revises: 234_auditorias_f4
"""
from __future__ import annotations

from alembic import op
from sqlalchemy import text

revision = "235_analitica_tipo_de_personal"
down_revision = "234_auditorias_f4"
branch_labels = None
depends_on = None

_ROL = "contecflow_analitica"
_FILTRO_PG = "t.organization_id::text = NULLIF(current_setting('app.tenant', true), '')"

_EXTERNO_IMPUTACION = (
    "CASE WHEN EXISTS (SELECT 1 FROM users u WHERE u.id = t.user_id AND u.role = 'subcontractor') "
    "OR EXISTS (SELECT 1 FROM subcontractor_workers w WHERE w.user_id = t.user_id "
    "AND w.organization_id = t.organization_id) THEN 'externo' ELSE 'interno' END AS tipo_personal")
_EXTERNO_PERSONA = (
    "CASE WHEN t.role = 'subcontractor' OR EXISTS (SELECT 1 FROM subcontractor_workers w "
    "WHERE w.user_id = t.id AND w.organization_id = t.organization_id) THEN 'externo' ELSE 'interno' END "
    "AS tipo_personal")

_COLUMNAS = {
    "ana_v_imputaciones": (
        "imputations",
        ["t.organization_id AS organization_id", "t.id AS id", "t.date AS fecha", "t.hours AS horas",
         "t.cost_amount AS coste", "t.is_billable AS facturable", "t.is_approved AS aprobada",
         "t.is_invoiced AS facturada", "t.work_type AS tipo_trabajo", "t.project_id AS proyecto_id",
         "t.task_id AS tarea_id", "t.user_id AS usuario_id"],
        _EXTERNO_IMPUTACION, None),
    "ana_v_personas": (
        "users",
        ["t.organization_id AS organization_id", "t.id AS id", "t.full_name AS nombre",
         "t.department AS departamento", "t.team AS equipo", "t.job_title AS puesto", "t.role AS rol"],
        _EXTERNO_PERSONA,
        ["CAST(t.status AS VARCHAR(40)) AS estado", "t.weekly_capacity_hours AS capacidad_semanal",
         "t.hourly_rate AS tarifa_coste", "t.hire_date AS fecha_alta", "t.manager_id AS responsable_id"]),
}


def _ddl(vista: str, dialecto: str, con_tipo: bool) -> str:
    tabla, columnas, tipo, resto = _COLUMNAS[vista]
    lista = list(columnas)
    if con_tipo and resto is None:
        lista.append(tipo)
    if resto is not None:
        if con_tipo:
            lista.append(tipo)
        lista += resto
    condiciones = ["(COALESCE(t.is_active, TRUE) = TRUE)"]
    if dialecto == "postgresql":
        condiciones.append(_FILTRO_PG)
    select = "SELECT\n  " + ",\n  ".join(lista) + f"\nFROM {tabla} t\nWHERE " + " AND ".join(condiciones)
    if dialecto == "postgresql":
        return f"CREATE VIEW {vista} WITH (security_barrier = true) AS\n{select}"
    return f"CREATE VIEW {vista} AS\n{select}"


def _rehacer(con_tipo: bool) -> None:
    conexion = op.get_bind()
    dialecto = conexion.dialect.name
    for vista in _COLUMNAS:
        conexion.execute(text(f"DROP VIEW IF EXISTS {vista}"))
        conexion.execute(text(_ddl(vista, dialecto, con_tipo)))
        if dialecto == "postgresql":
            # Solo constantes de este fichero (nada que venga de fuera).
            sentencia = f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{_ROL}') THEN "  # noqa: S608
            sentencia += f"EXECUTE 'GRANT SELECT ON {vista} TO {_ROL}'; END IF; END $$"
            conexion.execute(text(sentencia))


def upgrade() -> None:
    _rehacer(con_tipo=True)


def downgrade() -> None:
    _rehacer(con_tipo=False)
