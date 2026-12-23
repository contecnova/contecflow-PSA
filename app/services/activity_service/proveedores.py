"""Cuadro de mando de proveedores: puntuaciones y ranking.

D-19 (01-12-2026, migración 255): `vendor_scores` es una evaluación más del tercero de la
ficha única (`subcontractors`, `subcontractor_id`); antes colgaba de `alm_vendors`.

Parte de `app.services.activity_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.activity import VendorScore
from app.models.enterprise import Subcontractor
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error
from app.services.textos_de_salida import texto


# ═══════════════════════════════════════════════════════════════════════════════
# VENDOR SCORECARD
# ═══════════════════════════════════════════════════════════════════════════════

def score_composite(s) -> float:
    scores = [
        s.sla_score, s.quality_score, s.support_score,
        s.price_score, s.innovation_score, s.compliance_score,
    ]
    weights = [0.25, 0.20, 0.20, 0.15, 0.10, 0.10]
    total_w = 0.0
    total = 0.0
    for sc, w in zip(scores, weights):  # noqa: B905
        if sc is not None:
            total += sc * w
            total_w += w
    return round(total / total_w, 2) if total_w > 0 else 0.0


def _valoracion(puntos) -> tuple[str, str]:
    """(código, texto en el idioma de la petición) de una puntuación 0-10."""
    p = puntos or 0
    codigo = "excelente" if p >= 8 else "bueno" if p >= 6 else "regular" if p >= 4 else "deficiente"
    return codigo, texto(f"proveedor.valoracion_{codigo}")


def _tercero(db: Session, vendor_id: str) -> Subcontractor:
    # TenantSession: la sesión acota por empresa.
    v = db.query(Subcontractor).filter(Subcontractor.id == vendor_id).first()
    if not v:
        raise ErrorDeDominio(404)
    return v


def vendor_scorecard_payload(db: Session, vendor_id: str) -> dict:
    vendor = _tercero(db, vendor_id)
    scores = db.query(VendorScore).filter(
        VendorScore.subcontractor_id == vendor_id
    ).order_by(VendorScore.evaluated_at.desc()).all()
    return {
        "vendor_id": vendor_id,
        "vendor_name": vendor.name,
        "category": vendor.category,
        "evaluations": [{
            "id": s.id,
            "period": s.period,
            "composite_score": s.composite_score,
            "rating": _valoracion(s.composite_score)[0],
            "rating_label": _valoracion(s.composite_score)[1],
            "sla_score": s.sla_score,
            "quality_score": s.quality_score,
            "support_score": s.support_score,
            "price_score": s.price_score,
            "innovation_score": s.innovation_score,
            "compliance_score": s.compliance_score,
            "incidents_count": s.incidents_count,
            "notes": s.notes,
            "evaluated_at": s.evaluated_at.isoformat() if s.evaluated_at else None,
        } for s in scores],
        "latest_composite": scores[0].composite_score if scores else None,
        # M38 (auditoría 22-11-2026): `scores` va de más reciente a más antiguo;
        # la tendencia son las 6 MÁS RECIENTES en orden cronológico (antes, las 6 más antiguas).
        "trend": [{"period": s.period, "score": s.composite_score} for s in reversed(scores[:6])],
    }


def add_vendor_score_record(db: Session, vendor_id: str, payload, current_user: User) -> dict:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    vendor = _tercero(db, vendor_id)
    for field in ["sla_score", "quality_score", "support_score", "price_score", "innovation_score", "compliance_score"]:
        v = getattr(payload, field, None)
        if v is not None and not (0 <= v <= 10):
            raise error(400, "puntuacion_0_a_10", detail=f"{field} must be 0-10", campo=field)
    composite = score_composite(payload)
    score = VendorScore(
        subcontractor_id=vendor.id,
        evaluator_id=current_user.id,
        composite_score=composite,
        organization_id=current_user.organization_id,
        **payload.model_dump(),
    )
    db.add(score)
    db.flush()
    audit_log(db, current_user, "CREATE", "vendor_scores", score.id, vendor.name,
              new_values={"subcontractor_id": vendor.id, "period": score.period, "composite_score": composite})
    db.commit()
    db.refresh(score)
    return {"id": score.id, "composite_score": composite}


def vendor_scorecard_ranking_payload(db: Session) -> list:
    subq = (
        # TenantSession: la sesión acota por empresa.
        db.query(VendorScore.subcontractor_id, func.max(VendorScore.evaluated_at).label("last_eval"))
        .group_by(VendorScore.subcontractor_id)
        .subquery()
    )
    latest = (
        # TenantSession: la sesión acota por empresa.
        db.query(VendorScore, Subcontractor)
        .join(Subcontractor, VendorScore.subcontractor_id == Subcontractor.id)
        .join(subq, (VendorScore.subcontractor_id == subq.c.subcontractor_id)
              & (VendorScore.evaluated_at == subq.c.last_eval))
        .all()
    )
    result = [{
        "vendor_id": vs.subcontractor_id,
        "vendor_name": v.name,
        "category": v.category,
        "period": vs.period,
        "composite_score": vs.composite_score,
        "rating": _valoracion(vs.composite_score)[0],
        "rating_label": _valoracion(vs.composite_score)[1],
        "incidents_count": vs.incidents_count,
    } for vs, v in latest]
    result.sort(key=lambda x: -(x["composite_score"] or 0))
    return result
