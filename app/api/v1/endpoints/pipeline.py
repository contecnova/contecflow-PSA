from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.core.deps import (
    get_current_user,
    requiere_capacidad,
)
from app.core.abac_enforce import enforce_abac
from app.models.user import User
from app.models.pipeline import ETAPAS_ABIERTAS, ETAPAS_CERRADAS
from app.services import pipeline_service
from app.services.pipeline_service import STAGE_LABELS, serialize_opportunity as _opp_out
from app.services import proposal_service as proposal_svc
from app.schemas.pipeline import OpportunityIn, OpportunityUpdate, PipelineActivityIn as ActivityIn, StageConfigIn
from app.core.responses import APIListResponse, APIResponse
from app.core import timeutil
from app.core.codigos_de_error import error_http
from app.services.textos_de_salida import texto
from calendar import month_abbr

router = APIRouter()

STAGE_ORDER = [*ETAPAS_ABIERTAS, *ETAPAS_CERRADAS]


@router.get("", summary="Listar oportunidades")
def list_opportunities(
    stage: Optional[str] = None,
    owner_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("comercial.gestionar")),  # segunda auditoria 2026-11: lectura financiera, como sus hermanas (la matriz GRC `pipeline/ver` ya cuelga del router)
):
    opps = pipeline_service.get_opportunities(db, current_user, stage=stage, owner_id=owner_id)
    items = [_opp_out(o) for o in opps]
    return APIListResponse.ok(items=items, total=len(items))


@router.get("/pipeline", summary="Vista kanban del pipeline")
def get_pipeline(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("comercial.gestionar")),  # segunda auditoria 2026-11: lectura financiera, como sus hermanas (la matriz GRC `pipeline/ver` ya cuelga del router)
):
    opps = pipeline_service.get_pipeline_opps(db, current_user)
    stages = {}
    for s in STAGE_ORDER:
        stage_opps = [_opp_out(o) for o in opps if o.stage == s]
        stages[s] = {
            "label": STAGE_LABELS[s],
            "opportunities": stage_opps,
            "count": len(stage_opps),
            "total_revenue": sum(o["expected_revenue"] or 0 for o in stage_opps),
            "weighted_revenue": sum(o["weighted_revenue"] for o in stage_opps),
        }
    # Auditoria 04b M9: los totales salen de `resumir_pipeline` (regla unica:
    # pipeline abierto sin ganadas/perdidas/canceladas; win rate sin canceladas,
    # que se dan aparte). Se conservan las claves de antes y se anaden las nuevas.
    r = pipeline_service.resumir_pipeline(opps)
    return APIResponse.ok(data={
        "stages": stages,
        "summary": {
            "total_opportunities": len(opps),
            "open_opportunities": r["open_count"],
            "total_pipeline_weighted": round(r["weighted_value"], 0),
            "open_pipeline_value": round(r["open_value"], 0),
            "won_ytd": r["won_value"],
            "won_count": r["won_count"],
            "lost_count": r["lost_count"],
            "lost_value": r["lost_value"],
            "cancelled_count": r["cancelled_count"],
            "cancelled_value": r["cancelled_value"],
            "win_rate": r["win_rate"],
        }
    })


@router.post("", summary="Crear oportunidad")
def create_opportunity(
    payload: OpportunityIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("comercial.gestionar")),  # auditoria 2026-09: sus hermanas del fichero usan esa guarda
):
    opp = pipeline_service.create_opportunity(db, current_user, payload.model_dump())
    return APIResponse.ok(data=_opp_out(opp))


@router.patch("/{opp_id}", summary="Actualizar oportunidad")
def update_opportunity(
    opp_id: str,
    payload: OpportunityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.gestionar")),
):
    new_stage = payload.stage if "stage" in payload.model_fields_set else None
    opp = pipeline_service.update_opportunity(
        db, current_user, opp_id,
        data=payload.model_dump(exclude_unset=True),
        new_stage=new_stage,
        explicit_probability=payload.probability,
    )
    return APIResponse.ok(data=_opp_out(opp))


