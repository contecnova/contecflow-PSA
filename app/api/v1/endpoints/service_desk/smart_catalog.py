"""Service Desk — Smart Service Catalog REST API.

ML-enhanced recommendations, dynamic form prefill, and provisioning automation.
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIResponse, APIListResponse
from app.core.tenancy import org_scoped_or_404
from app.db.session import get_db
from app.models.user import User
from app.services.service_desk import smart_catalog_service as svc
from app.services.service_desk.scoping import empresa_activa
from app.services.service_desk.smart_catalog_service import (
    auto_prefill_request_form,
    get_popular_services,
    get_smart_recommendations,
    suggest_service_for_query,
)
from app.core.topes_de_texto import TextoBusqueda, TextoId, TextoLargo, largo_de_columna
from pydantic import Field
from app.core.constantes import MAX_SUGERENCIAS
from app.core.codigos_de_error import ErrorConCodigo, error
from app.models.service_desk import ServiceItem, Ticket


router = APIRouter(prefix="/catalog/smart", tags=["Smart Service Catalog"])

#: Con qué nombre firma el aprovisionamiento sus comentarios en el ticket.
#: Estaba en duro en medio del bucle de pasos.
NOMBRE_DEL_BOT_DE_APROVISIONAMIENTO = "Provisioning Bot"


# ── Pydantic schemas ───────────────────────────────────────────────────────────

class SuggestIn(BaseModel):
    query: TextoBusqueda
    use_ai: Optional[bool] = True


class PrefillIn(BaseModel):
    description: TextoLargo
    service_id: Optional[TextoId] = None


class ProvisioningConfigIn(BaseModel):
    enabled: bool = False
    steps: list[dict] = []
    auto_assign_group: Optional[TextoLargo] = None
    notify_on_provision: bool = True
    notes: Optional[TextoLargo] = None

    @field_validator("steps")
    @classmethod
    def _pasos_conocidos(cls, pasos: list[dict]) -> list[dict]:
        # PENDIENTE 90: un tipo que el ejecutor no conoce se rechaza al guardar, no al aprovisionar.
        malos = [str(p.get("type")) for p in pasos if p.get("type") not in svc.TIPOS_DE_PASO]
        if malos:
            raise ErrorConCodigo("aprovisionamiento_pasos_no_validos", tipos=", ".join(malos))
        return pasos


class ProvisionIn(BaseModel):
    ticket_id: TextoId
    # 18-12-2026 (PENDIENTE 90): el servicio va en la ruta; este campo era obligatorio y no se usaba.
    # Se admite por compatibilidad y se ignora.
    service_item_id: Optional[str] = Field(None, max_length=largo_de_columna("sd_tickets.service_item_id"))


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.get("/popular", summary="Servicios más solicitados por volumen de tickets")
def get_popular(
    weeks: int = Query(4, ge=1, le=52),
    limit: int = Query(10, ge=1, le=MAX_SUGERENCIAS),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIListResponse.ok(items=get_popular_services(db, weeks=weeks, limit=limit))


@router.get("/recommendations", summary="Recomendaciones personalizadas para el usuario actual")
def get_recommendations(
    query: Optional[str] = Query(None),
    limit: int = Query(5, ge=1, le=MAX_SUGERENCIAS),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recs = get_smart_recommendations(db, user_id=current_user.id, query=query, limit=limit)
    return APIResponse.ok(data={"recommendations": recs, "user_id": current_user.id})


@router.post("/suggest", summary="Sugerir servicio a partir de texto libre (IA + keywords)")
def suggest_service(
    payload: SuggestIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    # Mejoras de mercado 16-11-2026: lo usa quien abre una peticion (antes solo
    # un administrador, y el formulario no podia sugerir nada).
    _rol: User = Depends(requiere_capacidad("sd.completo")),
):
    return APIResponse.ok(data=suggest_service_for_query(db, query=payload.query, use_ai=payload.use_ai,
                                                            user_id=current_user.id))


@router.post("/prefill", summary="Pre-relleno de formulario basado en descripción (ML/patrones)")
def prefill_form(
    payload: PrefillIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # mejoras de mercado 16-11-2026: quien abre la peticion
):
    return APIResponse.ok(data=auto_prefill_request_form(db, description=payload.description, service_id=payload.service_id))


@router.get("/services/{service_item_id}/provisioning", summary="Configuración de provisioning automatizado de un servicio")
def get_provisioning(
    service_item_id: str,
    db: Session = Depends(get_db),
    # Auditoria 2026-11-22 (A-SD14): la configuracion lleva credenciales de
    # los proveedores (AD, Terraform, Ansible); antes la leia cualquier usuario.
    current_user: User = Depends(requiere_capacidad("sd.administrar")),
):
    org_id = empresa_activa(current_user)  # 23-11-2026 (A-SD13)
    config = svc.configuracion_de_aprovisionamiento(db, service_item_id, org_id)
    return APIResponse.ok(data={"service_item_id": service_item_id, "config": config,
                                "step_types": list(svc.TIPOS_DE_PASO)})


@router.put("/services/{service_item_id}/provisioning", summary="Guardar configuración de provisioning automatizado")
def put_provisioning(
    service_item_id: str,
    payload: ProvisioningConfigIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("sd.administrar")),
):
    org_id = empresa_activa(current_user)  # 23-11-2026 (A-SD13)
    svc.guardar_configuracion_de_aprovisionamiento(db, service_item_id, org_id, payload.model_dump(), current_user)
    return APIResponse.ok(data={"service_item_id": service_item_id, "status": "saved"})


@router.post("/services/{service_item_id}/provision", summary="Disparar provisioning automático para un ticket")
def trigger_provisioning(
    service_item_id: str,
    payload: ProvisionIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("sd.administrar")),
):
    """Execute automated provisioning steps for a service request ticket.

    Supports real external provisioning providers (AD/identity, Terraform,
    Ansible) plus local ticket mutations.

    18-12-2026 (PENDIENTE 90, botón «Aprovisionar» de la ficha del ticket): el servicio tiene que ser de la
    empresa (404), el ticket tiene que venir de ese servicio (422 `aprovisionamiento_ticket_de_otro_servicio`),
    el «no activado» sale como código traducible y la ejecución queda en la auditoría (tipos y resultado de
    cada paso, nunca su configuración: puede llevar credenciales).
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    org_id = empresa_activa(current_user)  # 23-11-2026 (A-SD13)
    ticket = org_scoped_or_404(db, Ticket, payload.ticket_id, current_user, detail="Ticket not found")
    servicio = db.query(ServiceItem).filter(ServiceItem.id == service_item_id,
                                            ServiceItem.organization_id == org_id).first()
    if servicio is None:
        raise error(404, "no_encontrado", detail="Servicio no encontrado", que="servicio")
    if ticket.service_item_id != service_item_id:
        raise error(422, "aprovisionamiento_ticket_de_otro_servicio", numero=ticket.number, servicio=servicio.name)

    config = svc.configuracion_de_aprovisionamiento(db, service_item_id, org_id)
    if not config.get("enabled"):
        return APIResponse.ok(data={"status": "skipped", "reason": "aprovisionamiento_no_activado"})

    steps_done = svc.ejecutar_pasos_de_aprovisionamiento(
        db, ticket, current_user, service_item_id, config,
        nombre_del_bot=NOMBRE_DEL_BOT_DE_APROVISIONAMIENTO)
    audit_log(db, current_user, "EXECUTE", "sd.catalog.provisioning", ticket.id, f"{ticket.number} · {servicio.name}",
              new_values={"service_item_id": service_item_id,
                          "steps": [{"type": str(p.get("type")), "status": p.get("status")} for p in steps_done]},
              organization_id=ticket.organization_id)
    db.commit()
    return APIResponse.ok(data={
        "ticket_id": payload.ticket_id,
        "service_item_id": service_item_id,
        "steps_executed": steps_done,
        "status": "completed",
    })
