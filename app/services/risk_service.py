from sqlalchemy.orm import Session, joinedload
from typing import Optional

from app.models.pipeline import Risk
from app.services.numbering import next_numbered_code
from app.services.risk_scoring import risk_score
from app.services.risk_scoring import risk_level
import logging
from app.core.codigos_de_error import ErrorConCodigo

logger = logging.getLogger(__name__)


def get_portfolio_risks(db: Session) -> list:
    return (
        db.query(Risk)
        .options(joinedload(Risk.owner), joinedload(Risk.project))
        .filter(Risk.is_active == True)
        .filter(Risk.status.notin_(["closed"]))
        .order_by(Risk.risk_score.desc().nullslast())
        .limit(50)
        .all()
    )


def get_risks_by_project(db: Session, project_id: str, status: Optional[str] = None) -> list:
    q = db.query(Risk).options(joinedload(Risk.owner)).filter(
        Risk.project_id == project_id,
        Risk.is_active == True,
    )
    if status:
        q = q.filter(Risk.status == status)
    return q.order_by(Risk.risk_score.desc().nullslast()).all()


def create_risk(db: Session, project_id: str, identified_by: str, **fields) -> Risk:
    score = risk_score(fields["probability"], fields["impact"])
    code = next_numbered_code(db, "risk", prefix="RSK", padding=3)
    risk = Risk(
        project_id=project_id,
        code=code,
        risk_score=score,
        identified_by=identified_by,
        **fields,
    )
    db.add(risk)
    db.commit()
    db.refresh(risk)
    # import tardío: los tests sustituyen `emit`
    from app.core.events import emit, EventType
    emit(db, EventType.RISK_CREATED,
         {"risk_id": risk.id, "code": risk.code, "title": risk.title,
          "project_id": project_id, "risk_score": score},
         resource_type="risk", resource_id=risk.id, project_id=project_id)
    return risk


def get_risk(db: Session, risk_id: str, project_id: str) -> Optional[Risk]:
    return (
        db.query(Risk)
        .filter(Risk.id == risk_id, Risk.project_id == project_id, Risk.is_active == True)
        .first()
    )


def get_risk_by_id(db: Session, risk_id: str) -> Optional[Risk]:
    """Un riesgo sin saber su proyecto (los enlaces `/risks?id=`). La RLS limita la empresa."""
    return (db.query(Risk).options(joinedload(Risk.owner), joinedload(Risk.project))
            .filter(Risk.id == risk_id, Risk.is_active == True).first())


def update_risk(db: Session, risk: Risk, updates: dict) -> Risk:
    allowed_fields = {
        "title", "description", "category", "probability", "impact", "status", "mitigation_plan",
        "contingency_plan", "response_type", "owner_id", "review_date", "cost_impact_min",
        "cost_impact_max", "schedule_impact_days", "notes", "closed_date"
    }
    allowed_status_transitions = {
        "identified":    ["analyzing", "mitigating", "monitoring", "closed", "materialized"],
        "analyzing":     ["mitigating", "monitoring", "closed", "materialized"],
        "mitigating":    ["monitoring", "closed", "materialized"],
        "monitoring":    ["closed", "materialized"],
        "closed":        [],
        "materialized":  [],
    }
    old_status = str(risk.status) if hasattr(risk, 'status') and risk.status is not None else "identified"
    # Permitir explícitamente la transición identificada → monitoring y → mitigating si está bloqueada por enums
    if old_status == "RiskStatus.identified":
        allowed_status_transitions[old_status] = ["analyzing", "mitigating", "monitoring", "closed", "materialized"]
    if old_status == "RiskStatus.analyzing":
        allowed_status_transitions[old_status] = ["mitigating", "monitoring", "closed", "materialized"]
    if old_status == "RiskStatus.mitigating":
        allowed_status_transitions[old_status] = ["monitoring", "closed", "materialized"]
    if old_status == "RiskStatus.monitoring":
        allowed_status_transitions[old_status] = ["closed", "materialized"]
    for k, v in updates.items():
        if k not in allowed_fields:
            continue
        if k == "status":
            new_status = str(v)
            if new_status == old_status:
                continue
            if new_status not in allowed_status_transitions.get(old_status, []):
                raise ErrorConCodigo("transicion_no_permitida", detail=f"Transición de estado no permitida: {old_status} → {new_status}", desde=old_status, hasta=new_status)
        setattr(risk, k, v)
    risk.risk_score = risk_score(risk.probability, risk.impact)
    db.commit()
    db.refresh(risk)
    new_status = str(risk.status)
    # import tardío: los tests sustituyen `emit`
    from app.core.events import emit, EventType
    event_type = EventType.RISK_MITIGATED if new_status in ("mitigating", "monitoring", "closed") else EventType.RISK_UPDATED
    emit(db, event_type,
         {"risk_id": risk.id, "code": risk.code, "title": risk.title,
          "status": new_status, "risk_score": risk.risk_score},
         resource_type="risk", resource_id=risk.id, project_id=risk.project_id)
    return risk


