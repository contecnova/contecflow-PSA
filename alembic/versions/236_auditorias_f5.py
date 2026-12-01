"""Auditorías F5: externos que ejecutan y autoevaluaciones por los portales (30-11-2026, docs/AUDITORIAS.md §14).

Solo aditiva (nada se copia ni se borra; ninguna tabla nueva):

- `aud_accesos` (enlace del auditor externo, D6): `exige_codigo` (código de un solo uso por correo antes de
  entrar, según la empresa), `codigo_hash` y `codigo_hasta` (solo la huella del código y su caducidad),
  `intentos_fallidos` y `bloqueado_hasta` (limitación de intentos por acceso), `sesion_hash` y `sesion_hasta`
  (la sesión que da el código, guardada como huella) e `idioma` (el del destinatario: correo y pantalla).
- `aud_auditorias`: `ejecutor_externo` (`auditor` | `proveedor` | `cliente`; vacío = la ejecuta una persona
  interna), `externo_objeto_id` (el auditor de `cert_auditores`, el proveedor de `subcontractors` o el cliente de
  `clients`; sin clave ajena porque apunta a tres tablas: lo valida el servicio por empresa) y
  `bloqueada_por_externo` (quién la ejecuta: `auditor:<id>`, `proveedor:<user_id>` o `cliente:<client_user_id>`).
  Índice (empresa, ejecutor, objeto) para el portal.
- `aud_respuestas.respondida_por_externo` y `aud_evidencias.subida_por_externo`: quién respondió o subió (la
  misma clave), para la copia y la supresión RGPD del externo.
- `aud_configuracion`: `externos_codigo` (exigir el código por correo), `externos_max_dias` (plazo máximo del
  enlace) y `externos_intentos_max` (intentos fallidos antes de bloquear el acceso un rato).
- `supplier_risk_assessments.auditoria_id`: la evaluación de riesgo del proveedor que nace de su autoevaluación o
  de su auditoría (D-19 de docs/propuestas/DUPLICADOS.md: un solo camino, sin una cuarta evaluación).

Autónoma (no importa servicios ni modelos de la aplicación): inspecciona y solo añade lo que falta, así que es
idempotente y vale desde cero en PostgreSQL y en SQLite (en SQLite, el borrado de columnas al deshacer va por
`batch_alter_table`).

Revision ID: 236_auditorias_f5
Revises: 235_analitica_tipo_de_personal
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "236_auditorias_f5"
down_revision = "235_analitica_tipo_de_personal"
branch_labels = None
depends_on = None

_TZ = sa.DateTime(timezone=True)

#: Columnas nuevas por tabla existente (las lee también el test de la 225 para comparar con los modelos).
COLUMNAS_NUEVAS = {
    "aud_accesos": (
        lambda: sa.Column("exige_codigo", sa.Boolean(), nullable=False, server_default=sa.false()),
        lambda: sa.Column("codigo_hash", sa.String(64), nullable=True),
        lambda: sa.Column("codigo_hasta", _TZ, nullable=True),
        lambda: sa.Column("intentos_fallidos", sa.Integer(), nullable=False, server_default="0"),
        lambda: sa.Column("bloqueado_hasta", _TZ, nullable=True),
        lambda: sa.Column("sesion_hash", sa.String(64), nullable=True),
        lambda: sa.Column("sesion_hasta", _TZ, nullable=True),
        lambda: sa.Column("idioma", sa.String(5), nullable=True),
    ),
    "aud_auditorias": (
        lambda: sa.Column("ejecutor_externo", sa.String(15), nullable=True),
        lambda: sa.Column("externo_objeto_id", sa.String(36), nullable=True),
        lambda: sa.Column("bloqueada_por_externo", sa.String(120), nullable=True),
    ),
    "aud_respuestas": (
        lambda: sa.Column("respondida_por_externo", sa.String(120), nullable=True),
    ),
    "aud_evidencias": (
        lambda: sa.Column("subida_por_externo", sa.String(120), nullable=True),
    ),
    "aud_configuracion": (
        lambda: sa.Column("externos_codigo", sa.Boolean(), nullable=False, server_default=sa.false()),
        lambda: sa.Column("externos_max_dias", sa.Integer(), nullable=False, server_default="30"),
        lambda: sa.Column("externos_intentos_max", sa.Integer(), nullable=False, server_default="5"),
    ),
}

#: Índices nuevos: (tabla, nombre, columnas, único). Los únicos empezarían por la empresa (no hay ninguno).
INDICES = (
    ("aud_auditorias", "ix_aud_auditorias_org_externo", ["organization_id", "ejecutor_externo", "externo_objeto_id"],
     False),
    ("aud_accesos", "ix_aud_accesos_sesion_hash", ["sesion_hash"], False),
)

#: Fuera del módulo: el enlace de la evaluación de riesgo del proveedor con la auditoría (D-19).
RIESGO = "supplier_risk_assessments"
RIESGO_COLUMNA = "auditoria_id"
RIESGO_INDICE = "ix_supplier_risk_assessments_auditoria_id"
RIESGO_FK = "fk_supplier_risk_assessments_auditoria"


def nombres_de_columnas() -> dict:
    """{tabla: {columna}} de lo que esta migración añade a tablas de la 225."""
    return {t: {f().name for f in cols} for t, cols in COLUMNAS_NUEVAS.items()}


def _inspector():
    return sa.inspect(op.get_bind())


def _columnas(tabla: str) -> set:
    insp = _inspector()
    return {c["name"] for c in insp.get_columns(tabla)} if tabla in insp.get_table_names() else set()


def _indices(tabla: str) -> set:
    insp = _inspector()
    return {i["name"] for i in insp.get_indexes(tabla)} if tabla in insp.get_table_names() else set()


def upgrade() -> None:
    tablas = set(_inspector().get_table_names())
    for tabla, columnas in COLUMNAS_NUEVAS.items():
        if tabla not in tablas:
            continue
        hay = _columnas(tabla)
        for hacer in columnas:
            col = hacer()
            if col.name not in hay:
                op.add_column(tabla, col)
    for tabla, nombre, cols, unico in INDICES:
        if tabla in tablas and nombre not in _indices(tabla):
            op.create_index(nombre, tabla, cols, unique=unico)
    if RIESGO in tablas and "aud_auditorias" in tablas and RIESGO_COLUMNA not in _columnas(RIESGO):
        # SQLite no añade claves ajenas con ALTER: `batch_alter_table` rehace la tabla (en PostgreSQL es un ALTER).
        with op.batch_alter_table(RIESGO) as lote:
            lote.add_column(sa.Column(RIESGO_COLUMNA, sa.String(36), nullable=True))
            lote.create_foreign_key(RIESGO_FK, "aud_auditorias", [RIESGO_COLUMNA], ["id"], ondelete="SET NULL")
    if RIESGO in tablas and RIESGO_COLUMNA in _columnas(RIESGO) and RIESGO_INDICE not in _indices(RIESGO):
        op.create_index(RIESGO_INDICE, RIESGO, [RIESGO_COLUMNA])


def downgrade() -> None:
    tablas = set(_inspector().get_table_names())
    if RIESGO in tablas and RIESGO_COLUMNA in _columnas(RIESGO):
        if RIESGO_INDICE in _indices(RIESGO):
            op.drop_index(RIESGO_INDICE, table_name=RIESGO)
        fks = {f.get("name") for f in _inspector().get_foreign_keys(RIESGO)}
        with op.batch_alter_table(RIESGO) as lote:
            if RIESGO_FK in fks:
                lote.drop_constraint(RIESGO_FK, type_="foreignkey")
            lote.drop_column(RIESGO_COLUMNA)
    for tabla, nombre, _cols, _unico in INDICES:
        if tabla in tablas and nombre in _indices(tabla):
            op.drop_index(nombre, table_name=tabla)
    for tabla, columnas in COLUMNAS_NUEVAS.items():
        if tabla not in tablas:
            continue
        quitar = [c().name for c in columnas if c().name in _columnas(tabla)]
        if not quitar:
            continue
        with op.batch_alter_table(tabla) as lote:
            for nombre in quitar:
                lote.drop_column(nombre)
