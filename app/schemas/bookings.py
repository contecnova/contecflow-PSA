from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.topes_de_texto import TextoCodigo, largo_de_columna
from app.models.bookings import RecurringFrequency
from app.schemas._dinero import Dinero, Tarifa
from app.schemas._fechas import FechaOpcional, MomentoOpcional


class BookingCreate(BaseModel):
    user_id: str = Field(..., description="ID del usuario reservado", max_length=largo_de_columna("resource_bookings.user_id"))
    project_id: Optional[str] = Field(None, description="ID del proyecto al que se asigna la reserva", max_length=largo_de_columna("resource_bookings.project_id"))
    task_id: Optional[str] = Field(None, description="ID de la tarea concreta de la reserva", max_length=largo_de_columna("resource_bookings.task_id"))
    booking_type: TextoCodigo = Field("hard", description="Tipo de reserva (hard, soft, tentative)")
    start_date: date = Field(..., description="Fecha de inicio de la reserva")
    end_date: date = Field(..., description="Fecha de fin de la reserva")
    hours_per_day: float = Field(settings.DEFAULT_WORKING_HOURS_PER_DAY, description="Horas reservadas por día")
    note: Optional[str] = Field(None, description="Nota explicativa sobre la reserva", max_length=largo_de_columna("resource_bookings.note"))


class BookingUpdate(BaseModel):
    start_date: FechaOpcional = Field(None, description="Nueva fecha de inicio")
    end_date: FechaOpcional = Field(None, description="Nueva fecha de fin")
    hours_per_day: Optional[float] = Field(None, description="Nuevas horas diarias reservadas")
    project_id: Optional[str] = Field(None, description="Nuevo proyecto asociado", max_length=largo_de_columna("resource_bookings.project_id"))
    task_id: Optional[str] = Field(None, description="Nueva tarea asociada", max_length=largo_de_columna("resource_bookings.task_id"))
    booking_type: Optional[TextoCodigo] = Field(None, description="Nuevo tipo de reserva")
    note: Optional[str] = Field(None, description="Nueva nota de la reserva", max_length=largo_de_columna("resource_bookings.note"))


class SLAScheduleCreate(BaseModel):
    name: str = Field(..., description="Nombre del calendario SLA")
    timezone: str = Field(settings.DEFAULT_TIMEZONE, description="Zona horaria del calendario")
    is_default: bool = Field(False, description="Indica si es el calendario por defecto de la organización")
    work_days: List[int] = Field([1, 2, 3, 4, 5], description="Días laborables (1=lunes, 7=domingo)")
    work_start: Optional[str] = Field("09:00", description="Hora de inicio de la jornada (HH:MM)")
    work_end: Optional[str] = Field("17:00", description="Hora de fin de la jornada (HH:MM)")


class ApiKeyCreate(BaseModel):
    name: str = Field(..., description="Nombre descriptivo de la API key", max_length=largo_de_columna("api_keys.name"))
    scopes: List[TextoCodigo] = Field(["read"], description="Lista de scopes/permisos concedidos a la clave")
    rate_limit_per_hour: int = Field(1000, description="Límite máximo de peticiones por hora")
    rate_limit_per_day: int = Field(10000, description="Límite máximo de peticiones por día")
    expires_at: MomentoOpcional = Field(None, description="Fecha de expiración de la clave")


#: PENDIENTE 90: tope técnico del plazo de pago (diez años); más allá la fecha de vencimiento se sale del calendario.
_PLAZO_MAXIMO_DIAS = 3650


class RecurringCreate(BaseModel):
    """Alta de una factura recurrente. PENDIENTE 90: la frecuencia es el enumerado (una mal escrita da 422, no un 500 al
    guardar) y el importe, el IVA y el plazo tienen rango; la moneda la comprueba el servicio con las de la empresa."""
    name: str = Field(..., min_length=1, description="Nombre de la facturación recurrente", max_length=largo_de_columna("recurring_invoices.name"))
    project_id: Optional[str] = Field(None, description="ID del proyecto asociado", max_length=largo_de_columna("recurring_invoices.project_id"))
    contract_id: Optional[str] = Field(None, description="ID del contrato asociado", max_length=largo_de_columna("recurring_invoices.contract_id"))
    frequency: RecurringFrequency = Field(RecurringFrequency.monthly, description="Frecuencia (weekly, monthly, quarterly, annually)")
    next_date: date = Field(..., description="Próxima fecha de emisión")
    end_date: FechaOpcional = Field(None, description="Fecha de fin de la recurrencia")
    client_name: Optional[str] = Field(None, description="Nombre del cliente facturado", max_length=largo_de_columna("recurring_invoices.client_name"))
    client_email: Optional[str] = Field(None, description="Email del cliente para envío", max_length=largo_de_columna("recurring_invoices.client_email"))
    client_vat: Optional[str] = Field(None, description="NIF/VAT del cliente", max_length=largo_de_columna("recurring_invoices.client_vat"))
    amount: Dinero = Field(..., gt=0, description="Importe a facturar antes de impuestos")
    tax_rate: Tarifa = Field(settings.DEFAULT_TAX_RATE, ge=0, le=100, description="Tipo impositivo aplicado")
    currency: str = Field(settings.DEFAULT_CURRENCY, description="Moneda en formato ISO 4217", max_length=largo_de_columna("recurring_invoices.currency"))
    description: Optional[str] = Field(None, description="Descripción del concepto facturado", max_length=largo_de_columna("recurring_invoices.description"))
    payment_terms_days: int = Field(30, ge=0, le=_PLAZO_MAXIMO_DIAS, description="Plazo de pago en días")
    is_active: bool = Field(True, description="Si se emite (pausada = False)")


class RecurringUpdate(BaseModel):
    """Edición parcial (PENDIENTE 90): antes `dict` libre, así que un importe o una frecuencia mal escritos daban 500."""
    name: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("recurring_invoices.name"))
    project_id: Optional[str] = Field(None, max_length=largo_de_columna("recurring_invoices.project_id"))
    contract_id: Optional[str] = Field(None, max_length=largo_de_columna("recurring_invoices.contract_id"))
    frequency: Optional[RecurringFrequency] = None
    next_date: Optional[date] = None
    end_date: FechaOpcional = None
    client_name: Optional[str] = Field(None, max_length=largo_de_columna("recurring_invoices.client_name"))
    client_email: Optional[str] = Field(None, max_length=largo_de_columna("recurring_invoices.client_email"))
    client_vat: Optional[str] = Field(None, max_length=largo_de_columna("recurring_invoices.client_vat"))
    amount: Optional[Dinero] = Field(None, gt=0)
    tax_rate: Optional[Tarifa] = Field(None, ge=0, le=100)
    currency: Optional[str] = Field(None, max_length=largo_de_columna("recurring_invoices.currency"))
    description: Optional[str] = Field(None, max_length=largo_de_columna("recurring_invoices.description"))
    payment_terms_days: Optional[int] = Field(None, ge=0, le=_PLAZO_MAXIMO_DIAS)
    is_active: Optional[bool] = None
