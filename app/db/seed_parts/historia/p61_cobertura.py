"""Historia · cobertura: nadie entra en la demo y encuentra algo vacío.

ORDEN 960 (tras `p60_flujos_tardios`, antes del relleno 999); `SIEMPRE`: solo completa lo que
falte y es idempotente. Recorre lo que ve cada persona activa al entrar (lo mismo que mide
`scripts/medir_siembra_demo.py`, `LO_QUE_VE`) y los tipos de flujo del código, y completa:

- bandeja: quien no tenga nada pendiente de decidir recibe una revisión entre pares de un
  documento pedida por un compañero; solicitudes propias, ausencias (vacaciones pedidas para
  el próximo trimestre), tareas o proyecto (las áreas corporativas trabajan en el proyecto de
  estructura con sus tareas recurrentes) y avisos de la campana coherentes con lo suyo;
- disparadores de automatización sin regla o sin ejecuciones, procesos BPMN activos sin
  instancias, evaluaciones de políticas (gastos, ausencias, horas extra) y fotos diarias de
  estado de tareas de los proyectos, si nadie las sembró.
"""
from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy import func, select

from app.db.seed_parts.historia._util_b import Lote, M, Persona, Recuento, js, plantilla, utc
from app.db.seed_parts.historia.p50_aprobaciones_bpm import _Bandeja
from app.db.seed_parts.historia.p60_flujos_tardios import _cargar_flujos

ORDEN = 960
SIEMPRE = True

CODIGO_ESTRUCTURA = "PRJ-INT-0001"
TAREAS_CORPORATIVAS = {"RRHH": ["Nóminas del mes", "Plan de formación anual", "Proceso de selección"],
                       "Finanzas": ["Cierre contable mensual", "Conciliación bancaria", "Previsión de tesorería"],
                       "Legal y Compliance": ["Revisión de contratos", "Registro de actividades RGPD"],
                       "Marketing": ["Plan de contenidos", "Campaña trimestral"],
                       "Ventas": ["Revisión de la cartera", "Previsión de ventas del trimestre"]}


def sembrar(db, ctx) -> dict[str, int]:
    r, lote = Recuento(db, ctx), Lote()
    personas = [p for p in plantilla(db, ctx) if p.baja is None] + _administradores(db, ctx)
    b = _Bandeja(db, ctx, lote, plantilla(db, ctx))
    _cargar_flujos(db, ctx, b)
    _bandejas(db, ctx, b, personas)
    _tareas_y_proyecto(db, ctx, lote, personas)
    _ausencias(db, ctx, lote, personas)
    _imputaciones(db, ctx, lote, personas)
    lote.volcar(r, ["project_members", "tasks", "absences", "imputations", "approval_requests",
                    "approval_request_steps", "approval_decisions"])
    _avisos(db, ctx, r, personas)
    _disparadores(db, ctx, r)
    _procesos_sin_instancias(db, ctx, r, personas)
    _politicas(db, ctx, r)
    _fotos_de_estado(db, ctx, r)
    _disenador_sd(db, ctx, r)
    return r.filas


def _administradores(db, ctx) -> list[Persona]:
    """El administrador de la demo (fuera de `plantilla` para no entrar en la historia), que también entra
    a mirar: tiene que encontrar su bandeja, sus partes y su proyecto como cualquiera."""
    U = M("users")
    filas = db.execute(select(U.id, U.full_name, U.department).where(
        U.organization_id == ctx.org_id, U.username == "admin", U.is_active.is_(True))).all()
    return [Persona(f.id, f.full_name or "Administración", "admin", f.department, None, None, ctx.inicio, None,
                    60.0, 35.0, 40.0) for f in filas]


def _imputaciones(db, ctx, lote: Lote, personas) -> None:
    """Dos semanas de horas en el proyecto de estructura para quien no tenga ninguna imputación."""
    I, P = M("imputations"), M("projects")
    con = _ids(db, select(I.user_id).where(I.organization_id == ctx.org_id).distinct())
    estructura = db.execute(select(P.id).where(P.organization_id == ctx.org_id, P.code == CODIGO_ESTRUCTURA)).scalar()
    if not estructura:
        return
    dias = ctx.fechas_laborables(ctx.hoy - timedelta(days=14), ctx.hoy - timedelta(days=1))
    for p in personas:
        if p.id in con:
            continue
        for d in dias:
            lote.add("imputations", user_id=p.id, project_id=estructura, date=d, hours=4.0,
                     hourly_rate_snapshot=p.tarifa, cost_amount=round(p.coste_hora * 4, 2),
                     description="Gestión y administración", is_approved=False, is_billable=False,
                     work_type="internal", is_invoiced=False, is_active=True, created_at=utc(d, 18))


