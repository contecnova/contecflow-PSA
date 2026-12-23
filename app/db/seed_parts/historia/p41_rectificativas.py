"""Historia · facturas rectificativas (PENDIENTE 85; docs/FACTURACION_COBROS.md §Rectificativas).

Sobre las facturas de `p40_finanzas`: enteras de las impagadas antiguas (se compensan y no queda nada por cobrar),
parciales de las cobradas (con la devolución hecha, salvo una pendiente de devolver) y una en borrador. Mismas
filas que deja `rectificativas_service`: importes en negativo, compensación en las dos facturas y serie `REC-`.
"""
from __future__ import annotations

import json
import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select, update

from app.db.seed_parts.historia._util_b import M, Recuento, usuario_admin, utc

ORDEN = 41
ENTERAS, PARCIALES = 12, 18
DIAS_DE_IMPAGO = 240


def sembrar(db, ctx) -> dict[str, int]:
    # app/db no importa servicios al cargarse (test_auditoria_2026_11_arquitectura_c4): solo al sembrar.
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.cobros_service import dinero
    from app.services.cobros_service import estado_de_cobro  # import tardío: ídem
    from app.services.rectificativas_service import ORIGEN_DE_LINEA  # import tardío: ídem
    F, L = M("invoices"), M("invoice_lines")
    de_aqui = (F.organization_id == ctx.org_id, F.number.like("FV-%"), F.total > 0)
    if db.execute(select(F.id).where(F.organization_id == ctx.org_id, F.rectifica_id.isnot(None)).limit(1)).first():
        return {}
    r = Recuento(db, ctx)
    admin = getattr(usuario_admin(db, ctx), "id", None)
    impagadas = db.scalars(select(F).where(*de_aqui, F.status == "overdue", F.importe_cobrado == 0,
                                           F.due_date < ctx.hoy - timedelta(days=DIAS_DE_IMPAGO))
                           .order_by(F.issue_date, F.number)).all()
    cobradas = db.scalars(select(F).where(*de_aqui, F.status == "paid").order_by(F.issue_date, F.number)).all()
    elegidas = [(f, None, "impagada") for f in _repartidas(impagadas, ENTERAS)]
    elegidas += [(f, ctx.rng.choice((0.1, 0.2, 0.25)), ctx.rng.choice(("devolucion", "descuento_posterior", "importe_erroneo")))
                 for f in _repartidas(cobradas, PARCIALES)]
    filas, lineas, cobros, cambios = [], [], [], []
    recientes = [f.id for f in sorted((f for f, parte, _ in elegidas if parte), key=lambda f: (f.paid_date, f.number))[-2:]]
    sin_emitir, sin_devolver = (recientes[-1:] or [None])[0], (recientes[:-1] or [None])[0]
    for f, parte, motivo in sorted(elegidas, key=lambda e: (e[0].paid_date or e[0].due_date, e[0].number)):
        emitida = min((f.due_date + timedelta(days=DIAS_DE_IMPAGO)) if parte is None
                      else f.paid_date + timedelta(days=ctx.rng.randint(5, 40)), ctx.hoy)
        rid, numero = str(uuid.uuid4()), f"REC-{emitida.year}-{ctx.siguiente('rec' + str(emitida.year)):04d}"
        sub = [(li, float(li.quantity) if parte is None else round(float(li.quantity) * parte, 4))
               for li in db.scalars(select(L).where(L.invoice_id == f.id).order_by(L.order)).all()]
        base = float(f.subtotal) if parte is None else round(sum(round(q * float(li.unit_price), 2) for li, q in sub), 2)
        if base <= 0:
            continue
        iva = float(f.tax_amount) if parte is None else round(base * float(f.tax_rate or 0) / 100, 2)
        total = -dinero(base + iva)
        borrador = parte is not None and f.id == sin_emitir
        saldado = Decimal(0)
        if parte is None:
            saldado = total
            for de, otra, importe in ((f.id, (rid, numero), -total), (rid, (f.id, f.number), total)):
                cobros.append({"invoice_id": de, "fecha": emitida, "importe": importe, "moneda": f.currency,
                               "medio": "compensacion", "referencia": otra[1], "factura_relacionada_id": otra[0],
                               "conciliado": False, "registrado_por": admin, "created_at": utc(emitida)})
        elif not borrador and f.id != sin_devolver and emitida < ctx.hoy - timedelta(days=15):
            saldado, dia = total, emitida + timedelta(days=ctx.rng.randint(2, 12))
            cobros.append({"invoice_id": rid, "fecha": dia, "importe": total, "moneda": f.currency, "medio": "transferencia",
                           "referencia": f"TRF {dia:%Y%m%d} {numero}", "conciliado": True, "conciliado_en": utc(dia + timedelta(days=2)),
                           "conciliado_por": admin, "registrado_por": admin, "created_at": utc(dia)})
        filas.append({"id": rid, "number": numero, "rectifica_id": f.id, "motivo_rectificacion": motivo,
                      "project_id": f.project_id, "client_id": f.client_id, "client_name": f.client_name,
                      "client_address": f.client_address, "client_vat": f.client_vat, "client_email": f.client_email,
                      "subtotal": -base, "tax_rate": f.tax_rate, "tax_amount": -iva, "total": total, "currency": f.currency,
                      "issue_date": emitida, "due_date": None, "period_from": f.period_from, "period_to": f.period_to,
                      "status": "draft" if borrador else "paid" if saldado else "sent", "importe_cobrado": saldado,
                      "paid_date": (cobros[-1]["fecha"] if saldado else None),
                      "estado_cobro": None if borrador else estado_de_cobro(total, saldado, None, ctx.hoy),
                      "created_by": admin, "created_at": utc(emitida)})
        lineas += [{"invoice_id": rid, "order": n, "description": li.description, "quantity": -q, "unit": li.unit,
                    "unit_price": li.unit_price, "discount_pct": 0,
                    "amount": -float(li.amount) if parte is None else -round(q * float(li.unit_price), 2),
                    "source_type": ORIGEN_DE_LINEA, "source_ids": json.dumps([li.id])} for n, (li, q) in enumerate(sub)]
        if not borrador:
            cambios.append((f.id, {"importe_rectificado": -total, **({} if parte is not None else {
                "importe_cobrado": f.total, "estado_cobro": "cobrada", "status": "paid", "paid_date": emitida})}))
    r.insertar(F, filas)
    r.insertar(L, lineas)
    r.insertar(M("cobros"), cobros)
    for fid, valores in cambios:
        db.execute(update(F).where(F.id == fid).values(**valores))
    return r.filas


def _repartidas(facturas: list, cuantas: int) -> list:
    """`cuantas` facturas repartidas por toda la historia, sin repetir."""
    if len(facturas) <= cuantas:
        return list(facturas)
    return [facturas[int(i * len(facturas) / cuantas)] for i in range(cuantas)]