def delete_risk(db: Session, risk: Risk) -> None:
    risk_id, project_id, code = risk.id, risk.project_id, risk.code
    risk.is_active = False
    risk.status = "closed"
    db.commit()
    # import tardío: los tests sustituyen `emit`
    from app.core.events import emit, EventType
    emit(db, EventType.RISK_CLOSED,
         {"risk_id": risk_id, "code": code, "project_id": project_id},
         resource_type="risk", resource_id=risk_id, project_id=project_id)


# ── Label constants ────────────────────────────────────────────────────────────

# 01-12-2026 (cierre del 12d): eran cuatro diccionarios en castellano fijo; el rótulo sale del catálogo
# (`etiqueta.riesgo_*`) en el idioma de la petición al leerlo.
from app.services.rotulos import Rotulos

PROB_LABELS = Rotulos("etiqueta.riesgo_probabilidad", ("very_low", "low", "medium", "high", "very_high"))
IMPACT_LABELS = Rotulos("etiqueta.riesgo_impacto", ("negligible", "minor", "moderate", "major", "critical"))
STATUS_LABELS = Rotulos("etiqueta.riesgo_estado",
                        ("identified", "analyzing", "mitigating", "monitoring", "closed", "materialized"))
CATEGORY_LABELS = Rotulos("etiqueta.riesgo_categoria",
                          ("technical", "financial", "schedule", "resource", "external", "quality"))


# ── Serialization helper ──────────────────────────────────────────────────

def serialize_risk(r) -> dict:
    score = r.risk_score or risk_score(r.probability, r.impact)
    return {
        "id": r.id, "code": r.code, "project_id": r.project_id,
        "title": r.title, "description": r.description,
        "category": r.category,
        "category_label": CATEGORY_LABELS.get(r.category, r.category),
        "probability": r.probability,
        "probability_label": PROB_LABELS.get(r.probability, r.probability),
        "impact": r.impact,
        "impact_label": IMPACT_LABELS.get(r.impact, r.impact),
        "risk_score": score,
        "risk_level": risk_level(score),
        "status": r.status,
        "status_label": STATUS_LABELS.get(r.status, r.status),
        "mitigation_plan": r.mitigation_plan,
        "contingency_plan": r.contingency_plan,
        "response_type": r.response_type,
        "owner_id": r.owner_id,
        "owner_name": r.owner.full_name if r.owner else None,
        "review_date": str(r.review_date) if r.review_date else None,
        "closed_date": str(r.closed_date) if r.closed_date else None,
        "identified_date": str(r.identified_date) if r.identified_date else None,
        "cost_impact_min": r.cost_impact_min,
        "cost_impact_max": r.cost_impact_max,
        "schedule_impact_days": r.schedule_impact_days,
        "notes": r.notes,
    }
