"""Pydantic schemas for collaboration domain."""
from app.models.collaboration import PresenceStatus
from app.schemas._enlaces import EnlaceSeguro, UrlHttpOpcional
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoId, TextoLargo, TextoNombre, largo_de_columna
from app.schemas._fechas import MomentoOpcional


# ── Common ───────────────────────────────────────────────────────────────────
class Page(BaseModel):
    items: list = Field(default_factory=list, description="Lista de elementos de la página actual")
    total: int = Field(0, description="Total de elementos disponibles")
    page: int = Field(1, description="Número de página actual")
    page_size: int = Field(50, description="Tamaño de página solicitado")


# ── Workspaces ───────────────────────────────────────────────────────────────
class WorkspaceOut(BaseModel):
    id: str
    organization_id: str
    name: str = Field(..., description="Nombre del workspace")
    icon_url: Optional[str] = Field(None, description="URL del icono del workspace")
    primary_color: Optional[str] = Field(None, description="Color primario en hexadecimal")
    settings: dict = Field({}, description="Configuración personalizada del workspace")
    is_active: bool = Field(True, description="Indica si el workspace está activo")


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Nuevo nombre del workspace", max_length=largo_de_columna("collaboration_workspaces.name"))
    icon_url: EnlaceSeguro = Field(None, description="Nueva URL del icono", max_length=largo_de_columna("collaboration_workspaces.icon_url"))
    primary_color: Optional[str] = Field(None, description="Nuevo color primario en hexadecimal", max_length=largo_de_columna("collaboration_workspaces.primary_color"))
    settings: Optional[dict] = Field(None, description="Nueva configuración del workspace")


# ── Teams ────────────────────────────────────────────────────────────────────
class TeamCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120, description="Nombre del equipo")
    slug: Optional[str] = Field(None, description="Slug URL-friendly del equipo", max_length=largo_de_columna("collaboration_channels.slug"))
    description: Optional[TextoLargo] = Field(None, description="Descripción del equipo")
    is_private: bool = Field(False, description="Indica si el equipo es privado")
    project_id: Optional[str] = Field(None, description="ID del proyecto asociado al equipo", max_length=largo_de_columna("collaboration_channels.project_id"))


class TeamUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Nuevo nombre del equipo", max_length=largo_de_columna("collaboration_teams.name"))
    description: Optional[TextoLargo] = Field(None, description="Nueva descripción del equipo")
    is_private: Optional[bool] = Field(None, description="Cambia el estado de privacidad")
    is_archived: Optional[bool] = Field(None, description="Archiva o desarchiva el equipo")


class TeamOut(BaseModel):
    id: str
    name: str = Field(..., description="Nombre del equipo")
    slug: str = Field(..., description="Slug URL-friendly del equipo")
    description: Optional[str] = Field(None, description="Descripción del equipo")
    is_private: bool = Field(..., description="Indica si el equipo es privado")
    project_id: Optional[str] = Field(None, description="ID del proyecto asociado")
    is_archived: bool = Field(..., description="Indica si el equipo está archivado")
    member_count: int = Field(0, description="Número de miembros del equipo")
    channel_count: int = Field(0, description="Número de canales del equipo")
    created_at: MomentoOpcional = None


class TeamMemberOut(BaseModel):
    id: str
    user_id: str = Field(..., description="ID del usuario miembro")
    user_name: Optional[str] = Field(None, description="Nombre del usuario")
    user_email: Optional[str] = Field(None, description="Email del usuario")
    role: str = Field("member", description="Rol del usuario en el equipo")
    joined_at: MomentoOpcional = Field(None, description="Fecha en que se unió al equipo")


class TeamMemberUpsert(BaseModel):
    user_ids: List[TextoId] = Field(..., description="Lista de IDs de usuarios a añadir o actualizar")
    role: TextoCodigo = Field("member", description="Rol a asignar a los usuarios")


