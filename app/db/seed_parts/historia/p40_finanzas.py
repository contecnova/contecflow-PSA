"""Historia · finanzas: 10 años de facturación, cobros, proveedores, pagos, gastos y cierres.

- Facturas emitidas que salen de lo trabajado: por horas (lo imputado facturable de cada
  mes × tarifa del proyecto, y las imputaciones quedan enlazadas a su factura), por hitos
  (precio cerrado) y cuotas mensuales (mantenimientos), con sus cobros (`cobros`, PENDIENTE 74): a tiempo,
  tarde, en dos plazos, parciales, impagadas en reclamación y anuladas; conciliados con el banco salvo los
  últimos días. Lo cobrado y el estado de cobro quedan en la factura (`importe_cobrado`, `estado_cobro`).
- Proveedores y subcontratas con contrato, tarifas, asignación a proyectos y sus facturas
  recibidas, aprobadas y PAGADAS (o rechazadas), con sus pagos (`pagos`; algunas aprobadas, pagadas en parte).
- Gastos de las personas agrupados en notas por viaje, dentro y fuera de política (resumen
  del motor de políticas en `policy_flags`), con reparto entre proyectos y reembolso.
- Presupuestos anuales por departamento (con partidas y reparto mensual) y de proyecto,
  campañas de presupuesto, tipos de cambio mensuales, cuotas recurrentes, cargos internos
  (showback/chargeback/intercompañía) y cierres mensuales de periodo con alguna reapertura.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import bindparam, select, update

from app.db.seed_parts.historia._util_b import M, Recuento, fin_de_mes, ipc, js, meses, plantilla, usuario_admin, utc
import uuid
from app.models.cierre_de_periodos import AMBITOS
from decimal import Decimal
from sqlalchemy import func

ORDEN = 40

CAMBIO_BASE = {"USD": 1.06, "GBP": 0.86, "MXN": 19.8}
CATEGORIAS = [("travel", 30, 60, 450), ("accommodation", 22, 70, 260), ("meals", 35, 12, 95),
              ("software", 4, 20, 400), ("hardware", 3, 40, 900), ("training", 4, 90, 1200), ("other", 2, 10, 150)]
CIUDADES = [("ES", "Madrid"), ("ES", "Barcelona"), ("ES", "Valencia"), ("ES", "Sevilla"), ("ES", "Bilbao"),
            ("PT", "Lisboa"), ("FR", "Paris"), ("DE", "Berlin"), ("GB", "London"), ("MX", "Ciudad de México")]
PROVEEDORES = ["Nube Sistemas", "Código Norte", "QA Factory", "Datos y Modelos", "Seguridad Perimetral", "UX Estudio",
               "Infra 24x7", "Traducciones Técnicas", "Formación Avanzada", "Mobile Lab", "Integra Consultores",
               "Soporte Atlántico"]


def sembrar(db, ctx) -> dict[str, int]:
    Inv = M("invoices")
    if db.execute(select(Inv.id).where(Inv.organization_id == ctx.org_id, Inv.number.like("FV-%")).limit(1)).first():
        return {}
    r = Recuento(db, ctx)
    personas = plantilla(db, ctx)
    admin = usuario_admin(db, ctx)
    _cambios(ctx, r)
    _Facturacion(db, ctx, r, admin).sembrar()
    _proveedores(db, ctx, r, personas)
    _gastos(db, ctx, r, personas)
    _presupuestos(db, ctx, r, personas)
    _cargos_internos(db, ctx, r, admin)
    _cierres(db, ctx, r, admin)
    return r.filas


def _cambios(ctx, r: Recuento) -> None:
    rng, filas = ctx.rng, []
    tipo = dict(CAMBIO_BASE)
    for m in meses(ctx.inicio, ctx.hoy):
        for moneda in tipo:
            tipo[moneda] = round(tipo[moneda] * rng.uniform(0.985, 1.016), 4)
            filas.append({"from_currency": "EUR", "to_currency": moneda, "rate": tipo[moneda], "effective_date": m,
                          "source": "BCE (demo)", "created_at": utc(m)})
    r.insertar(M("exchange_rates"), filas)


class _Facturacion:
    def __init__(self, db, ctx, r: Recuento, admin):
        self.db, self.ctx, self.r, self.rng = db, ctx, r, ctx.rng
        self.admin_id = admin.id if admin else None
        self.facturas: list[dict] = []
        self.lineas: list[dict] = []
        self.enlaces: list[dict] = []
        self.hitos: list[dict] = []
        self.cobros: list[dict] = []
        P, C = M("projects"), M("clients")
        self.proyectos = {p.id: p for p in db.execute(
            select(P.id, P.code, P.name, P.client_id, P.client_name, P.billing_type, P.billing_rate, P.retainer_amount,
                   P.start_date, P.end_date_real, P.end_date_planned, P.status, P.project_type, C.tax_id, C.address,
                   C.email, C.payment_terms, C.country)
            .outerjoin(C, C.id == P.client_id).where(P.organization_id == ctx.org_id, P.is_billable.is_(True)))}

    def sembrar(self) -> None:
        self._por_horas()
        self._por_hitos()
        self._cuotas()
        self.r.insertar(M("invoices"), self.facturas)
        self.r.insertar(M("invoice_lines"), self.lineas)
        self.r.insertar(M("cobros"), self.cobros)
        self._enlazar()
        self._recurrentes()

    def _por_horas(self) -> None:
        I = M("imputations")
        mes = func.date_trunc("month", I.date)
        filas = self.db.execute(select(I.project_id, mes.label("mes"), func.sum(I.hours).label("horas"))
                                .where(I.organization_id == self.ctx.org_id, I.is_billable.is_(True))
                                .group_by(I.project_id, mes)).all()
        for f in filas:
            p = self.proyectos.get(f.project_id)
            if p is None or p.billing_type != "time_material":
                continue
            inicio = f.mes.date() if hasattr(f.mes, "date") else f.mes
            fid = self._factura(p, fin_de_mes(inicio) + timedelta(days=1), float(f.horas) * float(p.billing_rate or 60),
                                inicio, fin_de_mes(inicio))
            if fid:
                self._linea(fid, f"Servicios profesionales {inicio:%m/%Y}", float(f.horas), "horas", float(p.billing_rate or 60),
                            "imputations")
                self.enlaces.append({"p": f.project_id, "a": inicio, "b": fin_de_mes(inicio), "f": fid})

    def _por_hitos(self) -> None:
        H = M("project_milestones")
        for h in self.db.execute(select(H.id, H.project_id, H.name, H.billing_amount, H.billed_at)
                                 .where(H.organization_id == self.ctx.org_id, H.is_billed.is_(True))):
            p = self.proyectos.get(h.project_id)
            if p is None or not h.billing_amount:
                continue
            fid = self._factura(p, h.billed_at, float(h.billing_amount), h.billed_at, h.billed_at)
            if fid:
                self._linea(fid, f"Hito: {h.name}", 1.0, "hito", float(h.billing_amount), "milestone")
                self.hitos.append({"h": h.id, "f": fid})

    def _cuotas(self) -> None:
        for p in self.proyectos.values():
            if p.billing_type != "recurring_retainer" or not p.retainer_amount or p.status == "planning":
                continue
            fin = min(p.end_date_real or p.end_date_planned or self.ctx.hoy, self.ctx.hoy)
            for m in meses(p.start_date, fin):
                cuota = float(p.retainer_amount) * ipc(m.year, p.start_date.year)
                fid = self._factura(p, m, cuota, m, fin_de_mes(m))
                if fid:
                    self._linea(fid, f"Cuota de mantenimiento {m:%m/%Y}", 1.0, "mes", cuota, "retainer")

    def _cobro(self, emitida: date, vence: date) -> tuple[str, date | None, str | None, list]:
        """(estado, fecha de cobro, nota interna, cobros [(fecha, fracción o None = el resto)]) según cómo pagó."""
        rng, hoy = self.rng, self.ctx.hoy
        abierta = "overdue" if vence < hoy else "sent"
        suerte = rng.random()
        if suerte < 0.02:
            return "cancelled", None, "Anulada antes de cobrarse: emitida por error", []
        if suerte < 0.72:
            pago = vence + timedelta(days=rng.randint(-10, 5))
        elif suerte < 0.90:
            pago = vence + timedelta(days=rng.randint(15, 120))
        elif suerte < 0.97:   # cobro parcial: una parte y el resto pendiente
            cuando = max(emitida, min(vence + timedelta(days=10), hoy))
            return abierta, None, None, [(cuando, rng.choice((30, 50, 60, 80)) / 100)]
        else:
            return abierta, None, "Impagada: en reclamación (aviso de insolvencia)", []
        pago = max(pago, emitida)
        if pago > hoy:
            return abierta, None, None, []
        if rng.random() < 0.12 and (pago - emitida).days > 10:   # en dos plazos
            return "paid", pago, None, [(emitida + (pago - emitida) / 2, 0.5), (pago, None)]
        return "paid", pago, None, [(pago, None)]

    def _cobros(self, fid: str, numero: str, total: float, plazos: list, domiciliada: bool) -> float:
        """Filas de `cobros` de la factura; devuelve lo cobrado."""
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.cobros_service import dinero
        rng, hoy = self.rng, self.ctx.hoy
        cobrado = Decimal(0)
        for fecha, fraccion in plazos:
            importe = dinero(total) - cobrado if fraccion is None else dinero(total * fraccion)
            if importe <= 0:
                continue
            cobrado += importe
            conciliado = fecha < hoy - timedelta(days=5) and rng.random() < 0.97
            self.cobros.append({
                "invoice_id": fid, "fecha": fecha, "importe": importe, "moneda": "EUR",
                "medio": "domiciliacion" if domiciliada else rng.choice(("transferencia",) * 9 + ("tarjeta",)),
                "referencia": f"{'ADEUDO' if domiciliada else 'TRF'} {fecha:%Y%m%d} {numero}",
                "conciliado": conciliado, "conciliado_en": utc(fecha + timedelta(days=2)) if conciliado else None,
                "conciliado_por": self.admin_id if conciliado else None, "registrado_por": self.admin_id,
                "created_at": utc(fecha)})
        return float(cobrado)

    def _factura(self, p, emitida: date, base: float, desde: date, hasta: date) -> str | None:
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.cobros_service import estado_de_cobro
        if emitida is None or base <= 0:
            return None
        hoy = self.ctx.hoy
        dias = int("".join(c for c in (p.payment_terms or "30") if c.isdigit()) or 30)
        vence = emitida + timedelta(days=dias)
        estado, pagada, nota, plazos = ("draft", None, None, []) if emitida > hoy - timedelta(days=3) \
            else self._cobro(emitida, vence)
        iva = 21.0 if (p.country or "ES") == "ES" else (23.0 if p.country == "PT" else 0.0)
        anio = emitida.year
        fid = str(uuid.uuid4())
        numero = f"FV-{anio}-{self.ctx.siguiente('fv' + str(anio)):05d}"
        total = round(base * (1 + iva / 100), 2)
        cobrado = self._cobros(fid, numero, total, plazos, p.billing_type == "recurring_retainer")
        self.facturas.append({
            "importe_cobrado": cobrado,
            "estado_cobro": None if estado in ("draft", "cancelled") else estado_de_cobro(total, cobrado, vence, hoy),
            "id": fid, "number": numero, "project_id": p.id,
            "client_id": p.client_id, "client_name": p.client_name, "client_address": p.address, "client_vat": p.tax_id,
            "client_email": p.email, "subtotal": round(base, 2), "tax_rate": iva, "tax_amount": round(base * iva / 100, 2),
            "total": total, "currency": "EUR", "issue_date": emitida, "due_date": vence,
            "paid_date": pagada, "status": estado, "internal_notes": nota, "period_from": desde, "period_to": hasta,
            "client_approval_status": "approved" if estado in ("paid", "sent", "overdue") else None,
            "po_reference": f"PO-{p.code[4:]}" if self.rng.random() < 0.4 else None, "created_by": self.admin_id,
            "created_at": utc(emitida), "updated_at": utc(min(pagada or hoy, hoy))})
        return fid

    def _linea(self, fid: str, texto: str, cantidad: float, unidad: str, precio: float, origen: str) -> None:
        self.lineas.append({"invoice_id": fid, "order": 0, "description": texto, "quantity": round(cantidad, 2), "unit": unidad,
                            "unit_price": round(precio if unidad == "horas" else precio, 2), "discount_pct": 0.0,
                            "amount": round(cantidad * precio, 2), "source_type": origen})

    def _enlazar(self) -> None:
        I, H = M("imputations").__table__, M("project_milestones").__table__
        if self.enlaces:
            self.db.execute(update(I).where(I.c.project_id == bindparam("p"), I.c.date >= bindparam("a"),
                                            I.c.date <= bindparam("b"), I.c.is_billable.is_(True))
                            .values(invoiced_invoice_id=bindparam("f"), is_invoiced=True)
                            .execution_options(synchronize_session=False), self.enlaces)
        if self.hitos:
            self.db.execute(update(H).where(H.c.id == bindparam("h")).values(invoice_id=bindparam("f")), self.hitos)

    def _recurrentes(self) -> None:
        filas = []
        for p in self.proyectos.values():
            if p.billing_type == "recurring_retainer" and p.retainer_amount and p.status in ("active", "on_hold"):
                filas.append({"name": f"Cuota {p.code}", "project_id": p.id, "frequency": "monthly",
                              "next_date": fin_de_mes(self.ctx.hoy) + timedelta(days=1), "end_date": p.end_date_planned,
                              "is_active": True, "client_name": p.client_name, "client_email": p.email, "client_vat": p.tax_id,
                              "amount": float(p.retainer_amount), "tax_rate": 21.0, "currency": "EUR",
                              "description": "Cuota mensual de mantenimiento", "payment_terms_days": 30,
                              "last_generated_at": utc(self.ctx.hoy.replace(day=1)), "total_generated":
                              len(list(meses(p.start_date, self.ctx.hoy))), "created_by": self.admin_id,
                              "created_at": utc(p.start_date)})
        self.r.insertar(M("recurring_invoices"), filas)


def _proveedores(db, ctx, r: Recuento, personas) -> None:
    rng = ctx.rng
    P = M("projects")
    proyectos = db.execute(select(P.id, P.start_date, P.end_date_real, P.end_date_planned, P.status, P.code)
                           .where(P.organization_id == ctx.org_id, P.is_billable.is_(True),
                                  P.status != "planning")).all()
    compras = [p for p in personas if p.departamento == "Finanzas"] or personas
    subs, contratos, tarifas, asign, facturas = [], [], [], [], []
    for n, nombre in enumerate(PROVEEDORES, start=1):
        alta = ctx.fecha(ctx.inicio, ctx.hoy - timedelta(days=400))
        baja = alta + timedelta(days=rng.randint(900, 3000))
        vivo = baja > ctx.hoy
        sid = _id()
        subs.append({"id": sid, "code": f"PRV-{n:04d}", "name": f"{nombre} S.L.", "company": f"{nombre} S.L.",
                     "email": f"administracion@{ctx.usuario_de(nombre)}.example.com", "country": "ES",
                     "vat_number": f"ESB{rng.randint(10000000, 99999999)}", "currency": "EUR", "is_active": vivo,
                     "kind": "company", "engagement_modes": ["staff_augmentation"] if n % 2 else ["outsourcing"],
                     "lifecycle_status": "active" if vivo else "offboarded", "roles": ["subcontrata"],
                     "internal_owner_id": rng.choice(compras).id, "legal_name": f"{nombre} Sociedad Limitada",
                     "risk_level": rng.choice(["low", "medium", "high"]), "offboarded_at": None if vivo else baja,
                     "offboarding_reason": None if vivo else "Fin de la relación comercial",
                     "created_at": utc(alta)})
        cid = _id()
        contratos.append({"id": cid, "subcontractor_id": sid, "code": f"CPR-{alta.year}-{n:03d}",
                          "title": f"Contrato marco con {nombre}", "contract_type": "framework",
                          "status": "active" if vivo else "terminated", "start_date": alta, "end_date": baja,
                          "auto_renew": vivo, "notice_days": 60, "currency": "EUR", "payment_terms_days": 60,
                          "internal_owner_id": rng.choice(compras).id, "terminated_at": None if vivo else baja,
                          "created_at": utc(alta)})
        tid = _id()
        coste = round(rng.uniform(32, 55), 2)
        tarifas.append({"id": tid, "subcontractor_id": sid, "description": "Perfil técnico estándar", "cost_rate": coste,
                        "sell_rate": round(coste * 1.35, 2), "currency": "EUR", "is_active": vivo, "valid_from": alta})
        candidatos = [p for p in proyectos if alta <= p.start_date <= baja] or proyectos[:3]
        for p in rng.sample(candidatos, min(len(candidatos), rng.randint(2, 6))):
            _asignacion(ctx, sid, cid, tid, coste, p, asign, facturas)
    for tabla, filas in (("subcontractors", subs), ("supplier_contracts", contratos), ("subcontractor_rates", tarifas),
                         ("subcontractor_assignments", asign)):
        r.insertar(M(tabla), filas)
    _pagos(ctx, r, facturas, rng.choice(compras).id)


def _pagos(ctx, r: Recuento, facturas: list[dict], tesoreria: str) -> None:
    """Facturas de proveedor con sus pagos (`pagos`): las pagadas, por su total (alguna en dos veces); de las
    aprobadas y vencidas, algunas pagadas en parte. Conciliados con el banco salvo los últimos días."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.cobros_service import dinero
    rng, hoy = ctx.rng, ctx.hoy
    plazos = []
    for f in facturas:
        total = dinero(f["total"])
        if f["status"] == "paid":
            if rng.random() < 0.1 and (f["paid_date"] - f["issue_date"]).days > 10:
                mitad = dinero(total / 2)
                plazos.append([(f["issue_date"] + (f["paid_date"] - f["issue_date"]) / 2, mitad),
                               (f["paid_date"], total - mitad)])
            else:
                plazos.append([(f["paid_date"], total)])
        elif f["status"] == "approved" and f["due_date"] < hoy and rng.random() < 0.3:
            plazos.append([(min(f["due_date"], hoy), dinero(float(f["total"]) * rng.choice((0.3, 0.5))))])
        else:
            plazos.append([])
        f["importe_pagado"] = float(sum((i for _d, i in plazos[-1]), dinero(0)))
    ids = r.insertar(M("subcontractor_invoices"), facturas)
    filas = []
    for fid, lista, f in zip(ids, plazos, facturas, strict=True):
        for fecha, importe in lista:
            fecha = min(max(fecha, f["issue_date"]), hoy)
            conciliado = fecha < hoy - timedelta(days=5) and rng.random() < 0.97
            filas.append({"subcontractor_invoice_id": fid, "fecha": fecha, "importe": importe, "moneda": "EUR",
                          "medio": "transferencia", "referencia": f"TRF {fecha:%Y%m%d} {f['invoice_number']}"[:120],
                          "conciliado": conciliado, "conciliado_en": utc(fecha + timedelta(days=2)) if conciliado else None,
                          "conciliado_por": tesoreria if conciliado else None, "registrado_por": tesoreria,
                          "created_at": utc(fecha)})
    r.insertar(M("pagos"), filas)


