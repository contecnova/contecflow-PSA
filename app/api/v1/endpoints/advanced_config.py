from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
import app.services.advanced_config_service as _svc
from app.core.codigos_de_error import desde_valor
from app.core.topes_de_texto import TextoCodigo, TextoLargo, TextoNombre, largo_de_columna
from pydantic import Field

router = APIRouter()

DEFAULT_MODULES = _svc.DEFAULT_MODULES


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class CustomRoleUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=largo_de_columna("custom_roles.name"))
    display_name: Optional[TextoNombre] = None
    description: Optional[str] = Field(None, max_length=largo_de_columna("custom_roles.description"))
    color: Optional[str] = Field(None, max_length=largo_de_columna("custom_roles.color"))
    # Auditoria 2026-11: faltaba, y la pantalla lo enviaba: se descartaba.
    module_access: Optional[dict] = None
    permissions: Optional[dict] = None
    is_active: Optional[bool] = None

class CustomRoleIn(BaseModel):
    name: str = Field(max_length=largo_de_columna("custom_roles.name"))
    description: Optional[str] = Field(None, max_length=largo_de_columna("custom_roles.description"))
    color: str = Field("#7a8aaa", max_length=largo_de_columna("custom_roles.color"))
    module_access: Optional[dict] = None
    permissions: Optional[dict] = None

class AlertConfigUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    threshold_value: Optional[float] = None
    severity: Optional[str] = Field(None, max_length=largo_de_columna("alert_configs.severity"))
    notify_admin: Optional[bool] = None
    notify_pm: Optional[bool] = None
    notify_hr: Optional[bool] = None
    notify_employee: Optional[bool] = None
    notify_email: Optional[bool] = None

class OfficeIn(BaseModel):
    name: str = Field(max_length=largo_de_columna("offices.name"))
    country: Optional[str] = Field(None, max_length=largo_de_columna("offices.country"))
    city: Optional[str] = Field(None, max_length=largo_de_columna("offices.city"))
    timezone: Optional[str] = Field(None, max_length=largo_de_columna("offices.timezone"))  # 18-11-2026: sin valor, la zona de la empresa (lo pone el servicio)

class NumberingIn(BaseModel):
    prefix: str = Field("", max_length=largo_de_columna("numbering_sequences.prefix"))
    suffix: str = Field("", max_length=largo_de_columna("numbering_sequences.suffix"))
    separator: str = Field("-", max_length=largo_de_columna("numbering_sequences.separator"))
    include_year: bool = False
    padding: int = 4
    reset_yearly: bool = False

class CustomFieldIn(BaseModel):
    entity: str = Field(max_length=largo_de_columna("custom_fields.entity"))
    name: str = Field(max_length=largo_de_columna("custom_fields.name"))
    field_key: str = Field(max_length=largo_de_columna("custom_fields.field_key"))
    field_type: str = Field(max_length=largo_de_columna("custom_fields.field_type"))
    options: Optional[list] = None
    is_required: bool = False
    placeholder: Optional[str] = Field(None, max_length=largo_de_columna("custom_fields.placeholder"))
    default_value: Optional[str] = Field(None, max_length=largo_de_columna("custom_fields.default_value"))
    visible_to_roles: Optional[list] = None
    sort_order: int = 0


class CustomFieldUpdate(BaseModel):
    """Lo que se puede cambiar de un campo: ni la entidad, ni la clave, ni el tipo (hay valores guardados con ellos)."""
    name: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("custom_fields.name"))
    options: Optional[list[TextoNombre]] = Field(None, max_length=200)
    is_required: Optional[bool] = None
    placeholder: Optional[str] = Field(None, max_length=largo_de_columna("custom_fields.placeholder"))
    default_value: Optional[str] = Field(None, max_length=largo_de_columna("custom_fields.default_value"))
    visible_to_roles: Optional[list[TextoCodigo]] = Field(None, max_length=100)
    sort_order: Optional[int] = None


class TemplatePhaseIn(BaseModel):
    name: str = Field(max_length=largo_de_columna("template_phases.name"))
    description: Optional[TextoLargo] = None
    order: int = 0
    estimated_weeks: Optional[int] = None
    estimated_hours: Optional[float] = None
    tasks: Optional[list] = []

class TemplateIn(BaseModel):
    name: TextoNombre
    description: Optional[TextoLargo] = None
    project_type: Optional[TextoCodigo] = None
    estimated_weeks: Optional[int] = None
    estimated_hours: Optional[float] = None
    phases: Optional[List[TemplatePhaseIn]] = []
    risks: Optional[list] = []
    deliverables: Optional[list] = []


