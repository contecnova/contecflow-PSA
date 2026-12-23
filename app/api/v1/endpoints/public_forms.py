"""
Public intake forms — anonymous form submissions that auto-create tickets.
Endpoints:
  Authenticated (admin/pm):
    GET    /forms                  — list own forms
    POST   /forms                  — create form
    GET    /forms/{id}             — get form detail
    PATCH  /forms/{id}             — update form
    DELETE /forms/{id}             — delete form
    GET    /forms/{id}/submissions — list submissions for a form

  Public (no auth required):
    GET    /forms/public/{token}   — get form metadata for rendering
    POST   /forms/public/{token}/submit — submit form (creates ticket)
"""
import json
import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from app.db.session import publicar_empresa, sesion_de_sistema

from app.core.deps import get_current_user, get_db, requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.ratelimit import limiter
from app.core.config import settings
from app.models.user import User, UserRole
from app.services import public_forms_service
from app.services.widget_de_formulario import TEXTOS
from app.services.formato_regional import IDIOMA_DE_RESPALDO
from app.services.public_forms_service import serialize_form as _form_out
from app.core.paginacion import Paginacion, lista_paginada, paginacion
from app.core.responses import APIListResponse, APIResponse
from app.core.codigos_de_error import error_http, desde_valor
from app.services.textos_de_salida import texto
from app.core.topes_de_texto import TextoCodigo, TextoEmail, TextoLargo, largo_de_columna
from pydantic import Field
from app.core.network import extract_client_ip
from app.services.etiquetas_legibles import etiqueta, etiquetas
from app.services.formularios.traduccion import traducir_definicion
from app.services.service_desk.pagina_de_estado_publica import idioma_de

router = APIRouter(prefix="/forms", tags=["Public Forms"])
log = logging.getLogger(__name__)


# ── Pydantic schemas ───────────────────────────────────────────────────────────

class FormCreateIn(BaseModel):
    name: str = Field(max_length=largo_de_columna("public_forms.name"))
    description: Optional[TextoLargo] = None
    form_type: str = Field("ticket", max_length=largo_de_columna("public_forms.form_type"))          # ticket | task
    is_active: bool = True
    target_project_id: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.target_project_id"))
    target_group_id: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.target_group_id"))
    default_priority: str = Field("medium", max_length=largo_de_columna("public_forms.default_priority"))
    default_category: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.default_category"))
    success_message: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.success_message"))
    notify_emails: list[TextoEmail] = []
    # F7: campos adicionales (`[{id, label, type, required, options, visible_when}]`) en el motor común.
    fields: Optional[list[dict]] = None
    # F7: o la definición del motor común (`{secciones: [...]}`) que hace el editor común de la pantalla.
    formulario: Optional[dict] = None


class FormUpdateIn(BaseModel):
    name: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.name"))
    description: Optional[TextoLargo] = None
    is_active: Optional[bool] = None
    target_project_id: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.target_project_id"))
    target_group_id: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.target_group_id"))
    default_priority: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.default_priority"))
    default_category: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.default_category"))
    success_message: Optional[str] = Field(None, max_length=largo_de_columna("public_forms.success_message"))
    notify_emails: Optional[list[TextoEmail]] = None
    fields: Optional[list[dict]] = None
    # F7: o la definición del motor común (`{secciones: [...]}`) que hace el editor común de la pantalla.
    formulario: Optional[dict] = None


class TraducirCamposIn(BaseModel):
    """Cierre de F7 (docs/AUDITORIAS.md §16.8): propuesta de traducción de los campos adicionales."""
    formulario: dict
    origen: Optional[TextoCodigo] = None
    idiomas: Optional[list[TextoCodigo]] = None
    usar_servicio: bool = False


class SubmitFormIn(BaseModel):
    submitter_name: Optional[str] = Field(None, max_length=largo_de_columna("public_form_submissions.submitter_name"))
    submitter_email: Optional[EmailStr] = None
    subject: str = Field(max_length=largo_de_columna("public_form_submissions.subject"))
    description: Optional[TextoLargo] = None
    priority: Optional[str] = Field(None, max_length=largo_de_columna("public_form_submissions.priority"))
    category: Optional[str] = Field(None, max_length=largo_de_columna("public_form_submissions.category"))
    extra_fields: dict = {}


# ── Helpers ────────────────────────────────────────────────────────────────────

# _form_out delegated to public_forms_service.serialize_form (see imports above)


# ── Authenticated endpoints ────────────────────────────────────────────────────

