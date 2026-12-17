from typing import Literal, Optional, List
from app.schemas._enlaces import UrlHttp, UrlHttpOpcional
from pydantic import BaseModel, Field, field_validator
from app.core.config import settings
from app.core.topes_de_texto import TextoCodigo, TextoId, TextoLargo, TextoNombre, TextoSecreto, largo_de_columna
from app.schemas._dinero import Dinero, Tarifa
from app.schemas._fechas import FechaOpcional, MomentoOpcional

class PermissionCreate(BaseModel):
    user_id: str = Field(..., description="ID del usuario al que se otorga el permiso", max_length=largo_de_columna("project_permissions.user_id"))
    level: TextoCodigo = Field("member", description="Nivel de permiso (none, viewer, member, manager, owner)")
    can_see_financials: bool = Field(False, description="Permiso para ver datos financieros")
    can_see_rates: bool = Field(False, description="Permiso para ver tarifas")
    can_export: bool = Field(True, description="Permiso para exportar datos")
    expires_at: MomentoOpcional = Field(None, description="Fecha de expiración del permiso")
    note: Optional[str] = Field(None, description="Nota explicativa del permiso concedido", max_length=largo_de_columna("project_permissions.note"))

class PermissionUpdate(BaseModel):
    level: Optional[TextoCodigo] = Field(None, description="Nuevo nivel de permiso")
    can_see_financials: Optional[bool] = Field(None, description="Actualiza el permiso para ver financieros")
    can_see_rates: Optional[bool] = Field(None, description="Actualiza el permiso para ver tarifas")
    can_export: Optional[bool] = Field(None, description="Actualiza el permiso de exportación")
    expires_at: MomentoOpcional = Field(None, description="Nueva fecha de expiración")
    note: Optional[str] = Field(None, description="Nueva nota explicativa", max_length=largo_de_columna("project_permissions.note"))

class WebhookCreate(BaseModel):
    name: str = Field(..., description="Nombre descriptivo del webhook", max_length=largo_de_columna("webhooks.name"))
    url: UrlHttp = Field(..., description="URL HTTPS destino del webhook", max_length=largo_de_columna("webhooks.url"))
    secret: Optional[TextoSecreto] = Field(None, description="Secreto compartido para firmar las peticiones")
    events: List[TextoCodigo] = Field(..., description="Lista de eventos a los que se suscribe")
    project_id: Optional[str] = Field(None, description="ID del proyecto si el webhook es específico", max_length=largo_de_columna("webhooks.project_id"))

class WebhookUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Nuevo nombre del webhook", max_length=largo_de_columna("webhooks.name"))
    url: UrlHttpOpcional = Field(None, description="Nueva URL destino", max_length=largo_de_columna("webhooks.url"))
    secret: Optional[TextoSecreto] = Field(None, description="Nuevo secreto compartido")
    events: Optional[List[TextoCodigo]] = Field(None, description="Nueva lista de eventos suscritos")
    is_active: Optional[bool] = Field(None, description="Activa o desactiva el webhook")

