"""Facturas rectificativas (PENDIENTE 85, 17-12-2026; docs/FACTURACION_COBROS.md §Rectificativas).

Una rectificativa es una `Invoice` con importes NEGATIVOS, serie propia (`credit_note`) y `rectifica_id` apuntando a la
original. Así todo lo que suma facturas (panel, presupuestos, rentabilidad, analítica, portal) da el neto sin saber
nada de rectificativas.

- Nace en borrador con las líneas de la original en negativo; quitando líneas o bajando cantidades es parcial.
- Entre todas no rectifican más que el total de la original (`rectificativa_supera_original`).
- Al emitirla se COMPENSA con lo que la original tenga por cobrar (un cobro en cada una, con signo contrario). Si ya
  se había cobrado, lo que queda en la rectificativa es dinero por devolver: se apunta como devolución en sus cobros.
- Emitida no se modifica ni se anula: es un documento fiscal.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import dinero as _dinero
from app.core import timeutil
from app.core.codigos_de_error import error
from app.db.session import is_postgres
from app.models.billing_reports import MOTIVOS_DE_RECTIFICACION, Invoice, InvoiceLine
from app.models.cobros import Cobro
from app.services.audit import audit_log
from app.services import cobros_service
from app.services.cobros_service import dinero, recalcular_factura

ORIGEN_DE_LINEA = "rectificacion"
#: Estados en los que una factura está emitida y se puede rectificar.
EMITIDAS = ("sent", "overdue", "paid")
#: Diferencia de redondeo que se admite entre la suma de las líneas y el total de la original.
REDONDEO = Decimal("0.02")


def _estado(inv: Invoice) -> str:
    return getattr(inv.status, "value", inv.status) or ""


def es_rectificativa(inv: Invoice) -> bool:
    """Por su serie y motivo: el enlace se vacía si la original se borra al vencer su conservación."""
    return bool(inv.rectifica_id or inv.motivo_rectificacion)


def por_rectificar(inv: Invoice) -> Decimal:
    return dinero(inv.total) - dinero(inv.importe_rectificado)


def se_puede_rectificar(inv: Invoice) -> bool:
    return not es_rectificativa(inv) and _estado(inv) in EMITIDAS and por_rectificar(inv) > 0


def de_la_factura(db: Session, inv: Invoice) -> list[Invoice]:
    """Las rectificativas de una factura, sin las anuladas."""
    return [r for r in db.query(Invoice).filter(Invoice.rectifica_id == inv.id).order_by(Invoice.issue_date, Invoice.number)
            if _estado(r) != "cancelled"]


def resumen(inv: Invoice) -> dict:
    return {"id": inv.id, "number": inv.number, "status": _estado(inv), "total": _dinero.a_float(inv.total),
            "issue_date": inv.issue_date}


def _numero(db: Session) -> str:
    from app.services import numbering
    return numbering.next_numbered_code(db, "credit_note", prefix=numbering.PREFIJO_RECTIFICATIVA, padding=4,
                                        include_year=True, reset_yearly=True, year_separator="-")


def _lineas_por_rectificar(original: Invoice, previas: list[Invoice]) -> list[dict]:
    """Las líneas de la original con la cantidad que les queda por rectificar, en negativo."""
    hechas: dict = {}
    for r in previas:
        for linea in r.lines:
            if linea.source_type == ORIGEN_DE_LINEA:
                for origen in json.loads(linea.source_ids or "[]"):
                    hechas[origen] = hechas.get(origen, 0) + abs(float(linea.quantity or 0))
    filas = []
    for linea in original.lines:
        queda = round(float(linea.quantity or 0) - hechas.get(linea.id, 0), 4)
        if queda > 0:
            filas.append({"description": linea.description, "quantity": -queda, "unit": linea.unit,
                          "unit_price": linea.unit_price, "discount_pct": linea.discount_pct,
                          "amount": None if hechas.get(linea.id) else -dinero(linea.amount), "origen": [linea.id]})
    if filas:
        return filas
    # Sin líneas (factura importada) o rectificadas por importe y no por cantidad: lo que falta, en una línea.
    precio = _dinero.proporcion(original.subtotal or 0, por_rectificar(original), original.total or 0)
    return [{"description": original.number, "quantity": -1, "unit": "ud", "discount_pct": 0, "amount": None,
             "unit_price": precio, "origen": []}]


def _hoy(factura: Invoice) -> date:
    """El día de hoy para la factura: el de quien pide o, fuera de una petición (bandeja de aprobación, tareas), el de
    la empresa, nunca el UTC del servidor. Entre la medianoche local y la UTC, una rectificativa de hoy salía
    «futura» al aprobarla desde la bandeja (PENDIENTE 99)."""
    return max(timeutil.today(), timeutil.today_for_organization(factura.__dict__.get("organization")))


def _fecha_valida(original: Invoice, fecha: date) -> date:
    if fecha > _hoy(original) or (original.issue_date and fecha < original.issue_date):
        raise error(422, "rectificativa_fecha_no_valida")
    return fecha


def crear(db: Session, user, invoice_id: str, datos: dict) -> dict:
    """Borrador de rectificativa con todo lo que le queda por rectificar a la factura."""
    # import tardío: ciclo con app.services.billing_reports_service
    from app.services.billing_reports_service import facturas
    # import tardío: ciclo con app.services.billing_reports_service._comun
    from app.services.billing_reports_service._comun import _set_serializable_if_postgres
    _set_serializable_if_postgres(db)
    original = facturas._factura(db, invoice_id, bloquear=True)
    if not se_puede_rectificar(original):
        raise error(409, "factura_no_rectificable")
    motivo = datos.get("motivo")
    if motivo not in MOTIVOS_DE_RECTIFICACION:
        raise error(422, "rectificativa_motivo_no_valido")
    previas = de_la_factura(db, original)
    en_borrador = next((r for r in previas if _estado(r) == "draft"), None)
    if en_borrador:
        raise error(409, "rectificativa_ya_en_borrador", numero=en_borrador.number)
    lineas = _lineas_por_rectificar(original, previas)
    for linea in lineas:
        if linea["amount"] is None:
            linea["amount"] = facturas.importe_de_linea(linea)
    inv = Invoice(
        number=_numero(db), organization_id=original.organization_id, rectifica_id=original.id,
        motivo_rectificacion=motivo, rectificacion_libera=bool(datos.get("volver_a_facturar")),
        project_id=original.project_id, client_id=original.client_id, contract_id=original.contract_id,
        client_name=original.client_name, client_address=original.client_address, client_vat=original.client_vat,
        client_email=original.client_email, currency=original.currency, tax_rate=original.tax_rate,
        po_reference=original.po_reference, period_from=original.period_from, period_to=original.period_to,
        issue_date=_fecha_valida(original, datos.get("issue_date") or _hoy(original)), due_date=None,
        notes=datos.get("notes") or None, created_by=getattr(user, "id", None))
    if previas:
        inv.subtotal, inv.tax_amount, inv.total = _dinero.totales((linea["amount"] for linea in lineas),
                                                                  inv.tax_rate or 0)
    else:   # entera: los importes de la original tal cual, sin redondear otra vez
        inv.subtotal, inv.tax_amount, inv.total = (-dinero(v) for v in
                                                   (original.subtotal, original.tax_amount, original.total))
    db.add(inv)
    db.flush()
    for orden, linea in enumerate(lineas):
        db.add(InvoiceLine(invoice_id=inv.id, organization_id=inv.organization_id, order=orden,
                           source_type=ORIGEN_DE_LINEA, source_ids=json.dumps(linea.pop("origen")), **linea))
    audit_log(db, user, "CREATE", "invoices", inv.id, inv.number,
              new_values={"rectifica": original.number, "motivo": motivo, "total": _dinero.a_float(inv.total),
                          "volver_a_facturar": inv.rectificacion_libera}, organization_id=inv.organization_id)
    facturas._commit_financiero(db)
    db.expire_all()
    return facturas.obtener_factura(db, inv.id)


def validar_borrador(db: Session, inv: Invoice) -> Invoice:
    """Comprueba un borrador de rectificativa contra su original (al guardarlo y al emitirlo); devuelve la original."""
    q = db.query(Invoice).filter(Invoice.id == inv.rectifica_id)
    original = (q.with_for_update() if is_postgres() else q).populate_existing().first()
    if original is None or not se_puede_rectificar(original):
        raise error(409, "factura_no_rectificable")
    if dinero(inv.total) >= 0 or any(float(linea.quantity or 0) > 0 for linea in inv.lines):
        raise error(422, "rectificativa_en_negativo")
    if -dinero(inv.total) > por_rectificar(original) + REDONDEO:
        raise error(422, "rectificativa_supera_original", importe=str(-dinero(inv.total)),
                    maximo=str(por_rectificar(original)))
    _fecha_valida(original, inv.issue_date)
    return original


def al_emitir(db: Session, inv: Invoice, user) -> None:
    """La rectificativa pasa a emitida: descuenta de la original, compensa y, si se pidió, libera lo facturado.

    La llaman el cambio de estado y la bandeja de aprobaciones, en su misma transacción."""
    original = validar_borrador(db, inv)
    inv.due_date = None
    original.importe_rectificado = min(dinero(original.importe_rectificado) - dinero(inv.total),
                                       dinero(original.total))
    compensar(db, original, user)
    recalcular_factura(db, inv)
    if inv.rectificacion_libera:
        _liberar(db, original, inv)
    audit_log(db, user, "UPDATE", "invoices", original.id, original.number,
              new_values={"rectificada_por": inv.number, "motivo": inv.motivo_rectificacion,
                          "importe_rectificado": _dinero.a_float(original.importe_rectificado),
                          "estado": _estado(original)},
              organization_id=original.organization_id)


def _liberar(db: Session, original: Invoice, inv: Invoice) -> None:
    """Devuelve a «por facturar» lo rectificado: todo si la original queda rectificada entera; si no, solo el trabajo
    de las líneas de esta rectificativa que ya lo están.

    PENDIENTE 168 (25-12-2026): se liberaba siempre todo. Rectificar una hora dejaba facturar otra vez las demás, que la
    original seguía cobrando."""
    # import tardío: ciclo con app.services.billing_reports_service.facturas
    from app.services.billing_reports_service.facturas import liberar_lineas, liberar_lo_facturado
    if por_rectificar(original) <= REDONDEO:
        liberar_lo_facturado(db, original)
        return
    rectificado: dict = {}
    for r in {r.id: r for r in [*de_la_factura(db, original), inv]}.values():
        if r.id != inv.id and _estado(r) not in EMITIDAS:
            continue
        for linea in r.lines:
            for origen in _origenes(linea):
                rectificado[origen] = rectificado.get(origen, Decimal(0)) - dinero(linea.amount)
    de_esta = {origen for linea in inv.lines for origen in _origenes(linea)}
    liberar_lineas(db, original, [linea for linea in original.lines if linea.id in de_esta
                                  and rectificado[linea.id] >= dinero(linea.amount)])


def _origenes(linea: InvoiceLine) -> list:
    """Las líneas de la original que rectifica esta (ninguna si se escribió a mano)."""
    return json.loads(linea.source_ids or "[]") if linea.source_type == ORIGEN_DE_LINEA else []


def compensar(db: Session, original: Invoice, user=None) -> None:
    """Cruza lo que la original tenga por cobrar con lo que sus rectificativas emitidas tengan por devolver."""
    recalcular_factura(db, original)
    hoy = _hoy(original)
    for r in de_la_factura(db, original):
        if _estado(r) not in EMITIDAS:
            continue
        recalcular_factura(db, r)
        importe = min(dinero(original.total) - dinero(original.importe_cobrado),
                      dinero(r.importe_cobrado) - dinero(r.total))
        if importe <= 0:
            continue
        for factura, otra, signo in ((original, r, 1), (r, original, -1)):
            db.add(Cobro(organization_id=factura.organization_id, invoice_id=factura.id, fecha=hoy,
                         importe=signo * importe, moneda=factura.currency, medio="compensacion",
                         referencia=otra.number, factura_relacionada_id=otra.id,
                         registrado_por=getattr(user, "id", None)))
            recalcular_factura(db, factura)
        audit_log(db, user, "CREATE", "cobros", original.id, original.number,
                  new_values={"factura": original.number, "compensada_con": r.number,
                              "importe": _dinero.a_float(importe)},
                  organization_id=original.organization_id)


def _compensar_lo_que_vuelve(db: Session, inv: Invoice, user=None) -> None:
    """Lo que vuelve a quedar por cobrar al quitar un cobro se cruza con su rectificativa."""
    if dinero(inv.importe_rectificado) > 0:
        compensar(db, inv, user)


def quitar_cobro(db: Session, user, invoice_id: str, cobro_id: str) -> dict:
    """Quitar un cobro (`cobros_service.quitar_cobro`) y compensar con la rectificativa lo que vuelva a deberse."""
    return cobros_service.quitar_cobro(db, user, invoice_id, cobro_id, al_recalcular=_compensar_lo_que_vuelve)
