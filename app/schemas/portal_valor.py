"""Esquemas de entrada del portal de valor (PENDIENTE 76, docs/portal/PORTAL_DE_VALOR.md). Textos con `max_length`
(los de las columnas), dinero en `Dinero`, `extra="forbid"`. Los valores de catálogo (tipo, impacto…) los valida el
servicio contra las tuplas de `app/models/portal_valor.py`."""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas._dinero import Dinero
from app.schemas._enlaces import UrlHttpOpcional
from app.schemas._fechas import FechaOpcional

_ID = 36
_CODIGO = 30


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ── Cliente (portal) ────────────────────────────────────────────────────────────────────────────────────────────────
class DestinatarioIn(_Base):
    email: EmailStr = Field(max_length=255)
    nombre: Optional[str] = Field(default=None, max_length=255)


class DecisionIn(_Base):
    decision: Literal["aprobar", "rechazar"]
    nombre: str = Field(min_length=2, max_length=200)
    cargo: Optional[str] = Field(default=None, max_length=120)
    nota: Optional[str] = Field(default=None, max_length=4000)
    acepto: Literal[True]


class PreguntaIn(_Base):
    """Pregunta al asistente único del portal (PENDIENTE 91). El contexto sale de la conversación guardada."""
    mensaje: str = Field(min_length=1, max_length=2000)
    sesion: Optional[str] = Field(default=None, max_length=_ID)
    idioma: Optional[str] = Field(default=None, max_length=16)


class ValoracionIn(_Base):
    util: bool
    comentario: Optional[str] = Field(default=None, max_length=2000)


# ── Equipo (FDE) ────────────────────────────────────────────────────────────────────────────────────────────────────
class GenerarInformeIn(_Base):
    client_id: str = Field(max_length=_ID)
    periodo: str = Field(pattern=r"^\d{4}-\d{2}$", max_length=7)


class TextoDeInformeIn(_Base):
    texto: str = Field(min_length=1, max_length=20000)


class AprobacionIn(_Base):
    client_id: str = Field(max_length=_ID)
    proyecto: Optional[str] = Field(default=None, max_length=_CODIGO)
    tipo: str = Field(max_length=20)
    titulo: str = Field(min_length=3, max_length=255)
    descripcion: Optional[str] = Field(default=None, max_length=10000)
    importe: Optional[Dinero] = None
    moneda: Optional[str] = Field(default=None, min_length=3, max_length=3)
    fecha_limite: FechaOpcional = None


class MantenimientoIn(_Base):
    nombre: str = Field(min_length=3, max_length=255)
    inicio: datetime
    fin: datetime
    despliegue: Optional[str] = Field(default=None, max_length=_CODIGO)
    impacto: Optional[str] = Field(default=None, max_length=12)
    nota: Optional[str] = Field(default=None, max_length=4000)
    visible: bool = True


class RiesgoEnPortalIn(_Base):
    proyecto: str = Field(max_length=_CODIGO)
    codigo: str = Field(max_length=20)
    visible: bool
    descripcion_cliente: Optional[str] = Field(default=None, max_length=4000)


class DemoDeEntregaIn(_Base):
    proyecto: str = Field(max_length=_CODIGO)
    codigo: str = Field(max_length=20)
    demo_url: UrlHttpOpcional = Field(default=None, max_length=500)
