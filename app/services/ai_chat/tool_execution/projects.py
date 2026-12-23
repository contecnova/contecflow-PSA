"""Herramientas de proyectos: estado, búsqueda, dashboard, presupuesto."""
from __future__ import annotations
import logging

from sqlalchemy import func, or_

from app.models.imputation import Imputation
from app.models.pipeline import Risk
from app.models.project import Project
from app.services.ai_chat.context_service import build_tenant_context
from app.services.ai_chat.tool_execution.politica import buscar_proyecto, proyectos_visibles
from app.services.ai_chat.tool_execution.textos import mensaje as _msg
from app.models.pipeline import ETAPAS_ABIERTAS
from app.models.user import UserRole
from app.schemas import ProjectUpdate
from app.services.gastos_avanzados import totales_por_proyecto
from app.services.project_service import contar_tareas, scope_projects_query, update_and_save_project
from datetime import timedelta


def _get_project_status(tool_input, db, user, now, is_financial_role):
    pid = tool_input.get("project_id", "")
    p = buscar_proyecto(db, user, pid)
    if not p: return {"error": _msg(db, user, "proyecto_no_encontrado")}
    # Punto 41 (09-12-2026, caso 5): contadas en SQL (antes, las tareas enteras con imputaciones y comentarios).
    c = contar_tareas(db, [p.id], now.date()).get(p.id, {})
    done, overdue_count = c.get("hechas", 0), c.get("vencidas", 0)
    hours = db.query(func.sum(Imputation.hours)).filter(Imputation.project_id == p.id).scalar() or 0
    risks_count = db.query(func.count(Risk.id)).filter(
        Risk.project_id == p.id, Risk.status.notin_(["closed"])
    ).scalar() or 0
    # D-32 (01-12-2026): el riesgo calculado sale de la fuente única (estado actual + previsión).
    # import tardío: los tests sustituyen `vigente`
    from app.services.riesgo_de_proyecto import vigente
    try:
        riesgo = vigente(db, p)
    except Exception:  # Nexus responde sin el riesgo calculado antes que fallar
        logging.getLogger(__name__).debug("_get_project_status: excepcion ignorada", exc_info=True)
        riesgo = {}
    return {
        "calculated_risk": riesgo.get("nivel"),
        "calculated_risk_current": riesgo.get("level"),
        "calculated_risk_forecast": (riesgo.get("prevision") or {}).get("nivel"),
        "id": p.id, "code": p.code, "name": p.name, "status": p.status,
        "risk_level": str(p.risk_level), "client": p.client_name,
        "budget_amount": p.budget_amount, "contract_amount": p.contract_amount,
        "budget_hours": p.budget_hours, "hours_logged": round(hours, 1),
        "tasks_total": c.get("total", 0), "tasks_done": done, "tasks_overdue": overdue_count,
        "active_risks": risks_count,
        "start_date": str(p.start_date) if p.start_date else None,
        "end_date_planned": str(p.end_date_planned) if p.end_date_planned else None,
    }


def _search_projects(tool_input, db, user, now, is_financial_role):
    # Segunda auditoría 2026-11: los proyectos que ve el usuario, no toda la empresa.
    q = scope_projects_query(db.query(Project), db, user)
    if tool_input.get("query"):
        term = f"%{tool_input['query']}%"
        q = q.filter(or_(Project.name.ilike(term), Project.client_name.ilike(term),
                         Project.code.ilike(term)))
    status = tool_input.get("status")
    if status and status != "all":
        q = q.filter(Project.status == status)
    if tool_input.get("risk_level"):
        q = q.filter(Project.risk_level == tool_input["risk_level"])
    projects = q.order_by(Project.status).limit(30).all()
    return {"projects": [{"id": p.id, "code": p.code, "name": p.name,
                          "status": p.status, "risk_level": str(p.risk_level),
                          "client": p.client_name, "budget": p.budget_amount,
                          "start_date": str(p.start_date) if p.start_date else None,
                          "end_date_planned": str(p.end_date_planned) if p.end_date_planned else None,
                          } for p in projects]}


#: Cifras del resumen que salen del catálogo del motor (F4, 29-11-2026): clave del resumen →
#: (métrica, filtros). Las horas son las de la semana en curso (lunes a hoy).
_CIFRAS_DEL_RESUMEN = {
    "active_projects": ("proyectos_activos", []),
    "open_tickets": ("tickets_abiertos", []),
    "hours_this_week": ("horas_imputadas", []),
}