def _ids(db, sql_select) -> set:
    return {x for (x,) in db.execute(sql_select)}


def _bandejas(db, ctx, b: _Bandeja, personas) -> None:
    AR, AS, D = M("approval_requests"), M("approval_request_steps"), M("documents")
    con_pendiente = _ids(db, select(AS.approver_user_id).join(AR, AR.id == AS.request_id).where(
        AR.organization_id == ctx.org_id, AR.status == "pending", AS.step_order == AR.current_step).distinct())
    con_propias = _ids(db, select(AR.requested_by).where(AR.organization_id == ctx.org_id).distinct())
    doc = db.execute(select(D.id, D.title).where(D.organization_id == ctx.org_id).limit(1)).first()
    if not doc or "document" not in b.flujo:
        return
    titulo = doc[1]
    for p in personas:
        if p.id not in con_pendiente:
            companero = ctx.elegir([x for x in personas if x.departamento == p.departamento and x.id != p.id] or personas)
            b.solicitud("document", doc[0], f"Revisión entre pares · {titulo} · pedida por {companero.nombre}",
                        companero.id, ctx.hoy - timedelta(days=ctx.rng.randint(0, 4)), "pending", aprobador=p.id)
        if p.id not in con_propias:
            b.solicitud("document", doc[0], f"Revisión de documento · {titulo}", p.id,
                        ctx.hoy - timedelta(days=ctx.rng.randint(5, 40)), "approved")


def _tareas_y_proyecto(db, ctx, lote: Lote, personas) -> None:
    T, PM, P = M("tasks"), M("project_members"), M("projects")
    con = _ids(db, select(T.assignee_id).where(T.organization_id == ctx.org_id).distinct()) | \
        _ids(db, select(PM.user_id).where(PM.organization_id == ctx.org_id).distinct())
    estructura = db.execute(select(P.id).where(P.organization_id == ctx.org_id, P.code == CODIGO_ESTRUCTURA)).scalar()
    if not estructura:
        return
    n = db.execute(select(func.count()).select_from(T).where(T.project_id == estructura)).scalar() or 0
    for p in personas:
        if p.id in con:
            continue
        lote.add("project_members", project_id=estructura, user_id=p.id, role="stakeholder", allocation_pct=100,
                 is_active=True, start_date=max(p.alta, ctx.inicio), created_at=utc(max(p.alta, ctx.inicio)))
        for k, titulo in enumerate(TAREAS_CORPORATIVAS.get(p.departamento, ["Gestión del área", "Informe mensual"])):
            n += 1
            ini = ctx.hoy - timedelta(days=20 - 7 * k)
            lote.add("tasks", code=f"TSK-INT-{n:05d}", project_id=estructura, title=titulo, assignee_id=p.id,
                     reporter_id=p.manager_id, status=["in_progress", "todo", "done"][k % 3], priority="medium",
                     estimated_hours=8.0, issue_type="task", start_date=ini, due_date=ini + timedelta(days=14),
                     is_active=True, progress_pct=[50.0, 0.0, 100.0][k % 3], created_at=utc(ini), version=1)


def _ausencias(db, ctx, lote: Lote, personas) -> None:
    A, TA = M("absences"), M("tipos_de_ausencia")
    con = _ids(db, select(A.user_id).where(A.organization_id == ctx.org_id).distinct())
    tipo = db.execute(select(TA.id).where(TA.organization_id == ctx.org_id, TA.clave == "vacation")).scalar()
    for p in personas:
        if p.id in con:
            continue
        ini = ctx.hoy + timedelta(days=ctx.rng.randint(20, 80))
        ini += timedelta(days=(7 - ini.weekday()) % 7)
        lote.add("absences", user_id=p.id, type="vacation", absence_type_id=tipo, status="pending", is_active=True,
                 start_date=ini, end_date=ini + timedelta(days=4), working_days=5.0, unit="dias", amount=5.0,
                 modo="dias", reason="[h] Vacaciones", requested_at=utc(ctx.hoy - timedelta(days=1)),
                 created_at=utc(ctx.hoy - timedelta(days=1)))


