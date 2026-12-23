"""Historia · aprobaciones, BPM y flujos: 10 años de bandeja común y procesos.

- Flujos de aprobación configurados para TODOS los tipos del motor (`fuentes.TIPOS`), con
  varios niveles (responsable directo, responsable del responsable, RRHH, Finanzas,
  Dirección, comité/CAB por grupo), condiciones por importe/impacto y variantes no por
  defecto; grupos de aprobación.
- Solicitudes en la bandeja sobre las entidades reales sembradas antes (ausencias, gastos,
  partes de horas, horas extra, cambios, presupuestos y traspasos, facturas, cargos
  internos, estados de cuenta de proveedor, pasos BPMN y de demanda) en todos los estados
  (pendiente, aprobada, rechazada, cancelada, delegada), con sus pasos y decisiones: cada
  persona es solicitante de las suyas y cada responsable decide las de su equipo; las
  pendientes de hoy quedan en la bandeja de quien toca. Delegaciones por ausencia
  (`away_delegate_id`) y decisiones delegadas.
- Procesos BPMN del catálogo con miles de instancias (completadas, en curso, canceladas,
  fallidas, suspendidas) y sus pasos; flujos de demanda de la biblioteca con peticiones,
  pasos y transiciones; automatizaciones (flujos y reglas) con sus ejecuciones.

Los tipos cuya entidad siembran otros módulos (ALM, licencias, vulnerabilidades, cartera,
catálogo del service desk) los completa `p60_flujos_tardios` (ORDEN 950), que además mide
que ninguna persona ni tipo quede sin flujos.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select, update

from app.db.seed_parts.historia._util_b import Lote, M, Recuento, js, plantilla, usuario_admin, utc
import json
from datetime import datetime, timezone

ORDEN = 50

#: Pasos tipo: (nombre, quién decide). Quién: manager | manager2 | hr | fin | ceo | pmo | cab | sec | pm.
_RESP, _RESP2 = ("Responsable directo", "manager"), ("Responsable de área", "manager2")
_RRHH, _FIN, _DIR = ("Recursos Humanos", "hr"), ("Control financiero", "fin"), ("Dirección general", "ceo")
_PMO, _CAB, _SEC = ("Oficina de proyectos (PMO)", "pmo"), ("Comité de cambios (CAB)", "cab"), ("Seguridad", "sec")

#: tipo → [(nombre del flujo, por defecto, condiciones, pasos)].
FLUJOS = {
    "leave": [("Ausencias y vacaciones", True, {}, [_RESP, _RRHH])],
    "expense": [("Gastos de empresa", True, {}, [_RESP, _FIN]),
                ("Gastos de importe alto", False, {"amount_gt": 1000}, [_RESP, _RESP2, _FIN])],
    "timesheet": [("Partes de horas semanales", True, {}, [_RESP])],
    "overtime": [("Horas extra", True, {}, [_RESP, _RRHH])],
    "change_request": [("Cambios de alcance", True, {}, [("Jefe/a de proyecto", "pm"), _PMO]),
                       ("Cambios de alto impacto", False, {"impact": "high"}, [("Jefe/a de proyecto", "pm"), _PMO, _CAB])],
    "invoice": [("Emisión de facturas", True, {"amount_gt": 30000}, [("Jefe/a de proyecto", "pm"), _FIN])],
    "budget": [("Presupuestos anuales", True, {}, [_RESP2, _FIN, _DIR])],
    "budget_transfer": [("Traspasos entre partidas", True, {}, [_FIN])],
    "alm_assignment": [("Asignación de licencias y equipos", True, {}, [_RESP, ("Sistemas internos", "it")])],
    "license_reclaim": [("Recuperación de licencias sin uso", True, {}, [_RESP])],
    "portfolio_gate": [("Fases de cartera de proyectos", True, {}, [_PMO, _DIR])],
    "catalog_request": [("Peticiones del catálogo de servicios", True, {}, [_RESP, ("Sistemas internos", "it")])],
    "vuln_exception": [("Excepciones de vulnerabilidad", True, {}, [_SEC, _DIR])],
    "supplier_statement": [("Estados de cuenta de proveedores", True, {}, [("Compras", "fin"), _FIN])],
    "demand_step": [("Pasos de demanda", True, {}, [_RESP])],
    "internal_charge": [("Cargos a clientes internos", True, {}, [_FIN])],
    "bpmn_step": [("Tareas de aprobación de procesos", True, {}, [_RESP])],
    "document": [("Revisión de documentos contractuales", True, {"category": "legal"}, [("Legal", "legal"), _DIR])],
}
#: Estado de la entidad → estado de la solicitud.
ESTADOS = {
    "pending": "pending", "submitted": "pending", "pendiente": "pending", "under_review": "pending", "enviado": "pending",
    "received": "pending", "borrador": "pending", "por_aprobar": "pending", "approved": "approved", "aprobada": "approved",
    "aprobado": "approved", "reimbursed": "approved", "implemented": "approved", "paid": "approved", "sent": "approved",
    "overdue": "approved", "emitido": "approved", "exportado": "approved", "rejected": "rejected", "rechazada": "rejected",
    "rechazado": "rejected", "cancelled": "cancelled", "cancelada": "cancelled", "waitlisted": "pending",
}
PROCESOS_INSTANCIAS = (20, 140)


def sembrar(db, ctx) -> dict[str, int]:
    AR = M("approval_requests")
    if db.execute(select(AR.id).where(AR.organization_id == ctx.org_id, AR.entity_summary.like("%·%")).limit(1)).first():
        return {}
    r, lote = Recuento(db, ctx), Lote()
    personas = plantilla(db, ctx)
    b = _Bandeja(db, ctx, lote, personas)
    b.flujos()
    _Origenes(db, ctx, lote, b).sembrar()
    _Bpmn(db, ctx, lote, b).sembrar()
    _Demanda(db, ctx, lote, b).sembrar()
    _automatizaciones(db, ctx, lote, personas)
    b.delegaciones()
    lote.volcar(r, ["approval_groups", "approval_workflows", "approval_steps", "budget_transfers", "supplier_statements",
                    "bpmn_instances", "bpmn_instance_steps", "demand_requests", "demand_step_states", "demand_transitions",
                    "approval_requests", "approval_request_steps", "approval_decisions", "automation_workflows",
                    "workflow_steps", "workflow_executions", "automation_rules", "automation_executions"])
    for uid, valores in b.ausencias_de_aprobadores.items():
        db.execute(update(M("users")).where(M("users").id == uid).values(**valores))
    return r.filas


class _Bandeja:
    """Flujos, aprobadores y la creación de solicitudes con sus pasos y decisiones."""

    def __init__(self, db, ctx, lote: Lote, personas):
        self.db, self.ctx, self.lote, self.rng = db, ctx, lote, ctx.rng
        self.personas = {p.id: p for p in personas}
        self.flujo: dict[str, tuple[str, list]] = {}
        self.ausencias_de_aprobadores: dict[str, dict] = {}
        D = M("departments")
        jefes = dict(db.execute(select(D.name, D.manager_id).where(D.organization_id == ctx.org_id)).all())
        admin = usuario_admin(db, ctx)
        ceo = next((p.id for p in personas if p.rol == "admin" and p.manager_id is None), admin.id if admin else None)
        self.roles = {"hr": jefes.get("RRHH"), "fin": jefes.get("Finanzas"), "ceo": ceo, "pmo": jefes.get("PMO"),
                      "sec": jefes.get("Ciberseguridad"), "it": jefes.get("Infraestructura"),
                      "legal": jefes.get("Legal y Compliance") or ceo}
        self.roles = {k: v or ceo for k, v in self.roles.items()}
        self.directores = [p.id for p in personas if p.rol == "admin"] or [ceo]

    def flujos(self) -> None:
        add = self.lote.add
        grupos = {"cab": add("approval_groups", name="Comité de cambios (CAB)", member_ids=js(self.directores[:5]),
                             description="Dirección y responsables de tecnología", created_at=utc(self.ctx.inicio))}
        add("approval_groups", name="Comité de dirección", member_ids=js(self.directores), created_at=utc(self.ctx.inicio),
            description="Decisiones de inversión y presupuestos")
        for tipo, variantes in FLUJOS.items():
            for nombre, defecto, cond, pasos in variantes:
                wid = add("approval_workflows", name=nombre, entity_type=tipo, is_active=True, is_default=defecto,
                          description=f"{len(pasos)} nivel(es): " + " → ".join(p for p, _ in pasos),
                          trigger_conditions=js(cond), sla_block_on_breach=False, created_at=utc(self.ctx.inicio),
                          auto_approval_rules=js([{"action": "auto_approve", "conditions": {"amount_lt": 50},
                                                   "label": "Importes menores de 50 €"}]) if tipo == "expense" else None)
                for orden, (paso, quien) in enumerate(pasos, start=1):
                    add("approval_steps", workflow_id=wid, step_order=orden, name=paso, kind="approve",
                        **_aprobador(quien, grupos), timeout_hours=72, on_timeout="escalate", required_approvals=1,
                        reminder_hours=24, is_optional=False, parallel_quorum=False)
                if defecto:
                    self.flujo[tipo] = (wid, pasos)

    def decisor(self, quien: str, solicitante: str, pm: str | None = None) -> str:
        p = self.personas.get(solicitante)
        jefe = (p.manager_id if p else None) or self.roles["ceo"]
        if quien == "manager":
            return jefe
        if quien == "manager2":
            j = self.personas.get(jefe)
            return (j.manager_id if j else None) or self.roles["ceo"]
        if quien == "pm":
            return pm or jefe
        if quien == "cab":
            return self.rng.choice(self.directores)
        return self.roles.get(quien) or self.roles["ceo"]

    def solicitud(self, tipo: str, entidad: str, resumen: str, solicitante: str, creada, estado: str,
                  contexto: dict | None = None, pm: str | None = None, aprobador: str | None = None) -> str:
        """Una solicitud con sus pasos y decisiones. `estado`: pending | approved | rejected | cancelled."""
        wid, pasos = self.flujo[tipo]
        rng = self.rng
        creada = creada or (self.ctx.hoy - timedelta(days=rng.randint(1, 30)))
        n = len(pasos)
        actual = rng.randint(1, n) if estado in ("pending", "rejected") else (n if estado == "approved" else 1)
        if aprobador and estado == "pending":
            actual = 1   # la decisión pendiente es de quien se indica
        fin = _instante(creada, 2 * actual)
        rid = self.lote.add(
            "approval_requests", workflow_id=wid, entity_type=tipo, entity_id=entidad, entity_summary=resumen[:500],
            requested_by=solicitante, current_step=actual, status=estado, step_started_at=_instante(creada, 2 * actual - 2),
            final_decision=estado if estado in ("approved", "rejected") else None,
            final_note="Conforme" if estado == "approved" else ("No procede" if estado == "rejected" else None),
            completed_at=fin if estado != "pending" else None, contexto=js(contexto or {}), created_at=_instante(creada, 0))
        for orden, (paso, quien) in enumerate(pasos, start=1):
            decide = aprobador if (aprobador and orden == 1) else self.decisor(quien, solicitante, pm)
            self.lote.add("approval_request_steps", request_id=rid, step_order=orden, name=paso, kind="approve",
                          approver_type="user", approver_user_id=decide, required_approvals=1, timeout_hours=72,
                          on_timeout="escalate", origen="flujo", created_at=_instante(creada, 0))
            if orden < actual or (orden == actual and estado in ("approved", "rejected")):
                self._decision(rid, orden, decide, "rejected" if estado == "rejected" and orden == actual else "approved",
                               _instante(creada, 2 * orden))
        return rid

    def _decision(self, rid: str, orden: int, decide: str, decision: str, cuando) -> None:
        if decision == "approved" and self.rng.random() < 0.03:
            delegado = self._delegado(decide)
            self.lote.add("approval_decisions", request_id=rid, step_order=orden, approver_id=decide, decision="delegated",
                          delegate_to=delegado, note="Delegada por ausencia", decided_at=cuando - timedelta(hours=3))
            decide = delegado
        self.lote.add("approval_decisions", request_id=rid, step_order=orden, approver_id=decide, decision=decision,
                      note=None if decision == "approved" else "Falta justificación suficiente", decided_at=cuando)

    def _delegado(self, quien: str) -> str:
        p = self.personas.get(quien)
        pares = [x.id for x in self.personas.values() if p and x.manager_id == p.manager_id and x.id != quien]
        return self.rng.choice(pares) if pares else self.roles["ceo"]

    def delegaciones(self) -> None:
        """Responsables con delegación configurada (vigente hoy, pasada o futura)."""
        rng, hoy = self.rng, self.ctx.hoy
        jefes = sorted({p.manager_id for p in self.personas.values() if p.manager_id and p.manager_id in self.personas})
        for uid in rng.sample(jefes, max(1, len(jefes) // 6)):
            desde = hoy + timedelta(days=rng.choice((-5, -2, 3, 10)))
            self.ausencias_de_aprobadores[uid] = {"away_delegate_id": self._delegado(uid), "away_from": desde,
                                                  "away_until": desde + timedelta(days=rng.randint(5, 15))}


def _aprobador(quien: str, grupos: dict) -> dict:
    if quien == "manager":
        return {"approver_type": "manager"}
    if quien == "manager2":
        return {"approver_type": "manager_level", "approver_level": 2}
    if quien == "cab":
        return {"approver_type": "group", "approver_group_id": grupos["cab"]}
    rol = {"hr": "hr", "fin": "admin", "ceo": "admin", "pmo": "pm", "pm": "pm", "sec": "team_lead", "it": "team_lead",
           "legal": "admin"}[quien]
    return {"approver_type": "role", "approver_role": rol}


def _instante(base, horas: int):
    if not isinstance(base, datetime):
        base = datetime.combine(base, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=9)
    return base + timedelta(hours=horas * 13)


class _Origenes:
    """Solicitudes de las entidades ya sembradas (ausencias, gastos, partes, horas extra, cambios, presupuestos,
    facturas, cargos internos) y las entidades nuevas que solo existen para aprobarse (traspasos, estados de cuenta)."""

    def __init__(self, db, ctx, lote: Lote, b: _Bandeja):
        self.db, self.ctx, self.lote, self.b, self.rng = db, ctx, lote, b, ctx.rng
        self.org = ctx.org_id

    def sembrar(self) -> None:
        self._ausencias()
        self._gastos()
        self._partes()
        self._horas_extra()
        self._cambios()
        self._presupuestos()
        self._facturas()
        self._cargos()
        self._estados_de_cuenta()

    def _filas(self, tabla: str, *cols, donde=None):
        T = M(tabla)
        q = select(*[getattr(T, c) for c in cols]).where(T.organization_id == self.org)
        return self.db.execute(q.where(donde(T)) if donde is not None else q).all()

    def _ausencias(self) -> None:
        for a in self._filas("absences", "id", "user_id", "type", "start_date", "end_date", "working_days", "status",
                             "requested_at", "unit", "hours"):
            cantidad = f"{a.hours:g} h" if a.unit == "horas" else f"{a.working_days or 0:g} d"
            self.b.solicitud("leave", a.id, f"Ausencia · {_tipo_ausencia(a.type)} · {a.start_date:%d/%m/%Y} → "
                             f"{a.end_date:%d/%m/%Y} · {cantidad}", a.user_id, a.requested_at, ESTADOS.get(a.status, "approved"),
                             {"days": a.working_days, "type": a.type})

    def _gastos(self) -> None:
        for g in self._filas("expenses", "id", "code", "user_id", "category", "amount", "description", "status",
                             "submitted_at", donde=lambda T: T.status != "draft"):
            self.b.solicitud("expense", g.id, f"Gasto {g.code} · {float(g.amount):.2f} € · {g.description}", g.user_id,
                             g.submitted_at, ESTADOS.get(g.status, "approved"), {"amount": float(g.amount), "category": g.category})

    def _partes(self) -> None:
        corte = self.ctx.hoy - timedelta(days=200)
        for t in self._filas("timesheets", "id", "user_id", "week_start", "total_hours", "billable_hours", "status",
                             "submitted_at", donde=lambda T: (T.week_start >= corte) & (T.status != "draft")):
            self.b.solicitud("timesheet", t.id, f"Parte semanal · semana del {t.week_start:%d/%m/%Y} · {t.total_hours:g} h",
                             t.user_id, t.submitted_at, ESTADOS.get(t.status, "approved"),
                             {"hours": t.total_hours, "billable_hours": t.billable_hours})

    def _horas_extra(self) -> None:
        for p in self._filas("peticiones_de_horas_extra", "id", "user_id", "fecha", "horas", "tipo", "estado", "created_at"):
            self.b.solicitud("overtime", p.id, f"Horas extra · {p.fecha:%d/%m/%Y} · {p.horas:g} h · {p.tipo}", p.user_id,
                             p.created_at, ESTADOS.get(p.estado, "approved"), {"hours": p.horas, "type": p.tipo})

    def _cambios(self) -> None:
        P = M("projects")
        pms = dict(self.db.execute(select(P.id, P.pm_id).where(P.organization_id == self.org)).all())
        for c in self._filas("change_requests", "id", "code", "project_id", "title", "cost_impact", "status",
                             "requested_by", "submitted_at", "impact", donde=lambda T: T.status != "draft"):
            self.b.solicitud("change_request", c.id, f"Cambio {c.code} · {c.title} · {float(c.cost_impact or 0):.0f} €",
                             c.requested_by or pms.get(c.project_id), c.submitted_at, ESTADOS.get(c.status, "approved"),
                             {"cost_impact": float(c.cost_impact or 0), "impact": str(c.impact)}, pm=pms.get(c.project_id))

    def _presupuestos(self) -> None:
        for p in self._filas("budgets", "id", "name", "total_amount", "estado", "responsable_id", "created_at", "year"):
            if p.responsable_id:
                self.b.solicitud("budget", p.id, f"Presupuesto · {p.name} · {float(p.total_amount or 0):,.0f} €",
                                 p.responsable_id, p.created_at, ESTADOS.get(p.estado, "pending"),
                                 {"amount": float(p.total_amount or 0)})
                self._traspaso(p)

    def _traspaso(self, p) -> None:
        if self.rng.random() > 0.35 or p.year > self.ctx.hoy.year:
            return
        rng = self.rng
        importe = round(float(p.total_amount or 0) * rng.uniform(0.01, 0.05), -2)
        cuando = date(p.year, rng.randint(3, 11), rng.randint(1, 28))
        estado = rng.choices(["aprobado", "rechazado", "pendiente"], weights=[75, 15, 10])[0] \
            if cuando < self.ctx.hoy - timedelta(days=20) else "pendiente"
        tid = self.lote.add("budget_transfers", budget_id=p.id, hacia_tipo="viajes", hacia_descripcion="Viajes a cliente",
                            importe=importe, motivo="Más desplazamientos de los previstos al cliente principal",
                            estado=estado, solicitante_id=p.responsable_id,
                            decisor_id=self.b.roles["fin"] if estado != "pendiente" else None,
                            decidido_at=utc(cuando + timedelta(days=3)) if estado != "pendiente" else None,
                            motivo_rechazo="Sin margen en la partida de origen" if estado == "rechazado" else None,
                            created_at=utc(cuando))
        self.b.solicitud("budget_transfer", tid, f"Traspaso · {p.name} · {importe:,.0f} € a viajes", p.responsable_id,
                         utc(cuando), ESTADOS[estado], {"amount": importe})

    def _facturas(self) -> None:
        P = M("projects")
        pms = dict(self.db.execute(select(P.id, P.pm_id).where(P.organization_id == self.org)).all())
        for f in self._filas("invoices", "id", "number", "client_name", "total", "status", "project_id", "issue_date",
                             donde=lambda T: (T.total >= 30000) & T.number.like("FV-%")):
            pm = pms.get(f.project_id)
            if pm:
                estado = "pending" if f.status == "draft" else ESTADOS.get(f.status, "approved")
                self.b.solicitud("invoice", f.id, f"Factura {f.number} · {f.client_name} · {float(f.total):,.2f} €", pm,
                                 f.issue_date - timedelta(days=2), estado, {"amount": float(f.total)}, pm=pm)

    def _cargos(self) -> None:
        for c in self._filas("internal_charges", "id", "number", "total", "status", "created_by", "created_at"):
            if c.created_by:
                self.b.solicitud("internal_charge", c.id, f"Cargo interno {c.number} · {float(c.total):,.2f} €",
                                 c.created_by, c.created_at, ESTADOS.get(c.status, "approved"), {"amount": float(c.total)})

    def _estados_de_cuenta(self) -> None:
        SC, SI = M("supplier_contracts"), M("subcontractor_invoices")
        contratos = self.db.execute(select(SC.id, SC.subcontractor_id, SC.code, SC.internal_owner_id)
                                    .where(SC.organization_id == self.org)).all()
        for c in contratos:
            facturas = self.db.execute(select(SI.id, SI.issue_date, SI.amount, SI.status).where(
                SI.contract_id == c.id).order_by(SI.issue_date)).all()
            for f in facturas[-12:]:
                self._estado_de_cuenta(c, f)

    def _estado_de_cuenta(self, c, f) -> None:
        rng = self.rng
        esperado = float(f.amount)
        facturado = round(esperado * rng.choice((1.0, 1.0, 1.0, 1.04, 0.97)), 2)
        estado = {"paid": "aprobado", "approved": "aprobado", "rejected": "en_disputa"}.get(f.status, "pendiente")
        ini = f.issue_date.replace(day=1)
        sid = self.lote.add("supplier_statements", subcontractor_id=c.subcontractor_id, contract_id=c.id, period_start=ini,
                            period_end=f.issue_date, currency="EUR", lines=[{"concepto": "Horas del periodo", "importe": esperado}],
                            subtotal=esperado, credits=0, bonus=0, adjustments=0, expected_amount=esperado, status=estado,
                            invoice_id=f.id, invoice_amount=facturado, difference=round(facturado - esperado, 2),
                            difference_pct=round((facturado - esperado) / esperado * 100, 2) if esperado else 0.0,
                            dispute_reason="Horas facturadas por encima de lo registrado" if estado == "en_disputa" else None,
                            approved_by=self.b.roles["fin"] if estado == "aprobado" else None,
                            approved_at=utc(f.issue_date + timedelta(days=5)) if estado == "aprobado" else None,
                            created_at=utc(f.issue_date))
        if c.internal_owner_id:
            self.b.solicitud("supplier_statement", sid, f"Estado de cuenta {c.code} · {f.issue_date:%m/%Y} · {facturado:,.2f} €",
                             c.internal_owner_id, utc(f.issue_date), "rejected" if estado == "en_disputa" else
                             ESTADOS.get(estado, "approved"), {"amount": facturado})


def _tipo_ausencia(clave: str) -> str:
    return {"vacation": "Vacaciones", "sick": "Baja médica", "personal": "Asunto personal", "training": "Formación",
            "maternity": "Maternidad", "paternity": "Paternidad", "other": "Otro", "asuntos_propios": "Asuntos propios",
            "consulta_medica": "Consulta médica", "matrimonio": "Matrimonio", "mudanza": "Traslado de domicilio",
            "fallecimiento": "Fallecimiento de familiar"}.get(clave, clave)


class _Bpmn:
    """Procesos del catálogo BPMN e instancias a lo largo de los años."""

    def __init__(self, db, ctx, lote: Lote, b: _Bandeja):
        self.db, self.ctx, self.lote, self.b, self.rng = db, ctx, lote, b, ctx.rng

    def sembrar(self) -> None:
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.bpmn_process_service import PROCESS_CATALOGUE
        from app.services.bpmn_process_service import _elementos_bpmn  # import tardío: ídem
        from app.services.bpmn_process_service import seed_catalogue  # import tardío: ídem
        seed_catalogue(self.db, organization_id=self.ctx.org_id)
        P = M("bpmn_processes")
        procesos = dict(self.db.execute(select(P.key, P.id).where(P.organization_id == self.ctx.org_id)).all())
        versiones = dict(self.db.execute(select(P.key, P.latest_version).where(P.organization_id == self.ctx.org_id)).all())
        gente = [p for p in self.b.personas.values()]
        for entrada in PROCESS_CATALOGUE:
            pid = procesos.get(entrada["key"])
            if pid:
                elementos = _elementos_bpmn(entrada["steps"])
                for _ in range(self.rng.randint(*PROCESOS_INSTANCIAS) // 4):
                    self._instancia(pid, entrada["key"], versiones.get(entrada["key"]) or 1, elementos, gente)

    def _instancia(self, pid: str, clave: str, version: int, elementos: list, gente: list) -> None:
        rng, ctx = self.rng, self.ctx
        quien = rng.choice(gente)
        ini = ctx.instante(max(quien.alta, ctx.inicio), quien.baja or ctx.hoy)
        reciente = ini.date() > ctx.hoy - timedelta(days=45)
        estado = rng.choices(["running", "completed", "cancelled", "suspended"], weights=[70, 20, 7, 3])[0] if reciente \
            else rng.choices(["completed", "cancelled", "failed"], weights=[92, 6, 2])[0]
        corte = len(elementos) if estado == "completed" else rng.randint(1, len(elementos) - 1)
        iid = self.lote.add(
            "bpmn_instances", process_id=pid, version=version, status=estado, started_by_user_id=quien.id, started_at=ini,
            business_key=f"{clave[:12].upper()}-{ini:%Y}-{ctx.siguiente('bk' + clave):05d}",
            variables=js({"solicitante": quien.nombre, "prioridad": rng.choice(["alta", "media", "baja"])}),
            ended_at=ini + timedelta(hours=6 * len(elementos)) if estado in ("completed", "cancelled", "failed") else None,
            suspended_at=ini + timedelta(hours=4) if estado == "suspended" else None,
            error="Tiempo de espera agotado en el servicio externo" if estado == "failed" else None,
            error_code="timeout" if estado == "failed" else None)
        for k, (eid, tipo, nombre) in enumerate(elementos[:corte + 1]):
            hecho = k < corte or estado == "completed"
            self._paso(iid, eid, tipo, nombre, hecho, ini + timedelta(hours=6 * k), quien)

    def _paso(self, iid, eid, tipo, nombre, hecho: bool, cuando, quien) -> None:
        espera = None if tipo != "task" else ("approval" if "prob" in nombre.lower() else "task")
        asignado = self.b.decisor("manager", quien.id) if tipo == "task" else None
        sid = self.lote.add("bpmn_instance_steps", instance_id=iid, element_id=eid, element_type=tipo, name=nombre[:255],
                            status="completed" if hecho else "active", wait_kind=None if hecho else espera,
                            assignee_user_id=asignado, completed_by_user_id=asignado if hecho and asignado else None,
                            candidate_role="team_lead" if tipo == "task" else None, attempts=1,
                            sla_due_at=cuando + timedelta(hours=48) if tipo == "task" else None,
                            created_at=cuando, completed_at=cuando + timedelta(hours=5) if hecho else None)
        if tipo == "task" and (espera == "approval" or self.rng.random() < 0.12):
            self.b.solicitud("bpmn_step", sid, f"Paso de proceso · {nombre[:120]}", quien.id, cuando,
                             "approved" if hecho else "pending")


class _Demanda:
    """Flujos de demanda de la biblioteca y peticiones que los recorren."""

    def __init__(self, db, ctx, lote: Lote, b: _Bandeja):
        self.db, self.ctx, self.lote, self.b, self.rng = db, ctx, lote, b, ctx.rng

    def sembrar(self) -> None:
        # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
        from app.services.demanda.biblioteca import PLANTILLAS
        from app.services.demanda.biblioteca import instalar  # import tardío: ídem
        admin = usuario_admin(self.db, self.ctx)
        if admin is None:
            return
        for clave in PLANTILLAS:
            instalar(self.db, admin, clave)
        T, F = M("demand_request_types"), M("demand_flows")
        tipos = self.db.execute(select(T.id, T.key, T.name, F.id.label("flow"), F.version, F.definition)
                                .join(F, F.id == T.flow_id).where(T.organization_id == self.ctx.org_id)).all()
        gente = list(self.b.personas.values())
        for t in tipos:
            defn = _json(t.definition)
            fases = [f["key"] for f in defn.get("phases", [])] or ["revision"]
            for _ in range(self.rng.randint(25, 60)):
                self._peticion(t, defn, fases, self.rng.choice(gente))

    def _peticion(self, t, defn: dict, fases: list, quien) -> None:
        rng, ctx = self.rng, self.ctx
        creada = ctx.instante(max(quien.alta, ctx.inicio), quien.baja or ctx.hoy)
        reciente = creada.date() > ctx.hoy - timedelta(days=60)
        estado = rng.choice(["in_progress", "pending_info", "on_hold", "draft"]) if reciente else \
            rng.choices(["approved", "rejected"], weights=[80, 20])[0]
        llega = len(fases) if estado in ("approved", "rejected") else rng.randint(1, len(fases))
        rid = self.lote.add(
            "demand_requests", code=f"DEM-{creada:%Y}-{ctx.siguiente('dem' + str(creada.year)):05d}", type_id=t.id,
            type_key=t.key, flow_id=t.flow, flow_version=t.version or 1, flow_snapshot=t.definition, origin="operator",
            title=f"{t.name}: {rng.choice(['equipo de ventas', 'área de finanzas', 'proyecto cliente', 'sede de Lisboa', 'RRHH'])}",
            standalone=True, scope_kind="none", requester_user_id=quien.id, created_by_user_id=quien.id, status=estado,
            current_phase_key=None if estado in ("approved", "rejected", "draft") else fases[llega - 1], phase_round=1,
            phase_entered_at=creada + timedelta(days=llega), data=js({"descripcion": "Necesidad detallada en la petición"}),
            submitted_at=creada if estado != "draft" else None,
            closed_at=creada + timedelta(days=3 * llega) if estado in ("approved", "rejected") else None,
            created_at=creada, updated_at=creada + timedelta(days=3 * llega))
        for k, fase in enumerate(fases[:llega]):
            self._fase(rid, fase, k, creada, quien, estado, k == llega - 1)

    def _fase(self, rid, fase, k, creada, quien, estado, ultima: bool) -> None:
        cerrada = not ultima or estado in ("approved", "rejected")
        decision = ("reject" if estado == "rejected" and ultima else "approve") if cerrada else None
        decide = self.b.decisor("manager", quien.id)
        sid = self.lote.add("demand_step_states", request_id=rid, phase_key=fase, round=1, step_key=fase,
                            status=({"approve": "approved", "reject": "rejected"}[decision]) if decision else "pending",
                            decided_by=decide if decision else None,
                            decided_at=creada + timedelta(days=3 * (k + 1)) if decision else None,
                            created_at=creada + timedelta(days=3 * k))
        if decision:
            self.lote.add("demand_transitions", request_id=rid, seq=k + 1, from_phase=fase, step_key=fase, decision=decision,
                          from_status="in_progress", to_status="in_progress" if not ultima else estado,
                          actor_user_id=decide, actor_name=self.b.personas[decide].nombre if decide in self.b.personas else None,
                          actor_role="approver", created_at=creada + timedelta(days=3 * (k + 1)))
        if estado != "draft":
            self.b.solicitud("demand_step", sid, f"Demanda · fase {fase}", quien.id, creada + timedelta(days=3 * k),
                             "pending" if not decision else ("rejected" if decision == "reject" else "approved"))


def _json(texto):
    try:
        return json.loads(texto) if texto else {}
    except ValueError:
        return {}


AUTOMATIZACIONES = [
    ("Aviso de presupuesto al 90 %", "budget_threshold", {"field": "budget_pct", "operator": "greater_than", "value": "90"},
     [{"type": "create_alert", "params": {"message": "Presupuesto al 90 %", "severity": "warning"}}]),
    ("Recordatorio de parte semanal", "timesheet_not_submitted", None,
     [{"type": "notify_role", "params": {"role": "employee", "message": "Envía tu parte de horas"}}]),
    ("Aviso de tarea vencida al PM", "task_overdue", None,
     [{"type": "notify_role", "params": {"role": "pm", "message": "Tarea vencida en tu proyecto"}}]),
    ("Gasto enviado: avisar a finanzas", "expense_submitted", None,
     [{"type": "notify_role", "params": {"role": "admin", "message": "Gasto pendiente de revisar"}}]),
    ("Inicio de sprint: avisar al equipo", "sprint_started", None,
     [{"type": "notify_role", "params": {"role": "employee", "message": "Nuevo sprint iniciado"}}]),
    ("Proyecto en riesgo alto: avisar a la PMO", "project_status_changed", {"field": "risk_level", "operator": "equals",
                                                                            "value": "high"},
     [{"type": "notify_role", "params": {"role": "pm", "message": "Proyecto en riesgo alto"}}]),
]
FLUJOS_AUTOMATICOS = [("Alta de empleado (onboarding)", "user_created"), ("Baja de empleado (offboarding)", "user_deactivated"),
                      ("Cierre de proyecto", "project_status_changed"), ("Escalado de ticket crítico", "ticket_created"),
                      ("Renovación de contrato", "contract_expiring"), ("Factura vencida: reclamación", "invoice_overdue")]


def _automatizaciones(db, ctx, lote: Lote, personas) -> None:
    rng = ctx.rng
    autor = usuario_admin(db, ctx)
    autor_id = autor.id if autor else None
    for nombre, disparo, cond, acciones in AUTOMATIZACIONES:
        rid = lote.add("automation_rules", name=nombre, is_active=True, is_global=True, trigger_type=disparo,
                       trigger_conditions=js(cond) if cond else None, actions=js(acciones), created_by=autor_id,
                       created_at=utc(ctx.inicio), last_run_at=utc(ctx.hoy - timedelta(days=1)))
        n = rng.randint(150, 700)
        lote.tablas["automation_rules"][-1]["run_count"] = n
        for _ in range(n):
            ok = rng.random() > 0.03
            lote.add("automation_executions", rule_id=rid, trigger_context=js({"origen": disparo}), success=ok,
                     actions_taken=js([a["type"] for a in acciones]), error=None if ok else "Destinatario sin correo",
                     executed_at=ctx.instante())
    for nombre, disparo in FLUJOS_AUTOMATICOS:
        wid = lote.add("automation_workflows", name=nombre, description=f"Flujo automático: {nombre.lower()}",
                       is_global=True, status="active", trigger_type=disparo, created_by=autor_id, created_at=utc(ctx.inicio))
        pasos = [("notify", {"role": "admin", "message": nombre}), ("wait", {"duration": 1, "unit": "days"}),
                 ("condition", {"field": "status", "operator": "not_equals", "value": "done"}),
                 ("action", {"type": "create_task", "title": f"Revisar: {nombre}"})]
        for i, (tipo, cfg) in enumerate(pasos):
            lote.add("workflow_steps", workflow_id=wid, order=i, step_type=tipo, name=f"{i + 1}. {tipo}", config=js(cfg))
        _ejecuciones(ctx, lote, wid, len(pasos))


def _ejecuciones(ctx, lote: Lote, wid: str, pasos: int) -> None:
    rng, total, ok = ctx.rng, 0, 0
    for _ in range(rng.randint(80, 400)):
        ini = ctx.instante()
        estado = "running" if ini.date() > ctx.hoy - timedelta(days=2) else rng.choices(
            ["completed", "failed", "cancelled"], weights=[93, 5, 2])[0]
        total += 1
        ok += estado == "completed"
        lote.add("workflow_executions", workflow_id=wid, trigger_context=js({"origen": "evento"}), status=estado,
                 current_step=pasos if estado == "completed" else rng.randint(0, pasos - 1),
                 steps_log=js([{"paso": i, "ok": True} for i in range(pasos)]),
                 error="Fallo al crear la tarea" if estado == "failed" else None, started_at=ini,
                 completed_at=ini + timedelta(hours=26) if estado != "running" else None)
    fila = lote.tablas["automation_workflows"][-1]
    fila.update(run_count=total, success_count=ok, error_count=total - ok, last_run_at=utc(ctx.hoy - timedelta(days=1)))


