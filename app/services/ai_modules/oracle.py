"""ai_modules.oracle — extracted from the former ai_modules_service god-file."""

from __future__ import annotations
import json
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.service_desk._enums import ESTADOS_DE_TICKET_EN_CURSO
from app.models.ai_chat import (
    AIPrediction,
)
from app.models.imputation import Imputation
from app.models.project import Project
from app.models.service_desk import Ticket
from app.models.task import Task
from app.models.user import User

_log = logging.getLogger(__name__)


from app.services.ai_modules._base import (
    _costes_internos, _severity_from_probability, burnout_score, _scope_query_by_org, log_action,
)


class _Lote:
    """Lo que el Oracle necesita de todos los proyectos, tickets y personas, leído en lote.

    Punto 41 (09-12-2026, caso 5 de RENDIMIENTO): antes cada sección consultaba por elemento (tareas enteras,
    horas y coste interno de cada proyecto —dos veces—, cuatro semanas de horas por persona y la predicción
    vigente de cada uno): 62 → 163 consultas con 2 → 8 de cada cosa. Ahora un número fijo.
    """

    def __init__(self, db: Session, projects: list, open_tickets: list, active_users: list, now: datetime):
        from sqlalchemy import and_, case
        pids = [p.id for p in projects]
        self.tareas: dict = {pid: [] for pid in pids}
        self.horas: dict = {}
        self.costes: dict = {}
        if pids:
            for t in db.query(Task.project_id, Task.status, Task.due_date).filter(Task.project_id.in_(pids)).all():
                self.tareas[t.project_id].append(t)
            self.horas = dict(db.query(Imputation.project_id, func.sum(Imputation.hours)).filter(
                Imputation.project_id.in_(pids)).group_by(Imputation.project_id).all())
            self.costes = _costes_internos(db, pids)
        # Horas por persona en cada una de las 4 últimas semanas (`CASE` con la semana y `GROUP BY`).
        self.semanas = [(now - timedelta(weeks=i)).date() for i in range(4)]
        self.horas_semana: dict = {}
        uids = [u.id for u in active_users]
        if uids:
            semana = case(*[(and_(Imputation.date >= ws, Imputation.date <= ws + timedelta(days=6)), n)
                            for n, ws in enumerate(self.semanas)], else_=None).label("semana")
            for uid, n, h in db.query(Imputation.user_id, semana, func.sum(Imputation.hours)).filter(
                    Imputation.user_id.in_(uids),
                    Imputation.date >= min(self.semanas), Imputation.date <= max(self.semanas) + timedelta(days=6),
            ).group_by(Imputation.user_id, semana).all():
                if n is not None:
                    self.horas_semana[(uid, n)] = h
        # Las predicciones vigentes (sin reconocer) de todos ellos, en una consulta.
        self.vigentes: dict = {}
        ids = pids + [t.id for t in open_tickets] + uids
        if ids:
            for pred in db.query(AIPrediction).filter(
                    AIPrediction.entity_id.in_(ids),
                    AIPrediction.prediction_type.in_(["project_delay", "sla_breach", "burnout", "budget_overrun"]),
                    AIPrediction.is_acknowledged == False,  # noqa: E712
            ).all():
                self.vigentes.setdefault((pred.prediction_type, pred.entity_id), pred)

        self._idiomas: dict = {}

    def vigente(self, tipo: str, entidad_id: str):
        return self.vigentes.get((tipo, entidad_id))

    def idioma(self, db: Session, org_id) -> str:
        """El idioma de las predicciones de la empresa, leído una vez por pasada (antes, una vez por alerta)."""
        if org_id not in self._idiomas:
            self._idiomas[org_id] = _idioma_de(db, org_id)
        return self._idiomas[org_id]


def _idioma_de(db: Session, org_id) -> str:
    """Idioma de las predicciones de una empresa (18-11-2026; antes, castellano fijo).

    Las predicciones las ven todos los de la empresa: van en su idioma, con los
    textos de `textos_de_salida` (clave + datos).
    """
    from app.services.formato_regional import idioma_de_salida
    return idioma_de_salida(db, org_id=org_id)

