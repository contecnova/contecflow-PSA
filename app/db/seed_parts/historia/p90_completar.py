"""Completar huecos: ningún proyecto, cliente ni persona de la demo con algo vacío.

ORDEN 970 (no 90): tiene que ir **después** de todos los módulos de dominio (personas, proyectos,
finanzas, aprobaciones, flujos tardíos 950-960…) para ver lo que ya crearon y completar solo lo que
falte, y antes del relleno genérico (999). `SIEMPRE`: idempotente, solo rellena hasta los objetivos.

Qué es «vacío» lo define `_completitud.py` (lo mismo que mide `scripts/medir_siembra_demo.py`).
Aquí los objetivos son más ricos que «al menos uno» (`OBJETIVO_*`), y los datos son coherentes:
miembros reales del proyecto imputan en días laborables dentro de las fechas del proyecto, las
tareas cuelgan de épicas y, si el proyecto es ágil, de sprints; los cambios de alcance llevan su
solicitud de aprobación (pendiente para el jefe de proyecto en los más recientes); los clientes
tienen contactos, contrato sobre uno de sus proyectos, facturas con líneas, tickets y documentos.
"""
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select, text

from app.db.buscar_texto import empieza_por
from app.db.seed_parts.historia import _completitud as C

ORDEN = 970
SIEMPRE = True

OBJETIVO_PROYECTO = {"miembros": 4, "épicas": 3, "tareas": 30, "sprints": 6, "hitos": 3, "riesgos": 3,
                     "documentos": 2, "imputaciones": 120, "flujos y aprobaciones": 2}
OBJETIVO_CLIENTE = {"contactos": 3, "proyectos": 1, "contratos": 1, "facturas": 6, "tickets": 8, "documentos": 2}

EPICAS = ("Autenticación y accesos", "Panel de control", "Integración con el ERP", "Informes y analítica",
          "Migración de datos", "Notificaciones", "Portal de clientes", "Rendimiento y escalado",
          "Cumplimiento RGPD", "Aplicación móvil", "Facturación electrónica", "Búsqueda avanzada")
VERBOS = ("Diseñar", "Implementar", "Revisar", "Probar", "Documentar", "Desplegar", "Corregir", "Optimizar",
          "Validar con el cliente", "Automatizar")
OBJETOS = ("el formulario de alta", "la API de pedidos", "el informe mensual", "la pantalla de login",
           "los permisos por rol", "la exportación a Excel", "el cuadro de mando", "la carga nocturna",
           "las alertas por correo", "el flujo de aprobación", "la integración SSO", "el buscador")
HITOS = ("Arranque del proyecto", "Análisis funcional cerrado", "Entrega del primer incremento",
         "Pruebas de aceptación (UAT)", "Puesta en producción", "Cierre y lecciones aprendidas")
RIESGOS = ("Retraso en la entrega de datos del cliente", "Rotación de personas clave", "Cambio de alcance no "
           "controlado", "Dependencia de un proveedor externo", "Rendimiento insuficiente en producción",
           "Falta de disponibilidad de usuarios para UAT", "Incumplimiento normativo")
DOCUMENTOS_PROYECTO = ("Acta de constitución", "Plan de proyecto", "Especificación funcional", "Plan de pruebas",
                       "Acta de reunión de seguimiento", "Informe de cierre")
DOCUMENTOS_CLIENTE = ("Contrato marco firmado", "Acuerdo de confidencialidad", "Propuesta comercial",
                      "Acuerdo de nivel de servicio")
TICKETS = ("No puedo acceder al portal", "Error al exportar el informe", "Solicitud de alta de usuario",
           "Lentitud en la aplicación", "Duda sobre la factura", "Cambio de contraseña", "Fallo en la integración",
           "Petición de nuevo informe")
CARGOS = ("Director de TI", "Responsable de compras", "Jefa de proyecto", "Administrador de sistemas",
          "Directora financiera", "Responsable de calidad")


# ── Utilidades ────────────────────────────────────────────────────────────────
def _correlativos(db, columna, prefijo: str, n: int) -> list[str]:
    """`n` códigos `PREFIJO-00001…` que no existen aún (sigue la numeración de la base)."""
    valores = db.execute(select(columna).where(empieza_por(columna, f"{prefijo}-"))).scalars().all()
    maximo = max((int(m.group(1)) for v in valores if (m := re.search(r"(\d+)$", v or ""))), default=0)
    return [f"{prefijo}-{maximo + i + 1:05d}" for i in range(n)]


