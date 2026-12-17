"""Facturas del cliente en el portal (PENDIENTE 76, bloque 2; docs/portal/PORTAL_DE_VALOR.md §5).

Solo con `can_view_budget` y solo facturas emitidas (enviada, vencida, pagada) de la empresa cliente o de sus
proyectos visibles, como el listado de siempre (`client_portal_service.facturas`). Añade:

- **estado de cobro**: pagada, vencida (con días) o pendiente, y si hay un pago online en curso;
- **resumen**: pendiente, vencido y pagado en el año, en la moneda de cada factura;
- **previsión**: los hitos de facturación de sus proyectos aún sin facturar (`billing_amount`, fecha prevista);
- **descarga** del PDF de siempre (`invoice_pdf.pdf_de_factura`, con la marca de la empresa);
- **pago online** con la pasarela configurada (`pasarelas.py`); cada intento es un `PAG-` (`portal_pagos`) y el rastro
  va a la cadena HMAC. La factura solo pasa a pagada cuando la pasarela lo confirma (webhook de Stripe o el doble).

En pantalla, la factura se identifica por su número (único por empresa), nunca por su id.
"""
from __future__ import annotations

from app.core.codigos_de_error import error
from app.services.portal_valor import comun

_EMITIDAS = ("sent", "overdue", "paid")
_FACTURADO = ("invoiced", "paid")


def _consulta(db, cliente):
    from sqlalchemy import or_
    from app.models.billing_reports import Invoice, InvoiceStatus
    comun.exigir(cliente, "can_view_budget")
    client_id = comun.cliente_de(db, cliente)
    proyectos = cliente.get_project_ids() or [""]
    return db.query(Invoice).filter(
        Invoice.organization_id == cliente.organization_id,
        Invoice.status.in_([InvoiceStatus(s) for s in _EMITIDAS]),
        or_(Invoice.client_id == client_id, Invoice.project_id.in_(proyectos)))


def _estado_de_cobro(inv, hoy) -> tuple[str, int]:
    estado = getattr(inv.status, "value", inv.status)
    if estado == "paid":   # saldada entre la original y su rectificativa: el cliente no ha «pagado» nada
        if (inv.total or 0) < 0:
            return "saldada", 0
        return ("rectificada" if (inv.importe_rectificado or 0) >= (inv.total or 0) > 0 else "pagada"), 0
    if (inv.total or 0) < 0:   # rectificativa con dinero por devolver al cliente
        return "por_devolver", 0
    if estado == "overdue" or (inv.due_date and inv.due_date < hoy):
        return "vencida", (hoy - inv.due_date).days if inv.due_date else 0
    return "pendiente", 0


def _ver(inv, hoy, proyectos: dict, en_curso: set) -> dict:
    from app.services.cobros_service import por_cobrar
    cobro, dias = _estado_de_cobro(inv, hoy)
    return {"numero": inv.number, "proyecto": proyectos.get(inv.project_id), "total": comun.num(inv.total),
            "impuestos": comun.num(inv.tax_amount), "base": comun.num(inv.subtotal), "moneda": inv.currency,
            "emitida": comun.iso(inv.issue_date), "vence": comun.iso(inv.due_date), "pagada": comun.iso(inv.paid_date),
            "cobro": cobro, "dias_vencida": dias, "por_cobrar": comun.num(por_cobrar(inv)),
            "rectifica": inv.rectificada.number if inv.rectificada else None, "pago_en_curso": inv.id in en_curso}


def _prevision(db, cliente, client_id: str) -> list[dict]:
    from app.models.financial import ProjectMilestone as H
    from app.models.project import Project
    proyectos = [p for (p,) in db.query(Project.id).filter(Project.organization_id == cliente.organization_id,
                                                          Project.client_id == client_id)]
    proyectos = [p for p in proyectos if p in set(cliente.get_project_ids() or [])] or proyectos
    if not proyectos:
        return []
    filas = (db.query(H, Project.code, Project.name, Project.currency).join(Project, Project.id == H.project_id)
             .filter(H.organization_id == cliente.organization_id, H.project_id.in_(proyectos),
                     H.is_active.isnot(False), H.billing_amount.isnot(None), H.billing_amount > 0,
                     ~H.billing_status.in_(_FACTURADO))
             .order_by(H.due_date).limit(50).all())
    return [{"hito": h.name, "proyecto": {"codigo": c, "nombre": n}, "importe": comun.num(h.billing_amount),
             "moneda": m, "fecha": comun.iso(h.due_date), "cumplido": bool(h.is_completed)} for h, c, n, m in filas]


def listar(db, cliente) -> dict:
    from sqlalchemy.orm import joinedload
    from app.models.billing_reports import Invoice
    from app.models.portal_valor import PagoDelPortal as P
    from app.services.portal_valor import pasarelas
    facturas = _consulta(db, cliente).options(joinedload(Invoice.rectificada)).order_by(Invoice.issue_date.desc()).limit(200).all()
    hoy = comun.hoy()
    proyectos = comun.nombres_de_proyectos(db, cliente.organization_id, [f.project_id for f in facturas])
    en_curso = {i for (i,) in db.query(P.invoice_id).filter(P.organization_id == cliente.organization_id,
                                                            P.invoice_id.in_([f.id for f in facturas] or [""]),
                                                            P.estado == "iniciado")}
    filas = [_ver(f, hoy, proyectos, en_curso) for f in facturas]
    resumen: dict = {}
    for f in filas:
        r = resumen.setdefault(f["moneda"] or "", {"moneda": f["moneda"], "pendiente": 0.0, "vencido": 0.0,
                                                    "pagado_anio": 0.0})
        if f["cobro"] in ("pagada", "rectificada", "saldada"):   # entre original y rectificativa, el neto
            if (f["pagada"] or "")[:4] == str(hoy.year):
                r["pagado_anio"] += f["total"] or 0
        else:
            r["pendiente"] += f["por_cobrar"] or 0
            if f["cobro"] == "vencida":
                r["vencido"] += f["por_cobrar"] or 0
    pasarela = pasarelas.elegida(db, cliente.organization_id)
    return {"facturas": filas, "resumen": list(resumen.values()),
            "prevision": _prevision(db, cliente, comun.cliente_de(db, cliente)),
            "pago_online": pasarela is not None, "pasarela": pasarela.clave if pasarela else None}