class SSOCreate(BaseModel):
    provider: TextoCodigo = Field(..., description="Proveedor SSO (oidc, azure_ad, okta, google, saml)")
    name: Optional[str] = Field(None, max_length=120, description="Texto del botón en el login")
    groups_claim: Optional[str] = Field("groups", max_length=100, description="Claim del id_token con los grupos (para role_mapping)")
    organization_id: Optional[str] = Field(None, description="ID de la organización a la que se asocia", max_length=largo_de_columna("sso_configs.organization_id"))
    saml_entity_id: Optional[str] = Field(None, description="Entity ID SAML del proveedor", max_length=largo_de_columna("sso_configs.saml_entity_id"))
    saml_sso_url: Optional[str] = Field(None, description="URL HTTPS de Single Sign-On SAML", max_length=largo_de_columna("sso_configs.saml_sso_url"))
    saml_slo_url: Optional[str] = Field(None, description="URL HTTPS de Single Logout SAML", max_length=largo_de_columna("sso_configs.saml_slo_url"))
    saml_certificate: Optional[TextoLargo] = Field(None, description="Certificado X509 del IdP en PEM")
    saml_attribute_email: str = Field("email", description="Atributo SAML que contiene el email", max_length=largo_de_columna("sso_configs.saml_attribute_email"))
    saml_attribute_name: str = Field("displayName", description="Atributo SAML que contiene el nombre", max_length=largo_de_columna("sso_configs.saml_attribute_name"))
    saml_attribute_role: Optional[str] = Field(None, description="Atributo SAML que contiene el rol", max_length=largo_de_columna("sso_configs.saml_attribute_role"))
    oidc_client_id: Optional[str] = Field(None, description="Client ID OIDC", max_length=largo_de_columna("sso_configs.oidc_client_id"))
    oidc_client_secret: Optional[TextoSecreto] = Field(None, description="Client Secret OIDC")
    oidc_discovery_url: Optional[str] = Field(None, description="URL HTTPS de discovery OIDC", max_length=largo_de_columna("sso_configs.oidc_discovery_url"))
    oidc_scopes: str = Field("openid email profile", description="Scopes OIDC solicitados", max_length=largo_de_columna("sso_configs.oidc_scopes"))
    role_mapping: Optional[dict] = Field(None, description="Mapping entre roles del IdP y roles internos")
    auto_create_users: bool = Field(True, description="Crea usuarios automáticamente en el primer login")
    default_role: str = Field("employee", description="Rol por defecto asignado a usuarios nuevos", max_length=largo_de_columna("sso_configs.default_role"))
    allowed_domains: Optional[str] = Field(None, description="Lista separada por comas de dominios permitidos", max_length=largo_de_columna("sso_configs.allowed_domains"))
    is_active: bool = Field(False, description="Activa el proveedor (aparece en el login)")
    # PENDIENTE 63 [M4]: Entra ID en la aplicación y en el portal.
    ambito: str = Field("app", description="app (personal de la empresa) o portal (usuarios del portal de clientes)", max_length=largo_de_columna("sso_configs.ambito"))
    entra_tenant_ids: Optional[str] = Field(None, max_length=500, description="Inquilinos (tid) admitidos, separados por comas")
    oidc_client_certificate: Optional[str] = Field(None, max_length=20000, description="Certificado público PEM de la aplicación (en lugar del secreto)")
    oidc_client_private_key: Optional[str] = Field(None, max_length=20000, description="Clave privada PEM del certificado (se guarda cifrada y nunca vuelve)")
    confiar_mfa_del_idp: bool = Field(False, description="No pedir MFA local si el proveedor la acredita (amr=mfa)")
    asignacion_de_clientes: Optional[dict] = Field(None, description='Portal: {"grupos": {grupo: id_cliente}, "dominios": {dominio: id_cliente}}')

    @field_validator("oidc_discovery_url", "saml_sso_url", "saml_slo_url", mode="before")
    @classmethod
    def _require_https(cls, v: Optional[str]) -> Optional[str]:
        if v and not v.startswith("https://"):
            raise ValueError("Solo se permiten URLs HTTPS para configuraciones SSO/OIDC")
        return v

    @field_validator("provider")
    @classmethod
    def _proveedor_soportado(cls, v: str) -> str:
        # 23-11-2026: SAML 2.0 implementado (app/services/auth_service/saml.py).
        if v not in ("oidc", "azure_ad", "okta", "google", "saml"):
            raise ValueError("Proveedor no soportado: usa oidc, azure_ad, okta, google o saml")
        return v


class SSOUpdate(BaseModel):
    """Cambios parciales. Auditoria 2026-11: heredaba `provider` obligatorio, asi
    que un PATCH solo con `is_active` daba 422 y no se podia activar."""
    name: Optional[str] = Field(None, max_length=120)
    is_active: Optional[bool] = Field(None, description="Activa o desactiva la configuración SSO")
    is_default: Optional[bool] = Field(None, description="Marca esta configuración como la predeterminada")
    organization_id: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.organization_id"))
    oidc_client_id: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.oidc_client_id"))
    oidc_client_secret: Optional[TextoSecreto] = None
    oidc_discovery_url: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.oidc_discovery_url"))
    oidc_scopes: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.oidc_scopes"))
    role_mapping: Optional[dict] = None
    groups_claim: Optional[str] = Field(None, max_length=100)
    auto_create_users: Optional[bool] = None
    default_role: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.default_role"))
    allowed_domains: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.allowed_domains"))
    saml_attribute_email: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.saml_attribute_email"))
    saml_attribute_name: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.saml_attribute_name"))
    # 23-11-2026: SAML editable (antes solo se podía fijar al crear).
    saml_entity_id: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.saml_entity_id"))
    saml_sso_url: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.saml_sso_url"))
    saml_slo_url: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.saml_slo_url"))
    saml_certificate: Optional[TextoLargo] = None
    saml_attribute_role: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.saml_attribute_role"))
    # PENDIENTE 63 [M4]
    ambito: Optional[str] = Field(None, max_length=largo_de_columna("sso_configs.ambito"))
    entra_tenant_ids: Optional[str] = Field(None, max_length=500)
    oidc_client_certificate: Optional[str] = Field(None, max_length=20000)
    oidc_client_private_key: Optional[str] = Field(None, max_length=20000)
    confiar_mfa_del_idp: Optional[bool] = None
    asignacion_de_clientes: Optional[dict] = None

    @field_validator("oidc_discovery_url", "saml_sso_url", "saml_slo_url", mode="before")
    @classmethod
    def _https(cls, v: Optional[str]) -> Optional[str]:
        if v and not v.startswith("https://"):
            raise ValueError("La URL debe ser HTTPS")
        return v

