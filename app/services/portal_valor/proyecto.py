"""Proyecto en vivo (PENDIENTE 76, bloque 3; docs/portal/PORTAL_DE_VALOR.md §7).

Por cada proyecto que el usuario del portal puede ver:

- **Roadmap**: entregas (`deliverables`) y hitos (`project_milestones`) en tres columnas: entregado (entregada o
  aceptada; hito completado), en curso (en curso o en revisión) y próximo (planificada; hito pendiente), con la demo o
  el vídeo de cada entrega (`deliverables.demo_url`, solo http/https).
- **Presupuesto** (solo con `can_view_budget`, como el resto del portal): horas previstas (`budget_hours`) frente a
  consumidas (imputaciones), por fase, y la **previsión al cierre** = consumidas / avance, con avance = horas
  estimadas de las tareas hechas / horas estimadas de todas (por número de tareas si no hay estimaciones); sin avance
  suficiente (< 5 %), la previsión es lo previsto. En dinero, el contrato frente a lo facturado.
- **Riesgos en lenguaje de negocio**: solo los que el equipo marca `visible_en_portal` y abiertos, con su descripción
  para el cliente (`descripcion_cliente`) y el nivel (`risk_scoring.risk_level`); nunca el texto interno.
"""
from __future__ import annotations

from sqlalchemy import func

from app.services.portal_valor import comun

AVANCE_MINIMO = 0.05
_ENTREGADO = ("delivered", "accepted")
_EN_CURSO = ("in_progress", "in_review")


def _url(valor):
    v = (valor or "").strip()
    return v if v.lower().startswith(("http://", "https://")) else None


def _roadmap(db, org: str, p) -> dict:
    from app.models.financial import ProjectMilestone as H
    from app.models.resources import Deliverable as E
    columnas = {"entregado": [], "en_curso": [], "proximo": []}
    for e in db.query(E).filter(E.organization_id == org, E.project_id == p.id).order_by(E.planned_date, E.code):
        estado = getattr(e.status, "value", e.status)
        if estado == "rejected":
            continue
        col = "entregado" if estado in _ENTREGADO else "en_curso" if estado in _EN_CURSO else "proximo"
        columnas[col].append({"tipo": "entrega", "codigo": e.code, "nombre": e.name, "estado": estado,
                              "fecha": comun.iso(e.delivered_date or e.planned_date), "demo_url": _url(e.demo_url)})
    for h in db.query(H).filter(H.organization_id == org, H.project_id == p.id, H.is_active.isnot(False)) \
            .order_by(H.due_date, H.sort_order):
        col = "entregado" if h.is_completed else "proximo"
        columnas[col].append({"tipo": "hito", "codigo": None, "nombre": h.name,
                              "estado": "completado" if h.is_completed else "pendiente",
                              "fecha": comun.iso(h.completed_date or h.due_date), "demo_url": None})
    return columnas


def _avance(db, org: str, project_id: str) -> float:
    from app.models.task import Task
    filas = db.query(Task.status, Task.estimated_hours).filter(Task.organization_id == org,
                                                               Task.project_id == project_id).all()
    filas = [(getattr(s, "value", s), h) for s, h in filas if getattr(s, "value", s) != "cancelled"]
    if not filas:
        return 0.0
    total = sum(float(h or 0) for _, h in filas)
    if total > 0:
        return sum(float(h or 0) for s, h in filas if s == "done") / total
    return sum(1 for s, _ in filas if s == "done") / len(filas)


