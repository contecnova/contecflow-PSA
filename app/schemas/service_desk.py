"""
Service Desk – Pydantic input schemas.

All request-body models are defined here so they can be tested independently
of the FastAPI router and reused across endpoints.
"""
from typing import Literal, Optional
from datetime import datetime
from pydantic import BaseModel, Field, field_validator

from app.core.config import settings
from app.core.topes_de_texto import TextoCodigo, TextoId, TextoLargo, largo_de_columna
from app.schemas._dinero import Dinero
from app.schemas._fechas import MomentoOpcional


# ── Ticket ────────────────────────────────────────────────────────────────────

class TicketCreateIn(BaseModel):
    title: str = Field(..., description="Título del ticket", max_length=largo_de_columna("sd_tickets.title"))
    description: TextoLargo = Field(..., description="Descripción detallada del ticket")
    ticket_type: TextoCodigo = Field("incident", description="Tipo de ticket (incident, request, problem, change)")
    urgency: TextoCodigo = Field("medium", description="Urgencia del ticket (low, medium, high, critical)")
    impact: TextoCodigo = Field("user", description="Impacto del ticket (user, department, organization)")
    priority: Optional[TextoCodigo] = Field(None, description="Prioridad del ticket (auto-calculada si no se proporciona)")
    service_item_id: Optional[str] = Field(None, description="ID del ítem de catálogo de servicios", max_length=largo_de_columna("sd_tickets.service_item_id"))
    project_id: Optional[str] = Field(None, description="ID del proyecto asociado", max_length=largo_de_columna("sd_tickets.project_id"))
    contract_id: Optional[str] = Field(None, description="ID del contrato asociado", max_length=largo_de_columna("sd_tickets.contract_id"))
    client_id: Optional[str] = Field(None, description="ID del cliente solicitante", max_length=largo_de_columna("sd_tickets.client_id"))
    ci_id: Optional[str] = Field(None, description="ID del configuration item afectado", max_length=largo_de_columna("sd_tickets.ci_id"))
    tags: Optional[str] = Field(None, description="Etiquetas separadas por comas", max_length=largo_de_columna("sd_tickets.tags"))
    assigned_to_user_id: Optional[str] = Field(None, description="ID del usuario asignado al ticket", max_length=largo_de_columna("sd_tickets.assigned_to_user_id"))
    assigned_group_id: Optional[str] = Field(None, description="ID del grupo asignado al ticket", max_length=largo_de_columna("sd_tickets.assigned_group_id"))
    requester_name: Optional[str] = Field(None, description="Nombre del solicitante externo", max_length=largo_de_columna("sd_tickets.requester_name"))
    requester_email: Optional[str] = Field(None, description="Email del solicitante externo", max_length=largo_de_columna("sd_tickets.requester_email"))
    source: str = Field("portal", description="Canal de origen del ticket (portal, email, phone, chat)", max_length=largo_de_columna("sd_tickets.source"))
    dynamic_fields: Optional[dict] = Field(None, description="Campos dinámicos personalizados del ticket")

    @field_validator('service_item_id', 'project_id', 'contract_id', 'client_id', 'ci_id',
                     'assigned_to_user_id', 'assigned_group_id', mode='before')
    @classmethod
    def empty_str_to_none(cls, v):
        return None if v == '' else v


