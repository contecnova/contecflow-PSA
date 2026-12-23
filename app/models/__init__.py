from app.models.user import User, UserRole, UserStatus, UserOrganizationMembership  # noqa: F401
from app.models.public_forms import PublicForm, PublicFormSubmission  # noqa: F401
from app.models.oauth_apps import OAuthApp, OAuthToken  # noqa: F401
from app.models.project import Project, ProjectPhase, ProjectType, ProjectStatus, ProjectRisk  # noqa: F401
from app.models.task import Task, TaskStatus, TaskPriority  # noqa: F401
from app.models.imputation import Imputation, TimerSession, ImputationAlert  # noqa: F401
# PENDIENTE 79 (pieza 2, migración 371): resumen mensual de imputaciones, derivado (docs/RENDIMIENTO.md)
from app.models.resumen_de_imputaciones import ResumenImputacionMes, ResumenImputacionTotal, ResumenImputacionEstado  # noqa: F401
# PENDIENTE 147 (migración 385): respuestas precalculadas de cumplimiento, presupuestos y rentabilidad, derivadas
from app.models.resumenes_precalculados import ResumenPrecalculado  # noqa: F401
from app.models.alert import Alert  # noqa: F401
# Bandeja común de avisos y alertas (D-28 resto, rev. 252, 01-12-2026): `notifications` con `canal`
from app.models.avisos import Aviso  # noqa: F401
from app.models.settings import AppSetting, Area, CustomClientIndustry, CustomExpenseCategory, CustomProjectType, CustomProjectStatus, CustomSupplierBillingUnit, CustomSupplierServiceType, Department, Holiday  # noqa: F401
from app.models.financial import Timesheet, CapacityPlan, ProjectMilestone, TimesheetStatus  # noqa: F401
from app.models.sprints import Sprint, SprintTask, SprintStatus  # noqa: F401
from app.models.pipeline import Opportunity, OpportunityActivity, OpportunityStage, Contract, WorkOrder, ContractType, ContractStatus, Risk, RiskProbability, RiskImpact, RiskStatus, PipelineStageConfig  # noqa: F401
from app.models.resources import Skill, UserSkill, SkillLevel, SkillCategory, Absence, AbsenceType, AbsenceStatus, ChangeRequest, ChangeRequestStatus, ChangeRequestImpact, Deliverable, DeliverableStatus, ResourceAlert, ResourceAlertType, ResourceUtilizationSnapshot  # noqa: F401
from app.models.advanced_config import CustomRole, ProjectTemplate, TemplatePhase, TemplateTask, TemplateTaskDependency, TemplateRisk, TemplateDeliverable, AlertConfig, RateTable, RateEntry, UserVacationBalance, Office, NumberingSequence, CustomField, CustomFieldValue  # noqa: F401
from app.models.client_portal import ClientUser, ClientSession, FeatureRequest, FeatureRequestStatus, FeatureRequestPriority, UATSession, UATTestCase, UATIssue, UATStatus, ClientMessage, ClientSurvey  # noqa: F401
from app.models.portal_conversations import (  # noqa: F401
    PortalConversationPolicy,
    PortalConversation, PortalConversationStatus, PortalConversationAssignmentMode,
    PortalConversationParticipant, PortalConversationParticipantType, PortalConversationRole,
    PortalConversationMessage, PortalConversationMessageType,
    PortalConversationClassification, PortalConversationGRCStatus, PortalConversationSource,
    # Migracion 209: chat del portal completo.
    PortalConversationMessageVersion,
    PortalConversationReaction, PortalConversationCall,
)
from app.models.service_desk import ServiceCategory, ServiceItem, SLAPolicy, ConfigurationItem, CIType, CIStatus, AgentGroup, AgentGroupMember, Ticket, TicketType, TicketStatus, TicketPriority, TicketUrgency, TicketImpact, SupportLevel, SLAStatus, TicketComment, TicketTimeLog, Problem, ProblemStatus, KBArticle, KBArticleVersion, KBStatus, Announcement, AutonomousPlaybook, AutonomousPlaybookExecution, ITSMMetricSnapshot, ComplianceReport  # noqa: F401