def _id() -> str:
    return str(uuid.uuid4())


def _asignacion(ctx, sid, cid, tid, coste, p, asign, facturas) -> None:
    rng = ctx.rng
    fin = min(p.end_date_real or p.end_date_planned or ctx.hoy, ctx.hoy)
    horas = float(rng.choice((160, 320, 480, 800)))
    aid = _id()
    asign.append({"id": aid, "subcontractor_id": sid, "project_id": p.id, "rate_id": tid,
                  "po_number": f"PC-{p.code[4:]}-{len(asign) + 1}", "po_amount": round(horas * coste, 2),
                  "hours_contracted": horas, "hours_logged": horas * rng.uniform(0.5, 1.0), "start_date": p.start_date,
                  "end_date": fin, "is_active": p.status in ("active", "on_hold"), "consumption_alert_pct": 80.0,
                  "created_at": utc(p.start_date)})
    for m in meses(p.start_date, fin):
        emitida = fin_de_mes(m)
        if emitida > ctx.hoy:
            break
        importe = round(horas / max(1, len(list(meses(p.start_date, fin)))) * coste, 2)
        vence = emitida + timedelta(days=60)
        estado = rng.choices(["paid", "approved", "rejected"], weights=[90, 6, 4])[0]
        if vence > ctx.hoy:
            estado = rng.choice(["received", "approved"])
        facturas.append({"subcontractor_id": sid, "assignment_id": aid, "contract_id": cid,
                         "invoice_number": f"{p.code[4:]}/{m:%y%m}-{len(facturas) + 1}", "issue_date": emitida,
                         "due_date": vence, "amount": importe, "tax_pct": 21.0, "total": round(importe * 1.21, 2),
                         "currency": "EUR", "status": estado,
                         "paid_date": min(vence + timedelta(days=rng.randint(-5, 20)), ctx.hoy) if estado == "paid" else None,
                         "description": f"Servicios {m:%m/%Y} en {p.code}",
                         "approved_at": utc(emitida + timedelta(days=10)) if estado in ("paid", "approved") else None,
                         "created_at": utc(emitida)})