# ── Channels ─────────────────────────────────────────────────────────────────
class ChannelCreate(BaseModel):
    team_id: str = Field(..., description="ID del equipo propietario del canal", max_length=largo_de_columna("collaboration_channels.team_id"))
    name: str = Field(..., min_length=1, max_length=120, description="Nombre del canal")
    slug: Optional[str] = Field(None, description="Slug URL-friendly del canal", max_length=largo_de_columna("collaboration_channels.slug"))
    topic: Optional[str] = Field(None, description="Tema breve del canal", max_length=largo_de_columna("collaboration_channels.topic"))
    description: Optional[TextoLargo] = Field(None, description="Descripción extendida del canal")
    channel_type: TextoCodigo = Field("public", description="Tipo de canal (public, private, announcement, project)")
    is_default: bool = Field(False, description="Indica si es canal por defecto del equipo")
    project_id: Optional[str] = Field(None, description="ID del proyecto si es canal de proyecto", max_length=largo_de_columna("collaboration_channels.project_id"))
    initial_member_ids: List[TextoId] = Field([], description="IDs de miembros iniciales del canal")


class ChannelUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Nuevo nombre del canal", max_length=largo_de_columna("collaboration_channels.name"))
    topic: Optional[str] = Field(None, description="Nuevo tema del canal", max_length=largo_de_columna("collaboration_channels.topic"))
    description: Optional[TextoLargo] = Field(None, description="Nueva descripción del canal")
    channel_type: Optional[TextoCodigo] = Field(None, description="Nuevo tipo de canal")
    is_archived: Optional[bool] = Field(None, description="Archiva o desarchiva el canal")


class ChannelOut(BaseModel):
    id: str
    conversation_id: str = Field(..., description="ID de la conversación subyacente")
    team_id: str = Field(..., description="ID del equipo propietario")
    name: str = Field(..., description="Nombre del canal")
    slug: str = Field(..., description="Slug del canal")
    topic: Optional[str] = Field(None, description="Tema del canal")
    description: Optional[str] = Field(None, description="Descripción del canal")
    channel_type: str = Field(..., description="Tipo de canal")
    is_default: bool = Field(..., description="Indica si es canal por defecto")
    is_archived: bool = Field(..., description="Indica si está archivado")
    project_id: Optional[str] = Field(None, description="ID del proyecto asociado")
    member_count: int = Field(0, description="Número de miembros del canal")
    unread_count: int = Field(0, description="Mensajes sin leer del usuario actual")
    last_activity_at: MomentoOpcional = Field(None, description="Marca temporal de la última actividad")


class ChannelMemberOut(BaseModel):
    id: str
    user_id: str = Field(..., description="ID del usuario miembro")
    user_name: Optional[str] = Field(None, description="Nombre del usuario")
    role: str = Field("member", description="Rol del usuario en el canal")
    notify_level: str = Field("all", description="Nivel de notificaciones (all, mentions, none)")
    is_starred: bool = Field(False, description="Indica si el canal está destacado por el usuario")
    is_muted: bool = Field(False, description="Indica si el canal está silenciado")
    last_read_at: MomentoOpcional = Field(None, description="Marca temporal de la última lectura")


# ── Direct + Group Conversations ─────────────────────────────────────────────
class DirectOpenIn(BaseModel):
    user_id: Optional[str] = Field(None, description="ID del usuario destinatario interno", max_length=largo_de_columna("collaboration_channel_members.user_id"))
    client_user_id: Optional[TextoId] = Field(None, description="ID del usuario cliente externo")


class GroupCreate(BaseModel):
    title: Optional[str] = Field(None, description="Título del chat de grupo", max_length=largo_de_columna("collaboration_group_conversations.title"))
    user_ids: List[TextoId] = Field([], description="IDs de usuarios internos miembros")
    client_user_ids: List[TextoId] = Field([], description="IDs de usuarios cliente miembros")


class ConversationOut(BaseModel):
    id: str
    kind: str = Field(..., description="Tipo de conversación (channel, direct, group)")
    workspace_id: str = Field(..., description="ID del workspace al que pertenece")
    last_activity_at: MomentoOpcional = Field(None, description="Marca temporal de la última actividad")
    last_message_id: Optional[str] = Field(None, description="ID del último mensaje enviado")
    is_archived: bool = Field(..., description="Indica si la conversación está archivada")
    title: Optional[str] = Field(None, description="Título de la conversación")
    icon_url: Optional[str] = Field(None, description="URL del icono de la conversación")
    members: List[dict] = Field([], description="Resumen de miembros de la conversación")
    unread_count: int = Field(0, description="Mensajes sin leer para el usuario actual")
    extra: dict = Field({}, description="Metadatos extra de la conversación")