from app.models.clients import Client, ClientStatus, ClientIndustry, ClientContact, ClientContactRole, ClientPortalConfig, ClientLicenseLink, ClientContractLink  # noqa: F401
from app.models.alm import (  # noqa: F401
    ALMCostCenter, ALMContract, ALMLicense, ALMAsset,
    ALMAsignacion, ALMActa, ALMPicoConcurrencia, ALMRenovacion, ALMFacturaProveedor,
)
from app.models.enterprise import (  # noqa: F401
    AuditLog, ProjectPermission, Webhook, WebhookDelivery, SSOConfig,
    Notification, Subcontractor, SubcontractorRate, SubcontractorAssignment,
    SubcontractorWorker,
    SubcontractorInvoice, SubcontractorTimeLog, RevenueForecast,
)
from app.models.billing_reports import (  # noqa: F401
    SLABreachLog, AutomationWorkflow, WorkflowStep, WorkflowExecution,
    ImportJob, Invoice, InvoiceLine, ReportDefinition, ScheduledReport,
    ApprovalWorkflow, ApprovalStep, ApprovalRequest, ApprovalDecision,
    RolePermission, SodRule, SodViolation,
)
from app.models.bookings import (  # noqa: F401
    TaskDependency, ResourceBooking, ExchangeRate,
    ApiKey, RecurringInvoice,
    WorkflowQueueItem,
)
from app.models.mfa import (  # noqa: F401 — Organization required for User.organization relationship
    Organization, MFABackupCode, SlackConfig, SlackNotificationLog,
    Budget, BudgetLine, BudgetCampaign, BudgetTemplate, BudgetCommitment, BudgetClose, BudgetVarianceNote, BudgetTransfer, AITaskEstimate, AITicketTriage,
    ScenarioModel, ScenarioProject, PDFExportJob,
    WebAuthnCredential, MFAChallenge,
)
from app.models.ai_chat import (  # noqa: F401
    AIConversation, AIMessage, AIAgentExecution, AIAgentStep,
    AIPrediction, AIGovernanceConfig, AIActionLog,
    AIMeeting, AIMeetingAction, AIContract, AIContractClause,
    AIVoiceCommand, AIClientChatSession, AIClientChatMessage,  # AIKBArticle: fusionada en KBArticle (F4)
)
from app.models.custom_fields import (  # noqa: F401
    WorkflowState, WorkflowTransition,
)
from app.models.epics import (  # noqa: F401
    WikiSpace, WikiPage, WikiVersion, WikiTemplate,
    Epic, EpicTask, EpicDependency, SavedFilter, TaskStateSnapshot,
    Mention, ThreadedComment,
)
from app.models.white_label import OrgBranding  # noqa: F401
from app.models.marketplace import (  # noqa: F401
    GanttBaseline, GanttBaselineTask,
    IntegrationConnector, IntegrationInstance,
    TemplateDocument, TemplateRole,
)
from app.models.issue_types import (  # noqa: F401
    IssueType, IssueTypeField, EpicDependencyMeta, FTSEntry,
)
from app.models.cmdb import (  # noqa: F401
    KanbanConfig, KanbanColumn, SprintPlan, SprintPlanTask,
    SLACalendar, V21SLAHoliday,
    CMDBDiscoveryProvider, CMDBDiscoveryJob,
)
from app.models.okrs import Objective, KeyResult, KRCheckin  # noqa: F401
from app.models.performance import (  # noqa: F401
    ReviewCycle, PerformanceReview, QuestionKind,
    ReviewCycleStatus, ReviewStatus,
    Review360Campaign, Review360CampaignStatus,
    DevelopmentPlan, DevGoal, DevPlanStatus, DevGoalStatus,
)
from app.models.training import Course, CourseEnrollment, Certification  # noqa: F401
from app.models.documents import (  # noqa: F401
    Document, DocumentVersion, DocumentPermission,
    DocumentCategory, DocumentAccessLevel, ApprovalStatus,
    # Gestor documental F1 (rev. 222, 30-11-2026, docs/DOCUMENTOS.md)
    DocumentoTipo, DocumentoCarpeta, DocumentoPermisoCarpeta, DocumentoEnlace,
)
from app.models.portfolio import (  # noqa: F401
    Portfolio, PortfolioProject, PortfolioStatus,
    PortfolioCriterion, PortfolioGate, PortfolioProposal,
)
from app.models.git_integration import GitPullRequest, GitDeployment, PRStatus, DeployStatus, GitProvider  # noqa: F401
from app.models.esign import ESignEnvelope, ESignSigner, ESignProvider, ESignStatus  # noqa: F401
from app.models.nps import ClientNPS, ClientHealthSnapshot, NPSCategory  # noqa: F401
from app.models.activity import (  # noqa: F401
    ProjectHealthSnapshot,
    RecurringTask, RecurringFreqType,
    ResourceDemandForecast, VendorScore,
)
from app.models.raci import (  # noqa: F401
    RACIEntry, RACIRole,
    SprintRetroNote,
    BurnoutRiskSnapshot, BurnoutRiskLevel,
    ProjectChangelogEntry, ChangelogEntryType,
)
from app.models.sessions import UserSession  # noqa: F401
from app.models.governance import TenantPolicyPack, ComplianceEvidence, RetentionPolicy, LegalHold  # noqa: F401
# `app.models.conectores` (enlaces y carpetas del conector antiguo) retirado en la F4 del gestor documental.
from app.models.lecciones import Leccion, LeccionUso, LeccionAccion  # noqa: F401
from app.models.expenses import ExpenseAllocation  # noqa: F401
from app.models.politicas import (  # noqa: F401
    Politica, ReglaDePolitica, TablaDeReferencia, FilaDeTablaDeReferencia, EvaluacionDePolitica,
)
from app.models.ausencias import (  # noqa: F401
    TipoDeAusencia, TipoDeDocumentoDeAusencia, RequisitoDocumentalDeTipo, Turno, PatronDeTurnos, MiembroDePatron,
    AsignacionDeTurno, HuecoDeCupo, ReservaDeCupo, DocumentoDeAusencia, RequisitoDeAusencia, EventoDeAusencia,
    AccesoEspecialAusencias,
)
from app.models.horario import JornadaLaboral, AsignacionDeJornada, MovimientoDeSaldo  # noqa: F401 — rev. 180
from app.models.horas_extra import (  # noqa: F401 — rev. 184: horas extra
    ConfigDeHorasExtra, PeticionDeHorasExtra, EventoDeHorasExtra, PresupuestoDeHorasExtra,
)
from app.models.alm_uso import (  # noqa: F401  — licencias y hardware, fase 2: uso real
    ALMUsoConexion, ALMUsoSincronizacion, ALMUsoEvidencia, ALMUsoMapeo, ALMUsoDerecho, ALMUsoNivel,
    ALMUsoAjusteDecision, ALMUsoRecuperacion, ALMSoftwareNoControlado,
)
from app.models.conectores_marketplace import RegistroDeConector  # noqa: F401 — PENDIENTE 42 (migración 279)
from app.models.alm_integracion import (  # noqa: F401  — licencias y hardware, fase 4: integración
    ALMKit, ALMKitElemento, ALMPropuestaDeKit, ALMBaja, ALMDevolucion, ALMItemDeCatalogo, ALMPeticion,
)
from app.models.abac import (  # noqa: F401
    AttributeDefinition, UserAttribute, ABACPolicy,
)
from app.models.security_observability import (  # noqa: F401
    SecurityEvent, SecurityDetection, SecurityIncident,
    LoginAnomaly, SecurityMetricSnapshot,
    EventCategory, EventSeverity, IncidentStatus, KillChainStage,
)
from app.models.ai_governance import AIGuardrailPolicyModel  # noqa: F401
from app.models.exchange_rates_log import CurrencyConversionLog  # noqa: F401  — ExchangeRate already declared in bookings.py
from app.models.document_collab import DocumentCollabSnapshot  # noqa: F401
from app.models.semantic_engine import (  # noqa: F401
    SemProfile, SemEmbeddingCache, SemAssignment, SemFeedback,
    SemConfig, SemEngineMode, SemAssignmentType,
)
from app.models.ai_providers import AIProvider, AIUsageLog  # noqa: F401
from app.models.revenue import (  # noqa: F401
    RevenueContract, RevenueObligation, RevenueEntry, RevenuePeriodClose,
    ASCMethod, EntryType,
)
from app.models.ml_model import MLModel, MLPredictionLog, MLModelType  # noqa: F401
from app.models.pipeline import ProposalTemplate  # noqa: F401  — ensures Alembic detects the new table
from app.models.jira_integration import (  # noqa: F401
    JiraConfig, JiraSyncMap, JiraSyncLog, JiraFieldMap,
    JiraSyncDirection, JiraSyncStatus, JiraSyncEventType,
)
from app.models.workflow_designer import (  # noqa: F401
    WorkflowBlueprint, WorkflowBlueprintVersion, WorkflowBlueprintStatus,
    WorkflowRun, WorkflowRunStatus, WorkflowRunStep, WorkflowRunStepStatus,
)
from app.models.bpmn_process import (  # noqa: F401
    BPMNInstance, BPMNInstanceStep,
    BPMNProcess, BPMNProcessVersion, BPMNProcessStatus,
    BPMFlujoOrigen,  # migración 227: flujos de otros editores en el BPM
    FlujoMotorViejo,  # migración 239: retirada del motor viejo de M4 y M5 (FLUJOS_EN_BPM P6)
)
from app.models.user_cost import (  # noqa: F401
    CountryEmployerCost, UserCostProfile,
)
from app.models.service_desk_ai_governance import (  # noqa: F401
    SDAIEvaluationRun, SDAIDriftSnapshot,
)
from app.models.bi_collaboration import (  # noqa: F401
    DashboardComment, DashboardVersion, DashboardShare,  # D-28: DashboardNotification → `notifications`
)
from app.models.cab import (  # noqa: F401
    VotoDeComite, MaintenanceWindow, ChangeRequestWindow,
    EmailTemplate, EmailLog,
    GDPRRequest, RgpdLimitacion, IntegrationConfig, CommitLink,
    CalendarEvent,
    DashboardWidget, OnboardingState, ProjectRiskScore,
)
from app.models.webhooks_entrantes import WebhookEntrante, WebhookEntranteRecepcion  # noqa: F401  (D-17)
from app.models.automations import AutomationRule, AutomationExecution, AutomationEvent  # noqa: F401
from app.models.expenses import Expense  # noqa: F401
from app.models.collaboration import (  # noqa: F401
    ConversationKind, ChannelType, TeamRole, ChannelRole,
    MessageType, MessageStatus, ReactionEmoji,
    CallKind, CallStatus, PresenceStatus,
    NotificationKind, ModerationVerdict,
    IntegrationKind, BotKind,
    CollaborationWorkspace, CollaborationTeam, CollaborationTeamMember,
    CollaborationConversation,
    CollaborationChannel, CollaborationChannelMember,
    CollaborationDirectConversation, CollaborationGroupConversation,
    CollaborationConversationMember,
    CollaborationMessage, CollaborationMessageVersion, CollaborationThread,
    CollaborationReaction, CollaborationMention, CollaborationRead,
    CollaborationCall, CollaborationCallParticipant,
    CollaborationRecording, CollaborationTranscript,
    CollaborationNotification, CollaborationPresenceState,
    CollaborationIntegration, CollaborationBotApp,
    CollaborationModerationCase, CollaborationRetentionPolicy,
    CollaborationLegalHold,
    CollaborationPinnedMessage, CollaborationSavedMessage,
    CollaborationDraft, CollaborationNotificationRule,
    CollaborationBotExecution, CollaborationSlashCommandLog,
    CollaborationPushSubscription,
)