AVISOS = [("approval_requested", "Tienes solicitudes pendientes de aprobar", "approvals", "/approvals"),
          ("timesheet_reminder", "Recuerda enviar tu parte de horas de la semana", "timesheets", "/timesheets"),
          ("task_assigned", "Se te ha asignado una tarea nueva", "tasks", "/tasks"),
          ("expense_approved", "Tu gasto ha sido aprobado", "expenses", "/expenses"),
          ("sprint_started", "Ha empezado un sprint en tu proyecto", "sprints", "/sprints"),
          ("system", "Nueva versión de contecflow disponible", None, "/")]


def _avisos(db, ctx, r: Recuento, personas) -> None:
    N = M("notifications")
    con = _ids(db, select(N.user_id).where(N.organization_id == ctx.org_id, N.user_id.isnot(None)).distinct())
    filas = []
    for p in personas:
        if p.id in con:
            continue
        for k, (tipo, titulo, recurso, url) in enumerate(ctx.elegir(AVISOS, k=ctx.rng.randint(3, 6))):
            cuando = utc(ctx.hoy - timedelta(days=k * 3 + ctx.rng.randint(0, 2)), 9 + k)
            filas.append({"canal": "general", "user_id": p.id, "type": tipo, "title": titulo, "resource": recurso,
                          "action_url": url, "is_read": k > 1, "read_at": cuando + timedelta(hours=2) if k > 1 else None,
                          "is_active": True, "created_at": cuando})
    r.insertar(N.__table__, filas)


#: Cómo se llama en castellano cada disparador (los textos de la pantalla de automatizaciones).
_DISPARADORES = {
    "task_created": "Tarea creada",
    "task_status_changed": "Estado de tarea cambiado",
    "task_assigned": "Tarea asignada",
    "task_completed": "Tarea completada",
    "task_blocked": "Tarea bloqueada",
    "task_overdue": "Tarea vencida",
    "task_deadline_approaching": "Fecha límite de tarea próxima",
    "project_created": "Proyecto creado",
    "project_status_changed": "Estado de proyecto cambiado",
    "budget_threshold": "Presupuesto supera umbral",
    "risk_score_high": "Puntuación de riesgo alta",
    "sprint_started": "Sprint iniciado",
    "sprint_ended": "Sprint finalizado",
    "timesheet_submitted": "Hoja de horas enviada",
    "timesheet_rejected": "Hoja de horas rechazada",
    "timesheet_not_submitted": "Hoja de horas no enviada",
    "absence_requested": "Ausencia solicitada",
    "absence_approved": "Ausencia aprobada",
    "absence_rejected": "Ausencia rechazada",
    "ticket_created": "Ticket creado",
    "ticket_resolved": "Ticket resuelto",
    "ticket_reopened": "Ticket reabierto",
    "ticket_escalated": "Ticket escalado",
    "ticket_sla_at_risk": "SLA de ticket en riesgo",
    "ticket_sla_breached": "SLA de ticket incumplido",
    "expense_submitted": "Gasto enviado",
    "expense_approved": "Gasto aprobado",
    "expense_rejected": "Gasto rechazado",
    "opportunity_stage_changed": "Oportunidad cambia de etapa",
    "invoice_sent": "Factura enviada",
    "invoice_paid": "Factura cobrada",
    "invoice_overdue": "Factura vencida",
    "approval_requested": "Aprobación pedida",
    "approval_approved": "Aprobación aprobada",
    "approval_rejected": "Aprobación rechazada",
    "scheduled": "Programada (calendario)",
}


def _disparadores(db, ctx, r: Recuento) -> None:
    from app.models.automations import TriggerType
    R, E = M("automation_rules"), M("automation_executions")
    con_regla = _ids(db, select(R.trigger_type).where(R.organization_id == ctx.org_id).distinct())
    nuevas = [{"name": f"Aviso automático · {_DISPARADORES[t.value]}", "is_active": True, "is_global": True,
               "trigger_type": t.value, "description": "Avisa al responsable cuando ocurre el evento",
               "actions": js([{"type": "notify_role", "params": {"role": "pm", "message": _DISPARADORES[t.value]}}]),
               "run_count": 0, "created_at": utc(ctx.inicio)} for t in TriggerType if t.value not in con_regla]
    r.insertar(R, nuevas)
    sin_ejec = db.execute(select(R.id, R.trigger_type).where(R.organization_id == ctx.org_id, ~R.id.in_(
        select(E.rule_id).where(E.organization_id == ctx.org_id)))).all()
    filas = []
    for rid, disparo in sin_ejec:
        for _ in range(ctx.rng.randint(12, 60)):
            filas.append({"rule_id": rid, "trigger_context": js({"origen": disparo}), "success": ctx.rng.random() > 0.04,
                          "actions_taken": js(["notify_role"]), "executed_at": ctx.instante()})
    r.insertar(E, filas)