# ── Roles ─────────────────────────────────────────────────────────────────────

@router.get("/roles", summary="Listar roles")
def get_roles(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return APIListResponse.ok(items=_svc.list_roles(db))

@router.post("/roles", summary="Crear rol personalizado")
def create_role(payload: CustomRoleIn, db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    return APIResponse.ok(data=_svc.create_role(payload.model_dump(), db))

@router.patch("/roles/{role_id}", summary="Actualizar rol")
def update_role(role_id: str, payload: CustomRoleUpdate, db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    try:
        return APIResponse.ok(data=_svc.update_role(role_id, payload.model_dump(exclude_unset=True), db))
    except _svc.NotFoundError as e:
        raise desde_valor(404, e)
    except ValueError as e:
        raise desde_valor(400, e)

@router.delete("/roles/{role_id}", summary="Eliminar rol")
def delete_role(role_id: str, db: Session = Depends(get_db), user: User = Depends(requiere_capacidad("org.administrar"))):
    enforce_abac(db, user, "custom_role", role_id, action="delete")
    try:
        return APIResponse.ok(data=_svc.delete_role(role_id, db))
    except _svc.NotFoundError as e:
        raise desde_valor(404, e)
    except ValueError as e:
        raise desde_valor(400, e)

@router.get("/modules", summary="Lista de módulos disponibles")
def get_modules(_: User = Depends(get_current_user)):
    return APIListResponse.ok(items=[{"id": m, "label": m.replace("_", " ").title()} for m in DEFAULT_MODULES])


# ── Task types ────────────────────────────────────────────────────────────────


# ── Alert configs ─────────────────────────────────────────────────────────────

@router.get("/alert-configs", summary="Configuración de alertas")
def get_alert_configs(db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    # Segunda auditoría 2026-11: solo pedía sesión. Umbrales y destinatarios de
    # las alertas de la empresa: lo administra (y lo edita) el administrador.
    return APIListResponse.ok(items=_svc.list_alert_configs(db))

@router.patch("/alert-configs/{alert_type}", summary="Actualizar configuración de alerta")
def update_alert_config(alert_type: str, payload: AlertConfigUpdate, db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    try:
        return APIResponse.ok(data=jsonable_encoder(_svc.update_alert_config(alert_type, payload.model_dump(exclude_unset=True), db)))
    except _svc.NotFoundError as e:
        raise desde_valor(404, e)


# ── Rate tables ───────────────────────────────────────────────────────────────


# ── Vacation policies ─────────────────────────────────────────────────────────


@router.get("/vacation-balances", summary="Saldos de vacaciones del equipo")
def get_vacation_balances(year: int = Query(default=None), db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("personas.config"))):
    return APIListResponse.ok(items=_svc.get_vacation_balances(year, db))

@router.patch("/vacation-balances/{user_id}", summary="Actualizar saldo de vacaciones")
def update_vacation_balance_endpoint(user_id: str, year: int = Query(...), days_entitled: float = Query(...), db: Session = Depends(get_db), user: User = Depends(requiere_capacidad("personas.config"))):
    # 19-11-2026 (GRC): el cambio queda auditado con quién lo hizo, el antes y el después.
    return APIResponse.ok(data=_svc.update_vacation_balance(user_id, year, days_entitled, db, actor=user))


# ── Offices ───────────────────────────────────────────────────────────────────

@router.get("/offices", summary="Sedes / oficinas")
def get_offices(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return APIListResponse.ok(items=_svc.list_offices(db))

@router.post("/offices", summary="Crear sede")
def create_office(payload: OfficeIn, db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    return APIResponse.ok(data=_svc.create_office(payload.model_dump(), db))

@router.patch("/offices/{office_id}", summary="Actualizar sede")
def update_office(office_id: str, payload: OfficeIn, db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    try:
        return APIResponse.ok(data=_svc.update_office(office_id, payload.model_dump(), db))
    except _svc.NotFoundError as e:
        raise desde_valor(404, e)

@router.delete("/offices/{office_id}", summary="Eliminar sede")
def delete_office(office_id: str, db: Session = Depends(get_db), user: User = Depends(requiere_capacidad("org.administrar"))):
    enforce_abac(db, user, "office", office_id, action="delete")
    try:
        return APIResponse.ok(data=_svc.delete_office(office_id, db))
    except _svc.NotFoundError as e:
        raise desde_valor(404, e)


# ── Numbering sequences ───────────────────────────────────────────────────────

@router.get("/numbering", summary="Secuencias de numeración")
def get_numbering(db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    return APIListResponse.ok(items=_svc.list_numbering(db))

@router.patch("/numbering/{entity}", summary="Actualizar numeración")
def update_numbering(entity: str, payload: NumberingIn, db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    return APIResponse.ok(data=_svc.update_numbering_seq(entity, payload.model_dump(), db))

@router.post("/numbering/{entity}/reset", summary="Resetear contador")
def reset_numbering(entity: str, db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    try:
        return APIResponse.ok(data=_svc.reset_numbering_seq(entity, db))
    except _svc.NotFoundError as e:
        raise desde_valor(404, e)


# ── Custom fields ─────────────────────────────────────────────────────────────

@router.get("/custom-fields", summary="Campos personalizados")
def get_custom_fields(entity: Optional[str] = None, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return APIListResponse.ok(items=_svc.list_custom_fields(entity, db))

@router.post("/custom-fields", summary="Crear campo personalizado")
def create_custom_field(payload: CustomFieldIn, db: Session = Depends(get_db), _: User = Depends(requiere_capacidad("org.administrar"))):
    try:
        return APIResponse.ok(data=_svc.create_custom_field(payload.model_dump(), db))
    except ValueError as e:
        raise desde_valor(400, e)

@router.patch("/custom-fields/{field_id}", summary="Actualizar campo")
def update_custom_field(field_id: str, payload: CustomFieldUpdate, db: Session = Depends(get_db), user: User = Depends(requiere_capacidad("org.administrar"))):
    try:
        return APIResponse.ok(data=_svc.update_custom_field(field_id, payload.model_dump(exclude_unset=True), db, user))
    except _svc.NotFoundError as e:
        raise desde_valor(404, e)

@router.delete("/custom-fields/{field_id}", summary="Eliminar campo")
def delete_custom_field(field_id: str, db: Session = Depends(get_db), user: User = Depends(requiere_capacidad("org.administrar"))):
    enforce_abac(db, user, "custom_field", field_id, action="delete")
    try:
        return APIResponse.ok(data=_svc.delete_custom_field(field_id, db))
    except _svc.NotFoundError as e:
        raise desde_valor(404, e)

@router.get("/custom-fields/values/{entity_id}", summary="Valores de campos personalizados")
def get_field_values(entity_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Segunda auditoría 2026-11: hay que poder leer la entidad dueña (404 si no).
    _svc.exigir_lectura_de_valores(db, current_user, entity_id)
    return APIResponse.ok(data=_svc.get_custom_field_values(entity_id, db))

@router.post("/custom-fields/values/{entity_id}", summary="Guardar valores de campos")
def save_field_values(entity_id: str, values: dict, db: Session = Depends(get_db), _: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("org.administrar")),  # auditoria 2026-09: sensible: configuracion del despliegue
):
    return APIResponse.ok(data=_svc.save_custom_field_values(entity_id, values, db))


# ── Project templates ─────────────────────────────────────────────────────────

@router.get("/templates", summary="Plantillas de proyecto")
def get_templates(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIListResponse.ok(items=_svc.list_templates(db, current_user))

@router.post("/templates", summary="Crear plantilla")
def create_template(payload: TemplateIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("org.administrar")),  # auditoria 2026-09: sensible: configuracion del despliegue
):
    return APIResponse.ok(data=_svc.create_template(
        payload.model_dump(),
        str(current_user.id),
        current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role),
        db,
    ))

@router.delete("/templates/{template_id}", summary="Eliminar plantilla")
def delete_template(template_id: str, db: Session = Depends(get_db), user: User = Depends(requiere_capacidad("org.administrar"))):
    enforce_abac(db, user, "project_template", template_id, action="delete")
    try:
        return APIResponse.ok(data=_svc.delete_template(template_id, db, user))
    except _svc.NotFoundError as e:
        raise desde_valor(404, e)

@router.post("/templates/{template_id}/apply/{project_id}", summary="Aplicar plantilla a proyecto")
def apply_template(template_id: str, project_id: str, start_date: Optional[str] = None,
    _rol: User = Depends(requiere_capacidad("org.administrar")),  # auditoria 2026-09: sensible: configuracion del despliegue
                   db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIResponse.ok(data=_svc.apply_template_to_project(
        template_id, project_id, start_date, str(current_user.id),
        current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role),
        db,
    ))
