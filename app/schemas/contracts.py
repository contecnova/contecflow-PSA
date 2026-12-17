from typing import Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoLargo, largo_de_columna
from app.schemas._dinero import Dinero, Tarifa
from app.schemas._fechas import FechaOpcional


class ContractIn(BaseModel):
    name: str = Field(..., description="Nombre del contrato", max_length=largo_de_columna("contracts.name"))
    project_id: str = Field(..., description="ID del proyecto asociado al contrato", max_length=largo_de_columna("contracts.project_id"))
    client_name: str = Field(..., description="Nombre del cliente", max_length=largo_de_columna("contracts.client_name"))
    client_id: Optional[str] = Field(default=None, description="Cliente de la ficha de clientes", max_length=36)
    contract_type: TextoCodigo = Field(..., description="Tipo de contrato (fixed, time_material, retainer...)")
    total_amount: Optional[Dinero] = Field(default=None, description="Importe total del contrato en euros")
    hourly_rate: Optional[Tarifa] = Field(default=None, description="Tarifa horaria aplicada en el contrato")
    hours_bag: Optional[float] = Field(default=None, description="Bolsa de horas contratadas")
    monthly_retainer: Optional[Dinero] = Field(default=None, description="Cuota mensual del retainer en euros")
    start_date: FechaOpcional = Field(default=None, description="Fecha de inicio del contrato")
    end_date: FechaOpcional = Field(default=None, description="Fecha de fin del contrato")
    signed_date: FechaOpcional = Field(default=None, description="Fecha de firma del contrato")
    client_contact: Optional[str] = Field(default=None, description="Persona de contacto del cliente", max_length=largo_de_columna("contracts.client_contact"))
    payment_terms: Optional[str] = Field(default=None, description="Condiciones de pago acordadas", max_length=largo_de_columna("contracts.payment_terms"))
    notes: Optional[TextoLargo] = Field(default=None, description="Notas internas sobre el contrato")
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3,
                                    description="Moneda ISO 4217 de los importes; vacía = la de la empresa")


class ContractUpdate(BaseModel):
    name: Optional[str] = Field(default=None, description="Nombre del contrato", max_length=largo_de_columna("contracts.name"))
    status: Optional[TextoCodigo] = Field(default=None, description="Estado del contrato")
    client_contact: Optional[str] = Field(default=None, max_length=largo_de_columna("contracts.client_contact"))
    # Solo en borrador: un contrato vigente no cambia de cliente, de tipo ni de inicio.
    client_id: Optional[str] = Field(default=None, max_length=36)
    contract_type: Optional[TextoCodigo] = Field(default=None, pattern="^(fixed_price|time_material|retainer|hourly_bag)$")
    start_date: FechaOpcional = None
    total_amount: Optional[Dinero] = Field(default=None, description="Importe total del contrato en euros")
    hourly_rate: Optional[Tarifa] = Field(default=None, description="Tarifa horaria aplicada en el contrato")
    hours_bag: Optional[float] = Field(default=None, description="Bolsa de horas contratadas")
    monthly_retainer: Optional[Dinero] = Field(default=None, description="Cuota mensual del retainer en euros")
    end_date: FechaOpcional = Field(default=None, description="Fecha de fin del contrato")
    signed_date: FechaOpcional = Field(default=None, description="Fecha de firma del contrato")
    payment_terms: Optional[str] = Field(default=None, description="Condiciones de pago acordadas", max_length=largo_de_columna("contracts.payment_terms"))
    notes: Optional[TextoLargo] = Field(default=None, description="Notas internas sobre el contrato")
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3,
                                    description="Moneda ISO 4217 de los importes")


class WorkOrderIn(BaseModel):
    name: str = Field(..., description="Nombre de la orden de trabajo", max_length=largo_de_columna("work_orders.name"))
    amount: Optional[Dinero] = Field(default=None, description="Importe de la orden de trabajo en euros")
    hours: Optional[float] = Field(default=None, description="Horas estimadas de la orden de trabajo")
    start_date: FechaOpcional = Field(default=None, description="Fecha de inicio de la orden de trabajo")
    end_date: FechaOpcional = Field(default=None, description="Fecha de fin de la orden de trabajo")
    description: Optional[TextoLargo] = Field(default=None, description="Descripción detallada del trabajo")