class SubCreate(BaseModel):
    name: str = Field(..., description="Nombre del subcontratista", max_length=largo_de_columna("subcontractors.name"))
    company: Optional[str] = Field(None, description="Nombre de la empresa del subcontratista", max_length=largo_de_columna("subcontractors.company"))
    email: Optional[str] = Field(None, description="Email de contacto del subcontratista", max_length=largo_de_columna("subcontractors.email"))
    phone: Optional[str] = Field(None, description="Teléfono de contacto", max_length=largo_de_columna("subcontractors.phone"))
    country: Optional[str] = Field(None, description="País del subcontratista", max_length=largo_de_columna("subcontractors.country"))
    vat_number: Optional[str] = Field(None, description="Número de IVA o NIF fiscal", max_length=largo_de_columna("subcontractors.vat_number"))
    currency: str = Field(settings.DEFAULT_CURRENCY, description="Moneda por defecto del subcontratista", max_length=largo_de_columna("subcontractors.currency"))
    notes: Optional[TextoLargo] = Field(None, description="Notas internas sobre el subcontratista")
    # D-19 (migración 255): roles de la ficha única de tercero (`proveedores.tipos.ROLES`).
    roles: Optional[List[TextoCodigo]] = Field(None, description="subcontrata, fabricante, certificacion, proveedor")

class SubUpdate(SubCreate):
    is_active: Optional[bool] = Field(None, description="Activa o desactiva el subcontratista")
    name: Optional[str] = Field(None, description="Nuevo nombre del subcontratista", max_length=largo_de_columna("subcontractors.name"))

class RateCreate(BaseModel):
    description: str = Field(..., description="Descripción de la tarifa", max_length=largo_de_columna("subcontractor_rates.description"))
    cost_rate: Tarifa = Field(..., description="Coste por hora del recurso")
    sell_rate: Optional[Tarifa] = Field(None, description="Tarifa de venta por hora")
    currency: str = Field(settings.DEFAULT_CURRENCY, description="Moneda de las tarifas", max_length=largo_de_columna("subcontractor_rates.currency"))
    valid_from: FechaOpcional = Field(None, description="Fecha desde la que aplica la tarifa")
    valid_until: FechaOpcional = Field(None, description="Fecha hasta la que aplica la tarifa")

class AssignmentCreate(BaseModel):
    project_id: TextoId = Field(..., description="ID del proyecto al que se asigna")
    worker_id: Optional[TextoId] = Field(None, description="ID del recurso asignado")
    rate_id: Optional[TextoId] = Field(None, description="ID de la tarifa aplicada")
    po_number: Optional[TextoCodigo] = Field(None, description="Número de orden de compra asociada")
    po_amount: Optional[Dinero] = Field(None, description="Importe de la orden de compra")
    hours_contracted: Optional[float] = Field(None, description="Horas contratadas en la asignación")
    start_date: FechaOpcional = Field(None, description="Fecha de inicio de la asignación")
    end_date: FechaOpcional = Field(None, description="Fecha de fin de la asignación")
    notes: Optional[TextoLargo] = Field(None, description="Notas internas de la asignación")
    member_role: Optional[Literal["lead", "developer", "designer", "qa", "analyst", "devops", "stakeholder", "other"]] = Field(
        None, description="Papel en el proyecto (ProjectMember); por defecto developer")
    allocation_pct: Optional[int] = Field(None, ge=1, le=100, description="Dedicación al proyecto (%)")


class AssignmentUpdate(BaseModel):
    """Corregir una asignación viva: todo menos el proyecto y la persona (para eso se termina y se crea otra)."""
    rate_id: Optional[TextoId] = None
    po_number: Optional[TextoCodigo] = None
    po_amount: Optional[Dinero] = Field(None, ge=0)
    hours_contracted: Optional[float] = Field(None, ge=0)
    start_date: FechaOpcional = None
    end_date: FechaOpcional = None
    notes: Optional[TextoLargo] = None
    member_role: Optional[Literal["lead", "developer", "designer", "qa", "analyst", "devops", "stakeholder", "other"]] = None
    allocation_pct: Optional[int] = Field(None, ge=1, le=100)


class ParteDeHorasEdicionIn(BaseModel):
    """Corregir un parte manual; el coste se recalcula con la tarifa vigente en la fecha."""
    log_date: FechaOpcional = None
    hours: Optional[float] = Field(None, gt=0, le=24)
    description: Optional[str] = Field(None, max_length=largo_de_columna("subcontractor_timelogs.description"))
    task_reference: Optional[str] = Field(None, max_length=largo_de_columna("subcontractor_timelogs.task_reference"))