def _gastos(db, ctx, r: Recuento, personas) -> None:
    rng = ctx.rng
    PM = M("project_members")
    proyectos = defaultdict(list)
    for u, pid, a, b in db.execute(select(PM.user_id, PM.project_id, PM.start_date, PM.end_date)
                                   .where(PM.organization_id == ctx.org_id)):
        proyectos[u].append((a, b or ctx.hoy, pid))
    gastos, repartos = [], []
    viajeros = [p for p in personas if p.departamento not in ("RRHH", "Finanzas", "Legal y Compliance")]
    for p in viajeros:
        for anio in range(max(p.alta, ctx.inicio).year, (p.baja or ctx.hoy).year + 1):
            for _ in range(rng.randint(0, 3)):
                _viaje(ctx, p, anio, proyectos.get(p.id, []), gastos, repartos)
    ids = r.insertar(M("expenses"), gastos)
    for rep in repartos:
        rep["expense_id"] = ids[rep.pop("_n")]
    r.insertar(M("expense_allocations"), repartos)


def _viaje(ctx, p, anio, proyectos, gastos, repartos) -> None:
    rng = ctx.rng
    ini = ctx.fecha(max(date(anio, 1, 1), p.alta, ctx.inicio), min(date(anio, 12, 31), p.baja or ctx.hoy, ctx.hoy))
    pais, ciudad = rng.choice(CIUDADES)
    activos = [x for x in proyectos if x[0] <= ini <= x[1]]
    proyecto = rng.choice(activos)[2] if activos else None
    nota = f"Viaje {ciudad} {ini:%m/%Y}"
    for _ in range(rng.randint(2, 6)):
        cat, _peso, minimo, maximo = rng.choices(CATEGORIAS, weights=[c[1] for c in CATEGORIAS])[0]
        importe = round(rng.uniform(minimo, maximo) * ipc(anio, ctx.inicio.year), 2)
        fuera = rng.random() < 0.12
        estado = _estado_gasto(rng, ini, ctx.hoy, fuera)
        n = len(gastos)
        gastos.append({
            "code": f"GTO-{anio}-{ctx.siguiente('gto' + str(anio)):05d}", "user_id": p.id, "project_id": proyecto,
            "category": cat, "description": f"{_texto_gasto(cat)} · {ciudad}", "amount": importe, "currency": "EUR",
            "expense_date": ini, "country": pais, "city": ciudad, "trip": nota, "is_billable": bool(proyecto) and rng.random() < 0.6,
            "receipt_name": f"justificante_{ini:%Y%m%d}_{n}.pdf", "status": estado,
            "submitted_at": utc(ini + timedelta(days=3)) if estado != "draft" else None,
            "reviewed_by": p.manager_id if estado in ("approved", "rejected", "reimbursed") else None,
            "reviewed_at": utc(ini + timedelta(days=6)) if estado in ("approved", "rejected", "reimbursed") else None,
            "rejection_reason": "Supera el límite de la política sin justificación" if estado == "rejected" else None,
            "reimbursed_at": utc(fin_de_mes(ini + timedelta(days=10))) if estado == "reimbursed" else None,
            "km": float(rng.randint(40, 600)) if cat == "travel" and rng.random() < 0.3 else None,
            "attendees": rng.randint(2, 6) if cat == "meals" and rng.random() < 0.3 else None,
            "policy_flags": js(_politica(cat, importe)) if fuera and estado != "draft" else None,
            "notes": "Fuera de política: aprobado por excepción" if fuera and estado in ("approved", "reimbursed") else None,
            "is_active": True, "created_at": utc(ini)})
        if proyecto and len(activos) > 1 and rng.random() < 0.15:
            otro = rng.choice([a for a in activos if a[2] != proyecto] or activos)[2]
            repartos += [{"_n": n, "project_id": proyecto, "percentage": 60.0}, {"_n": n, "project_id": otro, "percentage": 40.0}]


