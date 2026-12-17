"""Esquemas de entrada de los bloques 5-7 del portal (PENDIENTE 76; docs/portal/PORTAL_SERVICIO.md).

Textos con `max_length` (los de las columnas) y `extra="forbid"`. Los valores de catálogo (tipo, gravedad, nivel,
evento…) los valida el servicio contra las tuplas de `app/models/portal_*.py` y `app/models/training.py`.
"""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.topes_de_texto import TextoCodigo, TextoId, TextoNombre
from app.schemas._dinero import Dinero
from app.schemas._enlaces import UrlHttp, UrlHttpOpcional
from app.schemas._fechas import FechaOpcional, MomentoOpcional

_ID = 36
_CODIGO = 30
#: Cada opción de una pregunta del cuestionario (se guarda en el JSON del curso).
_Opcion = Annotated[str, StringConstraints(max_length=500)]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def datos(self) -> dict:
        return self.model_dump(exclude_unset=True)


# ── Alertas (equipo) ────────────────────────────────────────────────────────────────────────────────────────────────
class DestinoIn(_Base):
    modo: Literal["todos", "clientes", "afectados", "rol", "personas"] = "todos"
    clientes: list[TextoId] = Field(default_factory=list, max_length=500)
    productos: list[TextoId] = Field(default_factory=list, max_length=200)
    despliegues: bool = False
    papeles: list[TextoCodigo] = Field(default_factory=list, max_length=10)
    personas: list[TextoId] = Field(default_factory=list, max_length=2000)


class EnlaceIn(_Base):
    texto: str = Field(max_length=200)
    url: UrlHttp = Field(max_length=500)


class AlertaIn(_Base):
    tipo: Optional[str] = Field(default=None, max_length=20)
    gravedad: Optional[str] = Field(default=None, max_length=10)
    idioma: Optional[str] = Field(default=None, max_length=5)
    titulo: Optional[str] = Field(default=None, min_length=3, max_length=300)
    cuerpo: Optional[str] = Field(default=None, max_length=20000)
    pasos: Optional[str] = Field(default=None, max_length=10000)
    enlaces: Optional[list[EnlaceIn]] = Field(default=None, max_length=20)
    fuente: Optional[str] = Field(default=None, max_length=20)
    fuente_ref: Optional[str] = Field(default=None, max_length=80)
    fuente_url: UrlHttpOpcional = Field(default=None, max_length=500)
    vigente_desde: MomentoOpcional = None
    vigente_hasta: MomentoOpcional = None
    pide_medida: Optional[bool] = None
    destino: Optional[DestinoIn] = None
    curso: Optional[str] = Field(default=None, max_length=_CODIGO)


class AlertaNuevaIn(AlertaIn):
    tipo: str = Field(max_length=20)
    gravedad: str = Field(max_length=10)
    titulo: str = Field(min_length=3, max_length=300)


class TraduccionIn(_Base):
    idioma: str = Field(max_length=5)
    titulo: str = Field(min_length=1, max_length=300)
    cuerpo: Optional[str] = Field(default=None, max_length=20000)
    pasos: Optional[str] = Field(default=None, max_length=10000)


class DecisionAlertaIn(_Base):
    aprobar: bool
    nota: Optional[str] = Field(default=None, max_length=1000)


class MotivoIn(_Base):
    motivo: Optional[str] = Field(default=None, max_length=1000)


class ReenvioIn(_Base):
    client_id: Optional[str] = Field(default=None, max_length=_ID)


# ── Alertas (portal) ────────────────────────────────────────────────────────────────────────────────────────────────
class AcuseIn(_Base):
    accion: Literal["leida", "aplicada"]
    nota: Optional[str] = Field(default=None, max_length=1000)


# ── Formación (equipo) ──────────────────────────────────────────────────────────────────────────────────────────────
class PreguntaIn(_Base):
    texto: str = Field(min_length=1, max_length=500)
    opciones: list[_Opcion] = Field(min_length=2, max_length=10)
    correcta: int = Field(ge=0, le=9)


class CuestionarioIn(_Base):
    preguntas: list[PreguntaIn] = Field(default_factory=list, max_length=100)


class CursoIn(_Base):
    titulo: Optional[str] = Field(default=None, min_length=2, max_length=300)
    descripcion: Optional[str] = Field(default=None, max_length=10000)
    categoria: Optional[str] = Field(default=None, max_length=100)
    duracion_h: Optional[float] = Field(default=None, ge=0, le=1000)
    enlace: Optional[str] = Field(default=None, max_length=500)
    proveedor: Optional[str] = Field(default=None, max_length=200)
    tipo: Optional[str] = Field(default=None, max_length=20)
    idioma: Optional[str] = Field(default=None, max_length=5)
    nivel: Optional[str] = Field(default=None, max_length=20)
    etiquetas: Optional[list[TextoNombre]] = Field(default=None, max_length=30)
    caduca_el: FechaOpcional = None
    cuestionario: Optional[CuestionarioIn] = None
    ruta: Optional[list[TextoCodigo]] = Field(default=None, max_length=50)
    con_certificado: Optional[bool] = None
    validez_meses: Optional[int] = Field(default=None, ge=1, le=240)