class TicketUpdateIn(BaseModel):
    title: Optional[str] = Field(None, description="Nuevo título del ticket", max_length=largo_de_columna("sd_tickets.title"))
    description: Optional[TextoLargo] = Field(None, description="Nueva descripción del ticket")
    status: Optional[TextoCodigo] = Field(None, description="Nuevo estado del ticket")
    lifecycle_state: Optional[str] = Field(None, max_length=50, description="Estado propio del ciclo de vida del tipo (mejoras de mercado 16-11-2026); su estado base pasa a `status`")
    priority: Optional[TextoCodigo] = Field(None, description="Nueva prioridad del ticket")
    urgency: Optional[TextoCodigo] = Field(None, description="Nueva urgencia del ticket")
    impact: Optional[TextoCodigo] = Field(None, description="Nuevo impacto del ticket")
    support_level: Optional[TextoCodigo] = Field(None, description="Nivel de soporte asignado (l1, l2, l3)")
    assigned_to_user_id: Optional[str] = Field(None, description="Nuevo usuario asignado", max_length=largo_de_columna("sd_tickets.assigned_to_user_id"))
    assigned_group_id: Optional[str] = Field(None, description="Nuevo grupo asignado", max_length=largo_de_columna("sd_tickets.assigned_group_id"))
    ci_id: Optional[str] = Field(None, description="Nuevo configuration item asociado", max_length=largo_de_columna("sd_tickets.ci_id"))
    uc_contract_id: Optional[str] = Field(None, description="Contrato de soporte del proveedor (UC) mientras se espera a un tercero", max_length=largo_de_columna("sd_tickets.uc_contract_id"))
    uc_vendor_responded: Optional[bool] = Field(None, description="True: el proveedor ha respondido ahora (para el plazo de respuesta del UC)")
    project_id: Optional[str] = Field(None, description="Nuevo proyecto asociado", max_length=largo_de_columna("sd_tickets.project_id"))
    tags: Optional[str] = Field(None, description="Nuevas etiquetas", max_length=largo_de_columna("sd_tickets.tags"))
    resolution: Optional[TextoLargo] = Field(None, description="Texto de resolución del ticket")
    resolution_code: Optional[str] = Field(None, description="Código de resolución estandarizado", max_length=largo_de_columna("sd_tickets.resolution_code"))
    problem_id: Optional[str] = Field(None, description="ID del problema vinculado", max_length=largo_de_columna("sd_tickets.problem_id"))
    dynamic_fields: Optional[dict] = Field(None, description="Nuevos valores de campos dinámicos")

    @field_validator('assigned_to_user_id', 'assigned_group_id', 'ci_id', 'uc_contract_id',
                     'project_id', 'problem_id', mode='before')
    @classmethod
    def empty_str_to_none(cls, v):
        return None if v == '' else v


class CommentIn(BaseModel):
    body: TextoLargo = Field(..., description="Cuerpo del comentario en el ticket")
    is_public: bool = Field(True, description="Indica si el comentario es visible para el cliente")
    # Traduccion en tiempo real (16-11-2026): la vista previa en el idioma del
    # cliente, quiza corregida por el operador. Solo en respuestas publicas.
    client_text: Optional[str] = Field(None, max_length=20000, description="Versión en el idioma del cliente (vista previa)")
    client_language: Optional[str] = Field(None, max_length=16, description="Idioma de client_text")


class TimeLogIn(BaseModel):
    minutes: int = Field(..., description="Minutos invertidos en el ticket")
    unit: TextoCodigo = Field("minutes", description="Unidad de la cantidad reportada (minutes, hours)")
    description: Optional[str] = Field(None, description="Descripción del trabajo realizado", max_length=largo_de_columna("sd_ticket_time_logs.description"))
    billable: bool = Field(False, description="Indica si el tiempo es facturable")


class TimeLogUpdateIn(BaseModel):
    minutes: Optional[int] = Field(None, ge=1, le=100_000, description="Minutos corregidos")
    description: Optional[str] = Field(None, max_length=largo_de_columna("sd_ticket_time_logs.description"))
    billable: Optional[bool] = None


class CSATIn(BaseModel):
    score: int = Field(..., description="Puntuación de satisfacción del cliente (1-5)")
    comment: Optional[TextoLargo] = Field(None, description="Comentario libre del cliente")


class MergeIn(BaseModel):
    merged_ticket_id: TextoId = Field(..., description="ID del ticket que se fusiona con el actual")
    reason: Optional[str] = Field(None, description="Motivo de la fusión", max_length=largo_de_columna("sd_ticket_merges.reason"))


class SplitTicketIn(BaseModel):
    title: Optional[str] = Field(None, description="Título del nuevo ticket resultante del split", max_length=largo_de_columna("sd_tickets.title"))
    description: Optional[TextoLargo] = Field(None, description="Descripción del nuevo ticket")
    ticket_type: Optional[TextoCodigo] = Field(None, description="Tipo del nuevo ticket")
    priority: Optional[TextoCodigo] = Field(None, description="Prioridad del nuevo ticket")
    urgency: Optional[TextoCodigo] = Field(None, description="Urgencia del nuevo ticket")
    impact: Optional[TextoCodigo] = Field(None, description="Impacto del nuevo ticket")
    support_level: Optional[TextoCodigo] = Field(None, description="Nivel de soporte del nuevo ticket")
    tags: Optional[str] = Field(None, description="Etiquetas del nuevo ticket", max_length=largo_de_columna("sd_tickets.tags"))
    copy_latest_comments: int = Field(0, description="Número de comentarios recientes a copiar al nuevo ticket")


