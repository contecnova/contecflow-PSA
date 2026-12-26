"""Cobros de facturas emitidas y pagos a proveedores (PENDIENTE 74, 13-12-2026; docs/FACTURACION_COBROS.md).

- Cada cobro/pago es una fila (`app/models/cobros.py`) con importe exacto (`Decimal`).
- Al registrar, quitar o (des)conciliar se recalcula la factura (`recalcular_factura` / `recalcular_factura_proveedor`):
  lo cobrado, el estado de cobro (pendiente | parcial | cobrada | vencida) y el estado de la factura
  (`paid` con su fecha de cobro al cubrir el total; si se quita un cobro, vuelve a `sent`/`overdue`).
- Reglas: solo se cobran facturas enviadas, vencidas o ya cobradas en parte (nunca borradores ni anuladas); el
  importe es > 0 y no supera lo pendiente; la fecha no es futura ni anterior a la emisión; un cobro conciliado no se
  quita sin deshacer antes la conciliación. Pagos: solo facturas de proveedor aprobadas y con segregación (quien la
  registró no la paga, como en `enterprise_service.subcontratas`).
- Todo cambio deja rastro en la cadena de auditoría (`audit_log`), con el importe y la factura.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import dinero as _dinero
from app.core import timeutil
from app.core.codigos_de_error import error
from app.db.session import is_postgres
from app.models.billing_reports import Invoice
from app.models.cobros import MEDIOS, Cobro, Pago
from app.models.enterprise import SubcontractorInvoice
from app.services.audit import audit_log
from app.services.settings_service.por_empresa import moneda_de_empresa
from app.models.user import User

#: Estados de factura emitida en los que se puede registrar un cobro.
COBRABLES = ("sent", "overdue", "paid")
#: Estados de factura de proveedor en los que se puede registrar un pago.
PAGABLES = ("approved", "paid")


def dinero(valor) -> Decimal:
    """Un importe como `Decimal` redondeado al céntimo (acepta float, str, int o Decimal): `app/core/dinero.py`;
    lo que no es un importe, 422 en vez de 500."""
    try:
        return _dinero.redondear(valor)
    except ValueError:
        raise error(422, "cobro_importe_no_valido")


def _moneda(db: Session, inv) -> str:
    """La moneda de la factura o, si no la trae, la de su empresa (PENDIENTE 114: antes «EUR» fijo)."""
    return (inv.currency or moneda_de_empresa(db, registro=inv))[:3]


def _estado(inv) -> str:
    st = inv.status
    return st.value if hasattr(st, "value") else str(st or "")


def estado_de_cobro(total, cobrado, vence: Optional[date], hoy: Optional[date] = None) -> str:
    """pendiente | parcial | cobrada | vencida (vencida: plazo pasado y algo por cobrar, aunque sea en parte)."""
    total, cobrado = dinero(total), dinero(cobrado)
    if total < 0:   # rectificativa: «cobrada» es devuelta o compensada del todo; no vence
        return "cobrada" if cobrado <= total else "parcial" if cobrado < 0 else "pendiente"
    if total > 0 and cobrado >= total:
        return "cobrada"
    if vence and vence < (hoy or timeutil.today()):
        return "vencida"
    return "parcial" if cobrado > 0 else "pendiente"


def por_cobrar(inv: Invoice) -> Decimal:
    """Lo que el cliente aún debe de la factura (sin cobros ni compensaciones); en una rectificativa, 0."""
    return max(dinero(inv.total) - dinero(inv.importe_cobrado), Decimal(0))


def _bloquear(q):
    return q.with_for_update() if is_postgres() else q


# ── Facturas emitidas: cobros ────────────────────────────────────────────────

def _factura(db: Session, invoice_id: str, bloquear: bool = False) -> Invoice:
    # import tardío: ciclo con app.services.billing_reports_service._comun
    from app.services.billing_reports_service._comun import _scope_invoice_query
    q = _scope_invoice_query(db).filter(Invoice.id == invoice_id)
    inv = (_bloquear(q) if bloquear else q).first()
    if not inv:
        raise error(404, "no_encontrado", que="factura")
    return inv


def recalcular_factura(db: Session, inv: Invoice, hoy: Optional[date] = None) -> None:
    """Lo cobrado, el estado de cobro y el estado de la factura a partir de sus cobros."""
    db.flush()
    cobrado, ultimo = db.query(func.coalesce(func.sum(Cobro.importe), 0), func.max(Cobro.fecha)) \
        .filter(Cobro.invoice_id == inv.id).one()
    cobrado = dinero(cobrado)
    hoy = hoy or timeutil.today()
    inv.importe_cobrado = cobrado   # MoneyExact: Decimal (PENDIENTE 105)
    estado = _estado(inv)
    if estado in ("draft", "cancelled"):
        inv.estado_cobro = None
        return
    inv.estado_cobro = estado_de_cobro(inv.total, cobrado, inv.due_date, hoy)
    # import tardío: ciclo con app.services.billing_reports_service.facturas
    from app.services.billing_reports_service.facturas import _poner_estado
    if inv.estado_cobro == "cobrada":
        if estado != "paid":
            _poner_estado(inv, "paid")
        inv.paid_date = ultimo
    elif estado in ("paid", "sent", "overdue"):
        _poner_estado(inv, "overdue" if inv.due_date and inv.due_date < hoy else "sent")
        inv.paid_date = None


def _cobro_out(c: Cobro, nombres: dict) -> dict:
    return {"id": c.id, "fecha": c.fecha, "importe": _dinero.a_float(c.importe), "moneda": c.moneda, "medio": c.medio,
            "referencia": c.referencia, "conciliado": bool(c.conciliado), "conciliado_en": c.conciliado_en,
            "conciliado_por": nombres.get(c.conciliado_por), "registrado_por": nombres.get(c.registrado_por),
            "nota": c.nota, "created_at": c.created_at,
            "factura_relacionada_id": getattr(c, "factura_relacionada_id", None)}


def _nombres(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {u.id: u.full_name or u.username for u in db.query(User.id, User.full_name, User.username)
            .filter(User.id.in_(ids)).all()}


def _resumen(inv, movimientos: list, cobrado: Decimal, clave: str = "cobros") -> dict:
    total = dinero(inv.total)
    saldo = total - cobrado
    saldo = min(saldo, Decimal(0)) if total < 0 else max(saldo, Decimal(0))   # rectificativa: por devolver, negativo
    return {"total": _dinero.a_float(total), "cobrado": _dinero.a_float(cobrado), "saldo": _dinero.a_float(saldo),
            "moneda": inv.currency, clave: movimientos}


def listar_cobros(db: Session, invoice_id: str) -> dict:
    inv = _factura(db, invoice_id)
    cobros = db.query(Cobro).filter(Cobro.invoice_id == inv.id).order_by(Cobro.fecha, Cobro.created_at).all()
    nombres = _nombres(db, [c.registrado_por for c in cobros] + [c.conciliado_por for c in cobros])
    cobrado = sum((dinero(c.importe) for c in cobros), Decimal(0))
    return {**_resumen(inv, [_cobro_out(c, nombres) for c in cobros], cobrado),
            "estado_cobro": None if _estado(inv) in ("draft", "cancelled")
            else estado_de_cobro(inv.total, cobrado, inv.due_date),
            "devolucion": dinero(inv.total) < 0,
            "cobrable": _estado(inv) in COBRABLES and (cobrado > dinero(inv.total) if dinero(inv.total) < 0
                                                       else cobrado < dinero(inv.total))}


def _validar(datos: dict, saldo: Decimal, emitida: Optional[date], codigo_saldo: str) -> tuple[Decimal, date, str]:
    importe = dinero(datos.get("importe"))
    if importe <= 0:
        raise error(422, "cobro_importe_no_valido")
    if importe > saldo:
        raise error(422, codigo_saldo, importe=str(importe), saldo=str(saldo))
    fecha = datos.get("fecha") or timeutil.today()
    if isinstance(fecha, str):
        try:
            fecha = date.fromisoformat(fecha[:10])
        except ValueError:
            raise error(422, "cobro_fecha_no_valida")
    if fecha > timeutil.today() or (emitida and fecha < emitida):
        raise error(422, "cobro_fecha_no_valida")
    medio = datos.get("medio") or "transferencia"
    if medio not in MEDIOS:
        raise error(422, "cobro_medio_no_valido", medio=medio)
    return importe, fecha, medio


def registrar_cobro(db: Session, user, invoice_id: str, datos: dict, *, confirmar: bool = True) -> dict:
    """Apunta un cobro (total o parcial) y recalcula la factura. En una rectificativa, una devolución al cliente:
    el importe llega en positivo y se guarda en negativo."""
    inv = _factura(db, invoice_id, bloquear=True)
    if _estado(inv) not in COBRABLES:
        raise error(409, "cobro_factura_no_cobrable", estado=_estado(inv))
    cobrado = dinero(db.query(func.coalesce(func.sum(Cobro.importe), 0)).filter(Cobro.invoice_id == inv.id).scalar())
    signo = -1 if dinero(inv.total) < 0 else 1
    importe, fecha, medio = _validar(datos, signo * (dinero(inv.total) - cobrado), inv.issue_date, "cobro_supera_saldo")
    importe *= signo
    c = Cobro(organization_id=inv.organization_id, invoice_id=inv.id, fecha=fecha, importe=importe,
              moneda=_moneda(db, inv), medio=medio, referencia=(datos.get("referencia") or None),
              nota=(datos.get("nota") or None), registrado_por=getattr(user, "id", None))
    db.add(c)
    antes = {"estado": _estado(inv), "cobrado": _dinero.a_float(cobrado)}
    recalcular_factura(db, inv)
    audit_log(db, user, "CREATE", "cobros", c.id, inv.number, old_values=antes,
              new_values={"factura": inv.number, "importe": _dinero.a_float(importe), "moneda": c.moneda,
                          "fecha": str(fecha), "medio": medio, "referencia": c.referencia, "estado": _estado(inv),
                          "estado_cobro": inv.estado_cobro, "cobrado": _dinero.a_float(inv.importe_cobrado)},
              organization_id=inv.organization_id)
    if confirmar:
        _confirmar(db)
    return listar_cobros(db, inv.id)


def cobro_de_sistema(db: Session, inv: Invoice, *, medio: str, referencia: Optional[str] = None,
                     fecha: Optional[date] = None, user=None) -> Optional[Cobro]:
    """Cobro por todo lo pendiente cuando la factura se da por pagada sin detalle (marcar pagada, pasarela).

    No confirma: lo hace quien llama (webhook o cambio de estado). Devuelve None si no quedaba nada por cobrar."""
    cobrado = dinero(db.query(func.coalesce(func.sum(Cobro.importe), 0)).filter(Cobro.invoice_id == inv.id).scalar())
    saldo = dinero(inv.total) - cobrado
    if saldo == 0 or (saldo < 0) != (dinero(inv.total) < 0):   # nada por cobrar (ni por devolver)
        recalcular_factura(db, inv)
        return None
    c = Cobro(organization_id=inv.organization_id, invoice_id=inv.id, fecha=fecha or timeutil.today(), importe=saldo,
              moneda=_moneda(db, inv), medio=medio if medio in MEDIOS else "otro", referencia=referencia,
              registrado_por=getattr(user, "id", None))
    db.add(c)
    recalcular_factura(db, inv)
    audit_log(db, user, "CREATE", "cobros", c.id, inv.number,
              new_values={"factura": inv.number, "importe": _dinero.a_float(saldo), "moneda": c.moneda, "medio": c.medio,
                          "referencia": referencia, "automatico": True},
              organization_id=inv.organization_id)
    return c


def _cobro(db: Session, inv: Invoice, cobro_id: str) -> Cobro:
    c = db.query(Cobro).filter(Cobro.id == cobro_id, Cobro.invoice_id == inv.id).first()
    if not c:
        raise error(404, "no_encontrado", que="cobro")
    return c


def conciliar_cobro(db: Session, user, invoice_id: str, cobro_id: str, conciliado: bool = True) -> dict:
    """Marca (o desmarca) el cobro como conciliado con el extracto bancario."""
    inv = _factura(db, invoice_id, bloquear=True)
    c = _cobro(db, inv, cobro_id)
    if c.factura_relacionada_id:
        raise error(409, "cobro_de_rectificativa")
    if bool(c.conciliado) != conciliado:
        c.conciliado = conciliado
        c.conciliado_en = datetime.now(timezone.utc) if conciliado else None
        c.conciliado_por = getattr(user, "id", None) if conciliado else None
        audit_log(db, user, "UPDATE", "cobros", c.id, inv.number, old_values={"conciliado": not conciliado},
                  new_values={"conciliado": conciliado, "importe": _dinero.a_float(c.importe), "fecha": str(c.fecha)},
                  organization_id=inv.organization_id)
        _confirmar(db)
    return listar_cobros(db, inv.id)


def quitar_cobro(db: Session, user, invoice_id: str, cobro_id: str, al_recalcular=None) -> dict:
    """Quita un cobro mal apuntado (nunca uno conciliado) y recalcula la factura.

    `al_recalcular(db, inv, user)`: lo que haya que hacer con la factura ya recalculada antes de auditar (la
    compensación con su rectificativa: `rectificativas_service.quitar_cobro`). Así cobros no importa
    rectificativas, que ya depende de cobros (PENDIENTE 99, `test_ningun_import_dentro_de_una_funcion_esconde_un_ciclo`).
    """
    inv = _factura(db, invoice_id, bloquear=True)
    c = _cobro(db, inv, cobro_id)
    if c.factura_relacionada_id:
        raise error(409, "cobro_de_rectificativa")
    if c.conciliado:
        raise error(409, "cobro_conciliado_no_se_quita")
    antes = {"factura": inv.number, "importe": _dinero.a_float(c.importe), "fecha": str(c.fecha), "medio": c.medio,
             "referencia": c.referencia}
    db.delete(c)
    recalcular_factura(db, inv)
    if al_recalcular:
        al_recalcular(db, inv, user)
    audit_log(db, user, "DELETE", "cobros", cobro_id, inv.number, old_values=antes,
              new_values={"estado": _estado(inv), "estado_cobro": inv.estado_cobro,
                          "cobrado": _dinero.a_float(inv.importe_cobrado)},
              organization_id=inv.organization_id)
    _confirmar(db)
    return listar_cobros(db, inv.id)


# ── Facturas de proveedor: pagos ─────────────────────────────────────────────

def _factura_proveedor(db: Session, sub_id: str, inv_id: str, bloquear: bool = False) -> SubcontractorInvoice:
    q = db.query(SubcontractorInvoice).filter(SubcontractorInvoice.id == inv_id,
                                              SubcontractorInvoice.subcontractor_id == sub_id)
    inv = (_bloquear(q) if bloquear else q).first()
    if not inv:
        raise error(404, "no_encontrado", que="factura")
    return inv


def recalcular_factura_proveedor(db: Session, inv: SubcontractorInvoice) -> None:
    db.flush()
    pagado, ultimo = db.query(func.coalesce(func.sum(Pago.importe), 0), func.max(Pago.fecha)) \
        .filter(Pago.subcontractor_invoice_id == inv.id).one()
    pagado = dinero(pagado)
    inv.importe_pagado = _dinero.a_float(pagado)   # columna Money (float) de la factura de proveedor
    if dinero(inv.total) > 0 and pagado >= dinero(inv.total):
        inv.status, inv.paid_date = "paid", ultimo
    elif inv.status == "paid":
        inv.status, inv.paid_date = "approved", None


def _pago_out(p: Pago, nombres: dict) -> dict:
    return {**_cobro_out(p, nombres)}


def listar_pagos(db: Session, sub_id: str, inv_id: str) -> dict:
    inv = _factura_proveedor(db, sub_id, inv_id)
    pagos = db.query(Pago).filter(Pago.subcontractor_invoice_id == inv.id).order_by(Pago.fecha, Pago.created_at).all()
    nombres = _nombres(db, [p.registrado_por for p in pagos] + [p.conciliado_por for p in pagos])
    pagado = sum((dinero(p.importe) for p in pagos), Decimal(0))
    r = _resumen(inv, [_pago_out(p, nombres) for p in pagos], pagado, "pagos")
    r["pagado"] = r.pop("cobrado")
    r["pagable"] = (inv.status or "") in PAGABLES and pagado < dinero(inv.total)
    return r


def exigir_que_no_pague_quien_aprobo(inv: SubcontractorInvoice, user) -> None:
    """Segregación: quien aprobó la factura del proveedor no la paga (PENDIENTE 175, 25-12-2026)."""
    if user is not None and inv.approved_by and inv.approved_by == getattr(user, "id", None):
        raise error(403, "factura_subcontrata_aprobador_no_paga")


def registrar_pago(db: Session, user, sub_id: str, inv_id: str, datos: dict) -> dict:
    inv = _factura_proveedor(db, sub_id, inv_id, bloquear=True)
    if (inv.status or "received") not in PAGABLES:
        raise error(409, "pago_factura_no_pagable", estado=inv.status or "received")
    if user is not None and inv.created_by and inv.created_by == getattr(user, "id", None):
        raise error(403, "factura_subcontrata_misma_persona")
    exigir_que_no_pague_quien_aprobo(inv, user)
    pagado = dinero(db.query(func.coalesce(func.sum(Pago.importe), 0))
                    .filter(Pago.subcontractor_invoice_id == inv.id).scalar())
    importe, fecha, medio = _validar(datos, dinero(inv.total) - pagado, inv.issue_date, "pago_supera_saldo")
    p = Pago(organization_id=inv.organization_id, subcontractor_invoice_id=inv.id, fecha=fecha, importe=importe,
             moneda=_moneda(db, inv), medio=medio, referencia=(datos.get("referencia") or None),
             nota=(datos.get("nota") or None), registrado_por=getattr(user, "id", None))
    db.add(p)
    antes = {"estado": inv.status, "pagado": _dinero.a_float(pagado)}
    recalcular_factura_proveedor(db, inv)
    audit_log(db, user, "CREATE", "pagos", p.id, inv.invoice_number, old_values=antes,
              new_values={"factura": inv.invoice_number, "importe": _dinero.a_float(importe), "moneda": p.moneda,
                          "fecha": str(fecha), "medio": medio, "referencia": p.referencia, "estado": inv.status,
                          "pagado": inv.importe_pagado},
              organization_id=inv.organization_id)
    _confirmar(db)
    return listar_pagos(db, sub_id, inv_id)


def _pago(db: Session, inv: SubcontractorInvoice, pago_id: str) -> Pago:
    p = db.query(Pago).filter(Pago.id == pago_id, Pago.subcontractor_invoice_id == inv.id).first()
    if not p:
        raise error(404, "no_encontrado", que="pago")
    return p


def conciliar_pago(db: Session, user, sub_id: str, inv_id: str, pago_id: str, conciliado: bool = True) -> dict:
    inv = _factura_proveedor(db, sub_id, inv_id, bloquear=True)
    p = _pago(db, inv, pago_id)
    if bool(p.conciliado) != conciliado:
        p.conciliado = conciliado
        p.conciliado_en = datetime.now(timezone.utc) if conciliado else None
        p.conciliado_por = getattr(user, "id", None) if conciliado else None
        audit_log(db, user, "UPDATE", "pagos", p.id, inv.invoice_number, old_values={"conciliado": not conciliado},
                  new_values={"conciliado": conciliado, "importe": _dinero.a_float(p.importe), "fecha": str(p.fecha)},
                  organization_id=inv.organization_id)
        _confirmar(db)
    return listar_pagos(db, sub_id, inv_id)


def quitar_pago(db: Session, user, sub_id: str, inv_id: str, pago_id: str) -> dict:
    inv = _factura_proveedor(db, sub_id, inv_id, bloquear=True)
    p = _pago(db, inv, pago_id)
    if p.conciliado:
        raise error(409, "cobro_conciliado_no_se_quita")
    antes = {"factura": inv.invoice_number, "importe": _dinero.a_float(p.importe), "fecha": str(p.fecha), "medio": p.medio}
    db.delete(p)
    recalcular_factura_proveedor(db, inv)
    audit_log(db, user, "DELETE", "pagos", pago_id, inv.invoice_number, old_values=antes,
              new_values={"estado": inv.status, "pagado": inv.importe_pagado}, organization_id=inv.organization_id)
    _confirmar(db)
    return listar_pagos(db, sub_id, inv_id)


def _confirmar(db: Session) -> None:
    # import tardío: ciclo con app.services.billing_reports_service.facturas
    from app.services.billing_reports_service.facturas import _commit_financiero
    _commit_financiero(db)