def _estado_gasto(rng, d: date, hoy: date, fuera: bool) -> str:
    if d > hoy - timedelta(days=10):
        return rng.choice(["draft", "submitted"])
    if d > hoy - timedelta(days=40):
        return rng.choice(["submitted", "approved"])
    return rng.choices(["reimbursed", "rejected"], weights=[70, 30] if fuera else [97, 3])[0]


def _texto_gasto(cat: str) -> str:
    return {"travel": "Billete de tren o avión", "accommodation": "Hotel", "meals": "Comida con cliente",
            "software": "Licencia de herramienta", "hardware": "Material informático", "training": "Inscripción a curso",
            "other": "Taxi y aparcamiento"}[cat]


def _politica(cat: str, importe: float) -> dict:
    tope = {"meals": 45, "accommodation": 160, "travel": 300}.get(cat, 200)
    exceso = round(max(0.0, (importe - tope) / tope * 100), 1)
    aviso = f"El importe ({importe:.2f} €) supera el tope de {tope} € de la política"
    return {"decision": "require_approval", "niveles": 1, "pasos": 0, "avisos": [aviso], "requisitos": ["require_justification"],
            "bloqueos": [], "etiquetas": ["fuera_de_politica"], "exceso_pct": exceso or None, "politicas": ["Gastos de viaje"],
            "avisos_detalle": [{"politica": "Gastos de viaje", "regla": "Tope por categoría", "mensaje": aviso}]}