@router.get("", summary="Listar formularios públicos")
def list_forms(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    forms = public_forms_service.list_forms(db, current_user.id)
    items = [_form_out(f) for f in forms]
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/traducir", summary="Propuesta de traducción de los campos adicionales (no guarda)")
def traducir_campos(payload: TraducirCamposIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("portal.formularios"))):
    # import tardío: los tests sustituyen `idioma`
    from app.services.formato_regional import idioma
    org = db.info.get("organization_id") or current_user.organization_id
    return APIResponse.ok(data=traducir_definicion(
        db, current_user, payload.formulario, origen=(payload.origen or idioma(db, org_id=org) or IDIOMA_DE_RESPALDO),
        destinos=payload.idiomas, usar_servicio=payload.usar_servicio, org=org, que="public_form"))


@router.post("", summary="Crear formulario público", status_code=201)
def create_form(
    payload: FormCreateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("portal.formularios")),  # auditoria 2026-09: excepcion revisada: un formulario publico abre una puerta sin autenticar, pero la audiencia prevista es PM segun test_public_forms
):
    try:
        public_forms_service.validar_destino(
            payload.form_type, payload.target_project_id, db=db, target_group_id=payload.target_group_id,
            org_id=db.info.get("organization_id") or current_user.organization_id)
    except ValueError as exc:
        raise desde_valor(400, exc)
    form = public_forms_service.create_form(
        db,
        name=payload.name,
        description=payload.description,
        form_type=payload.form_type,
        is_active=payload.is_active,
        target_project_id=payload.target_project_id,
        target_group_id=payload.target_group_id,
        default_priority=payload.default_priority,
        default_category=payload.default_category,
        success_message=payload.success_message,
        notify_emails=payload.notify_emails,
        created_by=current_user.id,
        fields=payload.formulario or payload.fields,
    )
    return APIResponse.ok(data=_form_out(form))


@router.get("/{form_id}", summary="Detalle de formulario")
def get_form(form_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    form = public_forms_service.get_form_by_id(db, form_id)
    if not form:
        raise error_http(404, "no_encontrado", detail="Formulario no encontrado", que="formulario")
    return APIResponse.ok(data=_form_out(form))


@router.patch("/{form_id}", summary="Actualizar formulario")
def update_form(
    form_id: str,
    payload: FormUpdateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("portal.formularios")),  # auditoria 2026-09: excepcion revisada: idem que crear el formulario
):
    form = public_forms_service.get_form_by_id(db, form_id)
    if not form:
        raise error_http(404, "no_encontrado", detail="Formulario no encontrado", que="formulario")
    if form.created_by != current_user.id and current_user.role != UserRole.admin:
        raise error_http(403, "sin_permiso", detail="Acceso denegado")
    cambios = payload.model_dump(exclude_none=True)
    if "formulario" in cambios:
        cambios["fields"] = cambios.pop("formulario")
    try:
        public_forms_service.validar_destino(
            form.form_type, cambios.get("target_project_id", form.target_project_id), db=db,
            target_group_id=cambios.get("target_group_id", form.target_group_id),
            org_id=form.organization_id or db.info.get("organization_id"))
    except ValueError as exc:
        raise desde_valor(400, exc)
    form = public_forms_service.update_form(db, form, cambios, current_user.id)
    return APIResponse.ok(data=_form_out(form))


@router.delete("/{form_id}", summary="Eliminar formulario")
def delete_form(form_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("portal.formularios")),  # auditoria 2026-09: excepcion revisada: idem que crear el formulario
):
    form = public_forms_service.get_form_by_id(db, form_id)
    if not form:
        raise error_http(404, "no_encontrado", detail="Formulario no encontrado", que="formulario")
    if form.created_by != current_user.id and current_user.role != UserRole.admin:
        raise error_http(403, "sin_permiso", detail="Acceso denegado")
    enforce_abac(db, current_user, "public_form", form_id, action="delete")
    public_forms_service.delete_form(db, form)
    return APIResponse.ok(data={"ok": True, "message": texto("ok.formulario_eliminado")})