def _ventana(ctx, p) -> tuple[date, date]:
    inicio = p.start_date or ctx.inicio
    fin = min(p.end_date_planned or ctx.hoy, ctx.hoy)
    return (inicio, fin) if fin > inicio else (inicio, inicio + timedelta(days=90))


def _instante(d: date, ctx) -> datetime:
    return datetime.combine(d, time(ctx.rng.randint(8, 18), ctx.rng.randint(0, 59)), tzinfo=timezone.utc)


def _faltan(cuentas: dict, nombre: str, ident, objetivo: dict) -> int:
    return max(objetivo[nombre] - cuentas[nombre].get(str(ident), 0), 0)


class _Datos:
    """Proyectos, clientes, personas y recuentos de la empresa demo (se recargan tras cada fase)."""

    def __init__(self, db, ctx):
        from app.models.project import Project
        self.db, self.ctx = db, ctx
        self.proyectos = db.execute(select(Project).where(Project.organization_id == ctx.org_id)).scalars().all()
        conexion = db.connection()
        self.personas = [u for u, _ in conexion.execute(text(C.SQL_PERSONAS), {"o": ctx.org_id}).all()]
        self.clientes = conexion.execute(text(C.SQL_CLIENTES), {"o": ctx.org_id}).all()
        self.por_proyecto = C.recuentos(conexion, C.POR_PROYECTO, ctx.org_id)
        self.por_cliente = C.recuentos(conexion, C.POR_CLIENTE, ctx.org_id)
        self.miembros: dict[str, list] = {}
        for pid, uid in conexion.execute(text("SELECT project_id, user_id FROM project_members "
                                              "WHERE organization_id = :o"), {"o": ctx.org_id}).all():
            self.miembros.setdefault(str(pid), []).append(uid)

    def equipo(self, p) -> list:
        return self.miembros.get(str(p.id)) or ([p.pm_id] if p.pm_id else self.personas[:1])


# ── Proyectos ────────────────────────────────────────────────────────────────
def _miembros(db, ctx, d: _Datos) -> dict:
    from app.models.project import ProjectMember
    filas = []
    for p in d.proyectos:
        faltan = _faltan(d.por_proyecto, "miembros", p.id, OBJETIVO_PROYECTO)
        libres = [u for u in d.personas if u not in d.miembros.get(str(p.id), [])]
        for i, uid in enumerate(ctx.elegir(libres, k=faltan) if faltan else []):
            inicio, fin = _ventana(ctx, p)
            filas.append({"project_id": p.id, "user_id": uid, "allocation_pct": ctx.elegir((25, 50, 50, 75, 100)),
                          "role": "lead" if i == 0 and not d.miembros.get(str(p.id)) else ctx.elegir(
                              ("developer", "developer", "analyst", "qa", "designer", "devops")),
                          "start_date": inicio, "is_active": True})
    return {"project_members": len(ctx.insertar_masivo(db, ProjectMember, filas))}


def _epicas_y_tareas(db, ctx, d: _Datos) -> dict:
    from app.models.epics import Epic, EpicTask
    from app.models.task import Task
    epicas, tareas, enlaces = [], [], []
    for p in d.proyectos:
        inicio, fin = _ventana(ctx, p)
        # 13-12-2026: el estado lo pone `p999_coherencia` por el avance de sus tareas; antes era al azar
        # (y con `todo`, que no es un estado de épica) y salían épicas al 100 % «En progreso».
        nuevas = [{"id": None, "project_id": p.id, "title": t, "status": "open",
                   "priority": ctx.elegir(("high", "medium", "low")), "start_date": inicio, "end_date": fin,
                   "sort_order": i, "description": f"Épica del proyecto {p.code}: {t.lower()}."}
                  for i, t in enumerate(ctx.elegir(EPICAS, k=_faltan(d.por_proyecto, "épicas", p.id, OBJETIVO_PROYECTO)))]
        ids_epicas = ctx.insertar_masivo(db, Epic, nuevas) + _ids(db, Epic, p.id)
        epicas += nuevas
        n = _faltan(d.por_proyecto, "tareas", p.id, OBJETIVO_PROYECTO)
        codigos = _correlativos(db, Task.__table__.c.code, f"{p.code[:8]}-T", n) if n else []
        for codigo in codigos:
            tareas.append(_tarea(ctx, p, d, codigo, inicio, fin))
        ids_tareas = ctx.insertar_masivo(db, Task, tareas[-n:] if n else [])
        enlaces += [{"epic_id": ctx.elegir(ids_epicas), "task_id": t} for t in ids_tareas if ids_epicas]
    ctx.insertar_masivo(db, EpicTask, enlaces)
    return {"epics": len(epicas), "tasks": len(tareas), "epic_tasks": len(enlaces)}