# Proyectos — planificador, hub y vistas (rev. 173)
from app.models.planificacion import EvmSnapshot  # noqa: F401


# Traduccion en tiempo real (rev. 175)
from app.models.traduccion import (  # noqa: F401
    TranslationCacheEntry, MessageTranslation, TranslationGlossaryTerm, KBArticleTranslation,
    PortalContentTranslation,  # rev. 181: avisos y catalogo
)
# Proveedores y externalizacion (rev. 187)
from app.models.proveedores import (  # noqa: F401
    SupplierContract, SupplierPricingLine, SupplierService, SupplierWorkPackage, SupplierReport,
    SupplierUsageRecord, SupplierStatement, SupplierRiskAssessment, SupplierAccessGrant,
)
# Asistente de reuniones (rev. 188, 19-11-2026)
from app.models.reuniones import (  # noqa: F401
    AIMeetingParticipant, AIMeetingSegment, AIMeetingTranslation, AIMeetingAudio, AIMeetingEvent,
    AIMeetingUserPrefs,
)
# CMDB de software, composición y vulnerabilidades (rev. 190, 19-11-2026)
from app.models.cmdb_software import (  # noqa: F401
    SoftwareProduct, SoftwareVersion, SoftwareComponent, SoftwareSbomImport, SoftwareProductLicense,
    SoftwareInstance, SoftwareInstanceRelation, SoftwareConfigSnapshot, SoftwareBaseline,
    Vulnerability, VulnerabilityAffect, VulnerabilityFinding, VulnerabilityException, SoftwareConfig,
    VulnerabilitySyncRun,
)
# Índice de riesgo y gestión de vulnerabilidades (rev. 194, 22-11-2026)
from app.models.cmdb_riesgo import (  # noqa: F401
    RiskSnapshot, CompensatingControl, ExploitEvent, RiskAlertLog,
)
# Clientes internos: cargos, repartos, beneficios y adopción (rev. 193, 22-11-2026)
from app.models.clientes_internos import (  # noqa: F401
    InternalClientRole, InternalSharedCost, InternalCharge, InternalChargeLine,
    ProjectBenefit, InternalAdoptionItem,
)
# Flujo de demanda configurable (rev. 195, 22-11-2026, docs/FLUJO_DE_DEMANDA.md)
from app.models.demanda import (  # noqa: F401
    DemandRequestType, DemandFlow, DemandRequest, DemandStepState, DemandTransition,
    DemandFieldVersion, DemandComment,
)
# Políticas de cuenta (rev. 199, 23-11-2026, docs/seguridad/politicas_de_cuenta.md)
from app.models.seguridad_de_cuentas import (  # noqa: F401
    PasswordHistory, TrustedDevice, SecurityChangeRequest, AccessReviewCampaign, AccessReviewItem,
    AuditLogPurgePermit,
)
# «Mi cuaderno»: notas personales tipo OneNote (rev. 202, 23-11-2026, docs/CUADERNO.md)
from app.models.cuaderno import (  # noqa: F401
    Notebook, NotebookSection, NotebookPage, NotebookShare, NotebookItem, NotebookLink,
    NotebookTemplate,
)
# «Del ticket al PR»: agente de código que propone un PR (rev. 203, 23-11-2026, docs/integraciones/TICKET_A_PR.md)
from app.models.ticket_a_pr import TicketPrRepo, TicketPrRun  # noqa: F401
# Revisión posterior a la implantación (PIR) de cambios y proyectos (rev. 206, 23-11-2026, docs/PIR.md)
from app.models.pir import PirRevision, PirAccion, PirPlantilla, PirConfiguracion  # noqa: F401
# Motor de formularios común y auditorías de todo tipo (rev. 225, 30-11-2026, docs/AUDITORIAS.md).
# Antes que Certificaciones: sus auditorías, hallazgos, CAPA y accesos son subclases de las `aud_*`.
from app.models.formularios import (  # noqa: F401
    FrmPlantilla, FrmVersion, FrmBanco, FrmSeccion, FrmPregunta, FrmEnvio,
)
from app.models.auditorias import (  # noqa: F401
    AudTipo, AudNivelLpa, AudConfiguracion, AudReglaEscalado, AudAmbito, AudPrograma, AudPlan, AudAuditoria,
    AudRespuesta, AudEvidencia, AudHallazgo, AudAccion, AudEscalado, AudAcceso,
)
# Certificaciones y cumplimiento continuo (rev. 212, 24-11-2026, docs/CERTIFICACIONES.md)
from app.models.certificaciones import (  # noqa: F401
    CertMarco, CertControl, CertCorrespondencia, CertConfiguracion, CertPrograma, CertAplicabilidad,
    CertControlTarea, CertPrueba, CertEvidencia, CertEntidad, CertAuditor, CertAcceso,
    CertAuditoria, CertHallazgo, CertAccion, CertCertificado, CertIncidente, CertComunicacion, CertProveedor,
    CertPaquete,
)
# Grabación con consentimiento de las llamadas con clientes del portal (rev. 214, 24-11-2026,
# docs/portal/CHAT_DEL_PORTAL.md §11)
from app.models.grabacion_con_clientes import PortalCallRecordingConsent, PortalCallServerRecording  # noqa: F401
# Motor analítico: capa semántica, métricas, preguntas y recibos (rev. 215, 29-11-2026, docs/MOTOR_ANALITICO.md)
from app.models.analitica import (  # noqa: F401
    AnaliticaEntidad, AnaliticaColumna, AnaliticaRelacion, AnaliticaGlosario, AnaliticaMetrica,
    AnaliticaConversacion, AnaliticaPregunta, AnaliticaRecibo, AnaliticaEjemplo, AnaliticaValoracion,
)