@router.get("/{form_id}/submissions", summary="Envíos de un formulario")
def list_submissions(form_id: str, response: Response, pagina: Paginacion = Depends(paginacion),
                     db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    form = public_forms_service.get_form_by_id(db, form_id)
    if not form:
        raise error_http(404, "no_encontrado", detail="Formulario no encontrado", que="formulario")
    if form.created_by != current_user.id and current_user.role != UserRole.admin:
        raise error_http(403, "sin_permiso", detail="Acceso denegado")
    subs = public_forms_service.list_submissions(db, form_id, pagina)
    # Sin ids a la vista (30-11-2026): el ticket o la tarea creada, por su número/código y título.
    rotulos = etiquetas(db, form.organization_id, form.form_type,
                        [s.created_entity_id for s in getattr(subs, "items", None) or []])
    extra = public_forms_service.extra_fields_de(db, getattr(subs, "items", None) or [])
    return lista_paginada(response, subs.mapear(lambda s: {
            "id": s.id,
            "submitter_name": s.submitter_name,
            "submitter_email": s.submitter_email,
            "subject": s.subject,
            "description": s.description,
            "priority": s.priority,
            "category": s.category,
            "extra_fields": extra.get(s.id, {}),
            "created_entity_id": s.created_entity_id,
            "created_entity_label": rotulos.get(str(s.created_entity_id or "")),
            "created_entity_type": s.created_entity_type,
            "submitted_at": s.submitted_at.isoformat() if s.submitted_at else None,
        }))


# ── Public (unauthenticated) endpoints ────────────────────────────────────────

def _abierto(response: Response) -> None:
    """Público y sin credenciales: lo usa el widget desde la web del cliente (revisión 2026-11)."""
    response.headers["Access-Control-Allow-Origin"] = "*"


def _idioma(db: Session, form) -> str:
    idioma = idioma_de(db, getattr(form, "organization_id", None))
    return idioma if idioma in TEXTOS else IDIOMA_DE_RESPALDO




@router.get("/public/{token}", summary="Obtener metadatos de formulario público")
def get_public_form(token: str, response: Response, db: Session = Depends(sesion_de_sistema("formulario público: token del formulario"))):
    _abierto(response)
    form = public_forms_service.get_active_form_by_token(db, token)
    if not form:
        raise error_http(404, "no_encontrado", detail="Formulario no encontrado o inactivo", que="formulario")
    publicar_empresa(db, getattr(form, "organization_id", None))   # M8: el token dice la empresa
    idioma = _idioma(db, form)
    return {
        "idioma": idioma,
        "id": form.id,
        "name": form.name,
        "description": form.description,
        "form_type": form.form_type,
        "default_priority": form.default_priority,
        "default_category": form.default_category,
        "success_message": form.success_message or TEXTOS[idioma]["gracias"],
        # F7: campos adicionales para el ejecutor común (`CampoDePregunta`).
        "formulario": public_forms_service.version_y_definicion(db, form)[1],
    }


@router.post("/public/{token}/submit", summary="Enviar formulario público", status_code=201)
@limiter.limit(settings.RATE_LIMIT_FORMULARIO_PUBLICO)
def submit_public_form(
    token: str,
    payload: SubmitFormIn,
    request: Request,
    response: Response,
    tareas: BackgroundTasks,
    db: Session = Depends(sesion_de_sistema("formulario público: token del formulario")),
):
    _abierto(response)
    form = public_forms_service.get_active_form_by_token(db, token)
    if not form:
        raise error_http(404, "no_encontrado", detail="Formulario no encontrado o inactivo", que="formulario")
    # Auditoría 22-11-2026 (M8): el token dice la empresa; desde aquí filtra y sella.
    publicar_empresa(db, getattr(form, "organization_id", None))

    priority = payload.priority or form.default_priority
    category = payload.category or form.default_category
    # La IP real tras un proxy de confianza, no la del proxy (revisión 2026-11).
    ip = extract_client_ip(request)

    sub, created_entity_id = public_forms_service.submit_form(
        db,
        form=form,
        submitter_name=payload.submitter_name,
        submitter_email=payload.submitter_email,
        subject=payload.subject,
        description=payload.description,
        priority=priority,
        category=category,
        extra_fields=payload.extra_fields,
        ip_address=ip,
    )

    destinatarios = json.loads(form.notify_emails or "[]") if isinstance(form.notify_emails, str) else (form.notify_emails or [])
    # Sin ids a la vista (30-11-2026): el correo cita el número del ticket o el código de la tarea, no su id.
    referencia = etiqueta(db, form.organization_id, form.form_type, created_entity_id)
    if destinatarios:
        tareas.add_task(public_forms_service.avisar_por_correo, form.name, destinatarios, payload.subject,
                        payload.description, payload.submitter_email or payload.submitter_name, referencia)
    return {
        "ok": True,
        "message": form.success_message or TEXTOS[_idioma(db, form)]["gracias"],
        "submission_id": sub.id,
        "ticket_id": created_entity_id,
        "reference": referencia,
    }



