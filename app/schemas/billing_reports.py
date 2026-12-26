from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings
from app.core.topes_de_texto import TextoCodigo, TextoDocumento, TextoEmail, TextoLargo, TextoNombre, largo_de_columna
from app.schemas._dinero import Dinero, Tarifa
from app.schemas._fechas import FechaOpcional, MomentoOpcional


# ── Invoice output schemas (replaces _invoice_out dict) ───────────────────────

class InvoiceLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Identificador único de la línea de factura")
    order: int = Field(..., description="Orden de la línea en la factura")
    description: str = Field(..., description="Descripción del concepto facturado")
    quantity: float = Field(..., description="Cantidad facturada")
    unit: Optional[str] = Field(default=None, description="Unidad de medida (horas, días, etc.)")
    unit_price: Dinero = Field(..., description="Precio unitario en euros")
    discount_pct: float = Field(..., description="Porcentaje de descuento aplicado")
    amount: Dinero = Field(..., description="Importe total de la línea en euros")
    source_type: Optional[str] = Field(default=None, description="Tipo de origen del concepto (imputación, milestone...)")
    source_ids: Optional[str] = Field(default=None, description="JSON con los ids de origen (imputaciones si es timesheet): la edición del borrador lo reenvía")


class RectificativaOut(BaseModel):
    id: str = Field(..., description="Identificador de la rectificativa")
    number: str = Field(..., description="Número de la rectificativa")
    status: str = Field(..., description="Estado de la rectificativa")
    total: Optional[Dinero] = Field(default=None, description="Importe (negativo)")
    issue_date: FechaOpcional = Field(default=None, description="Fecha de emisión")


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Identificador único de la factura")
    number: str = Field(..., description="Número de factura")
    project_id: Optional[str] = Field(default=None, description="ID del proyecto facturado")
    client_id: Optional[str] = Field(default=None, description="ID del cliente facturado")
    project_name: Optional[str] = Field(default=None, description="Nombre del proyecto facturado")
    project_code: Optional[str] = Field(default=None, description="Código del proyecto facturado")
    client_name: Optional[str] = Field(default=None, description="Nombre del cliente facturado")
    client_email: Optional[str] = Field(default=None, description="Email de contacto del cliente")
    client_vat: Optional[str] = Field(default=None, description="NIF/CIF del cliente")
    client_address: Optional[str] = Field(default=None, description="Dirección postal del cliente")
    subtotal: Optional[Dinero] = Field(default=None, description="Subtotal de la factura en euros")
    tax_rate: Optional[Tarifa] = Field(default=None, description="Tipo impositivo aplicado")
    tax_amount: Optional[Dinero] = Field(default=None, description="Importe de impuestos en euros")
    total: Optional[Dinero] = Field(default=None, description="Importe total de la factura en euros")
    currency: Optional[str] = Field(default=None, description="Moneda de la factura")
    issue_date: FechaOpcional = Field(default=None, description="Fecha de emisión de la factura")
    due_date: FechaOpcional = Field(default=None, description="Fecha de vencimiento de la factura")
    paid_date: FechaOpcional = Field(default=None, description="Fecha de pago de la factura")
    status: Optional[str] = Field(default=None, description="Estado de la factura")
    importe_cobrado: Optional[Dinero] = Field(default=None, description="Lo cobrado (suma de sus cobros)")
    estado_cobro: Optional[str] = Field(default=None, description="pendiente | parcial | cobrada | vencida")
    rectifica_id: Optional[str] = Field(default=None, description="Factura a la que rectifica (vacío: no es rectificativa)")
    rectifica_numero: Optional[str] = Field(default=None, description="Número de la factura a la que rectifica")
    motivo_rectificacion: Optional[str] = Field(default=None, description="Clave del motivo de la rectificación")
    volver_a_facturar: bool = Field(default=False, description="Al emitirla, horas e hitos de las líneas rectificadas enteras vuelven a estar por facturar")
    importe_rectificado: Optional[Dinero] = Field(default=None, description="Lo ya rectificado de esta factura")
    rectificable: bool = Field(default=False, description="Se puede rectificar (emitida y con importe por rectificar)")
    rectificativas: List[RectificativaOut] = Field(default=[], description="Sus rectificativas (solo en la ficha)")
    notes: Optional[str] = Field(default=None, description="Notas internas de la factura")
    po_reference: Optional[str] = Field(default=None, description="Referencia de la orden de compra del cliente")
    period_from: FechaOpcional = Field(default=None, description="Inicio del periodo facturado")
    period_to: FechaOpcional = Field(default=None, description="Fin del periodo facturado")
    lines: List[InvoiceLineOut] = Field(default=[], description="Lista de líneas de la factura")
    created_at: MomentoOpcional = Field(default=None, description="Fecha de creación de la factura")


