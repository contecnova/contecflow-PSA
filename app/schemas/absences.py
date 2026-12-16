from datetime import date
from typing import Any, Optional

from pydantic import BaseModel, Field, model_validator
from app.core.topes_de_texto import TextoCodigo, TextoId, TextoLargo, largo_de_columna
from app.schemas._fechas import FechaOpcional


class AbsenceIn(BaseModel):
    """Una petición de ausencia. `type` (clave, API antiguo) o `absence_type_id` (tipo configurable, rev. 167)."""
    type: Optional[str] = Field(None, description="Clave del tipo (vacation, sick… o una propia)", max_length=largo_de_columna("absences.type"))
    absence_type_id: Optional[str] = Field(None, description="Id del tipo configurable", max_length=largo_de_columna("absences.absence_type_id"))
    start_date: date = Field(..., description="Fecha de inicio de la ausencia")
    end_date: date = Field(..., description="Fecha de fin de la ausencia")
    reason: Optional[TextoLargo] = Field(None, description="Motivo o justificación de la ausencia")
    shift_id: Optional[str] = Field(None, description="Turno (si se pide para un turno concreto)", max_length=largo_de_columna("absences.shift_id"))
    substitute_id: Optional[str] = Field(None, description="Sustituto", max_length=largo_de_columna("absences.substitute_id"))
    half_day_start: bool = Field(False, description="Medio día el primer día")
    half_day_end: bool = Field(False, description="Medio día el último día")
    hours: Optional[float] = Field(None, gt=0, description="Horas sin franja (compatibilidad; mejor start_time/end_time)")
    modo: Optional[str] = Field(None, description="dias | horas (rev. 180); por defecto, según la franja o la unidad del tipo", max_length=largo_de_columna("absences.modo"))
    start_time: Optional[TextoCodigo] = Field(None, description="Por horas: hora de inicio de la franja de cada día (HH:MM)")
    end_time: Optional[TextoCodigo] = Field(None, description="Por horas: hora de fin (HH:MM; menor que el inicio = cruza la medianoche)")
    id: Optional[str] = Field(None, description="Solo en la vista previa de una edición", max_length=largo_de_columna("absences.id"))

    @model_validator(mode="after")
    def _un_tipo(self):
        if not self.type and not self.absence_type_id:
            raise ValueError("Indica el tipo de ausencia")
        return self


class AbsenceReview(BaseModel):
    approved: bool = Field(..., description="Indica si la ausencia ha sido aprobada")
    rejection_reason: Optional[str] = Field(None, description="Motivo del rechazo en caso de no ser aprobada", max_length=largo_de_columna("absences.rejection_reason"))


class TipoDeAusenciaIn(BaseModel):
    clave: str = Field(max_length=largo_de_columna("tipos_de_ausencia.clave"))
    nombre: Optional[str] = Field(None, max_length=largo_de_columna("tipos_de_ausencia.nombre"))
    nombres: dict[str, str] = Field(default_factory=dict)
    color: Optional[str] = Field(None, max_length=largo_de_columna("tipos_de_ausencia.color"))
    icono: Optional[str] = Field(None, max_length=largo_de_columna("tipos_de_ausencia.icono"))
    descuenta_saldo: bool = False
    saldo: Optional[str] = Field(None, max_length=largo_de_columna("tipos_de_ausencia.saldo"))
    cupo_anual: Optional[float] = None
    unidad: str = Field("dias", max_length=largo_de_columna("tipos_de_ausencia.unidad"))
    visibilidad: str = Field("equipo", max_length=largo_de_columna("tipos_de_ausencia.visibilidad"))
    workflow_id: Optional[str] = Field(None, max_length=largo_de_columna("tipos_de_ausencia.workflow_id"))
    requiere_aprobacion: bool = True
    requiere_sustituto: bool = False
    datos_especiales: bool = False
    activo: bool = True
    orden: Optional[int] = None
    requisitos: Optional[list[dict[str, Any]]] = None
    # Rev. 180: modos de petición, retribución, periodo, arrastre, caducidad, prorrateo, tabla y bolsa.
    modos: list[TextoCodigo] = Field(default_factory=list)
    retribuido: bool = True
    periodo_saldo: Optional[str] = Field(None, max_length=largo_de_columna("tipos_de_ausencia.periodo_saldo"))
    inicio_periodo_mes: Optional[int] = None
    arrastre_max: Optional[float] = None
    arrastre_caduca_meses: Optional[int] = None
    caduca_meses: Optional[int] = None
    prorratear_alta: bool = False
    derecho_tabla_id: Optional[str] = Field(None, max_length=largo_de_columna("tipos_de_ausencia.derecho_tabla_id"))
    bolsa: Optional[dict[str, Any]] = None


class TipoDeDocumentoIn(BaseModel):
    clave: str = Field(max_length=largo_de_columna("tipos_de_documento_de_ausencia.clave"))
    nombre: Optional[str] = Field(None, max_length=largo_de_columna("tipos_de_documento_de_ausencia.nombre"))
    nombres: dict[str, str] = Field(default_factory=dict)
    categoria_especial: bool = False
    activo: bool = True
    orden: Optional[int] = None