@router.delete("/{opp_id}", summary="Eliminar oportunidad")
def delete_opportunity(
    opp_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.gestionar")),
):
    enforce_abac(db, current_user, "opportunity", opp_id, action="delete")
    return APIResponse.ok(data=pipeline_service.delete_opportunity(db, current_user, opp_id))


@router.get("/{opp_id}/activities", summary="Actividades de una oportunidad")
def get_activities(
    opp_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("comercial.gestionar")),  # segunda auditoria 2026-11: lectura financiera, como sus hermanas (la matriz GRC `pipeline/ver` ya cuelga del router)
):
    acts = pipeline_service.list_activities(db, opp_id, current_user)
    items = [{
        "id": a.id, "type": a.type, "content": a.content,
        "user_name": a.user.full_name if a.user else "Sistema",
        "created_at": str(a.created_at)[:16],
    } for a in acts]
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/{opp_id}/activities", summary="Añadir actividad")
def add_activity(
    opp_id: str,
    payload: ActivityIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("comercial.gestionar")),  # auditoria 2026-09: sus hermanas del fichero usan esa guarda
):
    act = pipeline_service.add_activity(db, current_user, opp_id, payload.type, payload.content)
    return APIResponse.ok(data={"id": act.id, "message": texto("pipeline.actividad_anadida")})

@router.post("/{opp_id}/convert", summary="Convertir oportunidad ganada a proyecto")
def convert_opportunity_to_project(
    opp_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.gestionar")),
):
    """Crea un proyecto a partir de los datos de la oportunidad y vincula ambos.
    También crea automáticamente un RevenueContract ASC 606 si el módulo está disponible.
    """
    return APIResponse.ok(data=pipeline_service.convert_opportunity_to_project(db, current_user, opp_id))


# ── Proposals ─────────────────────────────────────────────────────────────────

@router.post("/{opp_id}/generate-proposal", summary="Generar propuesta SOW para la oportunidad")
def generate_proposal(
    opp_id: str,
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("comercial.gestionar")),  # auditoria 2026-09: sus hermanas del fichero usan esa guarda
):
    opp = proposal_svc.generate_proposal(
        db, opp_id,
        template_id=payload.get("template_id"),
        user_id=current_user.id,
        extra_vars=payload.get("extra_vars"),
    )
    return APIResponse.ok(data={
        "id": opp.id,
        "proposal_content": opp.proposal_content,
        "proposal_status": "generated",
        "proposal_generated_at": str(opp.proposal_generated_at)[:16] if opp.proposal_generated_at else None,
        "message": texto("ok.propuesta_generada"),
    })


@router.post("/{opp_id}/mark-proposal-sent", summary="Marcar propuesta como enviada al cliente")
def mark_proposal_sent(
    opp_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("comercial.usar")),  # auditoria 2026-09: trabajo diario: la forma de la ruta manda sobre el fichero
):
    opp = proposal_svc.mark_proposal_sent(db, opp_id)
    return APIResponse.ok(data={
        "id": opp.id,
        "proposal_status": "sent",
        "proposal_sent_at": str(opp.proposal_sent_at)[:16] if opp.proposal_sent_at else None,
        "message": texto("ok.propuesta_enviada"),
    })


@router.get("/{opp_id}/proposal", summary="Obtener contenido de la propuesta generada")
def get_proposal(
    opp_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("comercial.gestionar")),  # segunda auditoria 2026-11: lectura financiera, como sus hermanas (la matriz GRC `pipeline/ver` ya cuelga del router)
):
    opp = proposal_svc.get_opportunity_by_id(db, opp_id)
    return APIResponse.ok(data={
        "id": opp.id,
        "proposal_content": opp.proposal_content,
        "proposal_template_id": opp.proposal_template_id,
        "proposal_generated_at": str(opp.proposal_generated_at)[:16] if opp.proposal_generated_at else None,
        "proposal_sent_at": str(opp.proposal_sent_at)[:16] if opp.proposal_sent_at else None,
    })