# Cierres del aislamiento entre empresas: vínculos de bot, verificación de identificadores,
# enlaces de estado y tokens de BI embebido (rev. 217, 29-11-2026, docs/seguridad/multitenant.md §6)
from app.models.cierres_multitenant import (  # noqa: F401
    VinculoDeBot, CodigoDeVerificacion, IdentificadorVerificado, EnlaceDeEstadoDeProyecto, BiEmbedToken,
)
# Superadmin con empresa elegida y registro agregado de sus lecturas (rev. 220, 30-11-2026,
# docs/seguridad/multitenant.md §5.1)
from app.models.acceso_de_superadmin import AccesoDeSuperadmin, LecturaDeSuperadmin  # noqa: F401
# IP de las consultas de los externos por enlace, fuera de la cadena de auditoría (rev. 260, 01-12-2026,
# docs/seguridad/ip_de_accesos_externos.md)
from app.models.ip_de_accesos_externos import IpDeAccesoExterno  # noqa: F401
# Etiquetas comunes: privadas, catálogo de espacio y libres (D-26, rev. 244, 01-12-2026)
from app.models.etiquetas import Etiqueta, EtiquetaEnlace  # noqa: F401
# Índice de conocimiento común y preguntas con cita (F2 del gestor documental, rev. 224,
# 30-11-2026, docs/DOCUMENTOS.md §15-§24)
from app.models.conocimiento import (  # noqa: F401
    ConocimientoFragmento, ConocimientoIndexado, ConocimientoPregunta, DocumentoTranscripcion,
)
# Almacenamiento S3 por empresa (PENDIENTE 52, migración 284, docs/ALMACENAMIENTO.md)
from app.models.almacen import AlmacenDeEmpresa, MigracionDeAlmacen  # noqa: F401

