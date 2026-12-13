"""Contecflow para FDE (PENDIENTE 75, 13-12-2026): el eje de la cuenta desplegada.

Docs: docs/FDE.md. Tablas nuevas (todas con `organization_id` NOT NULL y clave ajena en cascada; la RLS la aplica
`env.py` tras el `upgrade`):

- `fde_asignaciones`: FDE ↔ cliente con papel (`lider|fde|apoyo`) y desde/hasta.
- `cliente_despliegues`: despliegue por cliente y entorno (alojamiento, región, versión, URL, estado, responsable,
  configuración no secreta, referencia de credenciales en PAM, repositorio de Git, integraciones del hub, runbook).
- `valor_resultados` y `valor_mediciones`: valor comprometido y sus mediciones.
- `necesidades_de_producto` y `necesidad_peticiones` (N:M con `feature_requests`).
- `activos_reutilizables` y `activo_usos`.
- `incorporacion_fuentes` (fases en JSON; su historial, en la cadena de auditoría).
- `estancias_en_cliente`.

Columnas nuevas: `feature_requests.origen` (`portal` por defecto; `campo` si la crea un FDE),
`tasks.solo_para_cliente` y `git_pull_requests.solo_para_cliente` (parche por cliente).

Sin tablas de historial (cadena de auditoría y `git_deployments`). No destructiva. Deshacer real: borra las tablas y
las tres columnas (se pierden las asignaciones, despliegues, valor, necesidades, activos, incorporaciones y estancias;
su rastro sigue en la cadena de auditoría). Compatible con SQLite y PostgreSQL; autónoma (no importa modelos).
Idempotente.

Revision ID: 313_fde_cuentas_desplegadas
Revises: 312_orden_de_los_eventos_de_ausencia
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "313_fde_cuentas_desplegadas"
down_revision = "312_orden_de_los_eventos_de_ausencia"
branch_labels = None
depends_on = None

_IND = sa.Numeric(18, 4)
_DINERO = sa.Numeric(18, 2)


def _id():
    return sa.Column("id", sa.String(36), primary_key=True)


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _fk(nombre: str, tabla: str, borrar: str = "SET NULL", nula: bool = True):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey(f"{tabla}.id", ondelete=borrar), nullable=nula)


def _cliente():
    return _fk("client_id", "clients", "CASCADE", nula=False)


def _fechas(actualizada: bool = True):
    cols = [sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)]
    if actualizada:
        cols.append(sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))
    return cols


def _tablas() -> dict:
    return {
        "fde_asignaciones": (
            _id(), _org(), _fk("user_id", "users", "CASCADE", nula=False), _cliente(),
            sa.Column("papel", sa.String(10), nullable=False, server_default="fde"),
            sa.Column("desde", sa.Date(), nullable=False), sa.Column("hasta", sa.Date(), nullable=True),
            *_fechas(False),
            sa.UniqueConstraint("organization_id", "user_id", "client_id", "desde", name="uq_fde_asignaciones"),
        ),
        "cliente_despliegues": (
            _id(), _org(), _cliente(),
            sa.Column("codigo", sa.String(30), nullable=False), sa.Column("nombre", sa.String(255), nullable=False),
            sa.Column("entorno", sa.String(10), nullable=False, server_default="pro"),
            sa.Column("alojamiento", sa.String(20), nullable=False, server_default="nube_propia"),
            sa.Column("region", sa.String(60), nullable=True), sa.Column("version", sa.String(60), nullable=True),
            sa.Column("url", sa.String(500), nullable=True),
            sa.Column("estado", sa.String(12), nullable=False, server_default="activo"),
            _fk("responsable_user_id", "users"),
            sa.Column("configuracion", sa.JSON(), nullable=True),
            sa.Column("credenciales_ref", sa.String(200), nullable=True),
            sa.Column("repositorio", sa.String(256), nullable=True),
            sa.Column("entorno_git", sa.String(128), nullable=True),
            sa.Column("integraciones", sa.JSON(), nullable=True),
            sa.Column("runbook", sa.Text(), nullable=True),
            _fk("runbook_kb_id", "sd_kb_articles"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            *_fechas(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_cliente_despliegues_codigo"),
        ),
        "valor_resultados": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False), _cliente(),
            _fk("project_id", "projects"),
            sa.Column("indicador", sa.String(255), nullable=False), sa.Column("unidad", sa.String(30), nullable=True),
            sa.Column("valor_partida", _IND, nullable=False), sa.Column("objetivo", _IND, nullable=False),
            sa.Column("fecha_comprometida", sa.Date(), nullable=True),
            sa.Column("estado", sa.String(15), nullable=False, server_default="en_curso"),
            _fk("responsable_contacto_id", "client_contacts"),
            sa.Column("ahorro_anual", _DINERO, nullable=True),
            sa.Column("publicado_en_portal", sa.Boolean(), nullable=False, server_default=sa.false()),
            _fk("created_by_user_id", "users"),
            *_fechas(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_valor_resultados_codigo"),
        ),
        "valor_mediciones": (
            _id(), _org(), _fk("resultado_id", "valor_resultados", "CASCADE", nula=False),
            sa.Column("fecha", sa.Date(), nullable=False), sa.Column("valor", _IND, nullable=False),
            sa.Column("fuente", sa.String(12), nullable=False, server_default="manual"),
            sa.Column("nota", sa.String(500), nullable=True), _fk("registrada_por_user_id", "users"),
            *_fechas(False),
        ),
        "necesidades_de_producto": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False),
            sa.Column("titulo", sa.String(255), nullable=False), sa.Column("descripcion", sa.Text(), nullable=True),
            sa.Column("estado", sa.String(12), nullable=False, server_default="abierta"),
            sa.Column("urgencia", sa.String(10), nullable=False, server_default="media"),
            _fk("epic_id", "epics"), _fk("created_by_user_id", "users"),
            *_fechas(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_necesidades_de_producto_codigo"),
        ),
        "necesidad_peticiones": (
            _id(), _org(), _fk("necesidad_id", "necesidades_de_producto", "CASCADE", nula=False),
            _fk("feature_request_id", "feature_requests", "CASCADE", nula=False),
            *_fechas(False),
            sa.UniqueConstraint("necesidad_id", "feature_request_id", name="uq_necesidad_peticiones"),
        ),
        "activos_reutilizables": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False),
            sa.Column("nombre", sa.String(255), nullable=False),
            sa.Column("tipo", sa.String(25), nullable=False, server_default="otro"),
            sa.Column("descripcion", sa.Text(), nullable=True), sa.Column("repositorio", sa.String(500), nullable=True),
            sa.Column("version", sa.String(60), nullable=True), _fk("autor_user_id", "users"),
            sa.Column("estado", sa.String(10), nullable=False, server_default="borrador"),
            *_fechas(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_activos_reutilizables_codigo"),
        ),
        "activo_usos": (
            _id(), _org(), _fk("activo_id", "activos_reutilizables", "CASCADE", nula=False), _cliente(),
            _fk("despliegue_id", "cliente_despliegues"),
            sa.Column("version_usada", sa.String(60), nullable=True), sa.Column("desde", sa.Date(), nullable=True),
            *_fechas(False),
            sa.UniqueConstraint("activo_id", "client_id", "despliegue_id", name="uq_activo_usos"),
        ),
        "incorporacion_fuentes": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False), _cliente(),
            _fk("despliegue_id", "cliente_despliegues"),
            sa.Column("nombre", sa.String(255), nullable=False), _fk("responsable_contacto_id", "client_contacts"),
            sa.Column("fases", sa.JSON(), nullable=False),
            *_fechas(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_incorporacion_fuentes_codigo"),
        ),
        "estancias_en_cliente": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False),
            _fk("user_id", "users", "CASCADE", nula=False), _cliente(),
            sa.Column("desde", sa.Date(), nullable=False), sa.Column("hasta", sa.Date(), nullable=False),
            sa.Column("modalidad", sa.String(10), nullable=False, server_default="in_situ"),
            sa.Column("ubicacion", sa.String(255), nullable=True), sa.Column("notas", sa.Text(), nullable=True),
            *_fechas(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_estancias_en_cliente_codigo"),
        ),
    }


_INDICES = {
    "fde_asignaciones": ("organization_id", "user_id", "client_id"),
    "cliente_despliegues": ("organization_id", "client_id", "estado", "responsable_user_id"),
    "valor_resultados": ("organization_id", "client_id", "project_id", "estado", "responsable_contacto_id"),
    "valor_mediciones": ("organization_id", "resultado_id"),
    "necesidades_de_producto": ("organization_id", "estado", "epic_id"),
    "necesidad_peticiones": ("organization_id", "necesidad_id", "feature_request_id"),
    "activos_reutilizables": ("organization_id", "estado", "autor_user_id"),
    "activo_usos": ("organization_id", "activo_id", "client_id", "despliegue_id"),
    "incorporacion_fuentes": ("organization_id", "client_id", "despliegue_id", "responsable_contacto_id"),
    "estancias_en_cliente": ("organization_id", "user_id", "client_id", "desde"),
}

#: (tabla, columna, tipo, valor por defecto del servidor, índice)
_COLUMNAS = (
    ("feature_requests", "origen", sa.String(10), "portal", True),
    ("tasks", "solo_para_cliente", sa.Boolean(), sa.false(), False),
    ("git_pull_requests", "solo_para_cliente", sa.Boolean(), sa.false(), False),
)


def _columnas(bind, tabla: str) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def upgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla, columnas in _tablas().items():
        if tabla in existentes:
            continue
        op.create_table(tabla, *columnas)
        for col in _INDICES[tabla]:
            op.create_index(f"ix_{tabla}_{col}", tabla, [col])
    for tabla, col, tipo, defecto, indice in _COLUMNAS:
        if tabla not in existentes or col in _columnas(bind, tabla):
            continue
        with op.batch_alter_table(tabla) as b:
            b.add_column(sa.Column(col, tipo, nullable=False, server_default=defecto))
            if indice:
                b.create_index(f"ix_{tabla}_{col}", [col])


def downgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla, col, _tipo, _defecto, indice in _COLUMNAS:
        if tabla not in existentes or col not in _columnas(bind, tabla):
            continue
        indices = {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}
        with op.batch_alter_table(tabla) as b:
            if indice and f"ix_{tabla}_{col}" in indices:
                b.drop_index(f"ix_{tabla}_{col}")
            b.drop_column(col)
    for tabla in reversed(list(_tablas())):
        if tabla in existentes:
            op.drop_table(tabla)
