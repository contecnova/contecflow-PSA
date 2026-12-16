"""Cuerpos de la API del gestor documental (F1, docs/DOCUMENTOS.md §10)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoId
from app.schemas._fechas import MomentoOpcional


class CarpetaCrear(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=255, description="Nombre (único entre hermanas)")
    padre_id: Optional[TextoId] = Field(default=None, description="Carpeta padre (sin ella: la raíz de la empresa)")
    tipo_por_defecto_id: Optional[TextoId] = Field(default=None, description="Tipo que toman los documentos que se suben aquí")
    clasificacion: Optional[TextoCodigo] = Field(default=None, description="publico, interno, confidencial o restringido (vacía: la hereda)")
    retencion_dias: Optional[int] = Field(default=None, ge=1, description="Retención en días (vacía: la hereda)")
    hereda_permisos: bool = Field(default=True, description="False corta la herencia de permisos (excepción)")


class CarpetaCambiar(BaseModel):
    nombre: Optional[str] = Field(default=None, min_length=1, max_length=255)
    tipo_por_defecto_id: Optional[TextoId] = None
    clasificacion: Optional[TextoCodigo] = None
    retencion_dias: Optional[int] = Field(default=None, ge=1)
    hereda_permisos: Optional[bool] = None


class Destino(BaseModel):
    carpeta_id: TextoId = Field(..., description="Carpeta de destino")


class RestaurarIn(BaseModel):
    """F4: dónde vuelve un documento cuya carpeta sigue en la papelera (`carpeta` o `raiz`)."""
    destino: Optional[TextoCodigo] = Field(default=None, description="carpeta | raiz")


class Concesion(BaseModel):
    user_id: Optional[TextoId] = None
    role: Optional[TextoCodigo] = None
    department: Optional[TextoCodigo] = None
    team: Optional[TextoCodigo] = None
    access_level: TextoCodigo = Field(default="viewer", description="viewer, editor o admin")
    denegar: bool = Field(default=False, description="Excepción: deniega a este sujeto lo heredado")
    expires_at: MomentoOpcional = None


class TipoCrear(BaseModel):
    clave: str = Field(..., min_length=1, max_length=60, description="Identificador estable (a-z, 0-9, _)")
    nombres: dict = Field(..., description="{es, en, zh} obligatorios")
    descripciones: Optional[dict] = None
    campos: list = Field(default_factory=list, description="[{clave, tipo, obligatorio, opciones, etiquetas{es,en,zh}}]")
    clasificacion_minima: Optional[TextoCodigo] = None
    retencion_dias: Optional[int] = Field(default=None, ge=1)
    disposicion: TextoCodigo = Field(default="papelera", description="papelera, aprobar o conservar")
    requiere_aprobacion: bool = False
    flujo_aprobacion_id: Optional[TextoId] = None
    revision_meses: Optional[int] = Field(default=None, ge=1)
    orden: int = 0


class TipoCambiar(BaseModel):
    nombres: Optional[dict] = None
    descripciones: Optional[dict] = None
    campos: Optional[list] = None
    clasificacion_minima: Optional[TextoCodigo] = None
    retencion_dias: Optional[int] = Field(default=None, ge=1)
    disposicion: Optional[TextoCodigo] = None
    requiere_aprobacion: Optional[bool] = None
    flujo_aprobacion_id: Optional[TextoId] = None
    revision_meses: Optional[int] = Field(default=None, ge=1)
    activo: Optional[bool] = None
    orden: Optional[int] = None


class Clasificar(BaseModel):
    clasificacion: Optional[TextoCodigo] = Field(default=None, description="publico, interno, confidencial, restringido o vacía")


class Metadatos(BaseModel):
    tipo_id: Optional[TextoId] = Field(default=None, description="Cambiar de tipo (opcional)")
    metadatos: Optional[dict] = Field(default=None, description="Valores de los campos del tipo")


class Enlace(BaseModel):
    entidad: str = Field(..., max_length=30, description="Clave de una ficha declarada (`GET /documents/fichas-enlazables`)")
    entidad_id: TextoId


class Decision(BaseModel):
    decision: TextoCodigo = Field(..., description="approved o rejected")
    nota: Optional[str] = Field(default=None, max_length=1000)


class Disposicion(BaseModel):
    decision: TextoCodigo = Field(..., description="eliminar (a la papelera) o conservar")
    dias_extra: Optional[int] = Field(default=None, ge=1, description="Con «conservar»: cuántos días más")
