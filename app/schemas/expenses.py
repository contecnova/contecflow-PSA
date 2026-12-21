from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

from app.core.config import settings
from app.schemas._enlaces import EnlaceSeguro  # auditoría 22-11-2026: solo http(s)
from app.core.topes_de_texto import TextoCodigo, TextoLargo, largo_de_columna
from app.schemas._dinero import Dinero
from app.schemas._fechas import FechaOpcional


def _vacio_es_ninguno(v):
    """Un selector «Sin proyecto» envía "": es «ninguno», no un id (si no, la clave ajena da 500)."""
    return None if isinstance(v, str) and not v.strip() else v


def _pais_en_mayusculas(v):
    return v.upper() if isinstance(v, str) else v


def _importe_positivo(v, info: ValidationInfo):
    """PENDIENTE 94: un gasto con importe negativo o cero se aceptaba (no hay abonos de gastos: lo que se devuelve
    es otro flujo). El importe debe ser mayor que 0, salvo con kilómetros, donde el formulario manda 0 y el
    servidor lo calcula (`gastos_avanzados`). Error del tipo estándar `greater_than` → «mayor_que» traducido
    en los 3 idiomas de operador (`app/core/validacion.py`); `km` va antes que `amount` para estar en `info.data`."""
    if v is None or v > 0 or (v == 0 and info.data.get("km")):
        return v
    raise PydanticCustomError("greater_than", "Input should be greater than {gt}", {"gt": 0})


class ExpenseIn(BaseModel):
    user_id: Optional[str] = Field(None, description="ID del usuario propietario del gasto", max_length=largo_de_columna("expenses.user_id"))
    project_id: Optional[str] = Field(None, description="ID del proyecto al que se imputa el gasto", max_length=largo_de_columna("expenses.project_id"))
    category: Optional[str] = Field(None, description="Categoría del gasto", max_length=largo_de_columna("expenses.category"))
    km: Optional[float] = Field(None, gt=0, description="Kilómetros: con ellos el importe lo calcula el servidor")
    amount: Optional[Dinero] = Field(None, description="Importe del gasto")
    currency: Optional[str] = Field(None, description="Moneda en formato ISO 4217", max_length=largo_de_columna("expenses.currency"))
    expense_date: FechaOpcional = Field(None, description="Fecha en la que se produjo el gasto")
    description: Optional[str] = Field(None, description="Descripción breve del gasto", max_length=largo_de_columna("expenses.description"))
    notes: Optional[TextoLargo] = Field(None, description="Notas internas adicionales")
    country: Optional[str] = Field(None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$",
                                   description="País donde se hizo el gasto (ISO 3166-1 alfa-2)")
    city: Optional[str] = Field(None, max_length=120, description="Ciudad donde se hizo el gasto")
    attendees: Optional[int] = Field(None, ge=1, le=1000, description="Asistentes (comidas; incluye a quien paga)")
    trip: Optional[str] = Field(None, max_length=120, description="Viaje al que pertenece el gasto")
    receipt_url: EnlaceSeguro = Field(None, description="URL del justificante adjunto", max_length=largo_de_columna("expenses.receipt_url"))
    status: Optional[TextoCodigo] = Field(None, description="Estado del gasto (draft, submitted, approved, rejected)")
    is_billable: Optional[bool] = Field(None, description="Indica si el gasto es facturable al cliente")

    _sin_vacios = field_validator("project_id", "contract_id", "country", "city", "trip", mode="before",
                                  check_fields=False)(_vacio_es_ninguno)
    _pais = field_validator("country", check_fields=False)(_pais_en_mayusculas)
    _importe = field_validator("amount")(_importe_positivo)


class ExpenseCreate(BaseModel):
    project_id: Optional[str] = Field(None, description="ID del proyecto asociado al gasto", max_length=largo_de_columna("expenses.project_id"))
    contract_id: Optional[str] = Field(None, description="ID del contrato asociado al gasto", max_length=largo_de_columna("expenses.contract_id"))
    category: str = Field(..., description="Categoría del gasto", max_length=largo_de_columna("expenses.category"))
    description: str = Field(..., description="Descripción breve del gasto", max_length=largo_de_columna("expenses.description"))
    km: Optional[float] = Field(None, gt=0, description="Kilómetros: con ellos el importe lo calcula el servidor")
    amount: Dinero = Field(..., description="Importe del gasto")
    currency: str = Field(settings.DEFAULT_CURRENCY, description="Moneda en formato ISO 4217", max_length=largo_de_columna("expenses.currency"))
    expense_date: date = Field(..., description="Fecha en la que se produjo el gasto")
    is_billable: bool = Field(True, description="Indica si el gasto es facturable al cliente")
    receipt_name: Optional[str] = Field(None, description="Nombre del archivo de justificante", max_length=largo_de_columna("expenses.receipt_name"))
    notes: Optional[TextoLargo] = Field(None, description="Notas internas adicionales")
    country: Optional[str] = Field(None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$",
                                   description="País donde se hizo el gasto (ISO 3166-1 alfa-2)")
    city: Optional[str] = Field(None, max_length=120, description="Ciudad donde se hizo el gasto")
    attendees: Optional[int] = Field(None, ge=1, le=1000, description="Asistentes (comidas; incluye a quien paga)")
    trip: Optional[str] = Field(None, max_length=120, description="Viaje al que pertenece el gasto")

    _sin_vacios = field_validator("project_id", "contract_id", "country", "city", "trip", mode="before",
                                  check_fields=False)(_vacio_es_ninguno)
    _pais = field_validator("country", check_fields=False)(_pais_en_mayusculas)
    _importe = field_validator("amount")(_importe_positivo)


class ExpenseUpdate(BaseModel):
    category: Optional[str] = Field(None, description="Nueva categoría del gasto", max_length=largo_de_columna("expenses.category"))
    description: Optional[str] = Field(None, description="Nueva descripción del gasto", max_length=largo_de_columna("expenses.description"))
    km: Optional[float] = Field(None, gt=0, description="Kilómetros: con ellos el importe lo calcula el servidor")
    amount: Optional[Dinero] = Field(None, description="Nuevo importe del gasto")
    expense_date: FechaOpcional = Field(None, description="Nueva fecha del gasto")
    is_billable: Optional[bool] = Field(None, description="Actualiza si es facturable al cliente")
    notes: Optional[TextoLargo] = Field(None, description="Nuevas notas internas")
    country: Optional[str] = Field(None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$",
                                   description="País donde se hizo el gasto (ISO 3166-1 alfa-2)")
    city: Optional[str] = Field(None, max_length=120, description="Ciudad donde se hizo el gasto")
    attendees: Optional[int] = Field(None, ge=1, le=1000, description="Asistentes (comidas; incluye a quien paga)")
    trip: Optional[str] = Field(None, max_length=120, description="Viaje al que pertenece el gasto")

    _sin_vacios = field_validator("country", "city", "trip", mode="before")(_vacio_es_ninguno)
    _pais = field_validator("country")(_pais_en_mayusculas)
    _importe = field_validator("amount")(_importe_positivo)


class ExpenseReviewPayload(BaseModel):
    approved: bool = Field(..., description="Indica si el gasto se aprueba")
    rejection_reason: Optional[str] = Field(None, description="Motivo de rechazo en caso de no aprobar", max_length=largo_de_columna("expenses.rejection_reason"))
