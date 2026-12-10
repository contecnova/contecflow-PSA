"""
Service Desk — Alert Correlation & Deduplication endpoints (ITSM-P03).

Routes:
  GET  /sd/alert-clusters              — current clusters in the correlation window
  GET  /sd/alert-clusters/stats        — aggregate stats
  POST /sd/alert-clusters/merge        — merge a cluster into a Problem
  POST /sd/alert-clusters/run-scan     — admin: trigger clustering + auto-create Problems
  POST /sd/tickets/{ticket_id}/deduplicate — check / apply deduplication for a ticket
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIResponse
from app.core.tenancy import assert_org_id_is_own, org_scoped_or_404
from app.db.session import get_db
from app.models.user import User
from app.core.codigos_de_error import desde_valor
from app.core.topes_de_texto import TextoId

router = APIRouter(tags=["Service Desk - Alert Correlation"])


class MergeClusterIn(BaseModel):
    ticket_ids: list[TextoId] = Field(..., min_length=2)
    auto_rca: bool = True


def _org_objetivo(current_user: User, organization_id: Optional[str]) -> Optional[str]:
    """Organizacion sobre la que se calcula.

    Segunda auditoria 2026-11: el parametro `organization_id` sustituia sin mas
    a la del usuario, asi que un tenant leia (o escaneaba, creando Problems)
    los clusters de otro. Ahora un `organization_id` explicito solo vale si es
    la propia o si quien llama es superadmin; si no, 404 (no se revela si la
    organizacion existe). Sin parametro, la del usuario.
    """
    if organization_id:
        assert_org_id_is_own(current_user, organization_id)
        return organization_id
    return getattr(current_user, "organization_id", None)


# ── Cluster endpoints ─────────────────────────────────────────────────────────


@router.get(
    "/alert-clusters",
    summary="Listar clusters de alertas activos",
)
def list_alert_clusters(
    window_hours: int = Query(4, ge=1, le=72, description="Ventana temporal en horas"),
    min_size: int = Query(2, ge=2, le=20, description="Tamaño mínimo del cluster"),
    organization_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Return all active alert clusters within the correlation window.

    Clusters are scored using CI affinity, category, priority, temporal proximity,
    and semantic title similarity (when embeddings are available).
    """
    from app.services.service_desk.alert_correlation_service import (
        cluster_open_alerts,
        _enrich_cluster_score,
    )

    org = _org_objetivo(current_user, organization_id)
    clusters = cluster_open_alerts(
        db,
        organization_id=org,
        window_hours=window_hours,
        min_cluster_size=min_size,
    )

    # Semantic enrichment
    if clusters:
        from app.services.service_desk.alert_correlation_service import (
            _enrich_cluster_score,
            tickets_por_id,
        )

        tickets_map = tickets_por_id(
            db, [tid for c in clusters for tid in c.ticket_ids])
        clusters = [_enrich_cluster_score(c, tickets_map, db, org) for c in clusters]

    # Sin ids a la vista (30-11-2026): el CI por «código · nombre».
    from app.services.etiquetas_legibles import etiquetas
    rotulos_ci = etiquetas(db, org, "ci", [c.ci_id for c in clusters] + [x for c in clusters for x in c.root_ci_ids])
    return APIResponse.ok(data={
        "window_hours": window_hours,
        "clusters": [
            {
                "cluster_id": c.cluster_id,
                "size": c.size,
                "ticket_ids": c.ticket_ids,
                "ticket_numbers": c.ticket_numbers,
                "ci_id": c.ci_id,
                "ci_label": rotulos_ci.get(str(c.ci_id or "")),
                "category": c.category,
                "priority": c.priority,
                "correlation_score": c.correlation_score,
                "suggested_action": c.suggested_action,
                "root_ci_ids": c.root_ci_ids,
                "root_ci_labels": [rotulos_ci[x] for x in c.root_ci_ids if x in rotulos_ci],
                "earliest_at": c.earliest_at.isoformat() if c.earliest_at else None,
                "latest_at": c.latest_at.isoformat() if c.latest_at else None,
            }
            for c in clusters
        ],
        "total": len(clusters),
    })


@router.get(
    "/alert-clusters/stats",
    summary="Estadísticas de correlación de alertas",
)
def alert_cluster_stats(
    organization_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return aggregate correlation stats for the current window."""
    from app.services.service_desk.alert_correlation_service import get_correlation_stats

    org = _org_objetivo(current_user, organization_id)
    return APIResponse.ok(data=get_correlation_stats(db, organization_id=org))


@router.post(
    "/alert-clusters/merge",
    summary="Fusionar cluster en un Problema",
    status_code=201,
)
def merge_cluster_to_problem(
    payload: MergeClusterIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _rol: User = Depends(requiere_capacidad("sd.administrar")),  # auditoria 2026-09: dominio: operacion diaria del service desk
):
    """
    Create a Problem record from a correlation cluster and link all tickets.

    The new Problem will have auto_detected=True and, if auto_rca=True,
    an AI-generated RCA suggestion.
    """

    from app.services.service_desk.alert_correlation_service import merge_cluster_to_problem as _merge
    from app.services.service_desk.ticket_ops_service import commit_or_rollback

    try:
        result = _merge(db, ticket_ids=payload.ticket_ids, current_user=current_user, auto_rca=payload.auto_rca)
    except ValueError as exc:
        raise desde_valor(400, exc)

    commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True, **result})


@router.post(
    "/alert-clusters/run-scan",
    summary="Ejecutar escaneo de correlación (admin)",
)
def run_correlation_scan(
    organization_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _rol: User = Depends(requiere_capacidad("sd.administrar")),  # auditoria 2026-09: dominio: operacion diaria del service desk
):
    """
    Admin-only: trigger a full alert correlation scan.

    High-confidence clusters (score >= ALERT_CORRELATION_PROBLEM_SCORE, 0.65 by default; size >= 3) automatically
    generate Problem records if none already exist.
    """

    from app.services.service_desk.alert_correlation_service import run_correlation_scan_job

    org = _org_objetivo(current_user, organization_id)
    # Segunda auditoria 2026-11 (n.º 20): el escaneo (puntuacion semantica y
    # RCA con IA por cada Problem creado) va al worker. Con cola: 202
    # `{status: "queued"}`. Sin cola, como siempre.
    from app.core.segundo_plano import EN_COLA, encolar, respuesta_en_cola
    resultado = encolar(run_correlation_scan_job, organization_id=org, _sesion=db)
    if resultado is EN_COLA:
        return respuesta_en_cola(organization_id=org)
    return APIResponse.ok(data=resultado)


# ── Per-ticket deduplication ──────────────────────────────────────────────────


@router.post(
    "/tickets/{ticket_id}/deduplicate",
    summary="Verificar y aplicar deduplicación a un ticket",
)
def deduplicate_ticket(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-09: dominio: operacion diaria del service desk
):
    """
    Check whether *ticket_id* is a duplicate of an existing open ticket
    (same CI + category + priority within the deduplication window) and,
    if so, create a 'duplicates' link to the parent.

    Returns: {is_duplicate, parent_ticket_id, parent_number}
    """
    from app.models.service_desk import Ticket
    from app.services.service_desk.incident_intelligence_service import deduplicate_new_ticket
    from app.services.service_desk.ticket_ops_service import commit_or_rollback

    ticket = org_scoped_or_404(db, Ticket, ticket_id, current_user, detail="Ticket not found")

    result = deduplicate_new_ticket(db, ticket, acting_user_id=current_user.id)
    commit_or_rollback(db)
    return APIResponse.ok(data=result)