def _ids(db, modelo, proyecto) -> list:
    return list(db.execute(select(modelo.id).where(modelo.project_id == proyecto)).scalars().all())


def _tarea(ctx, p, d: _Datos, codigo: str, inicio: date, fin: date) -> dict:
    dia = ctx.fecha(inicio, fin)
    hecha = dia < ctx.hoy - timedelta(days=30) and ctx.rng.random() < 0.85
    estado = "done" if hecha else ctx.elegir(("todo", "in_progress", "in_review", "blocked", "backlog"))
    return {"code": codigo, "project_id": p.id, "title": f"{ctx.elegir(VERBOS)} {ctx.elegir(OBJETOS)}",
            "description": "Tarea planificada en la reunión de seguimiento; criterios de aceptación acordados.",
            "assignee_id": ctx.elegir(d.equipo(p)), "reporter_id": p.pm_id, "status": estado,
            "priority": ctx.elegir(("medium", "medium", "high", "low", "critical")),
            "estimated_hours": ctx.elegir((2, 4, 6, 8, 12, 16, 24)), "story_points": ctx.elegir((1, 2, 3, 5, 8)),
            "start_date": dia, "due_date": dia + timedelta(days=ctx.rng.randint(3, 20)),
            "completed_at": _instante(dia + timedelta(days=ctx.rng.randint(1, 15)), ctx) if hecha else None,
            "progress_pct": 100 if hecha else ctx.elegir((0, 20, 50, 80)), "created_at": _instante(dia, ctx),
            "created_by": p.pm_id}


def _sprints(db, ctx, d: _Datos) -> dict:
    from app.models.sprints import Sprint, SprintTask
    from app.models.task import Task
    sprints, enlaces = 0, []
    for p in d.proyectos:
        if str(getattr(p.project_type, "value", p.project_type)) not in C.TIPOS_AGILES:
            continue
        faltan = _faltan(d.por_proyecto, "sprints", p.id, OBJETIVO_PROYECTO)
        if not faltan:
            continue
        inicio, fin = _ventana(ctx, p)
        base = d.por_proyecto["sprints"].get(str(p.id), 0)
        filas = []
        for i in range(faltan):
            ini = inicio + timedelta(days=14 * (base + i))
            estado = "completed" if ini + timedelta(days=14) < ctx.hoy else (
                "active" if ini <= ctx.hoy else "planning")
            puntos = ctx.rng.randint(20, 45)
            filas.append({"project_id": p.id, "number": base + i + 1, "name": f"Sprint {base + i + 1}",
                          "goal": f"Cerrar {ctx.elegir(OBJETOS)}", "status": estado, "start_date": ini,
                          "end_date": ini + timedelta(days=13), "planned_points": puntos,
                          "completed_points": puntos - ctx.rng.randint(0, 8) if estado == "completed" else 0})
        ids = ctx.insertar_masivo(db, Sprint, filas)
        sprints += len(ids)
        tareas = _ids(db, Task, p.id)
        enlaces += [{"sprint_id": ctx.elegir(ids), "task_id": t, "backlog_order": n} for n, t in enumerate(tareas)]
    ctx.insertar_masivo(db, SprintTask, enlaces)
    return {"sprints": sprints, "sprint_tasks": len(enlaces)}


