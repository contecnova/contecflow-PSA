from typing import Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoLargo, largo_de_columna
from app.schemas._dinero import Dinero
from app.schemas._fechas import FechaOpcional


class PortfolioIn(BaseModel):
    name: str = Field(..., description="Nombre del portfolio", max_length=largo_de_columna("portfolios.name"))
    description: Optional[TextoLargo] = Field(None, description="Descripción del portfolio")
    status: Optional[TextoCodigo] = Field("active", description="Estado del portfolio (active, archived, etc.)")
    budget_total: Optional[Dinero] = Field(None, description="Presupuesto total agregado del portfolio")
    start_date: FechaOpcional = Field(None, description="Fecha de inicio del portfolio")
    end_date: FechaOpcional = Field(None, description="Fecha de fin del portfolio")


class PortfolioProjectIn(BaseModel):
    project_id: str = Field(..., description="ID del proyecto incluido en el portfolio", max_length=largo_de_columna("portfolio_projects.project_id"))
    rag_override: Optional[str] = Field(None, description="Override manual del estado RAG del proyecto", max_length=largo_de_columna("portfolio_projects.rag_override"))
    display_order: Optional[float] = Field(0.0, description="Orden de visualización dentro del portfolio")
