"""Esquemas del índice de conocimiento y las preguntas con cita (F2, docs/DOCUMENTOS.md §19)."""
from typing import Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoId


class PreguntaIn(BaseModel):
    pregunta: str = Field(..., min_length=1, max_length=4000)
    documento_ids: Optional[list[TextoId]] = Field(default=None, max_length=200)
    carpeta_id: Optional[str] = Field(default=None, max_length=36)


class ReindexarIn(BaseModel):
    #: Con `documento_id`, solo ese documento; sin él, toda la empresa (por lotes, en cola).
    documento_id: Optional[str] = Field(default=None, max_length=36)
    forzar: bool = True


class ValoracionIn(BaseModel):
    """F4 (30-11-2026): +1 (útil) o -1 (no útil) a una respuesta propia, con comentario opcional."""
    valor: int = Field(..., description="1 o -1")
    comentario: Optional[str] = Field(default=None, max_length=2000)
