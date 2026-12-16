"""Esquemas de entrada de contecflow para FDE (PENDIENTE 75, docs/FDE.md). Textos con `max_length` (los de las
columnas), dinero en `Dinero` (decimal exacto), indicadores finitos. Los valores de catálogo (entorno, estado…) los
valida el servicio contra las tuplas de `app/models/fde.py` (422 `fde_valor_no_permitido`)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.topes_de_texto import TextoCodigo, TextoId
from app.schemas._dinero import Dinero
from app.schemas._enlaces import UrlHttpOpcional
from app.schemas._fechas import FechaOpcional

_ID = 36
_CODIGO = 30


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AsignacionIn(_Base):
    user_id: str = Field(max_length=_ID)
    client_id: str = Field(max_length=_ID)
    papel: Optional[str] = Field(default=None, max_length=10)
    desde: FechaOpcional = None
    hasta: FechaOpcional = None


class TerminarAsignacionIn(_Base):
    hasta: FechaOpcional = None


class DespliegueIn(_Base):
    client_id: Optional[str] = Field(default=None, max_length=_ID)
    nombre: Optional[str] = Field(default=None, max_length=255)
    entorno: Optional[str] = Field(default=None, max_length=10)
    alojamiento: Optional[str] = Field(default=None, max_length=20)
    region: Optional[str] = Field(default=None, max_length=60)
    version: Optional[str] = Field(default=None, max_length=60)
    url: UrlHttpOpcional = Field(default=None, max_length=500)
    estado: Optional[str] = Field(default=None, max_length=12)
    responsable_user_id: Optional[str] = Field(default=None, max_length=_ID)
    configuracion: Optional[dict] = None
    credenciales_ref: Optional[str] = Field(default=None, max_length=200)
    repositorio: Optional[str] = Field(default=None, max_length=256)
    entorno_git: Optional[str] = Field(default=None, max_length=128)
    integraciones: Optional[list[TextoId]] = Field(default=None, max_length=50)
    runbook: Optional[str] = Field(default=None, max_length=100000)
    runbook_kb_id: Optional[str] = Field(default=None, max_length=_ID)


class ResultadoIn(_Base):
    client_id: Optional[str] = Field(default=None, max_length=_ID)
    proyecto: Optional[str] = Field(default=None, max_length=_CODIGO)
    indicador: Optional[str] = Field(default=None, max_length=255)
    unidad: Optional[str] = Field(default=None, max_length=30)
    valor_partida: Optional[float] = Field(default=None, allow_inf_nan=False, ge=-1e13, le=1e13)
    objetivo: Optional[float] = Field(default=None, allow_inf_nan=False, ge=-1e13, le=1e13)
    fecha_comprometida: FechaOpcional = None
    estado: Optional[str] = Field(default=None, max_length=15)
    responsable_contacto_id: Optional[str] = Field(default=None, max_length=_ID)
    ahorro_anual: Optional[Dinero] = None
    publicado_en_portal: Optional[bool] = None


class MedicionIn(_Base):
    fecha: FechaOpcional = None
    valor: float = Field(allow_inf_nan=False, ge=-1e13, le=1e13)
    fuente: Optional[str] = Field(default=None, max_length=12)
    nota: Optional[str] = Field(default=None, max_length=500)


class PeticionDeCampoIn(_Base):
    client_id: str = Field(max_length=_ID)
    proyecto: Optional[str] = Field(default=None, max_length=_CODIGO)
    titulo: str = Field(max_length=255)
    descripcion: str = Field(max_length=10000)
    justificacion: Optional[str] = Field(default=None, max_length=10000)
    area: Optional[str] = Field(default=None, max_length=100)
    prioridad: Optional[str] = Field(default=None, max_length=10)


class NecesidadIn(_Base):
    titulo: Optional[str] = Field(default=None, max_length=255)
    descripcion: Optional[str] = Field(default=None, max_length=10000)
    urgencia: Optional[str] = Field(default=None, max_length=10)
    peticiones: Optional[list[TextoCodigo]] = Field(default=None, max_length=200)


class DecisionNecesidadIn(_Base):
    estado: str = Field(max_length=12)
    epica_id: Optional[str] = Field(default=None, max_length=_ID)
    proyecto: Optional[str] = Field(default=None, max_length=_CODIGO)


class ParcheIn(_Base):
    solo_para_cliente: bool


class ActivoIn(_Base):
    nombre: Optional[str] = Field(default=None, max_length=255)
    tipo: Optional[str] = Field(default=None, max_length=25)
    descripcion: Optional[str] = Field(default=None, max_length=10000)
    repositorio: Optional[str] = Field(default=None, max_length=500)
    version: Optional[str] = Field(default=None, max_length=60)
    estado: Optional[str] = Field(default=None, max_length=10)


class UsoIn(_Base):
    client_id: str = Field(max_length=_ID)
    despliegue: Optional[str] = Field(default=None, max_length=_CODIGO)
    version_usada: Optional[str] = Field(default=None, max_length=60)
    desde: FechaOpcional = None


class FuenteIn(_Base):
    client_id: Optional[str] = Field(default=None, max_length=_ID)
    nombre: Optional[str] = Field(default=None, max_length=255)
    responsable_contacto_id: Optional[str] = Field(default=None, max_length=_ID)
    despliegue: Optional[str] = Field(default=None, max_length=_CODIGO)


class FaseIn(_Base):
    fase: str = Field(max_length=20)
    fecha: FechaOpcional = None
    resultado: Optional[str] = Field(default=None, max_length=15)
    contacto_id: Optional[str] = Field(default=None, max_length=_ID)
    notas: Optional[str] = Field(default=None, max_length=2000)
    deshacer: bool = False


class EstanciaIn(_Base):
    user_id: Optional[str] = Field(default=None, max_length=_ID)
    client_id: Optional[str] = Field(default=None, max_length=_ID)
    desde: FechaOpcional = None
    hasta: FechaOpcional = None
    modalidad: Optional[str] = Field(default=None, max_length=10)
    ubicacion: Optional[str] = Field(default=None, max_length=255)
    notas: Optional[str] = Field(default=None, max_length=4000)