def _get_dashboard_summary(tool_input, db, user, now, is_financial_role):
    # F4 del motor analítico: los totales (proyectos activos, tickets sin cerrar, horas de la
    # semana y pipeline ponderado) son las métricas del catálogo, la misma cifra que BI, cada
    # una con su recibo en `cifras`. El detalle (listas) sigue siendo el contexto operativo.
    # import tardío: ciclo con app.services.ai_chat.tool_execution.analitica
    from app.services.ai_chat.tool_execution.analitica import cifra_del_catalogo, origen_de, valor_unico
    ctx = build_tenant_context(db, user)
    lunes = (now.date() - timedelta(days=now.weekday())).isoformat()
    pedidas = dict(_CIFRAS_DEL_RESUMEN)
    if not (ctx.get("context_scope") or {}).get("financial_data_restricted"):
        pedidas["pipeline_weighted"] = ("pipeline_ponderado",
                                        [{"columna": "etapa", "op": "in", "valores": list(ETAPAS_ABIERTAS)}])
    cifras = {}
    for nombre, (clave, filtros) in pedidas.items():
        desde = lunes if nombre == "hours_this_week" else None
        r, sin_catalogo = cifra_del_catalogo(db, user, clave, filtros=filtros, desde=desde,
                                             hasta=now.date().isoformat() if desde else None,
                                             pregunta=f"nexus: get_dashboard_summary {nombre}")
        if r is None:
            cifras[nombre] = sin_catalogo
            continue
        valor = valor_unico(r)
        cifras[nombre] = {"valor": valor, **origen_de(r)}
        if nombre in ctx and valor is not None:
            ctx[nombre] = round(valor, 1) if nombre == "hours_this_week" else int(valor)
    return {"ok": True, "data": ctx, "cifras": cifras}


def _get_budget_status(tool_input, db, user, now, is_financial_role):
    pid = tool_input.get("project_id", "")
    if pid:
        projects = buscar_proyecto(db, user, pid, limite=5)
    else:
        projects = db.query(Project).filter(
            Project.id.in_(proyectos_visibles(db, user)), Project.status.in_(["active","planning"])
        ).limit(30).all()
    result = []
    project_ids = [p.id for p in projects]
    # F4 del motor analítico (29-11-2026): las horas son la métrica `horas_imputadas` del
    # catálogo por proyecto (la cifra de BI, auditada y con recibo); si el catálogo no la
    # sirve, la suma operativa de siempre y `origen` dice por qué.
    # import tardío: ciclo con app.services.ai_chat.tool_execution.analitica
    from app.services.ai_chat.tool_execution.analitica import cifra_del_catalogo, origen_de, por_clave
    r, sin_catalogo = (None, None) if not project_ids else cifra_del_catalogo(
        db, user, "horas_imputadas", dimensiones=["proyecto_id"],
        filtros=[{"columna": "proyecto_id", "op": "in", "valores": project_ids}],
        pregunta="nexus: get_budget_status")
    if r is not None:
        hours_by_project, origen = por_clave(r), origen_de(r)
    else:
        hours_by_project = {
            pid: hrs for pid, hrs in
            db.query(Imputation.project_id, func.sum(Imputation.hours))
              .filter(Imputation.project_id.in_(project_ids))
              .group_by(Imputation.project_id).all()
        }
        origen = sin_catalogo
    expenses_by_project = totales_por_proyecto(db, project_ids)
    for p in projects:
        hours = hours_by_project.get(p.id) or 0
        expenses_total = expenses_by_project.get(p.id) or 0
        budget_pct = round(hours / p.budget_hours * 100, 1) if p.budget_hours else None
        result.append({
            "id": p.id, "code": p.code, "name": p.name, "client": p.client_name,
            "budget_hours": p.budget_hours, "hours_logged": round(hours, 1),
            "budget_hours_pct": budget_pct,
            "budget_amount": p.budget_amount, "contract_amount": p.contract_amount,
            "expenses_approved": round(expenses_total, 2),
            "status": p.status,
        })
    return {"budget_status": result, "hours_origen": origen}


def _update_project_status(tool_input, db, user, now, is_financial_role):
    # Segunda auditoría 2026-11: como `PATCH /projects/{id}` (admin o su PM) y por
    # el mismo servicio; antes cambiaba cualquier proyecto de la empresa.
    p = buscar_proyecto(db, user, tool_input.get("project_id", ""))
    if not p: return {"error": _msg(db, user, "proyecto_no_encontrado")}
    if user.role == UserRole.pm and p.pm_id is not None and p.pm_id != user.id:
        return {"error": _msg(db, user, "solo_tus_proyectos")}
    cambios = ProjectUpdate(**{k: tool_input[k] for k in ("status", "risk_level") if tool_input.get(k)})
    p = update_and_save_project(db, p, cambios.model_dump(exclude_unset=True))
    return {"ok": True, "project_id": p.id, "name": p.name,
            "status": str(p.status), "risk_level": str(p.risk_level)}


HANDLERS = {
    "get_project_status": _get_project_status,
    "search_projects": _search_projects,
    "get_dashboard_summary": _get_dashboard_summary,
    "get_budget_status": _get_budget_status,
    "update_project_status": _update_project_status,
}