# Listeners de sesión que dependen de modelos (viven en app/db). Se registran aquí,
# con todos los modelos ya cargados, y no desde el propio modelo: un modelo no
# importa servicios ni cierra el ciclo modelo -> app/db -> modelo (prueba global 23-11-2026).
# - Rev. 199: desactivar a un usuario revoca sus sesiones y dispositivos de confianza.
# - Rev. 202: la baja de una persona aplica la política de sus cuadernos, y al borrar
#   páginas o adjuntos del cuaderno se borran sus ficheros e instantáneas tras confirmar.
# - D-27 (01-12-2026, migración 257): los adjuntos de los módulos son documentos del gestor con módulo;
#   al borrar una ficha dueña se borran sus documentos y, al confirmar, sus ficheros (sustituye a
#   `portal_chat_borrado`, que hacía lo segundo solo para los chats del portal y en vivo).
from app.db import adjuntos_de_modulo as _adjuntos_de_modulo
from app.db import cuaderno_baja as _cuaderno_baja
from app.db import cuaderno_borrado as _cuaderno_borrado
from app.db import revocar_al_desactivar as _revocar_al_desactivar
# - Migración 227: al confirmar un cambio en una definición de flujo (aprobaciones, automatizaciones,
#   demanda, estados, diseñador, políticas, ciclos de ticket) se sincroniza su proceso en el BPM.
from app.db import flujos_en_bpm as _flujos_en_bpm
# - Auditorías F1 (30-11-2026, docs/AUDITORIAS.md §10.4): una versión de formulario publicada no se
#   toca (filas de secciones y preguntas, huella, número), venga de donde venga el cambio.
from app.db import formularios_congelados as _formularios_congelados
# - D-16 resto completo (01-12-2026, migración 258): al borrar una conexión (o un ajuste JSON con
#   secretos) se borran sus secretos del almacén común en la misma transacción.
from app.db import secretos_de_conexiones as _secretos_de_conexiones
# - PENDIENTE 54 (09-12-2026, migración 289): nada se crea, cambia ni borra en un periodo cerrado
#   (imputaciones, gastos, facturas y sus líneas), venga de donde venga.
from app.db import periodos_cerrados as _periodos_cerrados
# - PENDIENTE 79 (13-12-2026, migración 371): el resumen mensual de imputaciones se rehace al escribir una imputación
#   de un mes ya resumido, y un tipo de cambio con fecha pasada marca su conversión para rehacer.
from app.db import resumen_de_imputaciones as _resumen_de_imputaciones
from app.core import cache_hasta_que_cambie as _cache_hasta_que_cambie