def _oracle_project_delay(db: Session, projects: list, now: datetime, lote: _Lote | None = None) -> list:
    """Sección 1 de Oracle: detección de riesgo de retraso por proyecto.

    Devuelve la lista de alertas generadas (dicts) y muta la DB añadiendo /
    actualizando ``AIPrediction(prediction_type='project_delay')``. No commit.
    """
    lote = lote or _Lote(db, projects, [], [], now)
    from app.core.config import settings as _s
    _rate_fb = float(getattr(_s, "AI_REVENUE_HOURLY_RATE_FALLBACK", 85.0) or 85.0)

    generated: list = []
    for p in projects:
        tasks = lote.tareas.get(p.id, [])
        if not tasks:
            continue
        done    = sum(1 for t in tasks if t.status == "done")
        overdue = sum(1 for t in tasks if t.status != "done" and t.due_date and t.due_date < now.date())
        pct_done = done / len(tasks)

        hours_total = lote.horas.get(p.id) or 0
        budget = p.budget_amount or 1
        # Tarifa: si el proyecto define billing_rate, ese gana. Si no, usar el
        # fallback global configurable (antes 100 aquí y 85 en run_oracle_health
        # → inconsistente). Centralizamos en AI_REVENUE_HOURLY_RATE_FALLBACK.
        revenue_consumed_pct = (hours_total * (getattr(p, "billing_rate", _rate_fb) or _rate_fb)) / max(budget, 1)
        # Item #83: añadimos coste interno como segunda métrica. El riesgo se
        # dispara con el PEOR de los dos — un proyecto que quema horas más
        # rápido de lo que factura debe surgir aunque parezca OK por revenue.
        cost_info_d = lote.costes[p.id]
        cost_consumed_pct = (float(cost_info_d["cost_eur"]) / max(budget, 1)) if budget else 0.0
        budget_consumed_pct = max(revenue_consumed_pct, cost_consumed_pct)

        risk_score = 0
        if overdue > 0:
            risk_score += min(overdue / max(len(tasks), 1) * 50, 40)
        if pct_done < 0.3 and p.end_date_planned and p.end_date_planned < (now + timedelta(days=14)).date():
            risk_score += 35
        # 19-11-2026: «presupuesto crítico» de la empresa (antes 0,9 fijo).
        from app.core.umbrales import tono_de as _tono_de
        if _tono_de("presupuesto", budget_consumed_pct * 100, db, registro=p) == "danger":
            risk_score += 25

        probability = min(round(risk_score / 100, 2), 0.99)
        if probability < 0.25:
            continue

        severity = _severity_from_probability(probability, db, getattr(p, "organization_id", None))
        from app.services.textos_de_salida import texto
        idioma = lote.idioma(db, getattr(p, "organization_id", None))
        title = texto("oracle.retraso.titulo", idioma, proyecto=p.name)
        explanation = texto(
            "oracle.retraso.explicacion", idioma, vencidas=overdue, total=len(tasks), hecho=round(pct_done * 100),
            facturable=round(revenue_consumed_pct * 100), coste=round(cost_consumed_pct * 100),
            metodo=cost_info_d['method'], cobertura=cost_info_d['coverage_pct'])
        action = texto("oracle.retraso.accion", idioma)

        existing = lote.vigente("project_delay", p.id)
        if existing:
            existing.probability = probability
            existing.severity = severity
            existing.explanation = explanation
            existing.recommended_action = action
        else:
            pred = AIPrediction(
                organization_id=getattr(p, "organization_id", None),   # revisión 2026-11: el job no tiene empresa
                prediction_type="project_delay", entity_type="project", entity_id=p.id,
                probability=probability, severity=severity,
                title=title, explanation=explanation, recommended_action=action,
                features_used=json.dumps({
                    "overdue_ratio": round(overdue / max(len(tasks), 1), 2),
                    "pct_done": round(pct_done, 2),
                    "budget_consumed": round(budget_consumed_pct, 2),
                    # Item #83: ambas vistas explícitas para auditoría
                    "revenue_consumed_pct": round(revenue_consumed_pct, 2),
                    "cost_consumed_pct": round(cost_consumed_pct, 2),
                    "cost_method": cost_info_d["method"],
                    "cost_coverage_pct": cost_info_d["coverage_pct"],
                }),
            )
            db.add(pred)
            generated.append({"type": "project_delay", "entity": p.name, "probability": probability})
    return generated

