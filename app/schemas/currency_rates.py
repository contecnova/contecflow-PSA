from typing import Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import largo_de_columna
from app.schemas._dinero import Tarifa
from app.schemas._fechas import FechaOpcional


class ExchangeRateCreate(BaseModel):
    from_currency: str = Field(..., description="Código ISO 4217 de la moneda origen", max_length=largo_de_columna("exchange_rates.from_currency"))
    to_currency: str = Field(..., description="Código ISO 4217 de la moneda destino", max_length=largo_de_columna("exchange_rates.to_currency"))
    rate: Tarifa = Field(..., description="Tipo de cambio aplicado de origen a destino")
    effective_date: FechaOpcional = Field(None, description="Fecha en la que entra en vigor el tipo")
    source: Optional[str] = Field("manual", description="Origen del tipo de cambio (manual, api, ecb, etc.)", max_length=largo_de_columna("exchange_rates.source"))