def _presupuesto(db, org: str, p) -> dict:
    from app.models.billing_reports import Invoice, InvoiceStatus
    from app.models.imputation import Imputation as I
    from app.models.project import ProjectPhase as F
    from app.models.task import Task as T
    consumidas = float(db.query(func.coalesce(func.sum(I.hours), 0)).filter(I.organization_id == org,
                                                                            I.project_id == p.id).scalar() or 0)
    previstas = float(p.budget_hours or 0) or None
    avance = _avance(db, org, p.id)
    prevision = round(consumidas / avance, 1) if avance >= AVANCE_MINIMO else previstas
    por_fase_h = dict(db.query(T.phase_id, func.sum(I.hours)).join(T, T.id == I.task_id)
                      .filter(I.organization_id == org, I.project_id == p.id, T.phase_id.isnot(None))
                      .group_by(T.phase_id).all())
    fases = [{"nombre": f.name, "previstas": comun.num(f.budget_hours), "consumidas": round(float(por_fase_h.get(f.id) or 0), 1)}
             for f in db.query(F).filter(F.organization_id == org, F.project_id == p.id, F.is_active.is_(True))
             .order_by(F.order)]
    facturado = db.query(func.coalesce(func.sum(Invoice.total), 0)).filter(
        Invoice.organization_id == org, Invoice.project_id == p.id,
        Invoice.status.in_((InvoiceStatus.sent, InvoiceStatus.overdue, InvoiceStatus.paid))).scalar()
    return {
        "horas_previstas": previstas, "horas_consumidas": round(consumidas, 1),
        "pct_consumido": round(consumidas / previstas * 100, 1) if previstas else None,
        "avance_pct": round(avance * 100, 1), "prevision_cierre_horas": prevision,
        "desviacion_pct": round((prevision - previstas) / previstas * 100, 1) if previstas and prevision else None,
        "fases": fases, "contrato": comun.num(p.contract_amount), "facturado": comun.num(facturado),
        "moneda": getattr(p, "currency", None),
    }


def _riesgos(db, org: str, p) -> list[dict]:
    from app.models.pipeline import Risk
    from app.services.risk_scoring import risk_level, risk_score
    filas = (db.query(Risk).filter(Risk.organization_id == org, Risk.project_id == p.id, Risk.is_active.isnot(False),
                                   Risk.visible_en_portal.is_(True), Risk.descripcion_cliente.isnot(None))
             .order_by(Risk.risk_score.desc().nullslast()).all())
    salida = []
    for r in filas:
        estado = getattr(r.status, "value", r.status)
        if estado == "closed" or not (r.descripcion_cliente or "").strip():
            continue
        puntos = r.risk_score if r.risk_score is not None else risk_score(
            getattr(r.probability, "value", r.probability), getattr(r.impact, "value", r.impact))
        salida.append({"codigo": r.code, "descripcion": r.descripcion_cliente.strip(), "nivel": risk_level(puntos),
                       "en_seguimiento": estado in ("mitigating", "monitoring"), "revision": comun.iso(r.review_date)})
    return salida


def en_vivo(db, cliente) -> dict:
    org = cliente.organization_id
    ve_presupuesto = bool(getattr(cliente, "can_view_budget", False))
    proyectos = []
    for p in comun.proyectos_visibles(db, cliente):
        proyectos.append({
            "codigo": p.code, "nombre": p.name, "estado": getattr(p.status, "value", p.status),
            "inicio": comun.iso(p.start_date), "fin_previsto": comun.iso(p.end_date_planned),
            "roadmap": _roadmap(db, org, p), "riesgos": _riesgos(db, org, p),
            "presupuesto": _presupuesto(db, org, p) if ve_presupuesto else None,
        })
    return {"proyectos": proyectos, "ve_presupuesto": ve_presupuesto}


def gasto_por_fase(db, cliente) -> list[dict]:
    """Para el asistente de la cuenta: horas previstas y consumidas por fase de cada proyecto visible."""
    comun.exigir(cliente, "can_view_budget")
    org = cliente.organization_id
    return [{"proyecto": f"{p.code} · {p.name}", **{k: v for k, v in _presupuesto(db, org, p).items()
                                                      if k in ("horas_previstas", "horas_consumidas", "fases",
                                                               "prevision_cierre_horas")}}
            for p in comun.proyectos_visibles(db, cliente)]