class CursoNuevoIn(CursoIn):
    titulo: str = Field(min_length=2, max_length=300)
    tipo: str = Field(max_length=20)


class AsignacionIn(_Base):
    curso: str = Field(max_length=_CODIGO)
    nivel: Literal["todos", "cliente", "rol", "persona"]
    client_id: Optional[str] = Field(default=None, max_length=_ID)
    papel: Optional[str] = Field(default=None, max_length=40)
    client_user_id: Optional[str] = Field(default=None, max_length=_ID)
    obligatoria: bool = False
    plazo_dias: Optional[int] = Field(default=None, ge=1, le=3650)
    plazo: FechaOpcional = None


class PlazoDeAsignacionIn(_Base):
    """Días desde que le llega a cada persona o una fecha; sin ninguno, sin plazo."""
    plazo_dias: Optional[int] = Field(default=None, ge=1, le=3650)
    plazo: FechaOpcional = None


class ReglaIn(_Base):
    evento: Literal["alta_usuario", "alerta", "despliegue"]
    curso: str = Field(max_length=_CODIGO)
    tipo_alerta: Optional[str] = Field(default=None, max_length=20)
    obligatoria: bool = True
    plazo_dias: Optional[int] = Field(default=None, ge=1, le=3650)


class ActivaIn(_Base):
    activa: bool


# ── Formación (portal) ──────────────────────────────────────────────────────────────────────────────────────────────
class AvanceIn(_Base):
    avance_pct: int = Field(ge=0, le=100)
    posicion: Optional[dict] = None


class RespuestasIn(_Base):
    respuestas: list[int] = Field(max_length=100)


# ── Autoservicio ────────────────────────────────────────────────────────────────────────────────────────────────────
class PeticionIn(_Base):
    tipo: Literal["alta_usuario", "baja_usuario", "servicio", "horas", "bolsa", "formacion"]
    nombre: Optional[str] = Field(default=None, max_length=200)
    correo: Optional[str] = Field(default=None, max_length=255)
    papel: Optional[str] = Field(default=None, max_length=40)
    usuario: Optional[str] = Field(default=None, max_length=_ID)
    servicio: Optional[str] = Field(default=None, max_length=_ID)
    horas: Optional[float] = Field(default=None, gt=0, le=100000)
    importe: Optional[Dinero] = Field(default=None, ge=0, le=100000000)
    tema: Optional[str] = Field(default=None, max_length=200)
    curso: Optional[str] = Field(default=None, max_length=_CODIGO)
    nota: Optional[str] = Field(default=None, max_length=2000)

    def datos(self) -> dict:
        return self.model_dump(exclude_unset=True, exclude={"tipo"})


class DecisionClienteIn(_Base):
    aprobar: bool
    nota: Optional[str] = Field(default=None, max_length=1000)


class PapelIn(_Base):
    usuario: str = Field(max_length=_ID)
    papel: str = Field(max_length=40)
    quitar: bool = False


class ResolverIn(_Base):
    estado: Literal["en_curso", "hecha", "rechazada"]
    nota: Optional[str] = Field(default=None, max_length=2000)


# ── Agenda ──────────────────────────────────────────────────────────────────────────────────────────────────────────
class ReservaIn(_Base):
    con: str = Field(max_length=_ID)
    inicio: datetime
    motivo: str = Field(min_length=2, max_length=300)


class DecisionReservaIn(_Base):
    confirmar: bool
    nota: Optional[str] = Field(default=None, max_length=1000)


class AccionIn(_Base):
    reunion: str = Field(max_length=_ID)
    accion: str = Field(max_length=_ID)


# ── Documentación ───────────────────────────────────────────────────────────────────────────────────────────────────
class ComentarioIn(_Base):
    texto: str = Field(min_length=1, max_length=4000)


# ── Integraciones ───────────────────────────────────────────────────────────────────────────────────────────────────
class IntegracionIn(_Base):
    tipo: Literal["teams", "slack", "webhook"]
    nombre: str = Field(min_length=2, max_length=120)
    url: UrlHttp = Field(min_length=8, max_length=1000)
    eventos: list[Literal["alerta", "formacion", "peticion", "informe"]] = Field(min_length=1, max_length=4)
    secreto: Optional[str] = Field(default=None, max_length=200)


class ClaveApiIn(_Base):
    nombre: str = Field(min_length=2, max_length=120)


# ── Primer acceso y PWA ─────────────────────────────────────────────────────────────────────────────────────────────
class PasoIn(_Base):
    paso: Optional[str] = Field(default=None, max_length=30)
    terminar: bool = False


class SuscripcionIn(_Base):
    endpoint: UrlHttp = Field(min_length=10, max_length=1000)
    p256dh: str = Field(min_length=10, max_length=300)
    auth: str = Field(min_length=4, max_length=100)


class BajaPushIn(_Base):
    endpoint: UrlHttp = Field(min_length=10, max_length=1000)


# ── Modo demostración ───────────────────────────────────────────────────────────────────────────────────────────────
class DemoIn(_Base):
    client_id: str = Field(max_length=_ID)