# ── Messages ─────────────────────────────────────────────────────────────────
class MessageCreate(BaseModel):
    conversation_id: Optional[str] = Field(None, description="ID de la conversación destino", max_length=largo_de_columna("collaboration_messages.conversation_id"))
    channel_id: Optional[str] = Field(None, description="ID del canal destino (alternativo a conversation_id)", max_length=largo_de_columna("collaboration_channel_members.channel_id"))
    direct_id: Optional[TextoId] = Field(None, description="ID del chat directo destino")
    group_id: Optional[str] = Field(None, description="ID del chat de grupo destino", max_length=largo_de_columna("collaboration_conversation_members.group_id"))
    parent_message_id: Optional[str] = Field(None, description="ID del mensaje al que se responde en hilo", max_length=largo_de_columna("collaboration_messages.parent_message_id"))
    body: str = Field(..., min_length=1, max_length=20000, description="Contenido textual del mensaje")
    type: TextoCodigo = Field("text", description="Tipo de mensaje (text, system, bot, etc.)")
    metadata_json: dict = Field({}, description="Metadatos adicionales del mensaje")
    mention_user_ids: List[TextoId] = Field([], description="IDs de usuarios mencionados")
    mention_client_ids: List[TextoId] = Field([], description="IDs de usuarios cliente mencionados")
    is_everyone: bool = Field(False, description="Indica si menciona a @everyone")
    scheduled_for: MomentoOpcional = Field(None, description="Marca temporal para envío programado")
    linked_task_id: Optional[str] = Field(None, description="ID de tarea vinculada al mensaje", max_length=largo_de_columna("collaboration_messages.linked_task_id"))
    linked_ticket_id: Optional[str] = Field(None, description="ID de ticket vinculado al mensaje", max_length=largo_de_columna("collaboration_messages.linked_ticket_id"))
    linked_deliverable_id: Optional[str] = Field(None, description="ID de entregable vinculado al mensaje", max_length=largo_de_columna("collaboration_messages.linked_deliverable_id"))
    linked_risk_id: Optional[str] = Field(None, description="ID de riesgo vinculado al mensaje", max_length=largo_de_columna("collaboration_messages.linked_risk_id"))


class MessageUpdate(BaseModel):
    body: Optional[TextoLargo] = Field(None, description="Nuevo contenido del mensaje")
    metadata_json: Optional[dict] = Field(None, description="Nuevos metadatos del mensaje")


class MessageOut(BaseModel):
    id: str
    conversation_id: str = Field(..., description="ID de la conversación a la que pertenece")
    thread_id: Optional[str] = Field(None, description="ID del hilo asociado")
    parent_message_id: Optional[str] = Field(None, description="ID del mensaje padre en el hilo")
    user_id: Optional[str] = Field(None, description="ID del usuario interno autor")
    client_user_id: Optional[str] = Field(None, description="ID del usuario cliente autor")
    bot_id: Optional[str] = Field(None, description="ID del bot autor si aplica")
    author_name: Optional[str] = Field(None, description="Nombre visible del autor")
    author_avatar: Optional[str] = Field(None, description="URL del avatar del autor")
    type: str = Field(..., description="Tipo de mensaje")
    status: str = Field(..., description="Estado del mensaje (sent, edited, deleted, etc.)")
    body: Optional[str] = Field(None, description="Contenido textual del mensaje")
    body_html: Optional[str] = Field(None, description="Contenido renderizado en HTML")
    metadata_json: dict = Field({}, description="Metadatos adicionales")
    has_attachments: bool = Field(False, description="Indica si tiene adjuntos")
    attachments: List[dict] = Field([], description="Lista de adjuntos del mensaje")
    reactions: List[dict] = Field([], description="Reacciones agregadas al mensaje")
    is_pinned: bool = Field(False, description="Indica si está fijado en la conversación")
    is_redacted: bool = Field(False, description="Indica si ha sido redactado por compliance")
    linked_task_id: Optional[str] = Field(None, description="ID de tarea vinculada")
    linked_ticket_id: Optional[str] = Field(None, description="ID de ticket vinculado")
    linked_deliverable_id: Optional[str] = Field(None, description="ID de entregable vinculado")
    linked_risk_id: Optional[str] = Field(None, description="ID de riesgo vinculado")
    edited_at: MomentoOpcional = Field(None, description="Marca temporal de la última edición")
    deleted_at: MomentoOpcional = None
    sent_at: datetime = Field(..., description="Marca temporal de envío")
    # 24-11-2026 (chat del portal): el mensaje citado (id, autor, trozo, borrado).
    reply_to: Optional[dict] = Field(None, description="Mensaje al que responde")