# ── Problem ───────────────────────────────────────────────────────────────────

class ProblemIn(BaseModel):
    title: str = Field(..., description="Título del problema raíz", max_length=largo_de_columna("sd_problems.title"))
    description: TextoLargo = Field(..., description="Descripción detallada del problema")
    priority: TextoCodigo = Field("p2_high", description="Prioridad del problema (p1_critical..p4_low)")
    ci_id: Optional[str] = Field(None, description="ID del configuration item afectado", max_length=largo_de_columna("sd_problems.ci_id"))
    project_id: Optional[str] = Field(None, description="ID del proyecto asociado", max_length=largo_de_columna("sd_problems.project_id"))
    owner_user_id: Optional[str] = Field(None, description="ID del propietario del problema", max_length=largo_de_columna("sd_problems.owner_user_id"))
    status: Optional[Literal["open", "investigating", "known_error", "resolved", "closed"]] = Field(
        None, description="Estado con el que nace (known_error: se publica en la base de errores conocidos)")
    root_cause: Optional[TextoLargo] = Field(None, description="Causa raíz identificada")
    workaround: Optional[TextoLargo] = Field(None, description="Solución temporal (obligatoria en un error conocido)")
    fix_description: Optional[TextoLargo] = Field(None, description="Solución definitiva")


class MajorIncidentUpdateIn(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("sd_major_incidents.title"))
    status: Optional[Literal["active", "resolved", "closed"]] = None
    severity: Optional[Literal["P1", "P2"]] = None
    impact_statement: Optional[TextoLargo] = None
    resolution_summary: Optional[TextoLargo] = None
    commander_id: Optional[TextoId] = None
    comm_lead_id: Optional[TextoId] = None
    timeline: Optional[TextoLargo] = Field(None, description="JSON: [{time, action, user}]")
    notifications_sent: Optional[int] = Field(None, ge=0)


class ProblemUpdateIn(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("sd_problems.title"))
    description: Optional[TextoLargo] = None
    priority: Optional[TextoCodigo] = Field(None, description="Prioridad (p1_critical..p4_low)")
    status: Optional[Literal["open", "investigating", "known_error", "resolved", "closed"]] = Field(None, description="Nuevo estado del problema")
    root_cause: Optional[TextoLargo] = Field(None, description="Causa raíz identificada")
    workaround: Optional[TextoLargo] = Field(None, description="Solución temporal disponible")
    fix_description: Optional[TextoLargo] = Field(None, description="Descripción de la solución definitiva")
    owner_user_id: Optional[str] = Field(None, description="Nuevo propietario del problema", max_length=largo_de_columna("sd_problems.owner_user_id"))


# ── Knowledge Base ────────────────────────────────────────────────────────────

class KBArticleIn(BaseModel):
    title: str = Field(..., description="Título del artículo de la KB", max_length=largo_de_columna("sd_kb_articles.title"))
    body: TextoLargo = Field(..., description="Contenido del artículo en formato markdown/HTML")
    summary: Optional[str] = Field(None, description="Resumen breve del artículo", max_length=largo_de_columna("sd_kb_articles.summary"))
    category_id: Optional[str] = Field(None, description="ID de la categoría a la que pertenece", max_length=largo_de_columna("sd_kb_articles.category_id"))
    tags: Optional[str] = Field(None, description="Etiquetas separadas por comas", max_length=largo_de_columna("sd_kb_articles.tags"))
    is_public: bool = Field(True, description="Indica si el artículo es visible para clientes")
    status: TextoCodigo = Field("draft", description="Estado del artículo (draft, published, archived)")
    created_from_ticket_id: Optional[str] = Field(None, description="ID del ticket origen del artículo", max_length=largo_de_columna("sd_kb_articles.created_from_ticket_id"))


class KBArticleUpdate(BaseModel):
    title: Optional[str] = Field(None, description="Nuevo título del artículo", max_length=largo_de_columna("sd_kb_articles.title"))
    body: Optional[TextoLargo] = Field(None, description="Nuevo contenido del artículo")
    summary: Optional[str] = Field(None, description="Nuevo resumen breve", max_length=largo_de_columna("sd_kb_articles.summary"))
    tags: Optional[str] = Field(None, description="Nuevas etiquetas", max_length=largo_de_columna("sd_kb_articles.tags"))
    is_public: Optional[bool] = Field(None, description="Actualiza la visibilidad pública")
    status: Optional[TextoCodigo] = Field(None, description="Nuevo estado del artículo")


