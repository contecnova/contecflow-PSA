"""Portal de valor del cliente, bloques 1-4 (PENDIENTE 76, 13-12-2026).

Docs: docs/portal/PORTAL_DE_VALOR.md (diseño en docs/propuestas/PORTAL_DE_VALOR.md).

Tablas nuevas (todas con `organization_id`; RLS la aplica `alembic/env.py`; índices `ix_<tabla>_<col>`):

- `portal_informes_ejecutivos`: informe ejecutivo mensual por cliente y periodo (`INF-`), con la foto de los datos,
  el texto (IA del catálogo o plantilla), el PDF en el almacén (`s3_service`, solo la clave y su huella), la revisión
  y la publicación del FDE y el envío programado.
- `portal_informe_destinatarios`: a quién manda el cliente su informe (correo y nombre; dato personal con retención).
- `portal_aprobaciones`: lo que se somete a la aprobación del cliente (`APC-`: presupuesto, cambio de alcance, hito
  facturable, acta, pase a producción), con su solicitud del motor común (`approval_requests`) y la firma (esign).
- `portal_pagos`: pagos online de facturas por la pasarela configurada (`PAG-`), sin datos de tarjeta.
- `portal_votos`: voto de un usuario del portal a una petición de su empresa (único por petición y persona).

Columnas nuevas en tablas existentes (opcionales):

- `approval_decisions.approver_client_user_id` y `approval_decisions.approver_id` pasa a admitir nulo: el aprobador
  externo (usuario del portal) del motor común; cada decisión lleva uno de los dos.
- `maintenance_windows.client_id`, `despliegue_id`, `visible_en_portal`, `impacto`, `nota_cliente`: los
  mantenimientos de siempre, ahora por cliente o despliegue y visibles en su página de estado.
- `risks.visible_en_portal` y `risks.descripcion_cliente`: el riesgo que ve el cliente, en lenguaje de negocio.
- `deliverables.demo_url`: la demo o el vídeo de una entrega.

Deshacer: borra las tablas nuevas y las columnas (se pierden informes, aprobaciones del portal, pagos online y votos;
las decisiones de aprobadores externos se borran antes de volver a exigir `approver_id`). Compatible con SQLite y
PostgreSQL; autónoma (no importa modelos). Idempotente.

Revision ID: 330_portal_de_valor
Revises: 320_ia_y_herramientas_en_presupuestos
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "330_portal_de_valor"
down_revision = "320_ia_y_herramientas_en_presupuestos"
branch_labels = None
depends_on = None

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
        "portal_informes_ejecutivos": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False), _cliente(),
            sa.Column("periodo", sa.String(7), nullable=False),
            sa.Column("estado", sa.String(12), nullable=False, server_default="borrador"),
            sa.Column("idioma", sa.String(5), nullable=True),
            sa.Column("datos", sa.JSON(), nullable=True),
            sa.Column("texto", sa.Text(), nullable=True),
            sa.Column("motor", sa.String(10), nullable=False, server_default="plantilla"),
            sa.Column("pdf_clave", sa.String(500), nullable=True),
            sa.Column("pdf_sha256", sa.String(64), nullable=True),
            sa.Column("generado_at", sa.DateTime(timezone=True), nullable=True),
            _fk("generado_por", "users"),
            sa.Column("publicado_at", sa.DateTime(timezone=True), nullable=True),
            _fk("publicado_por", "users"),
            sa.Column("enviar_desde", sa.DateTime(timezone=True), nullable=True),
            sa.Column("enviado_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("enviados", sa.Integer(), nullable=False, server_default="0"),
            *_fechas(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_portal_informes_ejecutivos_codigo"),
            sa.UniqueConstraint("organization_id", "client_id", "periodo", name="uq_portal_informes_periodo"),
        ),
        "portal_informe_destinatarios": (
            _id(), _org(), _cliente(),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("nombre", sa.String(255), nullable=True),
            sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
            _fk("creado_por_client_user_id", "client_users"),
            *_fechas(False),
            sa.UniqueConstraint("organization_id", "client_id", "email", name="uq_portal_informe_destinatarios"),
        ),
        "portal_aprobaciones": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False), _cliente(),
            _fk("project_id", "projects"),
            sa.Column("tipo", sa.String(20), nullable=False),
            sa.Column("titulo", sa.String(255), nullable=False),
            sa.Column("descripcion", sa.Text(), nullable=True),
            sa.Column("importe", _DINERO, nullable=True),
            sa.Column("moneda", sa.String(3), nullable=True),
            sa.Column("referencia_tipo", sa.String(40), nullable=True),
            sa.Column("referencia_id", sa.String(36), nullable=True),
            _fk("documento_id", "documents"),
            _fk("approval_request_id", "approval_requests"),
            _fk("esign_envelope_id", "esign_envelopes"),
            sa.Column("estado", sa.String(12), nullable=False, server_default="pendiente"),
            sa.Column("fecha_limite", sa.Date(), nullable=True),
            _fk("solicitado_por", "users"),
            _fk("decidido_por_client_user_id", "client_users"),
            sa.Column("decidido_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("nota_decision", sa.Text(), nullable=True),
            sa.Column("firma", sa.JSON(), nullable=True),
            *_fechas(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_portal_aprobaciones_codigo"),
        ),
        "portal_pagos": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False), _cliente(),
            _fk("invoice_id", "invoices", "CASCADE", nula=False),
            _fk("client_user_id", "client_users"),
            sa.Column("pasarela", sa.String(30), nullable=False),
            sa.Column("referencia_externa", sa.String(255), nullable=True),
            sa.Column("importe", _DINERO, nullable=False),
            sa.Column("moneda", sa.String(3), nullable=False),
            sa.Column("estado", sa.String(12), nullable=False, server_default="iniciado"),
            sa.Column("url_pago", sa.String(1000), nullable=True),
            sa.Column("error", sa.String(255), nullable=True),
            sa.Column("completado_at", sa.DateTime(timezone=True), nullable=True),
            *_fechas(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_portal_pagos_codigo"),
        ),
        "portal_votos": (
            _id(), _org(), _cliente(),
            _fk("feature_request_id", "feature_requests", "CASCADE", nula=False),
            _fk("client_user_id", "client_users", "CASCADE", nula=False),
            sa.Column("avisado_at", sa.DateTime(timezone=True), nullable=True),
            *_fechas(False),
            sa.UniqueConstraint("feature_request_id", "client_user_id", name="uq_portal_votos"),
        ),
    }


_INDICES = {
    "portal_informes_ejecutivos": ("organization_id", "client_id", "estado", "periodo"),
    "portal_informe_destinatarios": ("organization_id", "client_id"),
    "portal_aprobaciones": ("organization_id", "client_id", "project_id", "estado", "approval_request_id",
                            "documento_id", "decidido_por_client_user_id"),
    "portal_pagos": ("organization_id", "client_id", "invoice_id", "client_user_id", "estado"),
    "portal_votos": ("organization_id", "client_id", "feature_request_id", "client_user_id"),
}

#: (tabla, columna, tipo, valor por defecto del servidor, clave ajena «tabla» o None, índice)
_COLUMNAS = (
    ("approval_decisions", "approver_client_user_id", sa.String(36), None, "client_users", True),
    ("maintenance_windows", "client_id", sa.String(36), None, "clients", True),
    ("maintenance_windows", "despliegue_id", sa.String(36), None, "cliente_despliegues", True),
    ("maintenance_windows", "visible_en_portal", sa.Boolean(), sa.false(), None, False),
    ("maintenance_windows", "impacto", sa.String(12), None, None, False),
    ("maintenance_windows", "nota_cliente", sa.Text(), None, None, False),
    ("risks", "visible_en_portal", sa.Boolean(), sa.false(), None, False),
    ("risks", "descripcion_cliente", sa.Text(), None, None, False),
    ("deliverables", "demo_url", sa.String(500), None, None, False),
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
    for tabla, col, tipo, defecto, ajena, indice in _COLUMNAS:
        if tabla not in existentes or col in _columnas(bind, tabla):
            continue
        with op.batch_alter_table(tabla) as b:
            b.add_column(sa.Column(col, tipo, nullable=defecto is None, server_default=defecto))
            if ajena:
                b.create_foreign_key(f"fk_{tabla}_{col}", ajena, [col], ["id"], ondelete="SET NULL")
            if indice:
                b.create_index(f"ix_{tabla}_{col}", [col])
    if "approval_decisions" in existentes:
        with op.batch_alter_table("approval_decisions") as b:
            b.alter_column("approver_id", existing_type=sa.String(36), nullable=True)


def downgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    if "approval_decisions" in existentes and "approver_client_user_id" in _columnas(bind, "approval_decisions"):
        op.execute(sa.text("DELETE FROM approval_decisions WHERE approver_id IS NULL"))
        with op.batch_alter_table("approval_decisions") as b:
            b.alter_column("approver_id", existing_type=sa.String(36), nullable=False)
    for tabla, col, _tipo, _defecto, ajena, indice in reversed(_COLUMNAS):
        if tabla not in existentes or col not in _columnas(bind, tabla):
            continue
        indices = {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}
        ajenas = {f.get("name") for f in sa.inspect(bind).get_foreign_keys(tabla)}
        with op.batch_alter_table(tabla) as b:
            if indice and f"ix_{tabla}_{col}" in indices:
                b.drop_index(f"ix_{tabla}_{col}")
            if ajena and f"fk_{tabla}_{col}" in ajenas:
                b.drop_constraint(f"fk_{tabla}_{col}", type_="foreignkey")
            b.drop_column(col)
    for tabla in reversed(list(_tablas())):
        if tabla in existentes:
            op.drop_table(tabla)
