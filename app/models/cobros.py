"""Cobros de facturas emitidas y pagos a proveedores (PENDIENTE 74, 13-12-2026, migración 350).

Antes no había dónde apuntar un cobro: la factura pasaba de «enviada» a «pagada» de una vez y los cobros
parciales se escribían a mano en `invoices.internal_notes`. Ahora cada entrada de dinero es una fila:

- `cobros`: un cobro (total o parcial) de una factura emitida (`invoices`): fecha, importe exacto
  (`NUMERIC(18, 2)`, `Decimal` en Python), medio, referencia bancaria y conciliación con el extracto.
- `pagos`: un pago (total o parcial) de una factura recibida de un proveedor o subcontrata
  (`subcontractor_invoices`), con los mismos campos.

Lo cobrado/pagado y el estado de cobro de la factura los mantiene `app/services/cobros_service.py`
(`invoices.importe_cobrado` y `estado_cobro`: pendiente | parcial | cobrada | vencida;
`subcontractor_invoices.importe_pagado`). Historial: en la cadena de auditoría (`audit_logs`), no en tablas sueltas.
Docs: docs/FACTURACION_COBROS.md.
"""
from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Numeric, String, func

from app.db.base import Base

#: Medios de cobro y pago (claves; el rótulo lo pinta el frontend en es/en/zh).
MEDIOS = ("transferencia", "domiciliacion", "tarjeta", "pasarela", "cheque", "efectivo", "compensacion", "otro")
#: Estados de cobro de una factura emitida.
ESTADOS_DE_COBRO = ("pendiente", "parcial", "cobrada", "vencida")


def _id():
    return Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


class _Movimiento:
    """Columnas comunes de un cobro o un pago."""
    fecha = Column(Date, nullable=False, index=True)
    importe = Column(Numeric(18, 2), nullable=False)          # Decimal exacto; < 0 solo en una rectificativa
    moneda = Column(String(3), nullable=False)                # la de la factura
    medio = Column(String(20), nullable=False, default="transferencia")
    referencia = Column(String(120), nullable=True)           # referencia bancaria o de la pasarela
    conciliado = Column(Boolean, nullable=False, default=False, index=True)
    conciliado_en = Column(DateTime(timezone=True), nullable=True)
    nota = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Cobro(_Movimiento, Base):
    """Un cobro (total o parcial) de una factura emitida."""
    __tablename__ = "cobros"

    id = _id()
    organization_id = _org()
    invoice_id = Column(String(36), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    conciliado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    registrado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    # PENDIENTE 85: compensación entre una factura y su rectificativa; la otra factura. No se quita ni se concilia.
    factura_relacionada_id = Column(String(36), ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True, index=True)


class Pago(_Movimiento, Base):
    """Un pago (total o parcial) de una factura recibida de un proveedor o subcontrata."""
    __tablename__ = "pagos"

    id = _id()
    organization_id = _org()
    subcontractor_invoice_id = Column(String(36), ForeignKey("subcontractor_invoices.id", ondelete="CASCADE"),
                                      nullable=False, index=True)
    conciliado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    registrado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