_revocar_al_desactivar.registrar()
_cuaderno_baja.registrar()
_cuaderno_borrado.registrar()
_adjuntos_de_modulo.registrar()
_flujos_en_bpm.registrar()
_formularios_congelados.registrar()
_secretos_de_conexiones.registrar()
_periodos_cerrados.registrar()
_resumen_de_imputaciones.registrar()
_cache_hasta_que_cambie.registrar()
# PENDIENTE 54 (09-12-2026, migración 288): elevación temporal (JIT), catálogo de clasificación y claves de cifrado.
from app.models.pam import ElevacionDePrivilegios  # noqa: F401
from app.models.clasificacion import NivelDeClasificacion  # noqa: F401
from app.models.claves_de_cifrado import ClaveDeCifrado  # noqa: F401
# PENDIENTE 54 (09-12-2026, migración 289): cierre de periodos común y zonas y conductos de la CMDB (IEC 62443-3-2).
from app.models.cierre_de_periodos import PeriodoCerrado, ReaperturaDePeriodo  # noqa: F401
from app.models.cmdb_zonas import ZonaDeSeguridad, ConductoDeSeguridad  # noqa: F401
# PENDIENTE 75 (13-12-2026, migración 313): contecflow para FDE (docs/FDE.md).
from app.models.fde import (  # noqa: F401
    ActivoReutilizable, ActivoUso, AsignacionFde, ClienteDespliegue, EstanciaEnCliente, IncorporacionFuente,
    NecesidadDeProducto, NecesidadPeticion, ValorMedicion, ValorResultado,
)
# PENDIENTE 76 (13-12-2026, migración 330): portal de valor del cliente, bloques 1-4 (docs/portal/PORTAL_DE_VALOR.md).
from app.models.portal_valor import (  # noqa: F401
    AprobacionDelCliente, DestinatarioDeInforme, InformeEjecutivo, PagoDelPortal, VotoDelPortal,
)
# PENDIENTE 74 (13-12-2026, migración 350): cobros de facturas y pagos a proveedores (docs/FACTURACION_COBROS.md).
from app.models.cobros import Cobro, Pago  # noqa: F401
# PENDIENTE 76 (13-12-2026, migración 340): portal del cliente, bloques 5-7 (docs/portal/PORTAL_SERVICIO.md y
# docs/portal/FORMACION_DEL_PORTAL.md): alertas con acuses, formación del portal y autoservicio.
from app.models.portal_alertas import AcuseDeAlerta, AlertaDelPortal  # noqa: F401
from app.models.portal_formacion import AsignacionDeFormacion, ReglaDeFormacion  # noqa: F401
from app.models.portal_autoservicio import (  # noqa: F401
    ClaveApiDelCliente, ComentarioDeDocumento, IntegracionDelCliente, PapelDelPortal, PeticionDelPortal,
    PrimerAcceso, ReservaDelPortal, SuscripcionPushDelPortal,
)

# Escuchadores de sesión completos antes del primer uso (si no hay otro import de app.* a medias):
# registrar uno dentro de un evento rompe ese evento con «deque mutated during iteration».
_flujos_en_bpm.precargar()