def _oracle_sla_breach(db: Session, open_tickets: list, now: datetime, lote: _Lote | None = None) -> list:
    """Sección 2 de Oracle: detección de riesgo de incumplimiento SLA por ticket."""
    lote = lote or _Lote(db, [], open_tickets, [], now)
    from app.core.config import settings as _env
    from app.services.settings_service import get_runtime_namespace
    _s = get_runtime_namespace(db, {
        "SLA_PREDICTION_HOURS_CRITICAL": "int",
        "SLA_PREDICTION_HOURS_HIGH": "int",
        "SLA_PREDICTION_HOURS_MEDIUM": "int",
        "SLA_PREDICTION_HOURS_LOW": "int",
        "SLA_PREDICTION_WARNING_PCT": "float",
        "SLA_PREDICTION_SEVERITY_CRITICAL_H": "float",
        "SLA_PREDICTION_SEVERITY_HIGH_H": "float",
    })
    _sla_hours = {
        "critical": _s.SLA_PREDICTION_HOURS_CRITICAL or _env.SLA_PREDICTION_HOURS_CRITICAL,
        "high":     _s.SLA_PREDICTION_HOURS_HIGH or _env.SLA_PREDICTION_HOURS_HIGH,
        "medium":   _s.SLA_PREDICTION_HOURS_MEDIUM or _env.SLA_PREDICTION_HOURS_MEDIUM,
        "low":      _s.SLA_PREDICTION_HOURS_LOW or _env.SLA_PREDICTION_HOURS_LOW,
    }

    generated: list = []
    for t in open_tickets:
        if not t.created_at:
            continue
        created_aware = t.created_at.replace(tzinfo=timezone.utc) if t.created_at.tzinfo is None else t.created_at
        age_hours = (now - created_aware).total_seconds() / 3600
        # El ticket guarda `p1_critical`…`p4_low` (a veces el enum): se compara
        # por el nivel. Antes se buscaba el valor tal cual y siempre caia en
        # «medium», y el texto ensenaba «TicketPriority.p2_high».
        prioridad = str(getattr(t.priority, "value", t.priority) or "p3_medium")
        nivel = prioridad.split("_", 1)[-1]
        sla_limit = _sla_hours.get(nivel, _sla_hours["medium"])
        warn_pct = _s.SLA_PREDICTION_WARNING_PCT or _env.SLA_PREDICTION_WARNING_PCT
        if age_hours < sla_limit * warn_pct:
            continue

        remaining   = sla_limit - age_hours
        probability = min(round(age_hours / sla_limit, 2), 0.99)
        crit_h      = _s.SLA_PREDICTION_SEVERITY_CRITICAL_H or _env.SLA_PREDICTION_SEVERITY_CRITICAL_H
        high_h      = _s.SLA_PREDICTION_SEVERITY_HIGH_H or _env.SLA_PREDICTION_SEVERITY_HIGH_H
        severity    = ("critical" if remaining < crit_h
                       else "high" if remaining < high_h
                       else "medium")
        existing   = lote.vigente("sla_breach", t.id)
        if not existing:
            from app.services.textos_de_salida import texto
            idioma = lote.idioma(db, getattr(t, "organization_id", None))
            db.add(AIPrediction(
                organization_id=getattr(t, "organization_id", None),
                prediction_type="sla_breach", entity_type="ticket", entity_id=t.id,
                probability=probability, severity=severity,
                title=texto("oracle.sla.titulo", idioma, numero=t.number),
                explanation=texto("oracle.sla.explicacion", idioma, horas=round(age_hours, 1), nivel=nivel,
                                  limite=sla_limit, quedan=round(remaining, 1)),
                recommended_action=texto("oracle.sla.accion", idioma),
            ))
            generated.append({"type": "sla_breach", "entity": t.number, "probability": probability})
    return generated