# ── Proposal Templates ─────────────────────────────────────────────────────────

@router.get("/proposals/templates", summary="Listar plantillas de propuesta")
def list_templates(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    templates = proposal_svc.list_templates(db)
    items = [proposal_svc.serialize_template(t) for t in templates]
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/proposals/templates", summary="Crear plantilla de propuesta")
def create_template(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.gestionar")),
):
    t = proposal_svc.create_template(db, current_user.organization_id, current_user.id, payload)
    return APIResponse.ok(data=proposal_svc.serialize_template(t))


@router.patch("/proposals/templates/{template_id}", summary="Actualizar plantilla de propuesta")
def update_template(
    template_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.gestionar")),
):
    t = proposal_svc.update_template(db, template_id, payload)
    return APIResponse.ok(data=proposal_svc.serialize_template(t))


@router.delete("/proposals/templates/{template_id}", summary="Desactivar plantilla de propuesta")
def delete_template(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.gestionar")),
):
    enforce_abac(db, current_user, "proposal_template", template_id, action="delete")
    proposal_svc.delete_template(db, template_id)
    return APIResponse.ok(data={"ok": True, "message": texto("ok.plantilla_desactivada")})


# ── Weighted Forecast ─────────────────────────────────────────────────────────

@router.get("/forecast", summary="Previsión de ingresos ponderada por mes")
def get_weighted_forecast(
    months: int = Query(6, ge=1, le=36),  # PENDIENTE 167: con tope; sin él agotaba la memoria
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("comercial.gestionar")),  # segunda auditoria 2026-11: lectura financiera, como sus hermanas (la matriz GRC `pipeline/ver` ya cuelga del router)
):
    """
    Returns expected revenue weighted by win probability, aggregated by expected close month.
    Only includes active opportunities (not won/lost/cancelled).
    """

    today = timeutil.today()
    opps = pipeline_service.get_active_opportunities_for_forecast(db)

    # Build month buckets
    buckets: dict = {}
    for i in range(months):
        month_offset = (today.month - 1 + i) % 12 + 1
        year_offset = today.year + (today.month - 1 + i) // 12
        key = f"{year_offset}-{month_offset:02d}"
        buckets[key] = {
            "month": key,
            "label": f"{month_abbr[month_offset]} {year_offset}",
            "expected_revenue": 0.0,
            "weighted_revenue": 0.0,
            "count": 0,
        }

    unscheduled = {"expected_revenue": 0.0, "weighted_revenue": 0.0, "count": 0}

    for opp in opps:
        weighted = (opp.expected_revenue or 0) * (opp.probability or 0) / 100
        if opp.expected_close_date:
            key = f"{opp.expected_close_date.year}-{opp.expected_close_date.month:02d}"
            if key in buckets:
                buckets[key]["expected_revenue"] += opp.expected_revenue or 0
                buckets[key]["weighted_revenue"] += weighted
                buckets[key]["count"] += 1
            else:
                unscheduled["expected_revenue"] += opp.expected_revenue or 0
                unscheduled["weighted_revenue"] += weighted
                unscheduled["count"] += 1
        else:
            unscheduled["expected_revenue"] += opp.expected_revenue or 0
            unscheduled["weighted_revenue"] += weighted
            unscheduled["count"] += 1

    forecast_list = [
        {**v, "expected_revenue": round(v["expected_revenue"], 2), "weighted_revenue": round(v["weighted_revenue"], 2)}
        for v in buckets.values()
    ]
    total_weighted = sum(f["weighted_revenue"] for f in forecast_list)

    return APIResponse.ok(data={
        "forecast": forecast_list,
        "unscheduled": {k: round(v, 2) if isinstance(v, float) else v for k, v in unscheduled.items()},
        "total_weighted_pipeline": round(total_weighted, 2),
    })


# ── Configurable Stage Management ─────────────────────────────────────────────


# --- Compatibilidad: /stage-configs como alias de /stages ---
from fastapi import status

