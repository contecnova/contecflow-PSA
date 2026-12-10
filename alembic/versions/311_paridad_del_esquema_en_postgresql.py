"""Paridad del esquema en PostgreSQL: claves ajenas, un valor por defecto y una restricción única (PENDIENTE 62).

Medido el 10-12-2026 con `./setup.sh test-postgres tests/test_alembic_schema_parity.py` sobre una base nueva (hasta
entonces la cadena no llegaba al final en PostgreSQL y la paridad no se podía medir). Quedaban 31 diferencias
reales entre lo que dejan las migraciones y los modelos; esta migración las cierra:

- 10 claves de empresa con un `ondelete` distinto del modelo (`CASCADE`): se rehacen con el del modelo.
- `alm_license_assignments.assigned_by`: se rehace con `SET NULL`.
- 8 claves ajenas que el modelo declara y la base no tenía (`clients.*`, `client_nps.respondent_user_id`,
  `uat_sessions.internal_signed_by`), todas `SET NULL`. Antes de crearlas, las referencias a filas que ya no
  existen se ponen a NULL (lo mismo que habría hecho la clave al borrar la fila de destino).
- `ai_meeting_user_prefs.bot_for_my_calendar`: valor por defecto `true`, como el modelo (decisión del 19-11-2026:
  el bot entra en las reuniones del calendario salvo que la persona lo desactive). La 188 lo creó con `false`.
- `documentos_transcripciones`: el índice único `uq_documentos_transcripciones_org_version` pasa a restricción
  única con el mismo nombre (lo que declara el modelo; mismo efecto).

Solo PostgreSQL: en SQLite la paridad ya cuadra y rehacer claves ajenas obliga a recrear tablas. Autónoma (no
importa modelos ni servicios) e idempotente: mira lo que hay y solo cambia lo que no coincide. Deshacer: deja cada
cosa como estaba (claves con su `ondelete` anterior, sin las 8 claves nuevas, defecto `false`, índice único).

Revision ID: 311_paridad_del_esquema_en_postgresql
Revises: 310_dinero_en_decimal
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "311_paridad_del_esquema_en_postgresql"
down_revision = "310_dinero_en_decimal"
branch_labels = None
depends_on = None

#: (tabla, columna, tabla de destino, ondelete del modelo, ondelete anterior)
_REHACER = [
    ("abac_attribute_definitions", "organization_id", "organizations", "CASCADE", None),
    ("abac_policies", "organization_id", "organizations", "CASCADE", None),
    ("ai_guardrail_policies", "organization_id", "organizations", "CASCADE", None),
    ("login_anomalies", "organization_id", "organizations", "CASCADE", None),
    ("security_detections", "organization_id", "organizations", "CASCADE", None),
    ("security_events", "organization_id", "organizations", "CASCADE", None),
    ("security_incidents", "organization_id", "organizations", "CASCADE", None),
    ("security_metric_snapshots", "organization_id", "organizations", "CASCADE", None),
    ("user_attributes", "organization_id", "organizations", "CASCADE", None),
    ("alm_license_assignments", "assigned_by", "users", "SET NULL", None),
]

#: (tabla, columna, tabla de destino): claves nuevas, todas `SET NULL`.
_NUEVAS = [
    ("clients", "department_id", "departments"),
    ("clients", "area_id", "areas"),
    ("clients", "cost_center_id", "alm_cost_centers"),
    ("clients", "group_organization_id", "organizations"),
    ("clients", "business_owner_id", "users"),
    ("clients", "internal_rate_table_id", "rate_tables"),
    ("client_nps", "respondent_user_id", "users"),
    ("uat_sessions", "internal_signed_by", "users"),
]

_TRANSCRIPCIONES = "documentos_transcripciones"
_UQ = "uq_documentos_transcripciones_org_version"


def _es_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _claves(insp, tabla: str, columna: str) -> list[dict]:
    return [fk for fk in insp.get_foreign_keys(tabla) if fk["constrained_columns"] == [columna]]


def _ondelete(fk: dict) -> str | None:
    valor = (fk.get("options") or {}).get("ondelete")
    return valor.upper() if valor else None


def _poner_clave(tabla: str, columna: str, destino: str, ondelete: str | None) -> None:
    insp = sa.inspect(op.get_bind())
    actuales = _claves(insp, tabla, columna)
    if len(actuales) == 1 and _ondelete(actuales[0]) == ondelete and actuales[0]["referred_table"] == destino:
        return
    for fk in actuales:
        op.drop_constraint(fk["name"], tabla, type_="foreignkey")
    op.create_foreign_key(f"fk_{tabla}_{columna}", tabla, destino, [columna], ["id"], ondelete=ondelete)


def _quitar_huerfanas(tabla: str, columna: str, destino: str) -> None:
    op.execute(sa.text(
        f'UPDATE "{tabla}" SET "{columna}" = NULL WHERE "{columna}" IS NOT NULL '  # noqa: S608 (nombres fijos de este fichero)
        f'AND NOT EXISTS (SELECT 1 FROM "{destino}" d WHERE d.id = "{tabla}"."{columna}")'))


def upgrade() -> None:
    if not _es_postgres():
        return
    tablas = set(sa.inspect(op.get_bind()).get_table_names())
    for tabla, columna, destino, ondelete, _ in _REHACER:
        if tabla in tablas and destino in tablas:
            _poner_clave(tabla, columna, destino, ondelete)
    for tabla, columna, destino in _NUEVAS:
        if tabla in tablas and destino in tablas:
            _quitar_huerfanas(tabla, columna, destino)
            _poner_clave(tabla, columna, destino, "SET NULL")
    if "ai_meeting_user_prefs" in tablas:
        op.alter_column("ai_meeting_user_prefs", "bot_for_my_calendar", server_default=sa.true())
    if _TRANSCRIPCIONES in tablas:
        insp = sa.inspect(op.get_bind())
        if _UQ not in {u["name"] for u in insp.get_unique_constraints(_TRANSCRIPCIONES)}:
            if _UQ in {i["name"] for i in insp.get_indexes(_TRANSCRIPCIONES)}:
                op.drop_index(_UQ, table_name=_TRANSCRIPCIONES)
            op.create_unique_constraint(_UQ, _TRANSCRIPCIONES, ["organization_id", "version_id"])


def downgrade() -> None:
    if not _es_postgres():
        return
    tablas = set(sa.inspect(op.get_bind()).get_table_names())
    if _TRANSCRIPCIONES in tablas:
        insp = sa.inspect(op.get_bind())
        if _UQ in {u["name"] for u in insp.get_unique_constraints(_TRANSCRIPCIONES)}:
            op.drop_constraint(_UQ, _TRANSCRIPCIONES, type_="unique")
            op.create_index(_UQ, _TRANSCRIPCIONES, ["organization_id", "version_id"], unique=True)
    if "ai_meeting_user_prefs" in tablas:
        op.alter_column("ai_meeting_user_prefs", "bot_for_my_calendar", server_default=sa.false())
    for tabla, columna, _destino in _NUEVAS:
        if tabla in tablas:
            for fk in _claves(sa.inspect(op.get_bind()), tabla, columna):
                op.drop_constraint(fk["name"], tabla, type_="foreignkey")
    for tabla, columna, destino, _, anterior in _REHACER:
        if tabla in tablas and destino in tablas:
            _poner_clave(tabla, columna, destino, anterior)
