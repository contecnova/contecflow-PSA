"""
Time Tracking Schemas.
Support for timers, retroactive blocking, and alerts.
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, date
from app.core.topes_de_texto import TextoLargo, largo_de_columna
from app.schemas._fechas import MomentoOpcional


# ── Timer Schemas ──────────────────────────────────────────────────────────

class TimerSessionOut(BaseModel):
    id: str
    user_id: str = Field(..., description="ID del usuario propietario del timer")
    task_id: Optional[str] = Field(None, description="ID de la tarea asociada al timer")
    task_name: Optional[str] = Field(None, description="Nombre de la tarea asociada")
    project_id: str = Field(..., description="ID del proyecto asociado al timer")
    project_name: Optional[str] = Field(None, description="Nombre del proyecto asociado")
    started_at: datetime = Field(..., description="Marca temporal de inicio del timer")
    paused_at: MomentoOpcional = Field(None, description="Marca temporal de pausa actual")
    paused_duration_secs: int = Field(..., description="Total de segundos acumulados en pausa")
    ended_at: MomentoOpcional = Field(None, description="Marca temporal de fin del timer")
    total_elapsed_seconds: Optional[int] = Field(None, description="Segundos transcurridos efectivos calculados")

    class Config:
        from_attributes = True


class TimerStartPayload(BaseModel):
    task_id: Optional[str] = Field(None, description="ID de la tarea para la que se inicia el timer", max_length=largo_de_columna("timer_sessions.task_id"))
    project_id: str = Field(..., description="ID del proyecto para el que se inicia el timer", max_length=largo_de_columna("timer_sessions.project_id"))


class TimerStopPayload(BaseModel):
    description: Optional[TextoLargo] = Field(None, description="Descripción del trabajo realizado durante el timer")
    is_billable: Optional[bool] = Field(None, description="Si son facturables. Sin indicarlo: lo que diga el proyecto")
    task_id: Optional[str] = Field(None, description="ID de la tarea final a la que imputar el tiempo", max_length=largo_de_columna("imputations.task_id"))
    force_duplicate: bool = Field(False, description="Fuerza la creación aunque ya exista una imputación similar")
    # M31 (auditoría 22-11-2026): un cronómetro olvidado se para indicando las horas reales.
    hours: Optional[float] = Field(None, gt=0, le=24, description="Horas reales a imputar (como mucho, las medidas)")


# ── Imputation Alert Schemas ───────────────────────────────────────────────

class ImputationAlertOut(BaseModel):
    id: str
    user_id: str = Field(..., description="ID del usuario al que se notifica la alerta")
    alert_date: date = Field(..., description="Fecha a la que hace referencia la alerta")
    alert_type: str = Field(..., description="Tipo de alerta de imputación")
    created_at: datetime
    dismissed_at: MomentoOpcional = Field(None, description="Marca temporal en que el usuario descartó la alerta")

    class Config:
        from_attributes = True


# ── Imputation Snapshot Schemas ────────────────────────────────────────────

# ── Lockout Status Schemas ─────────────────────────────────────────────────

class LockoutStatusOut(BaseModel):
    lockout_days: int = Field(..., description="Días retroactivos permitidos para imputar")
    current_date: date = Field(..., description="Fecha actual de referencia")
    lockout_cutoff_date: date = Field(..., description="Fecha de corte a partir de la cual se bloquean imputaciones")
    locked_date_ranges: list = Field(..., description="Rangos de fechas bloqueadas (anteriores al cutoff)")
    editable_date_ranges: list = Field(..., description="Rangos de fechas editables (posteriores al cutoff)")