def _presupuestos(db, ctx, r: Recuento, personas) -> None:
    D = M("departments")
    deps = db.execute(select(D.name, D.id, D.area_id, D.manager_id, D.created_at).where(D.organization_id == ctx.org_id)).all()
    campanas = r.insertar(M("budget_campaigns"), [
        {"nombre": f"Presupuesto {a}", "year": a, "fecha_limite": date(a - 1, 11, 30), "abierta": a > ctx.hoy.year,
         "instrucciones": "Cada responsable presenta su presupuesto con el reparto mensual", "created_at": utc(date(a - 1, 10, 1))}
        for a in range(ctx.inicio.year + 1, ctx.hoy.year + 2)])
    presupuestos, lineas = [], []
    for (anio, campana) in zip(range(ctx.inicio.year + 1, ctx.hoy.year + 2), campanas, strict=True):
        for d in deps:
            gente = [p for p in personas if p.departamento == d.name and p.activa_en(date(anio, 6, 30))]
            if not gente:
                continue
            _presupuesto(ctx, anio, campana, d, gente, presupuestos, lineas)
    r.insertar(M("budgets"), presupuestos)
    r.insertar(M("budget_lines"), lineas)


def _presupuesto(ctx, anio, campana, d, gente, presupuestos, lineas) -> None:
    rng = ctx.rng
    estado = "aprobado" if anio <= ctx.hoy.year else rng.choice(["borrador", "enviado"])
    bid = _id()
    partidas = {"personal": sum(p.coste_hora for p in gente) * 1720 * ipc(anio, ctx.hoy.year),
                "licencias": len(gente) * 900 * ipc(anio, ctx.inicio.year), "viajes": len(gente) * 1400 * ipc(anio, ctx.inicio.year),
                "material": len(gente) * 600.0, "otros": 3000.0 * ipc(anio, ctx.inicio.year)}
    total = round(sum(partidas.values()), 2)
    presupuestos.append({"id": bid, "name": f"Presupuesto {d.name} {anio}", "year": anio, "department": d.name,
                         "total_amount": total, "currency": "EUR", "ambito": "departamento", "area_id": d.area_id,
                         "periodo_desde": date(anio, 1, 1), "periodo_hasta": date(anio, 12, 31), "version": 1,
                         "origen_id": bid, "estado": estado, "is_approved": estado == "aprobado",
                         "approved_by": d.manager_id if estado == "aprobado" else None,
                         "approved_at": utc(date(anio - 1, 12, 15)) if estado == "aprobado" else None,
                         "responsable_id": d.manager_id, "campana_id": campana, "escenario": "base",
                         "techo": round(total * 1.05, -2), "created_at": utc(date(anio - 1, 11, 10))})
    for tipo, importe in partidas.items():
        lineas.append({"budget_id": bid, "tipo": tipo, "descripcion": tipo.capitalize(), "importe": round(importe, 2),
                       "meses": js({f"{anio}-{m:02d}": round(importe / 12, 2) for m in range(1, 13)}),
                       "sentido": "gasto", "naturaleza": "capex" if tipo == "material" else "opex",
                       "recurrencia": "mensual", "mes_desde": f"{anio}-01", "mes_hasta": f"{anio}-12",
                       "created_at": utc(date(anio - 1, 11, 10))})