def _hitos_y_riesgos(db, ctx, d: _Datos) -> dict:
    from app.models.financial import ProjectMilestone
    from app.models.pipeline import Risk
    hitos, riesgos = [], []
    for p in d.proyectos:
        inicio, fin = _ventana(ctx, p)
        for i, nombre in enumerate(HITOS[:_faltan(d.por_proyecto, "hitos", p.id, OBJETIVO_PROYECTO)]):
            dia = inicio + (fin - inicio) * (i + 1) / (len(HITOS) + 1)
            hitos.append({"project_id": p.id, "name": nombre, "due_date": dia, "sort_order": i,
                          "is_completed": dia < ctx.hoy, "completed_date": dia if dia < ctx.hoy else None,
                          "is_go_live": nombre == "Puesta en producción"})
        n = _faltan(d.por_proyecto, "riesgos", p.id, OBJETIVO_PROYECTO)
        for codigo in (_correlativos(db, Risk.__table__.c.code, f"R-{p.code[:8]}", n) if n else []):
            riesgos.append({"code": codigo, "project_id": p.id, "title": ctx.elegir(RIESGOS),
                            "probability": ctx.elegir(("low", "medium", "high")),
                            "impact": ctx.elegir(("minor", "moderate", "major")),
                            "status": ctx.elegir(("identified", "mitigating", "monitoring", "closed")),
                            "owner_id": p.pm_id, "identified_date": ctx.fecha(inicio, fin),
                            "mitigation_plan": "Seguimiento semanal y plan de contingencia acordado con el cliente."})
    ctx.insertar_masivo(db, ProjectMilestone, hitos)
    ctx.insertar_masivo(db, Risk, riesgos)
    return {"project_milestones": len(hitos), "risks": len(riesgos)}


def _imputaciones(db, ctx, d: _Datos) -> dict:
    from app.models.imputation import Imputation
    from app.models.task import Task
    filas = []
    for p in d.proyectos:
        n = _faltan(d.por_proyecto, "imputaciones", p.id, OBJETIVO_PROYECTO)
        if not n:
            continue
        inicio, fin = _ventana(ctx, p)
        dias = ctx.fechas_laborables(inicio, fin) or [inicio]
        tareas = _ids(db, Task, p.id) or [None]
        for _ in range(n):
            horas = ctx.elegir((1, 2, 2, 3, 4, 4, 6, 8))
            filas.append({"user_id": ctx.elegir(d.equipo(p)), "project_id": p.id, "task_id": ctx.elegir(tareas),
                          "date": ctx.elegir(dias), "hours": horas, "is_billable": bool(p.is_billable),
                          "is_approved": True, "description": f"{ctx.elegir(VERBOS)} {ctx.elegir(OBJETOS)}",
                          "work_type": ctx.elegir(("development", "meeting", "analysis", "testing"))})
    return {"imputations": len(ctx.insertar_masivo(db, Imputation, filas))}


def _cambios_y_aprobaciones(db, ctx, d: _Datos) -> dict:
    from app.models.resources import ChangeRequest
    cambios, solicitudes = [], []
    for p in d.proyectos:
        n = _faltan(d.por_proyecto, "flujos y aprobaciones", p.id, OBJETIVO_PROYECTO)
        if not n:
            continue
        inicio, fin = _ventana(ctx, p)
        for codigo in _correlativos(db, ChangeRequest.__table__.c.code, f"CR-{p.code[:8]}", n):
            dia = ctx.fecha(inicio, fin)
            pendiente = dia > ctx.hoy - timedelta(days=45) or ctx.rng.random() < 0.15
            cambios.append({"code": codigo, "project_id": p.id, "title": f"Ampliar {ctx.elegir(OBJETOS)}",
                            "description": "El cliente solicita ampliar el alcance tras la revisión del incremento.",
                            "impact": ctx.elegir(("low", "medium", "high")), "cost_impact": ctx.importe(500, 15000),
                            "schedule_impact_days": ctx.rng.randint(0, 20),
                            "status": "submitted" if pendiente else ctx.elegir(("approved", "rejected", "implemented")),
                            "requested_by": ctx.elegir(d.equipo(p)), "submitted_at": _instante(dia, ctx)})
            solicitudes.append((p, dia, pendiente))
    ids = ctx.insertar_masivo(db, ChangeRequest, cambios)
    return {"change_requests": len(ids), **_aprobaciones(db, ctx, d, zip(ids, cambios, solicitudes, strict=True))}