def _procesos_sin_instancias(db, ctx, r: Recuento, personas) -> None:
    P, V, I = M("bpmn_processes"), M("bpmn_process_versions"), M("bpmn_instances")
    procesos = db.execute(select(P.id, P.key, P.latest_version).where(
        P.organization_id == ctx.org_id, P.is_active.is_(True), ~P.id.in_(select(I.process_id)))).all()
    instancias, pasos = [], []
    for pid, clave, version in procesos:
        xml = db.execute(select(V.bpmn_xml).where(V.process_id == pid).order_by(V.version.desc()).limit(1)).scalar() or ""
        elementos = re.findall(r'<bpmn:(startEvent|endEvent|task|userTask|serviceTask)\s+id="([^"]+)"(?:\s+name="([^"]*)")?',
                               xml) or [("startEvent", "Inicio", "Inicio"), ("endEvent", "Fin", "Fin")]
        for n in range(ctx.rng.randint(10, 30)):
            _instancia_generica(ctx, pid, clave, version or 1, elementos, ctx.elegir(personas), n, instancias, pasos)
    ids = r.insertar(I, instancias)
    for p in pasos:
        p["instance_id"] = ids[p.pop("_n")]
    r.insertar(M("bpmn_instance_steps"), pasos)


def _instancia_generica(ctx, pid, clave, version, elementos, quien, n, instancias, pasos) -> None:
    ini = ctx.instante(max(quien.alta, ctx.inicio))
    vivo = ini.date() > ctx.hoy - timedelta(days=30)
    k = len(instancias)
    instancias.append({"process_id": pid, "version": version, "status": "running" if vivo else "completed",
                       "started_by_user_id": quien.id, "started_at": ini,
                       "business_key": f"{clave[:14].upper()}-{ini:%Y}-{n + 1:04d}",
                       "ended_at": None if vivo else ini + timedelta(hours=8)})
    for j, (tipo, eid, nombre) in enumerate(elementos):
        hecho = not vivo or j < len(elementos) - 1
        pasos.append({"_n": k, "element_id": eid, "element_type": tipo, "name": (nombre or eid)[:255],
                      "status": "completed" if hecho else "active", "attempts": 1, "created_at": ini + timedelta(hours=j),
                      "completed_at": ini + timedelta(hours=j, minutes=30) if hecho else None,
                      "assignee_user_id": quien.manager_id if tipo != "startEvent" else None})


def _politicas(db, ctx, r: Recuento) -> None:
    PE, E, AR = M("politica_evaluaciones"), M("expenses"), M("approval_requests")
    if db.execute(select(PE.id).where(PE.organization_id == ctx.org_id).limit(1)).first():
        return
    sol = dict(db.execute(select(AR.entity_id, AR.id).where(AR.organization_id == ctx.org_id,
                                                           AR.entity_type == "expense")).all())
    filas = []
    for g in db.execute(select(E.id, E.policy_flags, E.submitted_at, E.reviewed_by).where(
            E.organization_id == ctx.org_id, E.submitted_at.isnot(None)).limit(4000)):
        fuera = bool(g.policy_flags)
        filas.append({"dominio": "gastos", "entidad_id": g.id, "momento": "envio",
                      "decision": "require_approval" if fuera else "allow",
                      "resultado": g.policy_flags or js({"decision": "allow", "avisos": []}),
                      "explicacion": js([{"politica": "Gastos de viaje", "cumple": not fuera}]),
                      "solicitud_id": sol.get(g.id), "evaluado_por": g.reviewed_by, "created_at": g.submitted_at})
    r.insertar(PE, filas)