class TurnoIn(BaseModel):
    nombre: str = Field(max_length=largo_de_columna("turnos.nombre"))
    color: Optional[str] = Field(None, max_length=largo_de_columna("turnos.color"))
    hora_inicio: Optional[TextoCodigo] = None
    hora_fin: Optional[TextoCodigo] = None
    tramos: list[list[str]] = Field(default_factory=list, description="Turno partido: [[inicio, fin], …]")
    pausa_minutos: int = Field(0, ge=0)
    dias_semana: list[int] = Field(default_factory=list)
    equipo: Optional[str] = Field(None, max_length=largo_de_columna("turnos.equipo"))
    departamento: Optional[str] = Field(None, max_length=largo_de_columna("turnos.departamento"))
    office_id: Optional[str] = Field(None, max_length=largo_de_columna("turnos.office_id"))
    personas_requeridas: int = 0
    trabaja_festivos: bool = False
    activo: bool = True
    orden: Optional[int] = None


class MiembroIn(BaseModel):
    user_id: str = Field(max_length=largo_de_columna("miembros_de_patron.user_id"))
    desde: date
    hasta: FechaOpcional = None
    desfase: int = 0


class PatronIn(BaseModel):
    nombre: str = Field(max_length=largo_de_columna("patrones_de_turnos.nombre"))
    ciclo: list[Optional[TextoCodigo]]
    inicio: date
    activo: bool = True
    miembros: list[MiembroIn] = Field(default_factory=list)


class CambioDeTurnoIn(BaseModel):
    user_id: str = Field(max_length=largo_de_columna("asignaciones_de_turno.user_id"))
    fecha: date
    turno_id: Optional[str] = Field(None, max_length=largo_de_columna("asignaciones_de_turno.turno_id"))
    quitar: bool = False
    nota: Optional[str] = Field(None, max_length=largo_de_columna("asignaciones_de_turno.nota"))


class CuadranteIn(BaseModel):
    cambios: list[CambioDeTurnoIn]


class PedirDocumentoIn(BaseModel):
    tipo_id: str = Field(max_length=largo_de_columna("requisitos_de_ausencia.tipo_id"))
    vence: date
    nota: Optional[str] = Field(None, max_length=largo_de_columna("requisitos_de_ausencia.nota"))


class NotaIn(BaseModel):
    nota: Optional[str] = Field(None, max_length=largo_de_columna("requisitos_de_ausencia.nota"))


class AmpliarIn(BaseModel):
    end_date: date
    nota: Optional[str] = Field(None, max_length=largo_de_columna("documentos_de_ausencia.nota"))


class AccesoEspecialIn(BaseModel):
    user_id: str = Field(max_length=largo_de_columna("acceso_especial_ausencias.user_id"))


# ── Rev. 180: jornadas, ficha laboral, ajustes de saldo, bolsa ───────────────

class JornadaIn(BaseModel):
    nombre: Optional[str] = Field(None, max_length=largo_de_columna("jornadas_laborales.nombre"))
    nombres: dict[str, str] = Field(default_factory=dict)
    color: Optional[str] = Field(None, max_length=largo_de_columna("jornadas_laborales.color"))
    semana: dict[str, list[list[str]]] = Field(default_factory=dict, description='{"1": [["09:00","14:00"], …], …, "7": []}')
    pausa_minutos: int = Field(0, ge=0)
    activo: bool = True
    orden: Optional[int] = None


class AsignacionDeJornadaIn(BaseModel):
    jornada_id: str = Field(max_length=largo_de_columna("asignaciones_de_jornada.jornada_id"))
    ambito: str = Field("empresa", description="empresa | sede | departamento | equipo | grupo | persona", max_length=largo_de_columna("asignaciones_de_jornada.ambito"))
    valor: Optional[str] = Field(None, max_length=largo_de_columna("asignaciones_de_jornada.valor"))
    desde: FechaOpcional = None
    hasta: FechaOpcional = None
    recurrente_anual: bool = False
    prioridad: int = 0
    nota: Optional[str] = Field(None, max_length=largo_de_columna("asignaciones_de_jornada.nota"))


class FichaLaboralIn(BaseModel):
    office_id: Optional[TextoId] = None
    hire_date: FechaOpcional = None
    employment_type: Optional[str] = Field(None, max_length=40)


class MovimientoDeSaldoIn(BaseModel):
    user_id: str = Field(max_length=largo_de_columna("movimientos_de_saldo.user_id"))
    saldo_clave: str = Field(..., description="«vacaciones» o el id del tipo con saldo propio o bolsa", max_length=largo_de_columna("movimientos_de_saldo.saldo_clave"))
    cantidad: float
    unidad: Optional[str] = Field(None, max_length=largo_de_columna("movimientos_de_saldo.unidad"))
    fecha: FechaOpcional = None
    caduca: FechaOpcional = None
    nota: str = Field(..., min_length=1, max_length=500)


class RecalcularBolsaIn(BaseModel):
    desde: date
    hasta: date
    user_ids: Optional[list[TextoId]] = None