def _aprobaciones(db, ctx, d: _Datos, cambios) -> dict:
    from app.models.billing_reports import ApprovalRequest, ApprovalRequestStep
    solicitudes, pasos = [], []
    for cr_id, cr, (p, dia, pendiente) in cambios:
        aprobador = p.pm_id or ctx.elegir(d.personas)
        solicitudes.append({"entity_type": "change_request", "entity_id": cr_id, "requested_by": cr["requested_by"],
                            "entity_summary": f"{cr['code']} · {cr['title']}", "current_step": 1,
                            "status": "pending" if pendiente else "approved",
                            "final_decision": None if pendiente else "approved",
                            "completed_at": None if pendiente else _instante(dia + timedelta(days=3), ctx),
                            "step_started_at": _instante(dia, ctx), "created_at": _instante(dia, ctx)})
        pasos.append({"step_order": 1, "name": "Aprobación del jefe de proyecto", "approver_type": "user",
                      "approver_user_id": aprobador})
    ids = ctx.insertar_masivo(db, ApprovalRequest, solicitudes)
    for rid, paso in zip(ids, pasos, strict=True):
        paso["request_id"] = rid
    ctx.insertar_masivo(db, ApprovalRequestStep, pasos)
    return {"approval_requests": len(ids), "approval_request_steps": len(pasos)}


# ── Documentos (de proyectos y de clientes) ───────────────────────────────────
def _documentos(db, ctx, entidad: str, destinos: list[tuple[str, int]], titulos) -> dict:
    """`destinos`: [(id de la entidad, cuántos faltan)]. Documento + versión 1 + enlace a la ficha."""
    from app.models.documents import Document, DocumentoEnlace, DocumentVersion
    docs, enlaces = [], []
    for ident, faltan in destinos:
        for titulo in ctx.elegir(titulos, k=faltan):
            docs.append({"title": titulo, "description": f"{titulo} ({entidad}).", "created_by": ctx.elegir(
                ctx.obtener("usuarios")), "created_at": ctx.instante()})
            enlaces.append({"entidad": entidad, "entidad_id": str(ident), "rol": "relacionado"})
    ids = ctx.insertar_masivo(db, Document, docs)
    versiones = [{"document_id": i, "version_num": 1, "file_key": f"demo/documentos/{i}.pdf",
                  "file_name": f"{doc['title']}.pdf", "file_size": ctx.rng.randint(40_000, 900_000),
                  "file_mime_type": "application/pdf", "created_by": doc["created_by"]}
                 for i, doc in zip(ids, docs, strict=True)]
    ctx.insertar_masivo(db, DocumentVersion, versiones)
    for i, enlace in zip(ids, enlaces, strict=True):
        enlace["documento_id"] = i
    ctx.insertar_masivo(db, DocumentoEnlace, enlaces)
    return {"documents": len(ids), "document_versions": len(versiones), "documentos_enlaces": len(enlaces)}


def _documentos_de_proyectos(db, ctx, d: _Datos) -> dict:
    destinos = [(p.id, _faltan(d.por_proyecto, "documentos", p.id, OBJETIVO_PROYECTO)) for p in d.proyectos]
    return _documentos(db, ctx, "project", [x for x in destinos if x[1]], DOCUMENTOS_PROYECTO)


# ── Clientes ──────────────────────────────────────────────────────────────────
def _proyectos_de_clientes(db, ctx, d: _Datos) -> dict:
    """Un cliente sin proyectos recibe uno (el resto se completa en la fase de proyectos)."""
    from app.models.project import Project
    sin = [(cid, nombre) for cid, nombre in d.clientes if not d.por_cliente["proyectos"].get(str(cid))]
    codigos = _correlativos(db, Project.__table__.c.code, "PRJ-C", len(sin)) if sin else []
    filas = []
    for (cid, nombre), codigo in zip(sin, codigos, strict=True):
        inicio = ctx.fecha(ctx.inicio, ctx.hoy - timedelta(days=120))
        filas.append({"code": codigo, "name": f"Servicio gestionado {nombre}"[:255], "client_id": cid,
                      "client_name": nombre, "project_type": "maintenance", "status": "active",
                      "start_date": inicio, "end_date_planned": inicio + timedelta(days=ctx.rng.randint(180, 900)),
                      "pm_id": ctx.elegir(d.personas), "is_billable": True, "billing_type": "time_material",
                      "budget_hours": ctx.rng.randint(300, 3000), "currency": "EUR"})
    return {"projects": len(ctx.insertar_masivo(db, Project, filas))}


