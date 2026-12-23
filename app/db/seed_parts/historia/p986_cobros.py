"""Historia · cobros y pagos que falten (PENDIENTE 74, 13-12-2026; docs/FACTURACION_COBROS.md).

`p40_finanzas` siembra sus facturas con sus cobros y pagos, pero hay facturas de otros sitios: la siembra base
(`app.db.seed`), `p90_completar` (facturas por cliente) y otros dominios. Aquí, después de todos ellos:

- toda factura emitida PAGADA sin ningún cobro recibe uno por su total en su fecha de pago (transferencia,
  conciliada si tiene más de 5 días);
- toda factura de proveedor pagada sin ningún pago, lo mismo en `pagos`;
- lo cobrado/pagado y el estado de cobro de cada factura se ponen al día con sus filas (la misma regla que
  `cobros_service.estado_de_cobro`).

`SIEMPRE`: solo completa lo que falta; repetir no crea nada.
"""
from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import text

from app.core.config import settings

ORDEN = 986
SIEMPRE = True
DIAS_PARA_CONCILIAR = 5


def sembrar(db, ctx) -> dict[str, int]:
    hoy = ctx.hoy
    conciliar = hoy - timedelta(days=DIAS_PARA_CONCILIAR)
    r = {}
    for tabla, origen, fk, numero, fecha_pago in (("cobros", "invoices", "invoice_id", "number", "paid_date"),
                                                  ("pagos", "subcontractor_invoices", "subcontractor_invoice_id",
                                                   "invoice_number", "paid_date")):
        faltan = db.execute(text(
            f"SELECT f.id, f.organization_id, f.total, f.currency, coalesce(f.{fecha_pago}, f.issue_date) AS fecha, "  # noqa: S608 (nombres fijos)
            f"f.{numero} AS numero FROM {origen} f WHERE f.status = 'paid' AND coalesce(f.total, 0) > 0 "
            f"AND NOT EXISTS (SELECT 1 FROM {tabla} c WHERE c.{fk} = f.id)")).all()
        filas = [{"id": str(uuid.uuid4()), "o": f.organization_id, "f": f.id, "fecha": min(f.fecha, hoy),
                  "imp": f.total, "m": (f.currency or settings.DEFAULT_CURRENCY)[:3], "ref": f"TRF {min(f.fecha, hoy):%Y%m%d} {f.numero}"[:120],
                  "c": f.fecha < conciliar,
                  "ce": datetime.combine(f.fecha + timedelta(days=2), time(9), timezone.utc) if f.fecha < conciliar
                  else None} for f in faltan]
        if filas:
            db.execute(text(
                f"INSERT INTO {tabla} (id, organization_id, {fk}, fecha, importe, moneda, medio, referencia, conciliado, "  # noqa: S608
                "conciliado_en, created_at) VALUES (:id, :o, :f, :fecha, :imp, :m, 'transferencia', :ref, :c, :ce, :fecha)"),
                filas)
            r[tabla] = len(filas)
    # Lo cobrado / pagado y el estado de cobro, con sus filas (solo donde no cuadra: repetir no toca nada).
    db.execute(text(
        "UPDATE invoices f SET importe_cobrado = s.cobrado FROM (SELECT i.id, coalesce(sum(c.importe), 0) AS cobrado "
        "FROM invoices i LEFT JOIN cobros c ON c.invoice_id = i.id GROUP BY i.id) s "
        "WHERE s.id = f.id AND f.importe_cobrado IS DISTINCT FROM s.cobrado"))
    db.execute(text(
        "UPDATE invoices SET estado_cobro = e.estado FROM (SELECT id, CASE "
        "WHEN status IN ('draft', 'cancelled') THEN NULL "
        "WHEN total < 0 THEN CASE WHEN importe_cobrado <= total THEN 'cobrada' WHEN importe_cobrado < 0 THEN 'parcial' ELSE 'pendiente' END "
        "WHEN total > 0 AND importe_cobrado >= total THEN 'cobrada' "
        "WHEN due_date < :hoy THEN 'vencida' WHEN importe_cobrado > 0 THEN 'parcial' ELSE 'pendiente' END AS estado "
        "FROM invoices) e WHERE e.id = invoices.id AND invoices.estado_cobro IS DISTINCT FROM e.estado"), {"hoy": hoy})
    db.execute(text(
        "UPDATE subcontractor_invoices f SET importe_pagado = s.pagado FROM (SELECT i.id, coalesce(sum(p.importe), 0) "
        "AS pagado FROM subcontractor_invoices i LEFT JOIN pagos p ON p.subcontractor_invoice_id = i.id GROUP BY i.id) s "
        "WHERE s.id = f.id AND f.importe_pagado IS DISTINCT FROM s.pagado"))
    return r