# ── Generic ────────────────────────────────────────────────────────────────────

class OkResponse(BaseModel):
    ok: bool = Field(default=True, description="Indica que la operación se completó correctamente")


class InvoiceStatusOut(BaseModel):
    count: int = Field(..., description="Número de facturas en este estado")
    total: Dinero = Field(..., description="Importe total agregado en euros")


class InvoiceSummaryOut(BaseModel):
    by_status: Dict[str, InvoiceStatusOut] = Field(..., description="Agregación de facturas por estado")
    currency: str = Field(default_factory=lambda: settings.DEFAULT_CURRENCY, description="Moneda de los totales: la de la empresa (DEFAULT_CURRENCY)")
    total_invoiced: Dinero = Field(..., description="Importe total facturado, en `currency`")
    total_paid: Dinero = Field(..., description="Importe total cobrado, en `currency`")
    total_pending: Dinero = Field(..., description="Importe pendiente de cobro, en `currency`")
    overdue_count: int = Field(..., description="Número de facturas vencidas")
    overdue_amount: Dinero = Field(..., description="Importe vencido total, en `currency`")
    sin_tipo_de_cambio: Dict[str, Dinero] = Field(default_factory=dict,
                                                 description="Importes sin tipo de cambio a `currency`, por moneda: no se suman")


# ── Approval workflow output schemas ───────────────────────────────────────────

# ── Report / Import / ITSM output schemas ─────────────────────────────────────

class SlaTicketMiniOut(BaseModel):
    id: str
    number: Optional[str] = None
    title: str
    priority: Optional[str] = None
    status: Optional[str] = None
    assigned_to: Optional[str] = None
    sla_due: Optional[str] = None
    breach_minutes: Optional[int] = None
    remaining_minutes: Optional[int] = None
    requester: Optional[str] = None


class SlaPriorityComplianceOut(BaseModel):
    total: int
    breached: int
    compliance_pct: float


class SlaRealTimeOut(BaseModel):
    open: int
    breached: int
    at_risk_2h: int
    at_risk_4h: int
    healthy: int


class SlaHeatmapPointOut(BaseModel):
    day: int
    hour: int
    count: int


class SlaDashboardOut(BaseModel):
    real_time: SlaRealTimeOut
    breached_tickets: List[SlaTicketMiniOut] = []
    at_risk_tickets: List[SlaTicketMiniOut] = []
    compliance_by_priority: Dict[str, SlaPriorityComplianceOut] = {}
    volume_heatmap: List[SlaHeatmapPointOut] = []


class AgentPerformanceOut(BaseModel):
    user_id: str
    user_name: str
    total: int
    resolved: int
    breached: int
    total_mttr: float
    csat_sum: float
    csat_count: int
    open: int
    avg_mttr_hours: float
    avg_csat: Optional[float] = None
    sla_compliance_pct: float
    resolution_rate_pct: float


class SlaPauseResumeOut(BaseModel):
    ok: bool
    message: str
    sla_resolution_due: Optional[str] = None