def _cargos_internos(db, ctx, r: Recuento, admin) -> None:
    C, P, I = M("clients"), M("projects"), M("imputations")
    internos = db.execute(select(C.id, C.name, C.finance_mode).where(C.organization_id == ctx.org_id, C.kind == "interno",
                                                                    C.finance_mode != "showback")).all()
    trimestre = func.date_trunc("quarter", I.date)
    horas = db.execute(select(P.client_id, P.id, P.code, trimestre.label("t"), func.sum(I.hours), func.sum(I.cost_amount))
                       .join(P, P.id == I.project_id).where(P.client_id.in_([c.id for c in internos]))
                       .group_by(P.client_id, P.id, P.code, trimestre)).all()
    cargos, lineas = {}, []
    modo = {c.id: c.finance_mode for c in internos}
    for cliente, pid, code, t, h, coste in horas:
        t = t.date() if hasattr(t, "date") else t
        clave = (cliente, t)
        if clave not in cargos:
            vivo = t >= (ctx.hoy - timedelta(days=95)).replace(day=1)
            cargos[clave] = {"id": _id(), "client_id": cliente, "number": f"CI-{t.year}-T{(t.month - 1) // 3 + 1}-{len(cargos) + 1:03d}",
                             "period": f"{t:%Y-%m}", "mode": modo[cliente], "status": "borrador" if vivo else "exportado",
                             "total": 0.0, "currency": "EUR", "created_by": admin.id if admin else None,
                             "issued_by": None if vivo else (admin.id if admin else None),
                             "issued_at": None if vivo else utc(t + timedelta(days=95)),
                             "exported_at": None if vivo else utc(t + timedelta(days=100)),
                             "erp_reference": None if vivo else f"ERP-{t:%Y%m}-{len(cargos) + 1}", "created_at": utc(t + timedelta(days=92))}
        importe = round(float(coste or 0) * 1.08, 2)
        cargos[clave]["total"] = round(cargos[clave]["total"] + importe, 2)
        lineas.append({"charge_id": cargos[clave]["id"], "source": "horas", "source_ref": code, "project_id": pid,
                       "description": f"Horas de {code}", "quantity": round(float(h), 1),
                       "unit_amount": round(importe / max(float(h), 1), 2), "amount": importe})
    r.insertar(M("internal_charges"), list(cargos.values()))
    r.insertar(M("internal_charge_lines"), lineas)