def _factura(db, cliente, numero: str):
    from app.models.billing_reports import Invoice
    inv = _consulta(db, cliente).filter(Invoice.number == numero).first()
    if inv is None:
        raise error(404, "no_encontrado", que="factura")
    return inv


def pdf(db, cliente, numero: str) -> tuple[bytes, str]:
    from app.core.config import settings
    from app.services import invoice_pdf
    from app.services._pdf_marca import PALETA_DE_FACTURA, marca_de_organizacion
    inv = _factura(db, cliente, numero)
    marca = marca_de_organizacion(db, cliente.organization_id, base=PALETA_DE_FACTURA,
                                  nombre_por_defecto=settings.PROJECT_NAME)
    contenido = invoice_pdf.pdf_de_factura(db, inv, org_id=cliente.organization_id, company_name=marca.nombre,
                                           paleta=marca.paleta)
    comun.auditar_cliente(db, cliente, "export", "invoice", inv.id, inv.number, {"formato": "pdf"})
    db.commit()
    return contenido, (inv.number or "factura").replace("/", "-").replace(" ", "_")


def pagar(db, cliente, numero: str) -> dict:
    """Abre un pago online de la factura con la pasarela configurada; devuelve la URL a la que ir."""
    from app.core.config import settings
    from app.models.portal_valor import PagoDelPortal as P
    from app.services.portal_valor import pasarelas
    inv = _factura(db, cliente, numero)
    if getattr(inv.status, "value", inv.status) == "paid":
        raise error(409, "factura_ya_pagada")
    from app.services.cobros_service import por_cobrar
    if por_cobrar(inv) <= 0:
        raise error(409, "factura_sin_nada_por_cobrar")
    pasarela = pasarelas.elegida(db, cliente.organization_id)
    if pasarela is None:
        raise error(501, "portal_sin_pasarela")
    pago = P(organization_id=cliente.organization_id, codigo=comun.codigo_nuevo(db, "portal_pago",
                                                                               cliente.organization_id),
             client_id=comun.cliente_de(db, cliente), invoice_id=inv.id, client_user_id=cliente.id,
             pasarela=pasarela.clave, importe=por_cobrar(inv), moneda=inv.currency, estado="iniciado")
    db.add(pago)
    db.flush()
    volver = f"{settings.FRONTEND_URL.rstrip('/')}/portal?seccion=invoices"
    pago.url_pago = pasarela.iniciar(db, inv, pago, volver=volver)
    comun.auditar_cliente(db, cliente, "create", "portal_pago", pago.id, pago.codigo,
                          {"factura": inv.number, "pasarela": pasarela.clave, "importe": comun.num(pago.importe)})
    db.commit()
    return {"codigo": pago.codigo, "url": pago.url_pago, "pasarela": pasarela.clave}


def cobro_confirmado(db, inv) -> None:
    """La pasarela (webhook de Stripe) confirmó el cobro: cierra los pagos del portal en curso. No confirma."""
    from app.models.portal_valor import PagoDelPortal as P
    for pago in db.query(P).filter(P.organization_id == inv.organization_id, P.invoice_id == inv.id,
                                   P.estado == "iniciado"):
        pago.estado, pago.completado_at = "completado", comun.ahora()


def confirmar_doble(db, cliente, codigo: str) -> dict:
    """Confirma un pago del doble de pruebas (sin dinero). Rechazado si el doble no está disponible."""
    from app.models.billing_reports import Invoice
    from app.models.portal_valor import PagoDelPortal as P
    from app.services.portal_valor import pasarelas
    if not pasarelas.PASARELAS["doble"].disponible(db, cliente.organization_id):
        raise error(403, "portal_pasarela_de_pruebas")
    pago = db.query(P).filter(P.organization_id == cliente.organization_id, P.codigo == codigo,
                              P.client_user_id == cliente.id, P.pasarela == "doble").first()
    if pago is None:
        raise error(404, "no_encontrado", que="factura")
    if pago.estado != "iniciado":
        raise error(409, "estado_no_valido_valor", estado=pago.estado)
    inv = db.query(Invoice).filter(Invoice.organization_id == cliente.organization_id,
                                   Invoice.id == pago.invoice_id).first()
    pago.estado, pago.completado_at = "completado", comun.ahora()
    if inv is not None and getattr(inv.status, "value", inv.status) != "paid":
        # El cobro se apunta como los de la pasarela real (P74): cobro por el saldo y factura recalculada.
        from app.services.cobros_service import cobro_de_sistema
        cobro_de_sistema(db, inv, medio="pasarela", referencia=pago.codigo)
    comun.auditar_cliente(db, cliente, "pay", "portal_pago", pago.id, pago.codigo,
                          {"factura": inv.number if inv else None, "pasarela": "doble", "estado": "completado"})
    db.commit()
    return {"codigo": pago.codigo, "estado": pago.estado, "factura": inv.number if inv else None}