class AssignmentEnd(BaseModel):
    end_date: FechaOpcional = Field(None, description="Último día de la asignación (por defecto hoy)")

class WorkerCreate(BaseModel):
    name: str = Field(..., description="Nombre del recurso externo", max_length=largo_de_columna("subcontractor_workers.name"))
    role: Optional[str] = Field(None, description="Rol o cargo del recurso", max_length=largo_de_columna("subcontractor_workers.role"))
    email: Optional[str] = Field(None, description="Email de contacto del recurso", max_length=largo_de_columna("subcontractor_workers.email"))
    phone: Optional[str] = Field(None, description="Teléfono de contacto", max_length=largo_de_columna("subcontractor_workers.phone"))
    cost_rate: Optional[Tarifa] = Field(None, description="Coste por hora del recurso")
    sell_rate: Optional[Tarifa] = Field(None, description="Tarifa de venta por hora")
    currency: str = Field(settings.DEFAULT_CURRENCY, description="Moneda de las tarifas", max_length=largo_de_columna("subcontractor_workers.currency"))
    available_from: FechaOpcional = Field(None, description="Fecha desde la que está disponible")
    available_until: FechaOpcional = Field(None, description="Fecha hasta la que está disponible")
    weekly_capacity_hours: Optional[float] = Field(None, description="Horas semanales de capacidad")
    notes: Optional[TextoLargo] = Field(None, description="Notas internas sobre el recurso")
    internal_owner_id: Optional[str] = Field(None, description="Responsable interno (obligatorio)", max_length=largo_de_columna("subcontractor_workers.internal_owner_id"))
    has_access: bool = Field(True, description="Con acceso (login); sin él es un recurso planificable")
    access_until: FechaOpcional = Field(None, description="Fin del acceso (por defecto, disponible hasta)")

class WorkerUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Nuevo nombre del recurso", max_length=largo_de_columna("subcontractor_workers.name"))
    role: Optional[str] = Field(None, description="Nuevo rol o cargo", max_length=largo_de_columna("subcontractor_workers.role"))
    email: Optional[str] = Field(None, description="Nuevo email de contacto", max_length=largo_de_columna("subcontractor_workers.email"))
    phone: Optional[str] = Field(None, description="Nuevo teléfono", max_length=largo_de_columna("subcontractor_workers.phone"))
    cost_rate: Optional[Tarifa] = Field(None, description="Nuevo coste por hora")
    sell_rate: Optional[Tarifa] = Field(None, description="Nueva tarifa de venta por hora")
    currency: Optional[str] = Field(None, description="Nueva moneda", max_length=largo_de_columna("subcontractor_workers.currency"))
    available_from: FechaOpcional = Field(None, description="Nueva fecha de inicio de disponibilidad")
    available_until: FechaOpcional = Field(None, description="Nueva fecha de fin de disponibilidad")
    weekly_capacity_hours: Optional[float] = Field(None, description="Nueva capacidad semanal en horas")
    is_active: Optional[bool] = Field(None, description="Activa o desactiva el recurso")
    notes: Optional[TextoLargo] = Field(None, description="Nuevas notas internas")
    internal_owner_id: Optional[str] = Field(None, description="Nuevo responsable interno", max_length=largo_de_columna("subcontractor_workers.internal_owner_id"))
    has_access: Optional[bool] = Field(None, description="Da o quita el acceso (login)")
    access_until: FechaOpcional = Field(None, description="Nuevo fin del acceso")

class WorkerSkillCreate(BaseModel):
    skill_id: TextoId = Field(..., description="ID de la skill asignada al recurso")
    level: TextoCodigo = Field("intermediate", description="Nivel de dominio (beginner, intermediate, advanced, expert)")
    years_experience: Optional[float] = Field(None, description="Años de experiencia con la skill")
    certified: bool = Field(False, description="Indica si el recurso está certificado")
    cert_name: Optional[TextoNombre] = Field(None, description="Nombre de la certificación")
    notes: Optional[TextoLargo] = Field(None, description="Notas sobre la skill")

class ForecastUpdate(BaseModel):
    revenue_planned: Optional[Dinero] = Field(None, description="Ingresos planificados del periodo")
    revenue_actual: Optional[Dinero] = Field(None, description="Ingresos reales del periodo")
    revenue_forecast: Optional[Dinero] = Field(None, description="Ingresos previstos del periodo")
    cost_planned: Optional[Dinero] = Field(None, description="Costes planificados del periodo")
    cost_actual: Optional[Dinero] = Field(None, description="Costes reales del periodo")
    hours_planned: Optional[float] = Field(None, description="Horas planificadas del periodo")
    hours_actual: Optional[float] = Field(None, description="Horas reales imputadas del periodo")
    notes: Optional[str] = Field(None, description="Notas sobre la actualización del forecast", max_length=largo_de_columna("revenue_forecasts.notes"))