class MessageVersionOut(BaseModel):
    id: str
    body: Optional[str] = Field(None, description="Contenido del mensaje en esa versión")
    edited_by_user_id: Optional[str] = Field(None, description="Usuario que realizó la edición")
    edited_at: datetime = Field(..., description="Marca temporal de la edición")


# ── Reactions / Mentions / Reads ─────────────────────────────────────────────
class ReactionToggle(BaseModel):
    emoji: str = Field(..., min_length=1, max_length=60, description="Emoji aplicado como reacción")


class ReadUpdate(BaseModel):
    last_message_id: str = Field(..., description="ID del último mensaje leído por el usuario", max_length=largo_de_columna("collaboration_conversations.last_message_id"))


# ── Pinned + Saved ───────────────────────────────────────────────────────────
class PinIn(BaseModel):
    message_id: str = Field(..., description="ID del mensaje a fijar", max_length=largo_de_columna("collaboration_pinned_messages.message_id"))


class SaveIn(BaseModel):
    message_id: str = Field(..., description="ID del mensaje guardado", max_length=largo_de_columna("collaboration_saved_messages.message_id"))
    note: Optional[TextoLargo] = Field(None, description="Nota personal asociada al guardado")


# ── Drafts ───────────────────────────────────────────────────────────────────
class DraftIn(BaseModel):
    body: TextoLargo = Field("", description="Contenido del borrador")
    metadata_json: dict = Field({}, description="Metadatos asociados al borrador")
    parent_message_id: Optional[TextoId] = Field(None, description="Mensaje padre si es respuesta en hilo")


# ── Presence ─────────────────────────────────────────────────────────────────
class PresenceIn(BaseModel):
    # PENDIENTE 55 [A2]: el enum (un valor desconocido daba 500; medido con el ZAP autenticado).
    status: PresenceStatus = Field(PresenceStatus.online, description="Estado de presencia (online, away, busy, do_not_disturb, offline)")
    custom_message: Optional[str] = Field(None, description="Mensaje personalizado de estado", max_length=largo_de_columna("collaboration_presence_states.custom_message"))


# ── Notification rules ───────────────────────────────────────────────────────
class NotificationRuleIn(BaseModel):
    scope: str = Field("global", description="Ámbito de la regla (global, workspace, channel)", max_length=largo_de_columna("collaboration_notification_rules.scope"))
    target_id: Optional[str] = Field(None, description="ID del objetivo al que aplica la regla", max_length=largo_de_columna("collaboration_notification_rules.target_id"))
    notify_messages: str = Field("all", description="Nivel de notificación de mensajes (all, mentions, none)", max_length=largo_de_columna("collaboration_notification_rules.notify_messages"))
    desktop_push: bool = Field(True, description="Indica si se envían notificaciones push de escritorio")
    email_digest: str = Field("weekly", description="Frecuencia del resumen por email", max_length=largo_de_columna("collaboration_notification_rules.email_digest"))
    do_not_disturb_from: Optional[str] = Field(None, description="Hora de inicio de no molestar (HH:MM)", max_length=largo_de_columna("collaboration_notification_rules.do_not_disturb_from"))
    do_not_disturb_to: Optional[str] = Field(None, description="Hora de fin de no molestar (HH:MM)", max_length=largo_de_columna("collaboration_notification_rules.do_not_disturb_to"))