# ── Service Catalog ───────────────────────────────────────────────────────────

class ServiceCategoryIn(BaseModel):
    name: str = Field(..., description="Nombre de la categoría del catálogo", max_length=largo_de_columna("sd_service_categories.name"))
    description: Optional[TextoLargo] = Field(None, description="Descripción de la categoría")
    icon: str = Field("🔧", description="Icono asociado a la categoría", max_length=largo_de_columna("sd_service_categories.icon"))
    color: str = Field("#00d4ff", description="Color en hexadecimal de la categoría", max_length=largo_de_columna("sd_service_categories.color"))
    sort_order: int = Field(0, description="Orden de visualización de la categoría")


class ServiceItemIn(BaseModel):
    category_id: str = Field(..., description="ID de la categoría a la que pertenece el ítem", max_length=largo_de_columna("sd_service_items.category_id"))
    name: str = Field(..., description="Nombre del servicio del catálogo", max_length=largo_de_columna("sd_service_items.name"))
    description: Optional[TextoLargo] = Field(None, description="Descripción del servicio")
    ticket_type: TextoCodigo = Field("service_request", description="Tipo de ticket que genera el servicio")
    default_priority: TextoCodigo = Field("p3_medium", description="Prioridad por defecto del servicio")
    default_support_level: TextoCodigo = Field("l1", description="Nivel de soporte por defecto")
    sla_response_hours: float = Field(8, description="Horas máximas para primera respuesta")
    sla_resolution_hours: float = Field(24, description="Horas máximas para resolución")
    requires_approval: bool = Field(False, description="Indica si requiere aprobación previa")
    approval_user_id: Optional[str] = Field(None, description="Quién aprueba; obligatorio si requiere aprobación", max_length=largo_de_columna("sd_service_items.approval_user_id"))
    approval_mode: str = Field("single", pattern="^(single|engine)$", description="single: el aprobador; engine: el motor de aprobaciones (catalog_request)", max_length=largo_de_columna("sd_service_items.approval_mode"))
    approval_workflow_id: Optional[str] = Field(None, description="Flujo del motor de aprobaciones (engine); vacío: por condiciones", max_length=largo_de_columna("sd_service_items.approval_workflow_id"))
    fulfillment_tasks: Optional[list[dict]] = Field(None, description="Tareas: [{title, group_id, assignee_user_id?, sla_hours?, stage?, description?}]")
    is_visible_to_clients: bool = Field(True, description="Indica si es visible en el portal de clientes")
    sort_order: int = Field(0, description="Orden de visualización del servicio")
    internal_price: Optional[Dinero] = Field(None, ge=0, description="Precio del catálogo interno por petición atendida (clientes internos, rev. 193)")


class ServiceItemUpdate(BaseModel):
    category_id: Optional[str] = Field(None, description="Nueva categoría a la que pertenece", max_length=largo_de_columna("sd_service_items.category_id"))
    name: Optional[str] = Field(None, description="Nuevo nombre del servicio", max_length=largo_de_columna("sd_service_items.name"))
    description: Optional[TextoLargo] = Field(None, description="Nueva descripción del servicio")
    ticket_type: Optional[TextoCodigo] = Field(None, description="Nuevo tipo de ticket")
    default_priority: Optional[TextoCodigo] = Field(None, description="Nueva prioridad por defecto")
    default_support_level: Optional[TextoCodigo] = Field(None, description="Nuevo nivel de soporte por defecto")
    sla_response_hours: Optional[float] = Field(None, description="Nuevas horas SLA de respuesta")
    sla_resolution_hours: Optional[float] = Field(None, description="Nuevas horas SLA de resolución")
    requires_approval: Optional[bool] = Field(None, description="Actualiza si requiere aprobación")
    approval_user_id: Optional[str] = Field(None, description="Quién aprueba", max_length=largo_de_columna("sd_service_items.approval_user_id"))
    approval_mode: Optional[str] = Field(None, pattern="^(single|engine)$", description="single o engine", max_length=largo_de_columna("sd_service_items.approval_mode"))
    approval_workflow_id: Optional[str] = Field(None, description="Flujo del motor de aprobaciones (engine)", max_length=largo_de_columna("sd_service_items.approval_workflow_id"))
    fulfillment_tasks: Optional[list[dict]] = Field(None, description="Tareas: [{title, group_id, assignee_user_id?, sla_hours?, stage?, description?}]")
    is_visible_to_clients: Optional[bool] = Field(None, description="Actualiza la visibilidad para clientes")
    sort_order: Optional[int] = Field(None, description="Nuevo orden de visualización")
    internal_price: Optional[Dinero] = Field(None, ge=0, description="Precio del catálogo interno por petición atendida")


