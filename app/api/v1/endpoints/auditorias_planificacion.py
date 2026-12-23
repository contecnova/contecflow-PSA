"""Auditorías F3: planificación, LPA y escalado (docs/AUDITORIAS.md §12).

Se monta DENTRO del router de `auditorias.py` (prefijo `/api/v1/auditorias`) y antes que sus rutas, para que
`/programas`, `/planes`, `/calendario`… no las capture `/{auditoria_id}`. La lógica está en
`app/services/auditorias/` (`planificacion`, `lpa`, `escalado`). Capacidades en literal en cada firma:

- `auditorias.ver`: programas, planes, calendario (sin `gestionar`, solo las auditorías en las que se participa y
  sin las previstas), cumplimiento, niveles LPA y cobertura;
- `auditorias.gestionar`: programas (crear, editar, aprobar/en curso/cerrar), planes (crear, editar, borrar o
  desactivar, previsualizar la recurrencia, generar ahora), registro de escalados y resolverlos;
- `auditorias.administrar`: niveles LPA, reglas de escalado y los interruptores del planificador y del escalado.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services.auditorias import escalado, lpa, planificacion
from app.core.topes_de_texto import TextoId, TextoNombre
from app.core.constantes import MAX_LISTA_SIN_PAGINAR

router = APIRouter()


def _ok(data):
    return APIResponse.ok(data=data)


def _d(m: BaseModel) -> dict:
    return m.model_dump(exclude_unset=True)


# ── Esquemas ─────────────────────────────────────────────────────────────────

class ProgramaIn(BaseModel):
    nombre: Optional[str] = Field(None, max_length=300)
    anio: Optional[int] = Field(None, ge=2000, le=2100)
    objetivos: Optional[str] = Field(None, max_length=20000)
    riesgos: Optional[str] = Field(None, max_length=20000)
    alcance: Optional[str] = Field(None, max_length=20000)
    responsable_id: Optional[str] = Field(None, max_length=36)


class EstadoIn(BaseModel):
    estado: str = Field(min_length=1, max_length=15)


class PlanIn(BaseModel):
    nombre: Optional[str] = Field(None, max_length=300)
    tipo: Optional[str] = Field(None, max_length=60)
    plantilla_id: Optional[str] = Field(None, max_length=36)
    programa_id: Optional[str] = Field(None, max_length=36)
    ambito_ids: Optional[list[TextoId]] = Field(None, max_length=500)
    rrule: Optional[str] = Field(None, max_length=500)
    ventana_dias: Optional[int] = Field(None, ge=0, le=366)
    aviso_dias: Optional[int] = Field(None, ge=0, le=90)
    antelacion_dias: Optional[int] = Field(None, ge=0, le=366)
    nivel_lpa: Optional[int] = Field(None, ge=1, le=20)
    auditores: Optional[list[TextoNombre]] = Field(None, max_length=100)
    estrategia: Optional[str] = Field(None, max_length=15)
    banco_clave: Optional[str] = Field(None, max_length=80)
    banco_preguntas: Optional[int] = Field(None, ge=1, le=50)
    banco_seleccion: Optional[str] = Field(None, max_length=15)
    activo: Optional[bool] = None


class PrevisualizarIn(BaseModel):
    rrule: Optional[str] = Field(None, max_length=500)
    nivel_lpa: Optional[int] = Field(None, ge=1, le=20)
    inicio: Optional[str] = Field(None, max_length=10)
    n: Optional[int] = Field(None, ge=1, le=100)


class NivelIn(BaseModel):
    nivel: Optional[int] = Field(None, ge=1, le=20)
    nombres: Optional[dict[str, str]] = None
    rol: Optional[str] = Field(None, max_length=40)
    equipo: Optional[str] = Field(None, max_length=100)
    frecuencia: Optional[str] = Field(None, max_length=300)
    escala_a_nivel: Optional[int] = Field(None, ge=1, le=20)
    activo: Optional[bool] = None


class ReglaIn(BaseModel):
    clave: Optional[str] = Field(None, max_length=60)
    nombres: Optional[dict[str, str]] = None
    evento: Optional[str] = Field(None, max_length=40)
    condicion: Optional[dict[str, Any]] = None
    tras_horas: Optional[int] = Field(None, ge=0, le=24 * 366)
    destino: Optional[str] = Field(None, max_length=20)
    destino_valor: Optional[str] = Field(None, max_length=100)
    proceso_bpm: Optional[str] = Field(None, max_length=60)
    activo: Optional[bool] = None


class ConfiguracionIn(BaseModel):
    planificador_activo: Optional[bool] = None
    escalado_activo: Optional[bool] = None
    firma_exigida: Optional[bool] = None
    independencia_por_defecto: Optional[bool] = None
    disenador_no_publica: Optional[bool] = None
    dias_verificacion_eficacia: Optional[int] = Field(None, ge=0, le=365)
    proyecto_acciones_id: Optional[str] = Field(None, max_length=36)


# ── Programas ────────────────────────────────────────────────────────────────

@router.get("/programas", summary="Programas anuales de auditoría (ISO 19011)")
def listar_programas(anio: Optional[int] = Query(None, ge=2000, le=2100), db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(planificacion.listar_programas(db, current_user, anio=anio))


@router.get("/programas/{programa_id}", summary="Programa con sus planes")
def ver_programa(programa_id: str, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(planificacion.ver_programa(db, current_user, programa_id))


@router.post("/programas", status_code=201, summary="Nuevo programa (borrador)")
def crear_programa(payload: ProgramaIn, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(planificacion.crear_programa(db, current_user, _d(payload)))


@router.patch("/programas/{programa_id}", summary="Editar un programa")
def editar_programa(programa_id: str, payload: ProgramaIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(planificacion.editar_programa(db, current_user, programa_id, _d(payload)))


@router.post("/programas/{programa_id}/estado", summary="Aprobar, poner en curso, cerrar o volver a borrador")
def estado_programa(programa_id: str, payload: EstadoIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(planificacion.cambiar_estado_programa(db, current_user, programa_id, payload.estado))


# ── Planes ───────────────────────────────────────────────────────────────────

@router.get("/planes", summary="Planes de auditoría recurrentes")
def listar_planes(programa_id: Optional[str] = Query(None, max_length=36), tipo: Optional[str] = Query(None, max_length=60),
                  nivel_lpa: Optional[int] = Query(None, ge=1, le=20), activos: Optional[bool] = None,
                  db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(planificacion.listar_planes(db, current_user, programa_id=programa_id, tipo=tipo, nivel_lpa=nivel_lpa,
                                           activos=activos))


@router.get("/planes/{plan_id}", summary="Plan con sus próximas fechas")
def ver_plan(plan_id: str, db: Session = Depends(get_db),
             current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(planificacion.ver_plan(db, current_user, plan_id))


@router.post("/planes/previsualizar", summary="Próximas fechas de una recurrencia (no guarda)")
def previsualizar_plan(payload: PrevisualizarIn, db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(planificacion.previsualizar(db, current_user, _d(payload)))


@router.post("/planes", status_code=201, summary="Nuevo plan recurrente")
def crear_plan(payload: PlanIn, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(planificacion.crear_plan(db, current_user, _d(payload)))


@router.patch("/planes/{plan_id}", summary="Editar un plan")
def editar_plan(plan_id: str, payload: PlanIn, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(planificacion.editar_plan(db, current_user, plan_id, _d(payload)))


@router.delete("/planes/{plan_id}", summary="Borrar un plan (o desactivarlo si ya generó auditorías)")
def borrar_plan(plan_id: str, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(planificacion.borrar_plan(db, current_user, plan_id))


@router.post("/planes/{plan_id}/generar", summary="Generar ahora las auditorías del plan hasta su antelación")
def generar_plan(plan_id: str, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(planificacion.generar_ahora(db, current_user, plan_id))


# ── Calendario y cumplimiento ────────────────────────────────────────────────

@router.get("/calendario", summary="Calendario: auditorías del rango y previstas de los planes")
def ver_calendario(desde: Optional[str] = Query(None, max_length=10), hasta: Optional[str] = Query(None, max_length=10),
                   tipo: Optional[str] = Query(None, max_length=60), ambito_id: Optional[str] = Query(None, max_length=36),
                   auditor_id: Optional[str] = Query(None, max_length=36), nivel_lpa: Optional[int] = Query(None, ge=1, le=20),
                   plan_id: Optional[str] = Query(None, max_length=36), programa_id: Optional[str] = Query(None, max_length=36),
                   db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(planificacion.calendario(db, current_user, desde=desde, hasta=hasta, tipo=tipo, ambito_id=ambito_id,
                                        auditor_id=auditor_id, nivel_lpa=nivel_lpa, plan_id=plan_id,
                                        programa_id=programa_id))


@router.get("/cumplimiento", summary="Cumplimiento del plan: hechas a tiempo, tarde, vencidas y pendientes")
def ver_cumplimiento(desde: Optional[str] = Query(None, max_length=10), hasta: Optional[str] = Query(None, max_length=10),
                     agrupar: str = Query("plan", max_length=15), programa_id: Optional[str] = Query(None, max_length=36),
                     db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(planificacion.cumplimiento(db, current_user, desde=desde, hasta=hasta, agrupar=agrupar,
                                          programa_id=programa_id))


# ── LPA ──────────────────────────────────────────────────────────────────────

@router.get("/niveles-lpa", summary="Niveles LPA de la empresa")
def listar_niveles(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(lpa.listar_niveles(db, current_user))


@router.get("/lpa/cobertura", summary="Cobertura por capa: cumplimiento, ámbitos, % NOK y NOK repetidos")
def ver_cobertura(desde: Optional[str] = Query(None, max_length=10), hasta: Optional[str] = Query(None, max_length=10),
                  db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(lpa.cobertura(db, current_user, desde=desde, hasta=hasta))


@router.post("/niveles-lpa", status_code=201, summary="Nuevo nivel LPA")
def crear_nivel(payload: NivelIn, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(lpa.crear_nivel(db, current_user, _d(payload)))


@router.patch("/niveles-lpa/{nivel_id}", summary="Editar un nivel LPA")
def editar_nivel(nivel_id: str, payload: NivelIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(lpa.editar_nivel(db, current_user, nivel_id, _d(payload)))


@router.delete("/niveles-lpa/{nivel_id}", summary="Borrar un nivel LPA sin uso")
def borrar_nivel(nivel_id: str, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(lpa.borrar_nivel(db, current_user, nivel_id))


# ── Escalado ─────────────────────────────────────────────────────────────────

@router.get("/reglas-escalado", summary="Reglas de escalado de la empresa")
def listar_reglas(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(escalado.listar_reglas(db, current_user))


@router.post("/reglas-escalado", status_code=201, summary="Nueva regla de escalado")
def crear_regla(payload: ReglaIn, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(escalado.crear_regla(db, current_user, _d(payload)))


@router.patch("/reglas-escalado/{regla_id}", summary="Editar una regla de escalado")
def editar_regla(regla_id: str, payload: ReglaIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(escalado.editar_regla(db, current_user, regla_id, _d(payload)))


@router.delete("/reglas-escalado/{regla_id}", summary="Borrar una regla (o desactivarla si ya escaló)")
def borrar_regla(regla_id: str, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(escalado.borrar_regla(db, current_user, regla_id))


@router.get("/escalados", summary="Registro de escalados")
def listar_escalados(solo_abiertos: bool = False, evento: Optional[str] = Query(None, max_length=40),
                     limite: int = Query(500, ge=1, le=MAX_LISTA_SIN_PAGINAR), db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(escalado.listar_escalados(db, current_user, solo_abiertos=solo_abiertos, evento=evento, limite=limite))


@router.post("/escalados/{escalado_id}/resolver", summary="Dar por resuelto un escalado")
def resolver_escalado(escalado_id: str, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(escalado.resolver_a_mano(db, current_user, escalado_id))


# ── Interruptores del planificador y del escalado ────────────────────────────

@router.get("/configuracion/planificacion", summary="Planificador, escalado y reglas de la empresa")
def ver_configuracion(db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(planificacion.ver_configuracion(db, current_user))


@router.patch("/configuracion/planificacion", summary="Cambiar el planificador, el escalado y las reglas de la empresa")
def guardar_configuracion(payload: ConfiguracionIn, db: Session = Depends(get_db),
                          current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(planificacion.guardar_configuracion(db, current_user, _d(payload)))
