"""
cab — all P2 pending features:
  cab              — Change Advisory Board flow + maintenance windows
  webhooks         — Incoming webhook triggers
  email            — SMTP email templates + send actions
  gdpr             — GDPR right to erasure + data portability
  search           — Global full-text search (Cmd+K)
  dashboard-widgets— Per-user dashboard personalisation
  onboarding       — Onboarding wizard state
  integrations     — GitHub/GitLab/Jira/Calendar/QuickBooks connectors
  revenue          — ASC 606/IFRS 15 revenue recognition
  risk-scores      — Project risk prediction engine
"""
from fastapi import APIRouter, Depends, Query, Request, Response, BackgroundTasks, Body
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import date, datetime
from pydantic import BaseModel, Field, model_validator
from app.core.network import ip_del_cliente  # 01-12-2026: la IP real tras el proxy (01 B9)
from app.models.cab import GDPRRequestType
import json
import logging
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http, ErrorConCodigo, desde_valor

logger = logging.getLogger("contecflow.v14")

from app.db.session import get_db, sesion_de_sistema
from app.core.deps import get_current_user, requiere_capacidad
from app.core.ratelimit import limiter
from app.core.config import settings
from app.core.paginacion import Paginacion, lista_paginada, paginacion
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.core.abac_enforce import enforce_abac

router = APIRouter()
import app.services.cab_service as _svc
from app.core.topes_de_texto import TextoCodigo, TextoDocumento, TextoEmail, TextoLargo, TextoNombre, TextoToken, largo_de_columna
from app.core.async_db import run_db
from app.db.session import publicar_empresa
from app.services.audit import auditar_y_confirmar
from fastapi.responses import Response as _Respuesta


# ═══════════════════════════════════════════════════════════════════════════════
# CHANGE ADVISORY BOARD (CAB)
# ═══════════════════════════════════════════════════════════════════════════════