# ── SLA ───────────────────────────────────────────────────────────────────────

class SLAPolicyIn(BaseModel):
    name: str = Field(..., description="Nombre de la política de SLA", max_length=largo_de_columna("sd_sla_policies.name"))
    is_default: bool = Field(False, description="Indica si es la política por defecto")
    p1_response_hours: float = Field(1, description="Horas de respuesta para P1 crítico")
    p1_resolution_hours: float = Field(4, description="Horas de resolución para P1 crítico")
    p2_response_hours: float = Field(4, description="Horas de respuesta para P2 alto")
    p2_resolution_hours: float = Field(8, description="Horas de resolución para P2 alto")
    p3_response_hours: float = Field(8, description="Horas de respuesta para P3 medio")
    p3_resolution_hours: float = Field(24, description="Horas de resolución para P3 medio")
    p4_response_hours: float = Field(24, description="Horas de respuesta para P4 bajo")
    p4_resolution_hours: float = Field(72, description="Horas de resolución para P4 bajo")
    business_hours_only: bool = Field(True, description="Cuenta solo horas de la jornada laboral")
    business_start: int = Field(settings.SLA_BUSINESS_START_HOUR, ge=0, le=23,
                                description="Hora de inicio de la jornada (0-23)")
    business_end: int = Field(settings.SLA_BUSINESS_END_HOUR, ge=1, le=24,
                              description="Hora de fin de la jornada (1-24)")
    business_days: str = Field(settings.SLA_BUSINESS_DAYS,
                               description="Días laborables, ISO separados por comas (1 = lunes ... 7 = domingo)", max_length=largo_de_columna("sd_sla_policies.business_days"))
    timezone: Optional[str] = Field(None, description="Zona horaria IANA; vacía usa la de la organización", max_length=largo_de_columna("sd_sla_policies.timezone"))
    calendar_id: Optional[str] = Field(None, description="Calendario de servicio; manda sobre el horario propio", max_length=largo_de_columna("sd_sla_policies.calendar_id"))

    @field_validator("business_days")
    @classmethod
    def _dias_validos(cls, v: str) -> str:
        from app.services.sla_service import parse_dias_laborables
        return ",".join(str(d) for d in sorted(parse_dias_laborables(v)))

    @field_validator("timezone")
    @classmethod
    def _zona_valida(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return None
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
            raise ValueError(f"zona horaria desconocida: {v}") from exc
        return v

    @field_validator("business_end")
    @classmethod
    def _fin_tras_inicio(cls, v: int, info) -> int:
        inicio = info.data.get("business_start")
        if inicio is not None and v <= inicio:
            raise ValueError("la jornada tiene que acabar después de empezar")
        return v


# `HolidayIn` del service desk ya no existe (migracion 174): los festivos del
# SLA son los de los calendarios SLA (`/cmdb/sla-calendars/{id}/holidays`).


# ── Configuration Items ───────────────────────────────────────────────────────

class CIIn(BaseModel):
    name: str = Field(..., description="Nombre del configuration item", max_length=largo_de_columna("sd_configuration_items.name"))
    ci_type: TextoCodigo = Field(..., description="Tipo de CI (server, application, network, etc.)")
    status: TextoCodigo = Field("operational", description="Estado operativo del CI")
    description: Optional[TextoLargo] = Field(None, description="Descripción detallada del CI")
    project_id: Optional[str] = Field(None, description="ID del proyecto al que pertenece", max_length=largo_de_columna("sd_configuration_items.project_id"))
    owner_user_id: Optional[str] = Field(None, description="ID del responsable del CI", max_length=largo_de_columna("sd_configuration_items.owner_user_id"))
    environment: Optional[str] = Field(None, description="Entorno (production, staging, dev)", max_length=largo_de_columna("sd_configuration_items.environment"))
    version: Optional[str] = Field(None, description="Versión del CI", max_length=largo_de_columna("sd_configuration_items.version"))
    location: Optional[str] = Field(None, description="Ubicación física o lógica del CI", max_length=largo_de_columna("sd_configuration_items.location"))
    vendor: Optional[str] = Field(None, description="Proveedor o fabricante del CI", max_length=largo_de_columna("sd_configuration_items.vendor"))
    criticality: str = Field("medium", description="Criticidad del CI (low, medium, high, critical)", max_length=largo_de_columna("sd_configuration_items.criticality"))
    sla_policy_id: Optional[str] = Field(None, description="Política SLA aplicada al CI", max_length=largo_de_columna("sd_configuration_items.sla_policy_id"))
    ip_address: Optional[str] = Field(None, max_length=45, description="Dirección IP")
    hostname: Optional[str] = Field(None, max_length=200, description="Nombre de host")
    attributes: Optional[dict] = Field(None, description="Atributos propios de la clase (SO, puerto, URL...)")
    ci_class: Optional[str] = Field(None, max_length=50, description="Clase propia de la empresa (sd_ci_classes.key); fija ci_type a su clase base")


# ── Agent Groups ──────────────────────────────────────────────────────────────

class AgentGroupIn(BaseModel):
    name: str = Field(..., description="Nombre del grupo de agentes", max_length=largo_de_columna("sd_agent_groups.name"))
    description: Optional[str] = Field(None, description="Descripción del grupo", max_length=largo_de_columna("sd_agent_groups.description"))
    support_level: TextoCodigo = Field("l1", description="Nivel de soporte del grupo (l1, l2, l3)")
    ola_hours: Optional[float] = Field(None, gt=0, description="OLA: horas de calendario que tiene la cola para resolver o pasar el ticket; vacío, sin OLA")


# ── Announcements ─────────────────────────────────────────────────────────────

class AnnouncementIn(BaseModel):
    title: str = Field(..., description="Título del anuncio", max_length=largo_de_columna("sd_announcements.title"))
    body: TextoLargo = Field(..., description="Contenido del anuncio")
    type: str = Field("info", description="Tipo del anuncio (info, warning, critical)", max_length=largo_de_columna("sd_announcements.type"))
    show_to_clients: bool = Field(True, description="Indica si es visible para clientes")
    ci_id: Optional[str] = Field(None, description="ID del CI afectado por el anuncio", max_length=largo_de_columna("sd_announcements.ci_id"))
    starts_at: MomentoOpcional = Field(None, description="Inicio de la vigencia del anuncio")
    ends_at: MomentoOpcional = Field(None, description="Fin de la vigencia del anuncio")


class AnnouncementUpdate(BaseModel):
    """Cambio parcial de un aviso (17-11-2026)."""
    title: Optional[str] = Field(None, min_length=1, max_length=255, description="Título del anuncio")
    body: Optional[TextoLargo] = Field(None, min_length=1, description="Contenido del anuncio")
    type: Optional[str] = Field(None, max_length=20, description="Tipo del anuncio (info, warning, outage, maintenance)")
    show_to_clients: Optional[bool] = Field(None, description="Indica si es visible para clientes")
    ci_id: Optional[str] = Field(None, description="ID del CI afectado por el anuncio", max_length=largo_de_columna("sd_announcements.ci_id"))
    starts_at: MomentoOpcional = Field(None, description="Inicio de la vigencia del anuncio")
    ends_at: MomentoOpcional = Field(None, description="Fin de la vigencia del anuncio")


# ── Escalation Rules ──────────────────────────────────────────────────────────

class EscalationRuleIn(BaseModel):
    name: str = Field(..., description="Nombre de la regla de escalado", max_length=largo_de_columna("sd_escalation_rules.name"))
    trigger: TextoCodigo = Field(..., description="Evento o condición que dispara el escalado")
    action: TextoCodigo = Field(..., description="Acción a ejecutar al activarse la regla")
    applies_to_priority: Optional[str] = Field(None, description="Prioridades a las que aplica (JSON list o vacío para todas)", max_length=largo_de_columna("sd_escalation_rules.applies_to_priority"))
    idle_hours_threshold: Optional[float] = Field(None, description="Horas de inactividad antes de escalar")
    group_id: Optional[str] = Field(None, description="ID del grupo origen al que aplica la regla", max_length=largo_de_columna("sd_escalation_rules.group_id"))
    target_group_id: Optional[str] = Field(None, description="ID del grupo destino del escalado", max_length=largo_de_columna("sd_escalation_rules.target_group_id"))
    notify_user_ids: Optional[TextoLargo] = Field(None, description="JSON list de IDs de usuarios a notificar")
    target_priority: Optional[str] = Field(None, description="Nueva prioridad asignada al escalar", max_length=largo_de_columna("sd_escalation_rules.target_priority"))
    sort_order: int = Field(100, description="Orden de evaluación de la regla")
    is_active: bool = Field(True, description="Indica si la regla está activa")


# ── Status Page ───────────────────────────────────────────────────────────────

class StatusComponentIn(BaseModel):
    name: str = Field(..., description="Nombre del componente del status page", max_length=largo_de_columna("sd_status_components.name"))
    description: Optional[str] = Field(None, description="Descripción del componente", max_length=largo_de_columna("sd_status_components.description"))
    group_name: Optional[str] = Field(None, description="Grupo de agrupación del componente", max_length=largo_de_columna("sd_status_components.group_name"))
    sort_order: int = Field(0, description="Orden de visualización del componente")
    status: TextoCodigo = Field("operational", description="Estado actual del componente")
    is_public: bool = Field(True, description="Indica si es público en el status page")
    ci_id: Optional[str] = Field(None, description="ID del CI vinculado", max_length=largo_de_columna("sd_status_components.ci_id"))

    @field_validator("status")
    @classmethod
    def _estado_valido(cls, v: str) -> str:
        # Un estado mal escrito llegaba al enum de la columna y daba un 500.
        from app.models.service_desk import StatusPageComponentStatus
        StatusPageComponentStatus(v)
        return v


class StatusIncidentIn(BaseModel):
    title: str = Field(..., description="Título del incidente del status page", max_length=largo_de_columna("sd_status_incidents.title"))
    status: str = Field("investigating", description="Estado inicial del incidente", max_length=largo_de_columna("sd_status_incidents.status"))
    impact: TextoCodigo = Field("partial_outage", description="Impacto del incidente")
    update_message: Optional[TextoLargo] = Field(None, description="Mensaje inicial del incidente")
    ticket_id: Optional[str] = Field(None, description="ID del ticket interno asociado", max_length=largo_de_columna("sd_status_incidents.ticket_id"))


class StatusIncidentUpdateIn(BaseModel):
    status: str = Field(..., description="Nuevo estado del incidente", max_length=largo_de_columna("sd_status_incidents.status"))
    message: TextoLargo = Field(..., description="Mensaje de actualización para el público")


# ── Canned Responses ──────────────────────────────────────────────────────────

class CannedResponseIn(BaseModel):
    title: str = Field(..., description="Título de la respuesta predefinida", max_length=largo_de_columna("sd_canned_responses.title"))
    body: TextoLargo = Field(..., description="Contenido de la respuesta predefinida")
    category: Optional[str] = Field(None, description="Categoría para agrupar las respuestas", max_length=largo_de_columna("sd_canned_responses.category"))
    shortcut: Optional[str] = Field(None, description="Atajo de teclado/slash para insertar la respuesta", max_length=largo_de_columna("sd_canned_responses.shortcut"))
    is_active: bool = Field(True, description="Indica si la respuesta está disponible")


# ── On-Call Schedules ────────────────────────────────────────────────────────

class OnCallScheduleIn(BaseModel):
    name: str = Field(..., description="Nombre del calendario on-call", max_length=largo_de_columna("sd_oncall_schedules.name"))
    group_id: str = Field(..., description="ID del grupo de agentes al que aplica", max_length=largo_de_columna("sd_oncall_schedules.group_id"))
    rotation: TextoCodigo = Field("weekly", description="Periodicidad de la rotación (daily, weekly, monthly)")
    timezone: str = Field(settings.DEFAULT_TIMEZONE, description="Zona horaria del calendario", max_length=largo_de_columna("sd_oncall_schedules.timezone"))
    description: Optional[str] = Field(None, description="Descripción del calendario", max_length=largo_de_columna("sd_oncall_schedules.description"))


class OnCallEntryIn(BaseModel):
    user_id: str = Field(..., description="ID del usuario de guardia", max_length=largo_de_columna("sd_oncall_entries.user_id"))
    start_dt: datetime = Field(..., description="Inicio del turno de guardia")
    end_dt: datetime = Field(..., description="Fin del turno de guardia")
    notes: Optional[str] = Field(None, description="Notas internas del turno", max_length=largo_de_columna("sd_oncall_entries.notes"))