class ImportJobHistoryOut(BaseModel):
    """Un trabajo del historial de importaciones (PENDIENTE 99: los de la importación desde Excel; los antiguos de
    la CSV retirada siguen con su tipo en inglés: projects, tasks, users, imputations, expenses)."""
    id: str
    entity_type: str
    filename: Optional[str] = None
    status: str
    total_rows: int
    succeeded: int
    failed_rows: int
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    #: Quién importó (su nombre; nunca su identificador).
    created_by_name: Optional[str] = None
    #: Cuántos de cada cosa se dieron de alta (clientes, contactos, personas, proyectos, tareas, activos,
    #: imputaciones, gastos) y cuántas filas ya existían.
    creados: Dict[str, int] = {}
    repetidas: int = 0
    #: Filas que no entraron: `{row, field, code, params, error}` (como mucho `IMPORTAR_ERRORES_EN_HISTORIAL`).
    errors: List[dict] = []


class WorkflowStepConfigOut(BaseModel):
    id: str
    order: int
    step_type: str
    name: Optional[str] = None
    config: Dict[str, Any] = {}
    next_step_yes: Optional[str] = None
    next_step_no: Optional[str] = None


class AutomationWorkflowOut(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    is_global: bool = False
    status: str
    trigger_type: str
    trigger_conditions: Optional[Dict[str, Any]] = None
    steps: List[WorkflowStepConfigOut] = []
    run_count: int = 0
    success_count: int = 0
    error_count: int = 0
    last_run_at: Optional[str] = None
    #: Nombres de los webhooks entrantes que lo disparan (solo en la lista; PENDIENTE 90).
    webhooks: List[str] = []


class WorkflowExecutionOut(BaseModel):
    id: str
    status: str
    current_step: int
    steps_log: List[Dict[str, Any]] = []
    error: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


class ScheduledReportOut(BaseModel):
    id: str
    name: str
    report_type: Optional[str] = None
    informe_clave: Optional[str] = None
    metric: Optional[str] = None
    frequency: str
    recipients: List[str] = []
    recipients_extra: List[str] = []
    include_pdf: bool = True
    include_narrative: bool = False
    day_of_week: Optional[int] = None
    day_of_month: Optional[int] = None
    send_hour: Optional[int] = None
    is_active: bool = True
    last_status: Optional[str] = None
    last_error: Optional[str] = None
    last_run_at: Optional[str] = None
    next_run_at: Optional[str] = None
    created_at: Optional[str] = None


class ScheduledReportCreateOut(BaseModel):
    ok: bool
    id: str


class ScheduledReportRunOut(BaseModel):
    ok: bool
    recipients: List[str] = []


class TemplateTaskOut(BaseModel):
    id: str
    title: str
    estimated_hours: Optional[float] = None
    skill_required: Optional[str] = None


class TemplatePhaseOut(BaseModel):
    id: str
    name: str
    order: int
    estimated_weeks: Optional[int] = None
    tasks: List[TemplateTaskOut] = []


class ProjectTemplateOut(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    project_type: Optional[str] = None
    estimated_weeks: Optional[int] = None
    estimated_hours: Optional[float] = None
    phases: List[TemplatePhaseOut] = []
    risk_count: int = 0
    deliverable_count: int = 0
    # Rev. 173 (plantillas unificadas)
    document_count: int = 0
    role_count: int = 0
    dependency_count: int = 0


class TemplateCreateOut(BaseModel):
    ok: bool
    id: str


class TemplateInstantiateOut(BaseModel):
    ok: bool
    project_id: str
    project_code: str
    project_name: str
    phases_created: int
    tasks_created: int


class SmartMatchQueryOut(BaseModel):
    skills: List[str] = []
    role: Optional[str] = None
    hours_needed: float
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class SmartMatchScoresOut(BaseModel):
    overall: float
    skills: float
    availability: float
    workload: float
    cost: float


class SmartMatchCandidateOut(BaseModel):
    user_id: str
    user_name: str
    role: Optional[str] = None
    department: Optional[str] = None
    job_title: Optional[str] = None
    hourly_rate: Tarifa
    weekly_capacity: float
    active_tasks: int
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    avg_skill_level: float
    availability_hours: float
    scores: SmartMatchScoresOut
    recommendation: str


class SmartMatchOut(BaseModel):
    query: SmartMatchQueryOut
    candidates: List[SmartMatchCandidateOut] = []
    total_evaluated: int
    message: str


# ── Report ─────────────────────────────────────────────────────────────────────

class InvoiceCreate(BaseModel):
    project_id: Optional[str] = Field(default=None, description="ID del proyecto a facturar", max_length=largo_de_columna("invoices.project_id"))
    contract_id: Optional[str] = Field(default=None, description="ID del contrato asociado a la factura", max_length=largo_de_columna("invoices.contract_id"))
    client_name: Optional[str] = Field(default=None, description="Nombre del cliente facturado", max_length=largo_de_columna("invoices.client_name"))
    client_address: Optional[TextoLargo] = Field(default=None, description="Dirección postal del cliente")
    client_vat: Optional[str] = Field(default=None, description="NIF/CIF del cliente", max_length=largo_de_columna("invoices.client_vat"))
    client_email: Optional[str] = Field(default=None, description="Email de contacto del cliente", max_length=largo_de_columna("invoices.client_email"))
    issue_date: date = Field(..., description="Fecha de emisión de la factura")
    due_date: FechaOpcional = Field(default=None, description="Fecha de vencimiento de la factura")
    # 18-11-2026: sin valor, el servicio pone el IVA y la moneda de la empresa (antes, los globales del entorno).
    tax_rate: Optional[Tarifa] = Field(default=None, description="Tipo impositivo aplicado; sin él, el de la empresa")
    currency: Optional[str] = Field(default=None, description="Moneda de la factura; sin ella, la del proyecto o la de la empresa", max_length=largo_de_columna("invoices.currency"))
    notes: Optional[TextoLargo] = Field(default=None, description="Notas internas de la factura")
    po_reference: Optional[str] = Field(default=None, description="Referencia de la orden de compra del cliente", max_length=largo_de_columna("invoices.po_reference"))
    period_from: FechaOpcional = Field(default=None, description="Inicio del periodo facturado")
    period_to: FechaOpcional = Field(default=None, description="Fin del periodo facturado")
    lines: List[dict] = Field(default=[], description="Líneas de la factura")


class WorkflowCreate(BaseModel):
    name: str = Field(max_length=largo_de_columna("automation_workflows.name"))
    description: Optional[str] = Field(None, max_length=largo_de_columna("automation_workflows.description"))
    project_id: Optional[str] = Field(None, max_length=largo_de_columna("automation_workflows.project_id"))
    is_global: bool = False
    trigger_type: str = Field(max_length=largo_de_columna("automation_workflows.trigger_type"))
    trigger_conditions: Optional[dict] = None
    steps: List[dict] = []


class TemplateCreate(BaseModel):
    name: TextoNombre
    description: Optional[TextoLargo] = None
    project_type: Optional[TextoCodigo] = None
    estimated_weeks: Optional[int] = None
    estimated_hours: Optional[float] = None
    phases: List[dict] = []
    risks: List[dict] = []
    deliverables: List[dict] = []
    # Rev. 173: dependencias (por clave de tarea), documentos requeridos y roles.
    dependencies: List[dict] = []
    documents: List[dict] = []
    roles: List[dict] = []


class ScheduledReportCreate(BaseModel):
    name: str = Field(max_length=largo_de_columna("scheduled_reports.name"))
    metric: Optional[str] = Field("hours_by_month", max_length=largo_de_columna("scheduled_reports.metric"))
    frequency: str = Field("weekly", max_length=largo_de_columna("scheduled_reports.frequency"))
    recipients: List[TextoEmail] = []
    include_pdf: bool = True
    filters_json: Optional[TextoDocumento] = "{}"
    # Revisión 2026-11: el alta los ignoraba; sólo los aceptaba la edición.
    report_type: Optional[str] = Field("custom", max_length=largo_de_columna("scheduled_reports.report_type"))
    include_narrative: bool = False
    day_of_week: Optional[int] = Field(None, ge=0, le=6)
    day_of_month: Optional[int] = Field(None, ge=1, le=31)
    send_hour: Optional[int] = Field(None, ge=0, le=23)
    recipients_extra: List[TextoEmail] = []