# ── Attachments ──────────────────────────────────────────────────────────────
class AttachmentOut(BaseModel):
    id: str
    name: str = Field(..., description="Nombre del archivo")
    mime_type: Optional[str] = Field(None, description="MIME type del archivo")
    size_bytes: int = Field(..., description="Tamaño del archivo en bytes")
    storage_provider: str = Field(..., description="Proveedor de almacenamiento")
    av_status: str = Field(..., description="Estado del análisis antivirus")
    dlp_status: str = Field(..., description="Estado del análisis DLP")
    is_quarantined: bool = Field(..., description="Indica si el archivo está en cuarentena")
    download_url: Optional[str] = Field(None, description="URL pre-firmada de descarga")
    preview_url: Optional[str] = Field(None, description="URL pre-firmada de previsualización")
    created_at: datetime


# ── Calls ────────────────────────────────────────────────────────────────────
class CallStartIn(BaseModel):
    conversation_id: str = Field(..., description="ID de la conversación donde se inicia la llamada", max_length=largo_de_columna("collaboration_calls.conversation_id"))
    kind: TextoCodigo = Field("video", description="Tipo de llamada (audio, video, screen_share)")
    invite_user_ids: List[TextoId] = Field([], description="IDs de usuarios invitados a la llamada")


class CallTokenOut(BaseModel):
    call_id: str = Field(..., description="ID de la llamada generada")
    livekit_url: str = Field(..., description="URL del servidor LiveKit")
    livekit_room: str = Field(..., description="Nombre de la sala LiveKit")
    livekit_token: str = Field(..., description="Token JWT para conectarse a LiveKit")
    kind: str = Field(..., description="Tipo de llamada")
    role: str = Field("participant", description="Rol del usuario en la llamada (host, participant)")


class CallSummaryOut(BaseModel):
    id: str
    conversation_id: str = Field(..., description="ID de la conversación de la llamada")
    kind: str = Field(..., description="Tipo de llamada")
    status: str = Field(..., description="Estado de la llamada")
    started_at: MomentoOpcional = Field(None, description="Marca temporal de inicio")
    ended_at: MomentoOpcional = Field(None, description="Marca temporal de fin")
    duration_seconds: int = Field(..., description="Duración total en segundos")
    is_recorded: bool = Field(..., description="Indica si la llamada fue grabada")
    has_transcript: bool = Field(..., description="Indica si hay transcripción disponible")
    has_summary: bool = Field(..., description="Indica si hay resumen IA disponible")
    summary_text: Optional[str] = Field(None, description="Resumen generado por IA")
    actions: List[dict] = Field([], description="Acciones derivadas de la llamada")
    participants: List[dict] = Field([], description="Lista de participantes de la llamada")


# ── Bots ─────────────────────────────────────────────────────────────────────
class BotOut(BaseModel):
    id: str
    kind: str = Field(..., description="Tipo de bot")
    handle: str = Field(..., description="Identificador único tipo @handle")
    display_name: str = Field(..., description="Nombre visible del bot")
    description: Optional[str] = Field(None, description="Descripción del bot")
    avatar_url: Optional[str] = Field(None, description="URL del avatar del bot")
    is_enabled: bool = Field(..., description="Indica si el bot está habilitado")


class BotMessageIn(BaseModel):
    bot_handle: TextoNombre = Field(..., description="Handle del bot al que se invoca")
    conversation_id: str = Field(..., description="ID de la conversación donde se invoca", max_length=largo_de_columna("collaboration_slash_command_logs.conversation_id"))
    args: TextoLargo = Field("", description="Argumentos pasados al bot")


# ── Slash command ────────────────────────────────────────────────────────────
class SlashCommandIn(BaseModel):
    conversation_id: str = Field(..., description="ID de la conversación donde se ejecuta el comando", max_length=largo_de_columna("collaboration_slash_command_logs.conversation_id"))
    command: str = Field(..., description="Nombre del comando slash (sin la barra)", max_length=largo_de_columna("collaboration_slash_command_logs.command"))
    args: TextoLargo = Field("", description="Argumentos pasados al comando")


class SlashCommandOut(BaseModel):
    command: str = Field(..., description="Comando ejecutado")
    success: bool = Field(..., description="Indica si la ejecución fue exitosa")
    response: dict = Field({}, description="Respuesta estructurada del comando")