def _fotos_de_estado(db, ctx, r: Recuento) -> None:
    TS, T, P = M("task_state_snapshots"), M("tasks"), M("projects")
    if db.execute(select(TS.id).where(TS.organization_id == ctx.org_id).limit(1)).first():
        return
    activos = [p for (p,) in db.execute(select(P.id).where(P.organization_id == ctx.org_id, P.status == "active"))]
    filas = []
    for pid in activos:
        cuenta = db.execute(select(T.status, func.count()).where(T.project_id == pid).group_by(T.status)).all()
        for dias in range(0, 60, 3):
            d = ctx.hoy - timedelta(days=dias)
            for estado, n in cuenta:
                filas.append({"project_id": pid, "snap_date": d.isoformat(), "status": str(getattr(estado, "value", estado)),
                              "count": max(0, int(n) - dias // 10), "created_at": utc(d, 23)})
    r.insertar(TS, filas)


#: Diseños del service desk (nombre, tipo de proceso, nodos intermedios `(id, tipo, etiqueta)`).
DISENOS_SD = [("Incidencia con escalado", "ticket", [("triage", "state", "Clasificación"), ("n2", "state", "Segundo nivel")]),
              ("Cambio con aprobación del CAB", "change", [("cab", "approval", "Aprobación del CAB"),
                                                           ("despliegue", "action", "Despliegue")]),
              ("Petición con visto bueno", "approval", [("vb", "approval", "Visto bueno"), ("aviso", "notify", "Aviso")])]


def _grafo(nodos) -> dict:
    todos = [("start", "start", "Inicio")] + nodos + [("end", "end", "Fin")]
    return {"nodes": [{"id": i, "type": t, "label": e} for i, t, e in todos],
            "edges": [{"source": a[0], "target": b[0], "branch": "approved" if a[1] == "approval" else "next"}
                      for a, b in zip(todos, todos[1:], strict=False)]}


def _disenador_sd(db, ctx, r: Recuento) -> None:
    """Diseños del service desk publicados con ejecuciones sobre tickets (si nadie los sembró)."""
    RUN, T = M("sd_workflow_runs"), M("sd_tickets")
    if db.execute(select(func.count()).select_from(RUN).where(RUN.organization_id == ctx.org_id)).scalar():
        return
    tickets = [t for (t,) in db.execute(select(T.id).where(T.organization_id == ctx.org_id).limit(120))]
    if not tickets:
        return
    for n, (nombre, tipo, nodos) in enumerate(DISENOS_SD):
        alta = ctx.hoy - timedelta(days=700 - 100 * n)
        bp = r.insertar(M("sd_workflow_blueprints"), [{"name": nombre, "description": f"Flujo de {nombre.lower()}",
                        "process_type": tipo, "scope": "global", "latest_version": 1, "status": "published",
                        "is_active": True, "created_at": utc(alta), "updated_at": utc(alta)}])[0]
        ver = r.insertar(M("sd_workflow_blueprint_versions"), [{"blueprint_id": bp, "version": 1,
                         "graph_json": js(_grafo(nodos)), "is_published": True, "published_at": utc(alta),
                         "created_at": utc(alta)}])[0]
        _ejecuciones(ctx, r, bp, ver, nodos, tickets[n::3])


def _ejecuciones(ctx, r: Recuento, bp, ver, nodos, tickets) -> None:
    runs, pasos = [], []
    for k, tid in enumerate(tickets):
        ini = utc(ctx.hoy - timedelta(days=ctx.rng.randint(1, 600)), 9)
        estado = "completed" if k % 5 else ctx.rng.choice(["waiting", "running", "cancelled"])
        hechos = nodos if estado == "completed" else nodos[:1]
        runs.append({"blueprint_id": bp,
                     "blueprint_version_id": ver, "blueprint_version": 1, "target_entity_type": "ticket",
                     "target_entity_id": tid, "status": estado,
                     "current_node_id": None if estado == "completed" else nodos[0][0], "context_json": {"origen": "demo"},
                     "started_at": ini, "completed_at": ini + timedelta(hours=30) if estado == "completed" else None,
                     "updated_at": ini + timedelta(hours=30)})
        pasos.append([(i, t, ini + timedelta(hours=8 * (j + 1))) for j, (i, t, _e) in enumerate(hechos)])
    ids = r.insertar(M("sd_workflow_runs"), runs)
    r.insertar(M("sd_workflow_run_steps"), [
        {"run_id": rid, "node_id": nodo, "node_type": tipo, "status": "done", "branch_taken": "next",
         "payload_json": {}, "created_at": cuando, "completed_at": cuando}
        for rid, lista in zip(ids, pasos, strict=True) for nodo, tipo, cuando in lista])