def _contactos(db, ctx, d: _Datos) -> dict:
    from app.models.clients import ClientContact
    filas = []
    for cid, _ in d.clientes:
        for i in range(_faltan(d.por_cliente, "contactos", cid, OBJETIVO_CLIENTE)):
            nombre = ctx.nombre_persona()
            filas.append({"client_id": cid, "full_name": nombre, "email": ctx.email_de(nombre, "cliente.example.com"),
                          "job_title": ctx.elegir(CARGOS), "is_primary": i == 0,
                          "role": ctx.elegir(("primary", "billing", "technical", "executive")), "is_active": True,
                          "phone": f"+34 9{ctx.rng.randint(10, 99)} {ctx.rng.randint(100, 999)} {ctx.rng.randint(100, 999)}"})
    return {"client_contacts": len(ctx.insertar_masivo(db, ClientContact, filas))}


def _proyecto_de(d: _Datos, cid):
    return next((p for p in d.proyectos if str(p.client_id) == str(cid)), None)


def _contratos_y_facturas(db, ctx, d: _Datos) -> dict:
    from app.models.billing_reports import Invoice, InvoiceLine
    from app.models.pipeline import Contract
    contratos, facturas = [], []
    for cid, nombre in d.clientes:
        p = _proyecto_de(d, cid)
        if p is None:
            continue
        inicio, fin = _ventana(ctx, p)
        if _faltan(d.por_cliente, "contratos", cid, OBJETIVO_CLIENTE):
            contratos.append({"code": _correlativos(db, Contract.__table__.c.code, "CTR-C", len(contratos) + 1)[-1],
                              "name": f"Contrato de servicios {nombre}"[:255], "project_id": p.id, "client_id": cid,
                              "client_name": nombre, "contract_type": "time_material", "status": "active",
                              "total_amount": ctx.importe(20_000, 400_000), "hourly_rate": ctx.elegir((55, 65, 75, 90)),
                              "currency": "EUR", "start_date": inicio, "end_date": fin, "signed_date": inicio,
                              "payment_terms": "30 días fecha factura"})
        for _ in range(_faltan(d.por_cliente, "facturas", cid, OBJETIVO_CLIENTE)):
            facturas.append(_factura(ctx, p, cid, nombre, inicio, fin))
    ctx.insertar_masivo(db, Contract, contratos)
    numeros = _correlativos(db, Invoice.__table__.c.number, f"FAC-{ctx.hoy.year}", len(facturas))
    for f, n in zip(facturas, numeros, strict=True):
        f["number"] = n
    ids = ctx.insertar_masivo(db, Invoice, _limpiar_privadas(facturas))
    lineas = [{"invoice_id": i, "description": "Servicios profesionales del periodo", "quantity": f["_horas"],
               "unit": "h", "unit_price": f["_tarifa"], "amount": f["subtotal"], "order": 1}
              for i, f in zip(ids, facturas, strict=True)]
    ctx.insertar_masivo(db, InvoiceLine, lineas)
    return {"contracts": len(contratos), "invoices": len(ids), "invoice_lines": len(lineas)}


def _factura(ctx, p, cid, nombre: str, inicio: date, fin: date) -> dict:
    dia = ctx.fecha(inicio, fin)
    horas, tarifa = ctx.rng.randint(20, 160), ctx.elegir((55, 65, 75, 90))
    subtotal = Decimal(horas * tarifa)
    pagada = dia < ctx.hoy - timedelta(days=45)
    return {"_horas": horas, "_tarifa": tarifa, "project_id": p.id, "client_id": cid, "client_name": nombre,
            "subtotal": subtotal, "tax_rate": Decimal("21"), "tax_amount": subtotal * Decimal("0.21"),
            "total": subtotal * Decimal("1.21"), "currency": "EUR", "issue_date": dia,
            "due_date": dia + timedelta(days=30), "paid_date": dia + timedelta(days=ctx.rng.randint(15, 60)) if pagada
            else None, "status": "paid" if pagada else ctx.elegir(("sent", "sent", "overdue", "draft")),
            "period_from": dia.replace(day=1), "period_to": dia}


def _limpiar_privadas(filas: list[dict]) -> list[dict]:
    return [{k: v for k, v in f.items() if not k.startswith("_")} for f in filas]


