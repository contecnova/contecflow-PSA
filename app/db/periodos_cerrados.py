"""Guarda: nada se crea, cambia ni borra en un periodo cerrado, venga de donde venga (PENDIENTE 54).

Docs: docs/CIERRE_DE_PERIODOS.md. Enganche de `before_flush` que mira las filas nuevas, cambiadas o borradas de
imputaciones (`imputations.date`), gastos (`expenses.expense_date`), facturas (`invoices.issue_date`) y líneas de
factura (la fecha de su factura). Si el mes (el de antes o el de después del cambio) está cerrado en
`periodos_cerrados` para su ámbito, corta con 409 `periodo_cerrado`. En una factura de periodo cerrado se dejan los
campos de `CIERRE_FACTURAS_CAMPOS_LIBRES` (el cobro: fecha de pago y estado, solo entre emitida, vencida y cobrada) y los que mantiene el propio programa
(`MANTENIDOS_POR_EL_PROGRAMA`: lo cobrado, lo rectificado, la pasarela y las notas internas).

Lo que no ve (un `UPDATE` masivo con `query().update()`, SQL a mano) queda fuera, como en la guarda de formularios
congelados; los servicios de estos módulos escriben por el ORM. La reapertura con SoD (`cierre_de_periodos.decidir`)
borra la fila del cierre: a partir de ahí la guarda deja pasar.
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Iterable, Optional

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from app.core.codigos_de_error import error

_CACHE = "periodos_cerrados_flush"

#: Lo que mantiene el propio programa en una factura ya emitida y no es su contenido fiscal: lo cobrado y lo rectificado
#: (derivados de sus cobros y rectificativas), la pasarela, la decisión del cliente y las notas internas. Siempre libre:
#: se cobra y se rectifica sobre todo cuando el mes de la factura ya está cerrado (17-12-2026, PENDIENTE 85; antes
#: apuntar un cobro de un mes cerrado daba 409).
MANTENIDOS_POR_EL_PROGRAMA = frozenset({
    "importe_cobrado", "estado_cobro", "importe_rectificado", "stripe_payment_intent_id", "stripe_payment_link_url",
    "stripe_payment_link_id", "stripe_paid_at", "client_approval_status", "internal_notes"})


def _modelos():
    # import tardío: ciclo con app.models.billing_reports
    from app.models.billing_reports import Invoice, InvoiceLine
    # import tardío: ciclo con app.models.expenses
    from app.models.expenses import Expense
    # import tardío: ciclo con app.models.imputation
    from app.models.imputation import Imputation
    return {Imputation: ("imputaciones", "date"), Expense: ("gastos", "expense_date"),
            Invoice: ("facturas", "issue_date"), InvoiceLine: ("facturas", None)}


def _fechas(obj, campo: str, nombre: str) -> list:
    """La fecha actual y, si cambió en este flush, la anterior."""
    actual = getattr(obj, campo, None)
    fechas = [actual]
    if nombre == "dirty":
        historia = inspect(obj).attrs[campo].history
        fechas += list(historia.deleted or ())
    elif nombre == "deleted":
        historia = inspect(obj).attrs[campo].history
        fechas = list(historia.deleted or ()) or [actual]
    return [f for f in fechas if isinstance(f, date)]


def _campos_libres(session: Session, org) -> set[str]:
    from app.core.config import settings
    try:
        from app.services.settings_service import get_runtime_str
        with session.no_autoflush:
            valor = get_runtime_str(session, "CIERRE_FACTURAS_CAMPOS_LIBRES", org)
    except Exception:
        logging.getLogger(__name__).debug("periodos_cerrados: CIERRE_FACTURAS_CAMPOS_LIBRES sin ajuste de empresa legible; se usa el de la instalación", exc_info=True)
        valor = None
    valor = valor if valor is not None else settings.CIERRE_FACTURAS_CAMPOS_LIBRES
    return {c.strip() for c in (valor or "").split(",") if c.strip()}


#: Estados de una factura emitida: entre ellos solo la mueve el cobro. PENDIENTE 170 (25-12-2026): emitirla o anularla
#: en un mes cerrado cambia lo facturado de ese mes, aunque `status` sea un campo libre.
_EMITIDA = frozenset({"sent", "overdue", "paid"})


def _cambio_de_estado_libre(obj) -> bool:
    """¿El cambio de estado, si lo hay, es solo del cobro? Anular un borrador también vale: nunca se facturó."""
    historia = inspect(obj).attrs["status"].history
    if not historia.has_changes():
        return True
    if not historia.deleted:   # el valor anterior no estaba cargado: no se puede dar por bueno
        return False
    antes, ahora = (getattr(v, "value", v) for v in (historia.deleted[0], obj.status))
    return (antes in _EMITIDA and ahora in _EMITIDA) or (antes == "draft" and ahora == "cancelled")


def exigir_factura_en_periodo_abierto(session: Session, factura) -> None:
    """409 `periodo_cerrado` si el mes de la factura está cerrado (para avisar antes de aprobarla en la bandeja)."""
    session.info.pop(_CACHE, None)
    _comprobar(session, factura.organization_id, "facturas", [factura.issue_date] if factura.issue_date else [])


def _solo_libres(session: Session, obj) -> bool:
    if not _cambio_de_estado_libre(obj):
        return False
    cambiados = {a.key for a in inspect(obj).attrs if a.history.has_changes()}
    libres = _campos_libres(session, getattr(obj, "organization_id", None)) | MANTENIDOS_POR_EL_PROGRAMA
    return bool(cambiados) and cambiados <= libres


def _cerrados(session: Session, org: str, ambito: str) -> set:
    cache = session.info.setdefault(_CACHE, {})
    if (org, ambito) not in cache:
        # import tardío: ciclo con app.models.cierre_de_periodos
        from app.models.cierre_de_periodos import PeriodoCerrado as P
        with session.no_autoflush:
            filas = session.query(P.anio, P.mes).filter(P.organization_id == org, P.ambito == ambito).all()
        cache[(org, ambito)] = {(int(a), int(m)) for a, m in filas}
    return cache[(org, ambito)]


def _factura_de(session: Session, linea) -> Optional[object]:
    # import tardío: ciclo con app.models.billing_reports
    from app.models.billing_reports import Invoice
    factura = getattr(linea, "invoice", None)
    if factura is None and getattr(linea, "invoice_id", None):
        with session.no_autoflush:
            factura = session.get(Invoice, linea.invoice_id)
    return factura


def _comprobar(session: Session, org: Optional[str], ambito: str, fechas: Iterable[date]) -> None:
    if not org:
        return
    cerrados = _cerrados(session, org, ambito)
    for f in fechas:
        if (f.year, f.month) in cerrados:
            raise error(409, "periodo_cerrado", ambito=ambito, periodo=f"{f.year}-{f.month:02d}")


def antes_de_guardar(session: Session, flush_context, instances) -> None:
    session.info.pop(_CACHE, None)
    modelos = _modelos()
    # import tardío: ciclo con app.models.billing_reports
    from app.models.billing_reports import Invoice, InvoiceLine
    for nombre, grupo in (("new", session.new), ("dirty", session.dirty), ("deleted", session.deleted)):
        for obj in grupo:
            tipo = type(obj)
            if tipo not in modelos:
                continue
            if nombre == "dirty" and not session.is_modified(obj):
                continue
            ambito, campo = modelos[tipo]
            if tipo is InvoiceLine:
                factura = _factura_de(session, obj)
                fechas = [getattr(factura, "issue_date", None)] if factura is not None else []
                fechas = [f for f in fechas if isinstance(f, date)]
            else:
                if tipo is Invoice and nombre == "dirty" and _solo_libres(session, obj):
                    continue
                fechas = _fechas(obj, campo, nombre)
            _comprobar(session, getattr(obj, "organization_id", None), ambito, fechas)


def registrar() -> None:
    if not event.contains(Session, "before_flush", antes_de_guardar):
        event.listen(Session, "before_flush", antes_de_guardar)