def _oracle_burnout(db: Session, active_users: list, now: datetime, lote: _Lote | None = None) -> list:
    """Sección 3 de Oracle: detección de burnout por usuario activo."""
    lote = lote or _Lote(db, [], [], active_users, now)
    generated: list = []
    for u in active_users:
        weekly = [lote.horas_semana.get((u.id, n)) or 0 for n in range(len(lote.semanas))]
        from app.core.umbrales import umbral as _umbral
        sobrecarga = _umbral("UMBRAL_SOBRECARGA_HORAS_SEMANA", db, registro=u)
        probability = burnout_score(weekly, sobrecarga)
        if probability < 0.25:
            continue
        avg   = sum(weekly) / max(len(weekly), 1)
        max_w = max(weekly)
        trend = weekly[0] - weekly[-1] if len(weekly) > 1 else 0
        from app.services.textos_de_salida import texto
        idioma = lote.idioma(db, getattr(u, "organization_id", None))
        trend_txt = (texto("oracle.burnout.creciente" if trend > 3 else "oracle.burnout.estable", idioma)
                     if len(weekly) > 1 else "")
        severity = _severity_from_probability(probability, db, getattr(u, "organization_id", None))
        existing = lote.vigente("burnout", u.id)
        if existing:
            existing.probability = probability
            existing.severity    = severity
        else:
            db.add(AIPrediction(
                organization_id=getattr(u, "organization_id", None),
                prediction_type="burnout", entity_type="user", entity_id=u.id,
                probability=probability,
                severity=severity,
                title=texto("oracle.burnout.titulo", idioma, persona=u.full_name),
                explanation=texto("oracle.burnout.explicacion", idioma, media=round(avg, 1), pico=round(max_w, 1),
                                  tendencia=trend_txt, semanas=sum(1 for h in weekly if h > sobrecarga)),
                recommended_action=texto("oracle.burnout.accion", idioma),
            ))
            generated.append({"type": "burnout", "entity": u.full_name, "probability": probability})
    return generated

def _oracle_budget_overrun(db: Session, projects: list, lote: _Lote | None = None) -> list:
    """Sección 4 de Oracle: detección de desviación presupuestaria.

    Item #83: dos métricas:
      - revenue_ratio = hours × billing_rate / budget (lo facturable al cliente)
      - cost_ratio    = internal_cost / budget       (lo que NOS cuesta, vía UserCostProfile)
    Alerta dispara cuando CUALQUIERA supera 85%. Severidad usa el peor ratio.
    Si cost_ratio > revenue_ratio + 0.10, marcamos margen erosionado.
    """
    lote = lote or _Lote(db, projects, [], [], datetime.now(timezone.utc))
    from app.core.config import settings as _s_oracle
    _rate_fb_oracle = float(getattr(_s_oracle, "AI_REVENUE_HOURLY_RATE_FALLBACK", 85.0) or 85.0)

    generated: list = []
    for p in projects:
        if not p.budget_amount:
            continue
        hours = lote.horas.get(p.id) or 0
        # Revenue (lo que facturas)
        rate  = getattr(p, "billing_rate", _rate_fb_oracle) or _rate_fb_oracle
        revenue_spent = hours * rate
        revenue_ratio = revenue_spent / p.budget_amount
        # Internal cost (lo que gastas)
        cost_info = lote.costes[p.id]
        cost_spent = float(cost_info["cost_eur"] or 0.0)
        cost_ratio = cost_spent / p.budget_amount if p.budget_amount else 0.0
        # Decisión: la peor de las dos manda
        worst_ratio = max(revenue_ratio, cost_ratio)
        # 19-11-2026: se avisa desde el «presupuesto crítico» de la empresa
        # (UMBRAL_PRESUPUESTO_CRITICO_PCT, 90 %); antes 0,85 fijo aquí.
        from app.core.umbrales import tono_de as _tono_de
        if _tono_de("presupuesto", worst_ratio * 100, db, registro=p) != "danger":
            continue
        margin_eroded = cost_ratio > revenue_ratio + 0.10  # >10pp de gap = mal margen
        existing = lote.vigente("budget_overrun", p.id)
        if not existing:
            from app.services.formato_regional import simbolo_de_moneda
            simbolo = simbolo_de_moneda(db, getattr(p, "organization_id", None),
                                        moneda=getattr(p, "currency", None))
            from app.services.textos_de_salida import texto
            idioma = lote.idioma(db, getattr(p, "organization_id", None))
            margin_note = ""
            if margin_eroded:
                margin_note = texto("oracle.presupuesto.margen", idioma, coste=round(cost_ratio * 100),
                                    facturable=round(revenue_ratio * 100))
            db.add(AIPrediction(
                organization_id=getattr(p, "organization_id", None),
                prediction_type="budget_overrun", entity_type="project", entity_id=p.id,
                probability=min(worst_ratio - 0.5, 0.99),
                severity="critical" if worst_ratio > 1 else "high",
                title=texto("oracle.presupuesto.titulo", idioma, proyecto=p.name),
                explanation=texto(
                    "oracle.presupuesto.explicacion", idioma, facturable=round(revenue_ratio * 100),
                    gastado=round(revenue_spent / 1000, 1), presupuesto=round(p.budget_amount / 1000, 1),
                    simbolo=simbolo, coste=round(cost_ratio * 100), coste_k=round(cost_spent / 1000, 1),
                    metodo=cost_info['method'], cobertura=cost_info['coverage_pct']) + margin_note,
                recommended_action=(
                    texto("oracle.presupuesto.accion", idioma)
                    + (texto("oracle.presupuesto.accion_margen", idioma) if margin_eroded else "")
                ),
                features_used=json.dumps({
                    "revenue_ratio": round(revenue_ratio, 3),
                    "cost_ratio": round(cost_ratio, 3),
                    "hours_total": round(hours, 1),
                    "budget_eur": round(p.budget_amount, 2),
                    "revenue_eur": round(revenue_spent, 2),
                    "cost_eur": round(cost_spent, 2),
                    "cost_method": cost_info["method"],
                    "cost_coverage_pct": cost_info["coverage_pct"],
                    "margin_eroded": margin_eroded,
                }),
            ))
            generated.append({
                "type": "budget_overrun", "entity": p.name,
                "probability": round(worst_ratio - 0.5, 2),
                "revenue_ratio": round(revenue_ratio, 2),
                "cost_ratio": round(cost_ratio, 2),
                "margin_eroded": margin_eroded,
            })
    return generated