@router.get("/cab/changes", response_model=APIListResponse[dict], summary="CRs pendientes de revisión CAB")
def cab_pending_changes(
    page: int = Query(1, ge=1),
    page_size: int | None = Query(None, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    """All change requests that need CAB review."""
    items = _svc.get_cab_pending_changes(db, current_user.id)
    return APIListResponse.pagina(items, page, page_size)


class CABVoteCreate(BaseModel):
    vote: TextoCodigo  # approve | reject | abstain
    comment: Optional[TextoLargo] = None


@router.post("/cab/changes/{cr_id}/vote", summary="Votar en CAB sobre una CR")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def cast_cab_vote(
    cr_id: str,
    payload: CABVoteCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    try:
        return APIResponse.ok(data=_svc.cast_cab_vote(cr_id, payload.vote, payload.comment, current_user, db))
    except ValueError as e:
        raise desde_valor(400, e)


@router.post("/cab/changes/{cr_id}/close", summary="Cerrar votación CAB — aprobar o rechazar")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def close_cab_vote(
    cr_id: str,
    payload: dict = Body(...),
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    try:
        return APIResponse.ok(data=_svc.close_cab_vote(cr_id, payload.get("decision"), payload.get("reason"), current_user, db))
    except ValueError as e:
        raise desde_valor(400, e)


@router.get("/cab/windows", response_model=APIListResponse[dict], summary="Ventanas de mantenimiento")
def list_maintenance_windows(
    upcoming_only: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int | None = Query(None, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = _svc.list_maintenance_windows(upcoming_only, db)
    return APIListResponse.pagina(items, page, page_size)


class WindowCreate(BaseModel):
    name: str = Field(max_length=largo_de_columna("maintenance_windows.name"))
    description: Optional[TextoLargo] = None
    start_dt: datetime
    end_dt: datetime
    environment: str = Field("production", max_length=largo_de_columna("maintenance_windows.environment"))
    is_recurring: bool = False
    recurrence: Optional[str] = Field(None, max_length=largo_de_columna("maintenance_windows.recurrence"))


@router.post("/cab/windows", summary="Crear ventana de mantenimiento")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def create_maintenance_window(
    payload: WindowCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    return APIResponse.ok(data=_svc.create_maintenance_window(payload, current_user, db))


class WindowUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("maintenance_windows.name"))
    description: Optional[TextoLargo] = None
    start_dt: Optional[datetime] = None
    end_dt: Optional[datetime] = None
    environment: Optional[str] = Field(None, max_length=largo_de_columna("maintenance_windows.environment"))


@router.patch("/cab/windows/{window_id}", summary="Editar ventana de mantenimiento")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def update_maintenance_window(
    window_id: str,
    payload: WindowUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    datos = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None or k == "description"}
    return APIResponse.ok(data=_svc.update_maintenance_window(window_id, datos, current_user, db))


@router.delete("/cab/windows/{window_id}", summary="Borrar ventana de mantenimiento sin cambios programados")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def delete_maintenance_window(
    window_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    return APIResponse.ok(data=_svc.delete_maintenance_window(window_id, current_user, db))


@router.post("/cab/changes/{cr_id}/schedule", summary="Asignar CR a ventana de mantenimiento")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def schedule_cr_in_window(
    cr_id: str,
    payload: dict = Body(...),
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    window_id = payload.get("window_id")
    if not window_id:
        raise error_http(422, "campo_obligatorio", detail="window_id es obligatorio", campo="window_id")
    try:
        return APIResponse.ok(data=_svc.schedule_cr_in_window(cr_id, window_id, payload.get("rollback_plan"), payload.get("test_plan"), db, current_user))
    except ValueError as e:
        raise desde_valor(404, e)


# ═══════════════════════════════════════════════════════════════════════════════
# INCOMING WEBHOOK TRIGGERS
# ═══════════════════════════════════════════════════════════════════════════════

class WebhookTriggerCreate(BaseModel):
    name: str = Field(max_length=largo_de_columna("webhooks_entrantes.name"))
    slug: str = Field(max_length=largo_de_columna("webhooks_entrantes.slug"))
    secret: Optional[str] = Field(None, max_length=largo_de_columna("webhooks_entrantes.secret"))
    workflow_id: Optional[str] = Field(None, max_length=largo_de_columna("webhooks_entrantes.workflow_id"))
    rule_id: Optional[str] = Field(None, max_length=largo_de_columna("webhooks_entrantes.rule_id"))
    field_mapping: Optional[dict] = None


@router.get("/webhooks", response_model=APIListResponse[dict], summary="Listar webhook triggers configurados")
def list_webhook_triggers(
    page: int = Query(1, ge=1),
    page_size: int | None = Query(None, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    items = _svc.list_webhook_triggers(db)
    return APIListResponse.pagina(items, page, page_size)


@router.post("/webhooks", summary="Crear webhook trigger")
def create_webhook_trigger(
    payload: WebhookTriggerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    try:
        return APIResponse.ok(data=_svc.create_webhook_trigger(payload, current_user.id, db))
    except ValueError as e:
        raise desde_valor(400, e)


@router.post("/webhooks/fire/{slug}", summary="Disparar webhook — endpoint público")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
async def fire_webhook(
    slug: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(sesion_de_sistema("webhook entrante: slug + firma HMAC")),
):
    """
    External systems POST here to trigger automations.
    Verifiable via X-Contecflow-Signature HMAC header.

    D-17 (01-12-2026): verificación, registro de la llamada, auditoría y reintentos del encolado
    en el sitio común de webhooks entrantes (`app.services.webhooks_entrantes`).
    """
    from app.services import webhooks_entrantes as _entrantes

    # Audit #C7: this endpoint is legitimately `async` because it needs the raw
    # request body (`await request.body()`) for HMAC verification. All DB ops
    # are now offloaded to the threadpool via `run_db` so they don't block the
    # event loop.
    trigger = await run_db(_svc.get_active_webhook_trigger_by_slug, db, slug)
    body = await request.body()
    payload_str = body.decode("utf-8") if body else "{}"
    ip = ip_del_cliente(request)

    fallo = _svc.verificar_firma_del_disparador(trigger, body, request.headers.get("X-Contecflow-Signature"))
    if fallo:
        await run_db(lambda: _entrantes.rechazar(db, proveedor="disparador", organization_id=trigger.organization_id,
                                                 webhook=trigger, motivo=fallo, cabeceras=request.headers, ip=ip))
        if fallo == "webhook_no_autorizado":
            raise error_http(401, "webhook_no_autorizado", detail="Webhook trigger no autorizado")
        raise error_http(401, "firma_no_valida", detail="Firma HMAC inválida")
    # Auditoría 22-11-2026 (M8): la firma ya dice la empresa; desde aquí filtra.
    await run_db(publicar_empresa, db, trigger.organization_id)

    # La llamada queda anotada (sin credenciales en las cabeceras) y el flujo se encola en segundo
    # plano; si el encolado falla, el beat lo reintenta con el cuerpo guardado.
    rec, _dup = await run_db(lambda: _entrantes.anotar(
        db, proveedor="disparador", organization_id=trigger.organization_id, webhook=trigger,
        id_externo=request.headers.get("X-Contecflow-Delivery"), cuerpo=payload_str,
        cabeceras=request.headers, status="pendiente" if trigger.workflow_id else "ok", ip=ip))
    if rec is not None and not _dup and trigger.workflow_id:
        background_tasks.add_task(_entrantes.procesar_en_segundo_plano, rec.id)

    return APIResponse.ok(data={"ok": True, "fired": True, "trigger": trigger.name})


@router.get("/webhooks/{trigger_id}/logs", summary="Historial de llamadas al webhook")
def webhook_logs(
    trigger_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    return APIListResponse.ok(items=_svc.get_webhook_logs(trigger_id, db))


@router.post("/webhooks/{trigger_id}/rotate", summary="Rotar slug del webhook trigger")
def rotate_webhook_trigger_slug(
    trigger_id: str,
    expires_in_days: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    """Regenerates the slug immediately, invalidating the previous URL.

    Query param `expires_in_days`: if provided, the new slug will expire after
    that many days. Omit for a non-expiring slug.
    """
    try:
        datos = _svc.rotate_webhook_trigger_slug(trigger_id, expires_in_days, db)
    except ValueError as e:
        raise desde_valor(404, e)
    # Revisión GRC 2026-11b: rotar la URL secreta del webhook no dejaba rastro.
    auditar_y_confirmar(db, current_user, "SECRET_ROTATED", "webhook_trigger", trigger_id,
                        new_values={"expires_in_days": expires_in_days})
    return APIResponse.ok(data=datos)


@router.delete("/webhooks/{trigger_id}", summary="Eliminar webhook trigger")
def delete_webhook_trigger(
    trigger_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    enforce_abac(db, current_user, "cab_webhook", trigger_id, action="delete")
    try:
        return APIResponse.ok(data=_svc.delete_webhook_trigger(trigger_id, db))
    except ValueError as e:
        raise desde_valor(404, e)


# ═══════════════════════════════════════════════════════════════════════════════
# EMAIL — SMTP TEMPLATES + SEND
# ═══════════════════════════════════════════════════════════════════════════════

SYSTEM_EMAIL_TEMPLATES = _svc.SYSTEM_EMAIL_TEMPLATES


@router.get("/email/templates", summary="Listar plantillas de email")
def list_email_templates(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    return APIResponse.ok(data=_svc.list_email_templates(db))


class EmailTemplateCreate(BaseModel):
    name: str = Field(max_length=largo_de_columna("email_templates.name"))
    subject: str = Field(max_length=largo_de_columna("email_templates.subject"))
    body_html: TextoDocumento
    body_text: Optional[TextoLargo] = None
    category: str = Field("automation", max_length=largo_de_columna("email_templates.category"))
    variables: Optional[List[TextoNombre]] = None


@router.post("/email/templates", summary="Crear plantilla de email")
def create_email_template(
    payload: EmailTemplateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    return APIResponse.ok(data=_svc.create_email_template(payload, current_user.id, db))


class EmailTemplateUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("email_templates.name"))
    subject: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("email_templates.subject"))
    body_html: Optional[TextoDocumento] = None
    body_text: Optional[TextoLargo] = None
    category: Optional[str] = Field(None, max_length=largo_de_columna("email_templates.category"))
    variables: Optional[List[TextoNombre]] = None


@router.patch("/email/templates/{template_id}", summary="Cambiar una plantilla de email propia")
def update_email_template(
    template_id: str,
    payload: EmailTemplateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    # Sin nulos: ninguno de estos campos se vacía (el texto plano y las variables sí, con "" y []).
    cambios = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None}
    return APIResponse.ok(data=_svc.update_email_template(db, template_id, cambios, current_user))


@router.delete("/email/templates/{template_id}", summary="Eliminar una plantilla de email propia")
def delete_email_template(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    enforce_abac(db, current_user, "email_template", template_id, action="delete")
    return APIResponse.ok(data=_svc.delete_email_template(db, template_id, current_user))


class SendEmailPayload(BaseModel):
    to: List[TextoEmail]
    cc: Optional[List[TextoEmail]] = None
    template_id: Optional[str] = Field(None, max_length=largo_de_columna("email_logs.template_id"))
    subject: Optional[str] = Field(None, max_length=largo_de_columna("email_logs.subject"))
    body_html: Optional[TextoDocumento] = None
    variables: Optional[dict] = None
    source: str = Field("manual", max_length=largo_de_columna("email_logs.source"))
    source_id: Optional[str] = Field(None, max_length=largo_de_columna("email_logs.source_id"))


@router.post("/email/send", summary="Enviar email (con plantilla o ad-hoc)")
def send_email(
    payload: SendEmailPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    return APIResponse.ok(data=_svc.send_email_action(payload, db))


@router.get("/email/logs", summary="Historial de emails enviados")
def email_logs(
    limit: int = Query(50, le=MAX_TAMANO_DE_PAGINA),
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    return APIListResponse.ok(items=_svc.get_email_logs(limit, status, db))


# ═══════════════════════════════════════════════════════════════════════════════
# GDPR
# ═══════════════════════════════════════════════════════════════════════════════

@router.get("/gdpr/requests", response_model=APIListResponse[dict], summary="Listar solicitudes GDPR")
def list_gdpr_requests(
    response: Response,
    pagina: Paginacion = Depends(paginacion),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    # Segunda auditoria 2026-11: `page`/`page_size` se aceptaban y se ignoraban.
    return lista_paginada(response, _svc.list_gdpr_requests(db, pagina, current_user.organization_id))


class GDPRRequestCreate(BaseModel):
    """Revisión GRC 16-11-2026: el tipo era texto libre (la columna es un enum)
    y se aceptaba una solicitud sin persona ni correo."""
    request_type: GDPRRequestType
    subject_user_id: Optional[str] = Field(None, max_length=36)
    subject_email: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = Field(None, max_length=5000)

    @model_validator(mode="after")
    def _alguien(self):
        if not (self.subject_user_id or (self.subject_email or "").strip()):
            raise ErrorConCodigo("indica_persona_o_correo")
        return self


class GDPRRejectIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=2000)


@router.post("/gdpr/requests", summary="Crear solicitud GDPR")
@limiter.limit(settings.RATE_LIMIT_RGPD_GESTION)
def create_gdpr_request(
    payload: GDPRRequestCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    return APIResponse.ok(data=_svc.create_gdpr_request(payload, current_user, db))


@router.post("/gdpr/requests/{request_id}/process", summary="Procesar solicitud GDPR")
@limiter.limit(settings.RATE_LIMIT_RGPD_SOLICITUD)
def process_gdpr_request(
    request_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    """Ejecuta la solicitud: supresión, copia de datos (acceso/portabilidad) o constancia de rectificación."""
    return APIResponse.ok(data=_svc.process_gdpr_request(request_id, current_user, db))


@router.post("/gdpr/requests/{request_id}/reject", summary="Rechazar solicitud GDPR (motivada)")
@limiter.limit(settings.RATE_LIMIT_RGPD_GESTION)
def reject_gdpr_request(
    request_id: str,
    payload: GDPRRejectIn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    return APIResponse.ok(data=_svc.reject_gdpr_request(request_id, payload.reason, current_user, db))


@router.get("/gdpr/requests/{request_id}/export", summary="Descargar la copia de datos de una solicitud GDPR")
def export_gdpr_request(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    datos = _svc.export_of_gdpr_request(request_id, current_user, db)
    return _Respuesta(json.dumps(datos, ensure_ascii=False, indent=1), media_type="application/json",
                      headers={"Content-Disposition": f'attachment; filename="gdpr-{request_id}.json"'})


# Migración 263 (PENDIENTE 7): limitación del tratamiento (art. 18). Se abre al procesar una solicitud
# `restriction` y se levanta aquí, con motivo (art. 18.3) y rastro en la auditoría común.

@router.get("/gdpr/restrictions", summary="Limitaciones del tratamiento (RGPD art. 18)")
def list_gdpr_restrictions(
    vigentes: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    filas = _svc.listar_limitaciones(db, current_user.organization_id, vigentes=vigentes)
    return APIListResponse.ok(items=filas, total=len(filas))


@router.post("/gdpr/restrictions/{restriction_id}/lift", summary="Levantar una limitación del tratamiento")
@limiter.limit(settings.RATE_LIMIT_RGPD_GESTION)
def lift_gdpr_restriction(
    restriction_id: str,
    payload: GDPRRejectIn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    return APIResponse.ok(data=_svc.levantar_limitacion(db, restriction_id, payload.reason, current_user))


# ═══════════════════════════════════════════════════════════════════════════════
# GLOBAL SEARCH (Cmd+K)
# ═══════════════════════════════════════════════════════════════════════════════

@router.get("/global-search", summary="Búsqueda global full-text")
@limiter.limit(settings.RATE_LIMIT_CONSULTA)
def global_search(
    q: str = Query(..., min_length=1),
    types: Optional[str] = Query(None),
    limit: int = Query(30, le=MAX_TAMANO_DE_PAGINA),
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Full-text search across projects, tasks, tickets, users, invoices, opportunities."""
    return APIResponse.ok(data=_svc.global_search(q, types, limit, db, current_user))


# ═══════════════════════════════════════════════════════════════════════════════
# DASHBOARD WIDGETS (personalisation)
# ═══════════════════════════════════════════════════════════════════════════════

AVAILABLE_WIDGETS = _svc.AVAILABLE_WIDGETS


@router.get("/dashboard-widgets/catalog", summary="Catálogo de widgets disponibles")
def widget_catalog(current_user: User = Depends(get_current_user)):
    return APIListResponse.ok(items=_svc.catalogo_de_widgets())  # 30-11-2026: etiquetas en su idioma


@router.get("/dashboard-widgets", summary="Widgets del usuario actual")
def get_user_widgets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIListResponse.ok(items=_svc.get_user_widgets(current_user, db))


@router.post("/dashboard-widgets", summary="Guardar layout de widgets del usuario")
def save_widget_layout(
    payload: list,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=_svc.save_widget_layout(payload, current_user.id, db))


@router.delete("/dashboard-widgets/reset", summary="Restablecer widgets por defecto")
def reset_widgets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enforce_abac(db, current_user, "dashboard_widget", str(current_user.id), action="delete")
    return APIResponse.ok(data=_svc.reset_widgets(current_user.id, db))


# ═══════════════════════════════════════════════════════════════════════════════
# ONBOARDING WIZARD
# ═══════════════════════════════════════════════════════════════════════════════

# 30-11-2026: los pasos viven en `cab_service.widgets_y_onboarding` (aquí había una copia sin uso).


@router.get("/onboarding", summary="Estado del onboarding del usuario")
def get_onboarding(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=_svc.get_onboarding(current_user, db))


@router.post("/onboarding/complete-step", summary="Marcar paso de onboarding como completado")
def complete_onboarding_step(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("cab.administrar")),  # auditoria 2026-09: sus hermanas del fichero usan esa guarda
):
    try:
        return APIResponse.ok(data=_svc.complete_onboarding_step(payload.get("step_id"), current_user, db))
    except ValueError as e:
        raise desde_valor(400, e)


@router.post("/onboarding/dismiss", summary="Cerrar onboarding wizard")
def dismiss_onboarding(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=_svc.dismiss_onboarding(current_user, db))


# ═══════════════════════════════════════════════════════════════════════════════
# EXTERNAL INTEGRATIONS (GitHub, Calendar, QuickBooks)
# ═══════════════════════════════════════════════════════════════════════════════

@router.get("/oauth-integrations", summary="Listar integraciones configuradas")
def list_integrations(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    return APIListResponse.ok(items=_svc.list_integrations(db))


class IntegrationCreate(BaseModel):
    integration_type: TextoCodigo
    name: str = Field(max_length=largo_de_columna("integration_configs.name"))
    access_token: Optional[TextoToken] = None
    refresh_token: Optional[TextoToken] = None
    config: Optional[dict] = None


@router.post("/oauth-integrations", summary="Crear/configurar integración")
def create_integration(
    payload: IntegrationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    return APIResponse.ok(data=_svc.create_integration(payload, current_user.id, db,
                                                       organization_id=current_user.organization_id))


@router.delete("/oauth-integrations/{integration_id}", summary="Desactivar integración")
def delete_integration(
    integration_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    """Auditoria 2026-08 (hallazgo 37): esta ruta **no existia**.

    Habia `GET` y `POST`, asi que se podia configurar una integracion OAuth y
    **no quitarla**. Desactiva y borra los tokens; el porque esta en el
    docstring de `desactivar_integracion`.
    """
    return APIResponse.ok(data=_svc.desactivar_integracion(db, integration_id))


@router.post("/oauth-integrations/{integration_id}/sync", summary="Sincronizar integración")
def sync_integration(
    integration_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.administrar")),
):
    try:
        return APIResponse.ok(data=_svc.run_integration_sync(integration_id, payload, db))
    except ValueError as e:
        raise desde_valor(400, e)


@router.get("/oauth-integrations/calendar/events", summary="Eventos de calendario sincronizados")
def calendar_events(
    user_id: Optional[str] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIListResponse.ok(items=_svc.get_calendar_events(user_id or current_user.id, from_date, to_date, db))


# ═══════════════════════════════════════════════════════════════════════════════
# REVENUE RECOGNITION (ASC 606 / IFRS 15)
# ═══════════════════════════════════════════════════════════════════════════════

@router.get("/oauth-integrations/{integration_id}/commits", summary="Commits vinculados a tareas")
def get_commit_links(
    integration_id: str,
    task_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIListResponse.ok(items=_svc.get_commit_links(integration_id, task_id, db))


@router.get("/risk-scores", summary="Puntuaciones de riesgo de todos los proyectos activos")
def get_risk_scores(
    refresh: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    return APIResponse.ok(data=_svc.get_risk_scores(refresh, db))


@router.get("/risk-scores/{project_id}", summary="Puntuación de riesgo detallada de un proyecto")
def get_project_risk_score(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cab.gestionar")),
):
    try:
        return APIResponse.ok(data=_svc.get_project_risk_score(project_id, db))
    except ValueError as e:
        raise desde_valor(404, e)