@router.get("/stages", summary="Listar configuración de etapas del pipeline")
@router.get("/stage-configs", summary="Listar configuración de etapas del pipeline (alias)")
def list_stage_configs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    configs = pipeline_service.list_stage_configs(db)
    items = [{
        "id": c.id, "stage_key": c.stage_key, "label": c.label,
        "description": c.description, "color": c.color, "order": c.order,
        "probability_default": c.probability_default,
        "is_terminal": c.is_terminal, "is_won": c.is_won,
    } for c in configs]
    return APIListResponse.ok(items=items, total=len(items))



@router.post("/stages", summary="Crear etapa personalizada", status_code=status.HTTP_201_CREATED)
@router.post("/stage-configs", summary="Crear etapa personalizada (alias)", status_code=status.HTTP_201_CREATED)
def create_stage_config(
    payload: StageConfigIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.administrar")),
):
    try:
        stage = pipeline_service.create_stage_config(db, payload.model_dump())
        return APIResponse.ok(data={"ok": True, "id": stage.id, "stage_key": stage.stage_key})
    except Exception as e:
        # Si es duplicado, devolver 400 (no 409) para cumplir el contrato de test
        if (hasattr(e, 'status_code') and getattr(e, 'status_code', None) in (400, 409)) and 'ya existe' in str(e):
            raise error_http(status.HTTP_400_BAD_REQUEST, "elemento_duplicado", detail=str(e))
        raise



@router.patch("/stages/{stage_id}", summary="Actualizar etapa del pipeline")
def update_stage_config(
    stage_id: str,
    payload: StageConfigIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.administrar")),
):
    stage = pipeline_service.update_stage_config(db, stage_id, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data={"ok": True, "id": stage.id})



@router.delete("/stages/{stage_id}", summary="Desactivar etapa del pipeline", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/stage-configs/{stage_id}", summary="Desactivar etapa del pipeline (alias)", status_code=status.HTTP_204_NO_CONTENT)
def delete_stage_config(
    stage_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.administrar")),
):
    enforce_abac(db, current_user, "pipeline_stage_config", stage_id, action="delete")
    pipeline_service.delete_stage_config(db, stage_id)
    return None


# ── El detalle de una oportunidad va EL ULTIMO, y no es estetica ─────────────
#
# Auditoria 2026-08 (hallazgo 37): esta ruta **no existia**. `usePipeline` la
# llama para abrir el detalle de una oportunidad y recibia 404; el `PATCH` y el
# `DELETE` si estaban.
#
# **Y la primera version se puso mal.** Se declaro justo antes del `PATCH`, con
# un comentario que decia que iba «despues de `/pipeline` y de
# `/proposals/templates`, asi que no tapa nada». Esas dos si estaban a salvo
# —una va antes y la otra tiene dos segmentos—, pero quedaban **tres rutas
# literales de un solo segmento declaradas mas abajo**: `/forecast`, `/stages` y
# `/stage-configs`. Un `GET /{opp_id}` declarado antes se las traga, y se las
# tragó: `test_rutas_tapadas.py` las nombro una a una, y con ellas cayeron siete
# tests de la prevision de ingresos y de la configuracion de etapas.
#
# Es exactamente el defecto de 3.g —ocho rutas inalcanzables porque otra las
# tapaba— cometido **mientras se escribia que no se repetia**. Queda aqui porque
# la leccion no es «mira las rutas de al lado», es **mira todas las del router**:
# el orden de declaracion es global al fichero, no local al bloque.
#
# Por eso ahora va al final y no «despues de las que me acordaba». Y el guardian
# que lo caza es estructural y ya existia; lo que fallo fue fiarse de una lectura
# en vez de ejecutarlo.
@router.get("/{opp_id}", summary="Detalle de una oportunidad")
def get_opportunity(
    opp_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("comercial.gestionar")),
):
    """Detalle de una oportunidad. Ver la nota de arriba sobre el orden."""
    opp = pipeline_service.oportunidad_propia(db, current_user, opp_id)
    return APIResponse.ok(data=_opp_out(opp))