def run_oracle_analysis(db: Session, current_user) -> dict:
    """
    Runs all rule-based risk analyses and stores results as AIPrediction records.
    Returns { ok, methodology, alerts_generated, alerts, run_at }.

    Multi-tenant: cuando ``current_user.is_superadmin`` es False, todas las
    queries se filtran por ``current_user.organization_id``. Antes este job
    iteraba proyectos / tickets / users globalmente.

    Refactor #25: delega cada sección a un helper privado
    (``_oracle_project_delay``, ``_oracle_sla_breach``, ``_oracle_burnout``,
    ``_oracle_budget_overrun``) para reducir complejidad ciclomática.
    """
    now      = datetime.now(timezone.utc)
    is_super = bool(getattr(current_user, "is_superadmin", False))
    user_org = None if is_super else getattr(current_user, "organization_id", None)

    projects = _scope_query_by_org(
        db.query(Project).filter(Project.status.in_(["active", "planning"])),
        Project, user_org,
    ).all()
    open_tickets = _scope_query_by_org(
        db.query(Ticket).filter(Ticket.status.in_(ESTADOS_DE_TICKET_EN_CURSO)),
        Ticket, user_org,
    ).all()
    active_users = _scope_query_by_org(
        db.query(User).filter(User.is_active == True),
        User, user_org,
    ).all()

    lote = _Lote(db, projects, open_tickets, active_users, now)
    generated: list = []
    generated.extend(_oracle_project_delay(db, projects, now, lote))
    generated.extend(_oracle_sla_breach(db, open_tickets, now, lote))
    generated.extend(_oracle_burnout(db, active_users, now, lote))
    generated.extend(_oracle_budget_overrun(db, projects, lote))

    log_action(db, current_user.id, "nexusoracle", "run",
               "oracle_full_analysis", f"Generated {len(generated)} predictions")
    db.commit()

    return {
        "ok": True,
        "methodology": "rules_based",
        "alerts_generated": len(generated),
        "alerts": generated,
        "run_at": datetime.now(timezone.utc).isoformat(),
    }