def _tickets(db, ctx, d: _Datos) -> dict:
    from app.models.service_desk.tickets import Ticket as SDTicket
    filas = []
    for cid, nombre in d.clientes:
        p = _proyecto_de(d, cid)
        for _ in range(_faltan(d.por_cliente, "tickets", cid, OBJETIVO_CLIENTE)):
            dia = ctx.fecha()
            cerrado = dia < ctx.hoy - timedelta(days=10)
            filas.append({"client_id": cid, "project_id": p.id if p else None, "title": ctx.elegir(TICKETS),
                          "description": f"Abierto por {nombre}. {ctx.elegir(TICKETS)}.", "requester_name": nombre,
                          "ticket_type": ctx.elegir(("incident", "service_request", "question")),
                          "status": "closed" if cerrado else ctx.elegir(("new", "assigned", "in_progress")),
                          "priority": ctx.elegir(("p3_medium", "p3_medium", "p4_low", "p2_high")),
                          "assigned_to_user_id": ctx.elegir(d.personas), "created_at": _instante(dia, ctx),
                          "resolved_at": _instante(dia + timedelta(days=2), ctx) if cerrado else None,
                          "closed_at": _instante(dia + timedelta(days=3), ctx) if cerrado else None,
                          "source": "portal"})
    numeros = _correlativos(db, SDTicket.__table__.c.number, "TCK-C", len(filas))
    for f, n in zip(filas, numeros, strict=True):
        f["number"] = n
    return {"sd_tickets": len(ctx.insertar_masivo(db, SDTicket, filas))}


def _documentos_de_clientes(db, ctx, d: _Datos) -> dict:
    destinos = [(cid, _faltan(d.por_cliente, "documentos", cid, OBJETIVO_CLIENTE)) for cid, _ in d.clientes]
    return _documentos(db, ctx, "client", [x for x in destinos if x[1]], DOCUMENTOS_CLIENTE)


# ── Personas: lo que ve cada una al entrar ────────────────────────────────────
def _huecos_de_personas(db, ctx) -> dict[str, list[str]]:
    """{nombre de lo que ve: [personas sin nada]}."""
    conexion, huecos = db.connection(), {}
    for uid, _ in conexion.execute(text(C.SQL_PERSONAS), {"o": ctx.org_id}).all():
        for nombre, sql in C.LO_QUE_VE.items():
            if not conexion.execute(text(sql), {"u": uid, "o": ctx.org_id}).scalar():
                huecos.setdefault(nombre, []).append(uid)
    return huecos


def _ausencia(ctx, uid, estado: str, dia: date) -> dict:
    tipo = ctx.elegir(("vacation", "vacation", "asuntos_propios", "training", "consulta_medica"))
    dias = 1 if tipo != "vacation" else ctx.rng.randint(2, 10)
    return {"user_id": uid, "type": tipo, "status": estado, "start_date": dia,
            "end_date": dia + timedelta(days=dias - 1), "working_days": dias, "is_active": True,
            "reason": "Solicitud registrada desde el portal del empleado.", "requested_at": _instante(dia, ctx)}


def _solicitudes_de_ausencia(db, ctx, d: _Datos, pares: list[tuple]) -> dict:
    """`pares`: [(quien pide, quien aprueba, pendiente)] → ausencia + solicitud + paso."""
    from app.models.resources import Absence
    from app.models.billing_reports import ApprovalRequest, ApprovalRequestStep
    ausencias, solicitudes = [], []
    for pide, _aprueba, pendiente in pares:
        dia = ctx.hoy + timedelta(days=ctx.rng.randint(7, 40)) if pendiente else ctx.fecha(hasta=ctx.hoy - timedelta(days=30))
        ausencias.append(_ausencia(ctx, pide, "pending" if pendiente else "approved", dia))
        solicitudes.append({"entity_type": "leave", "requested_by": pide, "current_step": 1,
                            "entity_summary": f"Ausencia del {dia:%d/%m/%Y}", "status": "pending" if pendiente
                            else "approved", "final_decision": None if pendiente else "approved",
                            "step_started_at": _instante(min(dia, ctx.hoy), ctx), "created_at": _instante(min(dia, ctx.hoy), ctx)})
    ids_aus = ctx.insertar_masivo(db, Absence, ausencias)
    for sol, aus in zip(solicitudes, ids_aus, strict=True):
        sol["entity_id"] = aus
    ids = ctx.insertar_masivo(db, ApprovalRequest, solicitudes)
    pasos = [{"request_id": r, "step_order": 1, "name": "Aprobación del responsable", "approver_type": "user",
              "approver_user_id": aprueba} for r, (_, aprueba, _) in zip(ids, pares, strict=True)]
    ctx.insertar_masivo(db, ApprovalRequestStep, pasos)
    return {"absences": len(ids_aus), "approval_requests": len(ids), "approval_request_steps": len(pasos)}