def _cierres(db, ctx, r: Recuento, admin) -> None:
    rng, quien = ctx.rng, (admin.id if admin else None)
    PC = M("periodos_cerrados")
    hay = {(a, y, m) for a, y, m in db.execute(select(PC.ambito, PC.anio, PC.mes).where(PC.organization_id == ctx.org_id))}
    limite = (ctx.hoy.replace(day=1) - timedelta(days=32)).replace(day=1)
    cerrados, ingresos, reaperturas = [], [], []
    for m in meses(ctx.inicio, limite):
        for ambito in AMBITOS:
            if (ambito, m.year, m.month) not in hay:
                cerrados.append({"ambito": ambito, "anio": m.year, "mes": m.month, "cerrado_por_user_id": quien,
                                 "notas": "Cierre mensual", "created_at": utc(fin_de_mes(m) + timedelta(days=8))})
        ingresos.append({"period_year": m.year, "period_month": m.month, "closed_by": quien,
                         "closed_at": utc(fin_de_mes(m) + timedelta(days=10)), "notes": "Reconocimiento de ingresos cerrado"})
        if rng.random() < 0.06:
            reaperturas.append({"codigo": f"REA-{m:%Y%m}", "ambito": rng.choice(AMBITOS), "anio": m.year, "mes": m.month,
                                "motivo": "Factura de proveedor recibida tras el cierre", "estado": rng.choice(["aprobada", "rechazada"]),
                                "pedida_por_user_id": quien, "solicitud_caduca_el": utc(fin_de_mes(m) + timedelta(days=40)),
                                "decidida_por_user_id": quien, "decidida_el": utc(fin_de_mes(m) + timedelta(days=20)),
                                "comentario": "Revisado por control de gestión", "created_at": utc(fin_de_mes(m) + timedelta(days=15))})
    r.insertar(PC, cerrados)
    RC = M("rev_period_closes")
    ya = {(y, m) for y, m in db.execute(select(RC.period_year, RC.period_month).where(RC.organization_id == ctx.org_id))}
    r.insertar(RC, [f for f in ingresos if (f["period_year"], f["period_month"]) not in ya])
    r.insertar(M("reaperturas_de_periodo"), reaperturas)