# ── Integrations / Webhooks ──────────────────────────────────────────────────
class IntegrationCreate(BaseModel):
    kind: TextoCodigo = Field(..., description="Tipo de integración (slack, teams, jira, etc.)")
    name: str = Field(..., description="Nombre descriptivo de la integración", max_length=largo_de_columna("collaboration_integrations.name"))
    config: dict = Field({}, description="Configuración específica de la integración")


class IntegrationOut(BaseModel):
    id: str
    kind: str = Field(..., description="Tipo de integración")
    name: str = Field(..., description="Nombre descriptivo")
    is_enabled: bool = Field(..., description="Indica si la integración está habilitada")
    config: dict = Field(..., description="Configuración asociada")
    created_at: datetime


class WebhookCreate(BaseModel):
    direction: str = Field("incoming", description="Dirección del webhook (incoming, outgoing)", max_length=largo_de_columna("webhooks_entrantes.direction"))
    name: str = Field(..., description="Nombre descriptivo del webhook", max_length=largo_de_columna("webhooks.name"))
    url: UrlHttpOpcional = Field(None, description="URL destino para webhooks salientes", max_length=largo_de_columna("webhooks.url"))
    target_channel_id: Optional[str] = Field(None, description="ID del canal destino para webhooks entrantes", max_length=largo_de_columna("webhooks_entrantes.target_channel_id"))
    events: List[TextoCodigo] = Field([], description="Eventos a los que se suscribe el webhook")


class IntegrationUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, description="Nombre descriptivo", max_length=largo_de_columna("collaboration_integrations.name"))
    is_enabled: Optional[bool] = Field(None, description="Activa o apaga la integración sin borrarla")


class WebhookUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, description="Nombre descriptivo", max_length=largo_de_columna("webhooks.name"))
    target_channel_id: Optional[str] = Field(None, description="Canal donde publica", max_length=largo_de_columna("webhooks_entrantes.target_channel_id"))
    is_active: Optional[bool] = Field(None, description="Activa o apaga el webhook sin borrarlo")


class WebhookOut(BaseModel):
    id: str
    direction: str = Field(..., description="Dirección del webhook")
    name: str = Field(..., description="Nombre descriptivo")
    url: Optional[str] = Field(None, description="URL destino del webhook")
    secret_token: str = Field(..., description="Token secreto para firmar las peticiones")
    target_channel_id: Optional[str] = Field(None, description="Canal destino para webhooks entrantes")
    events: List[str] = Field([], description="Eventos a los que se suscribe")
    is_active: bool = Field(..., description="Indica si el webhook está activo")
    last_called_at: MomentoOpcional = Field(None, description="Marca temporal de la última invocación")
    failure_count: int = Field(0, description="Número de fallos consecutivos")


# ── Compliance ───────────────────────────────────────────────────────────────
class RetentionPolicyIn(BaseModel):
    name: str = Field(..., description="Nombre de la política de retención", max_length=largo_de_columna("collaboration_retention_policies.name"))
    scope: str = Field("workspace", description="Ámbito de aplicación (workspace, team, channel)", max_length=largo_de_columna("collaboration_retention_policies.scope"))
    target_id: Optional[str] = Field(None, description="ID del objetivo al que aplica la política", max_length=largo_de_columna("collaboration_retention_policies.target_id"))
    # 19-11-2026: sin valor, el de la empresa (`CHAT_RETENTION_PROPOSED_MONTHS`, 24 por defecto).
    retention_months: Optional[int] = Field(None, description="Meses de retención antes de purgar (sin valor: el propuesto por la empresa)")
    apply_to: str = Field("all", description="Tipo de contenido afectado (all, messages, files)", max_length=largo_de_columna("collaboration_retention_policies.apply_to"))


class RetentionPolicyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, description="Nombre de la política", max_length=largo_de_columna("collaboration_retention_policies.name"))
    scope: Optional[str] = Field(None, pattern="^(workspace|team|channel)$", description="Ámbito (workspace, team, channel)", max_length=largo_de_columna("collaboration_retention_policies.scope"))
    target_id: Optional[str] = Field(None, description="Equipo o canal al que se aplica", max_length=largo_de_columna("collaboration_retention_policies.target_id"))
    retention_months: Optional[int] = Field(None, description="Meses de retención antes de purgar")
    apply_to: Optional[str] = Field(None, pattern="^(all|messages|attachments|calls)$", description="Contenido afectado", max_length=largo_de_columna("collaboration_retention_policies.apply_to"))
    is_active: Optional[bool] = Field(None, description="Activa o apaga la política")


class RetentionSettingsIn(BaseModel):
    """PENDIENTE 90: antes un `dict` suelto (un texto daba 500)."""
    default_months: int = Field(..., description="Meses que se guardan los mensajes sin política propia")
    max_months: int = Field(..., description="Tope de meses que puede pedir una política")


class RetentionPolicyOut(RetentionPolicyIn):
    id: str
    is_active: bool = Field(..., description="Indica si la política está activa")


class LegalHoldIn(BaseModel):
    case_reference: str = Field(..., description="Referencia del caso legal", max_length=largo_de_columna("legal_holds.case_reference"))
    description: Optional[TextoLargo] = Field(None, description="Descripción del legal hold")
    custodian_user_ids: List[TextoId] = Field([], description="Usuarios internos custodios")
    custodian_client_ids: List[TextoId] = Field([], description="Usuarios cliente custodios")
    channel_ids: List[TextoId] = Field([], description="Canales afectados por el legal hold")


class LegalHoldOut(LegalHoldIn):
    id: str
    started_at: datetime = Field(..., description="Marca temporal de inicio del hold")
    ended_at: MomentoOpcional = Field(None, description="Marca temporal de fin del hold")
    is_active: bool = Field(..., description="Indica si el legal hold está activo")


class EDiscoveryRequest(BaseModel):
    case_reference: Optional[TextoNombre] = Field(None, description="Referencia del caso de eDiscovery")
    user_ids: List[TextoId] = Field([], description="Usuarios a incluir en la búsqueda")
    keywords: List[TextoNombre] = Field([], description="Palabras clave de búsqueda")
    date_from: MomentoOpcional = Field(None, description="Fecha desde la que buscar")
    date_to: MomentoOpcional = Field(None, description="Fecha hasta la que buscar")
    include_attachments: bool = Field(True, description="Indica si se incluyen archivos adjuntos")


# ── Search ───────────────────────────────────────────────────────────────────
class SearchHit(BaseModel):
    kind: str = Field(..., description="Tipo de resultado (message, file, channel, user)")
    id: str = Field(..., description="ID del resultado encontrado")
    title: Optional[str] = Field(None, description="Título o nombre del resultado")
    snippet: Optional[str] = Field(None, description="Fragmento con la coincidencia destacada")
    conversation_id: Optional[str] = Field(None, description="ID de la conversación si aplica")
    sent_at: MomentoOpcional = Field(None, description="Marca temporal del recurso")
    score: float = Field(0.0, description="Puntuación de relevancia del resultado")
    extra: dict = Field({}, description="Metadatos extra del resultado")


class SearchResponse(BaseModel):
    hits: List[SearchHit] = Field(..., description="Lista de coincidencias encontradas")
    total: int = Field(..., description="Total de coincidencias")


# ── WebSocket events ─────────────────────────────────────────────────────────
# ── Audit ────────────────────────────────────────────────────────────────────
class AuditEventOut(BaseModel):
    id: str
    actor_user_id: Optional[str] = Field(None, description="ID del usuario que realizó la acción")
    action: str = Field(..., description="Acción auditada")
    entity_type: str = Field(..., description="Tipo de entidad afectada")
    entity_id: Optional[str] = Field(None, description="ID de la entidad afectada")
    # Sin ids a la vista (30-11-2026): lo que la pantalla pinta en lugar de los ids.
    entity_label: Optional[str] = Field(None, description="Nombre legible de la entidad (canal, equipo, grupo, adjunto…)")
    actor_name: Optional[str] = Field(None, description="Nombre de la persona que realizó la acción")
    payload: dict = Field({}, description="Información detallada de la acción")
    created_at: datetime
