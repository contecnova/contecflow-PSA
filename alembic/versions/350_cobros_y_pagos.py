"""Cobros de facturas y pagos a proveedores (PENDIENTE 74, 13-12-2026).

Docs: docs/FACTURACION_COBROS.md. Antes los cobros parciales se anotaban a mano en `invoices.internal_notes` y la
factura pasaba de «enviada» a «pagada» de una vez. Ahora:

- `cobros`: cobro (total o parcial) de una factura emitida: fecha, importe `NUMERIC(18, 2)`, moneda, medio,
  referencia, conciliado (con quién y cuándo), nota y quién lo registró.
- `pagos`: lo mismo para una factura recibida de proveedor o subcontrata (`subcontractor_invoices`).
- `invoices.importe_cobrado` (suma de sus cobros) y `invoices.estado_cobro` (pendiente | parcial | cobrada | vencida).
- `subcontractor_invoices.importe_pagado` (suma de sus pagos).

Las facturas que ya estaban «pagadas» reciben un cobro por su total en su fecha de pago (medio `otro`, sin
conciliar) y las de proveedor pagadas, un pago: así lo cobrado cuadra con el estado desde el primer día. Las demás
quedan con 0 cobrado y su estado de cobro calculado (pendiente o vencida).

Tablas con `organization_id` NOT NULL y claves ajenas en cascada (la RLS la aplica `env.py` tras el `upgrade`).
Historial en la cadena de auditoría. Deshacer real: borra las dos tablas y las tres columnas (se pierden los cobros
y pagos parciales; el estado de las facturas no cambia). Compatible con SQLite y PostgreSQL; autónoma (no importa
modelos ni servicios). Idempotente.

Revision ID: 350_cobros_y_pagos
Revises: 330_portal_de_valor
"""
from __future__ import annotations

import uuid
from datetime import date

import sqlalchemy as sa
from alembic import op

revision = "350_cobros_y_pagos"
down_revision = "330_portal_de_valor"
branch_labels = None
depends_on = None

_DINERO = sa.Numeric(18, 2)


def _movimiento(tabla: str, fk: str, destino: str) -> tuple:
    return (
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column(fk, sa.String(36), sa.ForeignKey(f"{destino}.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("importe", _DINERO, nullable=False),
        sa.Column("moneda", sa.String(3), nullable=False),
        sa.Column("medio", sa.String(20), nullable=False, server_default="transferencia"),
        sa.Column("referencia", sa.String(120), nullable=True),
        sa.Column("conciliado", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("conciliado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("conciliado_por", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("registrado_por", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("nota", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


_TABLAS = {
    "cobros": ("invoice_id", "invoices"),
    "pagos": ("subcontractor_invoice_id", "subcontractor_invoices"),
}
_INDICES = ("organization_id", "fecha", "conciliado", "registrado_por")

#: (tabla, columna, tipo, valor por defecto del servidor, nula, índice)
_COLUMNAS = (
    ("invoices", "importe_cobrado", _DINERO, "0", False, False),
    ("invoices", "estado_cobro", sa.String(12), None, True, True),
    ("subcontractor_invoices", "importe_pagado", _DINERO, "0", False, False),
)


def _columnas(bind, tabla: str) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _rellenar(bind) -> None:
    """Lo ya pagado: un cobro/pago por el total en su fecha y el estado de cobro de cada factura."""
    facturas = bind.execute(sa.text(
        "SELECT id, organization_id, total, currency, paid_date, issue_date FROM invoices "
        "WHERE status = 'paid' AND NOT EXISTS (SELECT 1 FROM cobros c WHERE c.invoice_id = invoices.id)")).all()
    filas = [{"id": str(uuid.uuid4()), "o": f.organization_id, "f": f.id, "fecha": f.paid_date or f.issue_date,
              "imp": f.total or 0, "m": (f.currency or "EUR")[:3]} for f in facturas]
    if filas:
        bind.execute(sa.text(
            "INSERT INTO cobros (id, organization_id, invoice_id, fecha, importe, moneda, medio, conciliado, nota) "
            "VALUES (:id, :o, :f, :fecha, :imp, :m, 'otro', false, 'Cobro anterior al registro de cobros')"), filas)
    bind.execute(sa.text("UPDATE invoices SET importe_cobrado = coalesce(total, 0), estado_cobro = 'cobrada' "
                         "WHERE status = 'paid'"))
    bind.execute(sa.text("UPDATE invoices SET estado_cobro = CASE WHEN due_date < :hoy THEN 'vencida' "
                         "ELSE 'pendiente' END WHERE status IN ('sent', 'overdue')"),
                 {"hoy": date.today()})
    pagadas = bind.execute(sa.text(
        "SELECT id, organization_id, total, currency, paid_date, issue_date FROM subcontractor_invoices "
        "WHERE status = 'paid' AND NOT EXISTS (SELECT 1 FROM pagos p WHERE p.subcontractor_invoice_id = "
        "subcontractor_invoices.id)")).all()
    filas = [{"id": str(uuid.uuid4()), "o": f.organization_id, "f": f.id, "fecha": f.paid_date or f.issue_date,
              "imp": f.total or 0, "m": (f.currency or "EUR")[:3]} for f in pagadas]
    if filas:
        bind.execute(sa.text(
            "INSERT INTO pagos (id, organization_id, subcontractor_invoice_id, fecha, importe, moneda, medio, "
            "conciliado, nota) VALUES (:id, :o, :f, :fecha, :imp, :m, 'otro', false, "
            "'Pago anterior al registro de pagos')"), filas)
    bind.execute(sa.text("UPDATE subcontractor_invoices SET importe_pagado = coalesce(total, 0) WHERE status = 'paid'"))


def upgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla, (fk, destino) in _TABLAS.items():
        if tabla in existentes:
            continue
        op.create_table(tabla, *_movimiento(tabla, fk, destino))
        for col in (*_INDICES, fk):
            op.create_index(f"ix_{tabla}_{col}", tabla, [col])
    for tabla, col, tipo, defecto, nula, indice in _COLUMNAS:
        if tabla not in existentes or col in _columnas(bind, tabla):
            continue
        with op.batch_alter_table(tabla) as b:
            b.add_column(sa.Column(col, tipo, nullable=nula, server_default=defecto))
            if indice:
                b.create_index(f"ix_{tabla}_{col}", [col])
    if {"invoices", "subcontractor_invoices"} <= existentes:
        _rellenar(bind)


def downgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla, col, _tipo, _defecto, _nula, indice in _COLUMNAS:
        if tabla not in existentes or col not in _columnas(bind, tabla):
            continue
        indices = {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}
        with op.batch_alter_table(tabla) as b:
            if indice and f"ix_{tabla}_{col}" in indices:
                b.drop_index(f"ix_{tabla}_{col}")
            b.drop_column(col)
    for tabla in reversed(list(_TABLAS)):
        if tabla in existentes:
            op.drop_table(tabla)
