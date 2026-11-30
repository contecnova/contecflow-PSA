"""
bi_gdpr.py — GDPR BI compliance endpoints.

Routes:
  POST /bi/gdpr/consent                 — record user consent
  GET  /bi/gdpr/consent/{user_id}       — get consent for a user
  GET  /bi/gdpr/consents                — list all consents (admin)
  POST /bi/gdpr/dsr                     — create a DSR
  PATCH /bi/gdpr/dsr/{dsr_id}/resolve   — resolve a DSR
  GET  /bi/gdpr/dsr                     — list DSRs
  POST /bi/gdpr/field-masks             — register a field mask
  GET  /bi/gdpr/field-masks             — list field masks
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.network import ip_del_cliente
from app.core.ratelimit import limiter
from app.core.responses import APIListResponse, APIResponse
from app.db.session import get_db
from app.models.user import User, UserRole
from app.core.codigos_de_error import error_http, desde_valor


def _es_admin(usuario) -> bool:
    """Admin de la empresa o superadmin (flag `is_superadmin`).

    18-11-2026: antes se comparaba `role` con `"superadmin"`, que no es un rol
    (`UserRole` no lo tiene): el superadmin con otro rol quedaba fuera.
    """
    return bool(getattr(usuario, "is_superadmin", False)) or getattr(usuario, "role", None) == UserRole.admin
from app.services import bi_gdpr_service as svc

import logging
from app.core.errores import ErrorDeDominio

router = APIRouter()
logger = logging.getLogger(__name__)


class ConsentIn(BaseModel):
    user_id: str
    consented: Optional[bool] = None
    granted: Optional[bool] = None
    purpose: Optional[str] = "analytics"
    channel: Optional[str] = "web"


class DSRIn(BaseModel):
    subject_id: Optional[str] = None
    user_id: Optional[str] = None
    request_type: str = Field(..., pattern="^(erasure|portability|rectification|restriction)$")
    notes: Optional[str] = None


class DSRResolveIn(BaseModel):
    status: Optional[str] = None
    resolution_notes: Optional[str] = None


class FieldMaskIn(BaseModel):
    dataset: Optional[str] = Field(None, min_length=1, max_length=100)
    entity: Optional[str] = Field(None, min_length=1, max_length=100)
    field: str = Field(..., min_length=1, max_length=100)
    mask_type: str = Field("pseudonymize", pattern="^(pseudonymize|suppress|hash|redact)$")


@router.post("/bi/gdpr/consent", summary="Registrar consentimiento de usuario para BI analytics")
@limiter.limit("30/minute")
def record_consent(
    request: Request,
    body: ConsentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: solicitudes RGPD: datos personales
):
    org_id = getattr(current_user, "organization_id", None)
    consented = body.consented if body.consented is not None else bool(body.granted)
    ip = ip_del_cliente(request)
    return APIResponse.ok(data=svc.record_consent(
        db,
        user_id=body.user_id,
        consented=consented,
        org_id=org_id,
        purpose=body.purpose or "analytics",
        channel=body.channel or "web",
        ip_address=ip,
    ))


@router.get("/bi/gdpr/consent/{user_id}", summary="Obtener estado de consentimiento de un usuario")
@limiter.limit("60/minute")
def get_consent(
    request: Request,
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, "organization_id", None)
    result = svc.get_consent(db, user_id=user_id, org_id=org_id)
    if result is None:
        return APIResponse.ok(data={"user_id": user_id, "consented": None, "updated_at": None})
    return APIResponse.ok(data=result)


@router.get("/bi/gdpr/consent/{user_id}/history", summary="Historial de consentimiento de un usuario")
@limiter.limit("30/minute")
def get_consent_history(
    request: Request,
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, "organization_id", None)
    history = svc.get_consent_history(db, user_id=user_id, org_id=org_id)
    return APIResponse.ok(data={"user_id": user_id, "history": history, "count": len(history)})


@router.get("/bi/gdpr/consent", summary="Obtener consentimiento por query param (compat)",
            deprecated=True, include_in_schema=False)  # D-08: alias obsoleto
@limiter.limit("60/minute")
def get_consent_compat(
    request: Request,
    user_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, "organization_id", None)
    if user_id:
        result = svc.get_consent(db, user_id=user_id, org_id=org_id)
        if result is None:
            return APIResponse.ok(data={"user_id": user_id, "consented": None, "updated_at": None})
        return APIResponse.ok(data=result)
    items = svc.list_consents(db, org_id=org_id)
    return APIListResponse.ok(items=items)


@router.get("/bi/gdpr/consents", summary="Listar todos los consentimientos (admin)")
@limiter.limit("30/minute")
def list_consents(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, "organization_id", None)
    items = svc.list_consents(db, org_id=org_id)
    return APIListResponse.ok(items=items)


@router.get("/bi/gdpr/stats", summary="Resumen GDPR: DSRs pendientes, vencidos, consentimientos")
@limiter.limit("30/minute")
def gdpr_stats(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=svc.get_dsr_stats(db, org_id=org_id))


@router.get("/bi/gdpr/dsr/{dsr_id}", summary="Obtener una DSR por ID")
@limiter.limit("60/minute")
def get_dsr(
    request: Request,
    dsr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, "organization_id", None)
    dsr = svc.get_dsr(db, dsr_id=dsr_id, org_id=org_id)
    if not dsr:
        raise error_http(404, "no_encontrado", detail="DSR not found", que="solicitud_rgpd")
    return APIResponse.ok(data=dsr)


@router.post("/bi/gdpr/dsr", summary="Crear solicitud de derechos GDPR (DSR)", status_code=201)
@limiter.limit("20/minute")
def create_dsr(
    request: Request,
    body: DSRIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: solicitudes RGPD: datos personales
):
    org_id = getattr(current_user, "organization_id", None)
    subject_id = body.subject_id or body.user_id
    if not subject_id:
        raise error_http(422, "campo_obligatorio", campo="subject_id")
    try:
        return APIResponse.ok(data=svc.create_dsr(
            db,
            subject_id=subject_id,
            request_type=body.request_type,
            org_id=org_id,
            requester_user_id=current_user.id,
            notes=body.notes,
        ))
    except ValueError as exc:   # 22-11-2026: `restriction` no tiene circuito → 422
        raise desde_valor(422, exc)


@router.patch("/bi/gdpr/dsr/{dsr_id}/resolve", summary="Resolver una DSR")
@limiter.limit("20/minute")
def resolve_dsr(
    request: Request,
    dsr_id: str,
    body: DSRResolveIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: solicitudes RGPD: datos personales
):
    org_id = getattr(current_user, "organization_id", None)
    try:
        return APIResponse.ok(data=svc.resolve_dsr(db, dsr_id=dsr_id, org_id=org_id, resolution_notes=body.resolution_notes,
                                                   actor=current_user))
    except ValueError as exc:
        raise desde_valor(404, exc)


@router.patch("/bi/gdpr/dsr/{dsr_id}", summary="Resolver una DSR (compat)",
              deprecated=True, include_in_schema=False)  # D-08: alias obsoleto
@limiter.limit("20/minute")
def resolve_dsr_compat(
    request: Request,
    dsr_id: str,
    body: DSRResolveIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: solicitudes RGPD: datos personales
):
    # Completing a DSR here triggers the same irreversible erasure pipeline as
    # the dedicated /erasure-execute endpoint, so it must carry the same admin
    # gate — otherwise any authenticated user could force a physical anonymise.
    if body.status == "completed" and not _es_admin(current_user):
        raise error_http(403, "solo_admin", detail="Admin role required to execute GDPR erasure")
    org_id = getattr(current_user, "organization_id", None)
    try:
        return APIResponse.ok(data=svc.resolve_dsr(
            db,
            dsr_id=dsr_id,
            org_id=org_id,
            resolution_notes=body.resolution_notes,
            execute_erasure_pipeline=(body.status == "completed"),
            actor=current_user,
        ))
    except ValueError as exc:
        raise desde_valor(404, exc)


@router.post("/bi/gdpr/dsr/{dsr_id}/erasure-execute", summary="Ejecutar pipeline de borrado/anonimización GDPR real")
@limiter.limit("5/minute")
def execute_erasure(
    request: Request,
    dsr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: solicitudes RGPD: datos personales
):
    """
    Physically anonymise all personal data for the subject referenced in a DSR.
    DSR must exist and be of type 'erasure'. Automatically resolves the DSR after execution.
    Requires admin role.
    """
    if not _es_admin(current_user):
        raise error_http(403, "solo_admin", detail="Admin role required for erasure execution")
    org_id = getattr(current_user, "organization_id", None)
    try:
        dsr_list = svc.list_dsrs(db, org_id=org_id)
        dsr = next((d for d in dsr_list if d["id"] == dsr_id), None)
        if not dsr:
            raise error_http(404, "no_encontrado", detail="DSR not found", que="solicitud_rgpd")
        if dsr["request_type"] != "erasure":
            raise error_http(422, "rgpd_no_es_borrado", detail="DSR is not an erasure request")
        # Segunda auditoria 2026-11: antes se borraba aqui y luego se resolvia
        # con `execute_erasure_pipeline=False`, rama que *revoca* el
        # consentimiento: volvia a escribir el identificador del interesado en
        # consentimientos e historial justo despues de borrarlo, y la solicitud
        # se quedaba con el identificador en claro. `resolve_dsr` con el
        # borrado hace las dos cosas en orden y seudonimiza la solicitud.
        resuelta = svc.resolve_dsr(
            db, dsr_id=dsr_id, org_id=org_id,
            resolution_notes="Erasure pipeline executed automatically",
            execute_erasure_pipeline=True, actor=current_user)
        return APIResponse.ok(data={"ok": True, "dsr_id": dsr_id, "erasure_report": resuelta["erasure_report"]})
    # intentional: chained re-raise preserves context
    except (HTTPException, ErrorDeDominio):
        raise
    except Exception:
        logger.exception("GDPR erasure execution failed for dsr=%s", dsr_id)
        raise error_http(500, "rgpd_borrado_error", detail="Error executing erasure pipeline")


@router.post("/bi/gdpr/dsr/{dsr_id}/portability-export", summary="Generar export de datos para DSR de portabilidad")
@limiter.limit("10/minute")
def portability_export(
    request: Request,
    dsr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: solicitudes RGPD: datos personales
):
    """
    Generate a full data export (JSON) for the subject referenced in a portability DSR.
    Available for the subject themselves or admins. Auto-resolves the DSR after generation.
    """
    org_id = getattr(current_user, "organization_id", None)
    dsr = svc.get_dsr(db, dsr_id=dsr_id, org_id=org_id)
    if not dsr:
        raise error_http(404, "no_encontrado", detail="DSR not found", que="solicitud_rgpd")
    if dsr["request_type"] != "portability":
        raise error_http(422, "rgpd_no_es_portabilidad", detail="DSR is not a portability request")
    # Allow admin or the subject themselves
    is_admin = _es_admin(current_user)
    is_subject = str(current_user.id) == dsr["subject_id"]
    if not is_admin and not is_subject:
        raise error_http(403, "sin_permiso", detail="Access denied")
    export = svc.execute_portability(db, subject_id=dsr["subject_id"], org_id=org_id)
    if dsr.get("registro") == "gdpr_requests":
        # Auditoría 22-11-2026 (05·H5): registro único; la copia queda en la
        # solicitud, cifrada y con caducidad, y la solicitud se completa.
        svc.completar_con_copia(db, dsr_id=dsr_id, org_id=org_id, actor=current_user, copia=export)
        return APIResponse.ok(data={"ok": True, "dsr_id": dsr_id, "export": export})
    # Store export reference in DSR and auto-resolve
    svc.resolve_dsr(
        db, dsr_id=dsr_id, org_id=org_id,
        resolution_notes="Portability export generated automatically",
        execute_erasure_pipeline=False, actor=current_user,
    )
    return APIResponse.ok(data={"ok": True, "dsr_id": dsr_id, "export": export})


@router.get("/bi/gdpr/dsr", summary="Listar solicitudes DSR")
@limiter.limit("30/minute")
def list_dsrs(
    request: Request,
    status: Optional[str] = Query(None, description="pending | completed"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, "organization_id", None)
    if status == "resolved":
        status = "completed"
    items = svc.list_dsrs(db, org_id=org_id, status=status)
    return APIListResponse.ok(items=items)


@router.post("/bi/gdpr/field-masks", summary="Registrar máscara de campo GDPR en BI", status_code=201)
@limiter.limit("20/minute")
def set_field_mask(
    request: Request,
    body: FieldMaskIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: solicitudes RGPD: datos personales
):
    org_id = getattr(current_user, "organization_id", None)
    dataset = body.dataset or body.entity
    if not dataset:
        raise error_http(422, "campo_obligatorio", campo="dataset")
    return APIResponse.ok(data=svc.set_field_mask(db, dataset=dataset, field=body.field, mask_type=body.mask_type, org_id=org_id))


@router.get("/bi/gdpr/field-masks", summary="Listar máscaras de campos GDPR")
@limiter.limit("60/minute")
def list_field_masks(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, "organization_id", None)
    items = svc.list_field_masks(db, org_id=org_id)
    return APIListResponse.ok(items=items)