def _personas(db, ctx, d: _Datos) -> dict:
    from app.models.enterprise import Notification
    huecos = _huecos_de_personas(db, ctx)
    otros = lambda u: [p for p in d.personas if p != u] or d.personas  # noqa: E731
    pares = [(ctx.elegir(otros(u)), u, True) for u in huecos.get("bandeja de aprobaciones", [])]
    pares += [(u, ctx.elegir(otros(u)), ctx.rng.random() < 0.3) for u in huecos.get("sus solicitudes", [])]
    pares += [(u, ctx.elegir(otros(u)), False) for u in huecos.get("ausencias", [])]
    recuento = _solicitudes_de_ausencia(db, ctx, d, pares) if pares else {}
    recuento.update(_trabajo_de_personas(db, ctx, d, huecos))
    avisos = [{"user_id": u, "canal": "general", "type": "task_assigned", "title": "Tienes una tarea nueva asignada",
               "body": f"{ctx.elegir(VERBOS)} {ctx.elegir(OBJETOS)}", "is_read": False, "created_at": ctx.instante(
                   ctx.hoy - timedelta(days=7))} for u in huecos.get("avisos", [])]
    recuento["notifications"] = len(ctx.insertar_masivo(db, Notification, avisos))
    return recuento


def _trabajo_de_personas(db, ctx, d: _Datos, huecos: dict) -> dict:
    """Sin proyecto o sin imputaciones: miembro de un proyecto en curso e imputaciones en él."""
    from app.models.imputation import Imputation
    from app.models.project import ProjectMember
    activos = [p for p in d.proyectos if (p.end_date_planned or ctx.hoy) >= ctx.hoy - timedelta(days=90)] or d.proyectos
    sin_proyecto = set(huecos.get("tareas o proyectos", []))
    sin_horas = set(huecos.get("imputaciones", []))
    miembros, horas = [], []
    for uid in sorted(sin_proyecto | sin_horas, key=str):
        p = ctx.elegir(activos)
        if uid in sin_proyecto or uid not in d.miembros.get(str(p.id), []):
            miembros.append({"project_id": p.id, "user_id": uid, "role": "developer", "allocation_pct": 50,
                             "start_date": ctx.hoy - timedelta(days=60), "is_active": True})
        for dia in ctx.fechas_laborables(ctx.hoy - timedelta(days=28), ctx.hoy - timedelta(days=1)):
            horas.append({"user_id": uid, "project_id": p.id, "date": dia, "hours": ctx.elegir((4, 6, 8)),
                          "is_billable": bool(p.is_billable), "description": f"{ctx.elegir(VERBOS)} {ctx.elegir(OBJETOS)}"})
    return {"project_members": len(ctx.insertar_masivo(db, ProjectMember, miembros)),
            "imputations": len(ctx.insertar_masivo(db, Imputation, horas))}


#: Fases en orden; cada una ve lo que crearon las anteriores (se recargan los datos).
FASES = (_proyectos_de_clientes, _miembros, _epicas_y_tareas, _sprints, _hitos_y_riesgos, _imputaciones,
         _cambios_y_aprobaciones, _documentos_de_proyectos, _contactos, _contratos_y_facturas, _tickets,
         _documentos_de_clientes, _personas)


def sembrar(db, ctx) -> dict[str, int]:
    recuento: dict[str, int] = {}
    for fase in FASES:
        datos = _Datos(db, ctx)
        if not datos.personas:
            return recuento
        with db.begin_nested():
            for tabla, n in fase(db, ctx, datos).items():
                recuento[tabla] = recuento.get(tabla, 0) + n
        db.flush()
    return recuento
