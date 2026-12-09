"""UN reloj para todos los flujos (FLUJOS_EN_BPM.md, fases P0 y P1).

Antes había cinco formas de «esperar», cada una con su entrada en el planificador:

| Motor | Qué espera (columna) | Antes |
|---|---|---|
| M1 BPMN | `bpmn_instance_steps.due_at` (temporizadores) | beat `bpmn-timers`, cada minuto |
| M2 aprobaciones | `approval_requests.step_started_at` + `timeout_hours` | beat `process-approval-timeouts`, a las :00 |
| M4 flujos de automatización | `workflow_queue.execute_at` | beat `automatizaciones-cola-de-flujos` (D-24) |
| M5 diseñador del SD | `sd_workflow_runs.wake_at` | beat `sd-flujos-esperas` (D-24) |
| M6 demanda | `demand_requests.sla_due_at` | beat `demanda-plazos`, a las :10 |

Ahora hay UN latido (beat `flujos-reloj`, cada minuto, o el planificador integrado sin Redis, que
replica beat) que recorre `RELOJES` y despierta cada motor en su cadencia de siempre (los de cada
hora siguen a su minuto: nada vence antes ni después que antes). Un motor que falla no para a
los demás: se anota y se sigue. `vencimientos()` lee en una sola lista todo lo que está
esperando, de los cinco motores, sin copiar nada (cada espera sigue en su columna: no hay una
tabla más que mantener al día).

**Plazos.** `plazo()` es el único cálculo de «desde + N horas» de los flujos: horas de reloj o,
con el ajuste `FLUJOS_PLAZOS_EN_HORARIO_LABORAL` de la empresa, horas laborables del motor SLA
(`sla_service.calendario_sla` + `sumar_horas_sla`: jornada, días laborables y festivos de la
empresa). `horas_transcurridas()` es su inversa. Lo usan el vencimiento de los pasos de aprobación
y el plazo de las fases de demanda. Los temporizadores BPMN (duraciones ISO del diagrama) y la
espera de un paso `wait` son tiempo de reloj por definición y no cambian.
"""
from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

logger = logging.getLogger(__name__)

#: Ajuste por empresa: plazos en horario laboral (calendario SLA) en vez de horas de reloj.
AJUSTE_LABORABLE = "FLUJOS_PLAZOS_EN_HORARIO_LABORAL"


@dataclass(frozen=True)
class Reloj:
    """Una espera de un motor: qué función la despierta y cada cuánto."""
    clave: str
    motor: str
    funcion: str            # «modulo:funcion»
    cada_minutos: int = 1
    minuto: int = 0         # con `cada_minutos` = 60: el minuto de la hora (los de siempre)
    #: «fila»: la función recorre las filas vencidas y publica la empresa de cada una
    #: (`como_organizacion`); «organizacion»: se llama una vez por empresa (`en_cada_organizacion`).
    alcance: str = "fila"
    #: La tarea suelta de antes (sigue registrada en el worker para lanzarla a mano).
    tarea_anterior: str = ""

    def toca(self, ahora: datetime) -> bool:
        if self.cada_minutos <= 1:
            return True
        if self.cada_minutos == 60:
            return ahora.minute == self.minuto
        return (ahora.hour * 60 + ahora.minute) % self.cada_minutos == self.minuto

    def resolver(self) -> Callable:
        modulo, nombre = self.funcion.split(":")
        return getattr(importlib.import_module(modulo), nombre)


RELOJES: tuple[Reloj, ...] = (
    Reloj("bpmn_temporizadores", "M1", "app.services.bpmn_engine:vencer_temporizadores",
          tarea_anterior="app.worker.bpmn_vencer_temporizadores"),
    Reloj("aprobaciones_vencimientos", "M2", "app.services.approval_engine.timeouts:process_approval_timeouts",
          cada_minutos=60, minuto=0, tarea_anterior="app.worker.process_approval_timeouts"),
    Reloj("flujos_de_automatizacion_cola", "M4",
          "app.services.bookings_service.cola_de_flujos:process_workflow_queue_record",
          tarea_anterior="app.worker.automatizaciones_procesar_cola_de_flujos"),
    Reloj("disenador_sd_esperas", "M5", "app.services.service_desk.workflow_engine:tick_waiting",
          tarea_anterior="app.worker.sd_flujos_despertar_esperas"),
    Reloj("demanda_plazos", "M6", "app.services.demanda.trabajos:plazos", cada_minutos=60, minuto=10,
          alcance="organizacion", tarea_anterior="app.worker.demanda_plazos"),
    # FLUJOS_EN_BPM P6 (30-11-2026): cada hora, retira el motor viejo de M4 y M5 en cuanto no le
    # queda nada en curso (copia su historial a `bpmn_instances` y lo comprueba fila a fila).
    Reloj("flujos_retirada", "M4", "app.services.flujos_comunes.retirada:retirar_si_vacio",
          cada_minutos=60, minuto=20),
)


def latido(ahora: Optional[datetime] = None, *, en_sesion: Callable, por_organizacion: Callable,
           solo: Optional[set] = None) -> dict:
    """Despierta los relojes a los que toca. Devuelve `{clave: resultado | {"error": …}}`.

    `en_sesion(funcion)` abre una sesión de worker y llama a `funcion(db)`;
    `por_organizacion(nombre, trabajo)` llama a `trabajo(db, org)` en cada empresa (los dos son los
    del worker). Un reloj que falla deja su error y su traza, y el latido sigue con los demás.
    """
    ahora = ahora or datetime.now(timezone.utc)
    salida: dict = {}
    errores = []
    for r in RELOJES:
        if solo is not None and r.clave not in solo:
            continue
        if solo is None and not r.toca(ahora):
            continue
        try:
            funcion = r.resolver()
            if r.alcance == "organizacion":
                salida[r.clave] = por_organizacion(r.tarea_anterior or r.clave, funcion)
            else:
                salida[r.clave] = en_sesion(funcion)
        except Exception as exc:  # noqa: BLE001 — un motor no para a los demás
            logger.exception("reloj de flujos: falló %s (%s)", r.clave, r.motor)
            salida[r.clave] = {"error": str(exc)[:300]}
            errores.append(r.clave)
    if errores:
        salida["_errores"] = errores
    return salida


# ── Plazos ───────────────────────────────────────────────────────────────────

def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def laborable(db, org_id: Optional[str]) -> bool:
    """¿Cuenta esta empresa los plazos de sus flujos en horario laboral?"""
    if db is None:
        return False
    try:
        from app.services.settings_service import get_runtime_bool
        return bool(get_runtime_bool(db, AJUSTE_LABORABLE, org_id))
    except Exception:  # noqa: BLE001 — sin ajuste legible, horas de reloj (lo de siempre)
        logger.debug("ajuste %s ilegible; horas de reloj", AJUSTE_LABORABLE, exc_info=True)
        return False


def plazo(desde: datetime, horas: float, *, db=None, org_id: Optional[str] = None) -> datetime:
    """`desde` + `horas` de plazo de un flujo (reloj o laborables del calendario SLA de la empresa)."""
    desde = _aware(desde)
    if not laborable(db, org_id):
        return desde + timedelta(hours=float(horas))
    from app.services.sla_service import calendario_sla, sumar_horas_sla
    return sumar_horas_sla(desde, float(horas), calendario_sla(db, None, org_id))


def horas_transcurridas(desde: datetime, hasta: datetime, *, db=None, org_id: Optional[str] = None) -> float:
    """Horas de plazo consumidas entre dos instantes (la inversa de `plazo`)."""
    desde, hasta = _aware(desde), _aware(hasta)
    if not laborable(db, org_id):
        return max(0.0, (hasta - desde).total_seconds() / 3600.0)
    from app.services.sla_service import calendario_sla, horas_sla_entre
    return horas_sla_entre(desde, hasta, calendario_sla(db, None, org_id))


# ── Lo que está esperando (lectura común, sin copiar) ────────────────────────

@dataclass(frozen=True)
class Vencimiento:
    motor: str
    reloj: str
    origen: str          # tabla
    referencia: str      # id de la fila que espera
    vence_en: Optional[datetime]
    organization_id: Optional[str]


class _LectorDeVencimientos:
    """Lee, motor a motor, lo que espera un vencimiento (cada método, una tabla)."""

    def __init__(self, db, org_id: Optional[str], limite: int):
        self.db = db
        self.org_id = org_id
        self.limite = limite
        self.salida: list[Vencimiento] = []

    def _anadir(self, motor, reloj, origen, filas):
        for ref, vence, org in filas:
            self.salida.append(Vencimiento(motor, reloj, origen, str(ref), _aware(vence) if vence else None, org))

    def _org(self, q, modelo):
        return q.filter(modelo.organization_id == self.org_id) if self.org_id else q

    def _bpmn(self):
        from app.models.bpmn_process import BPMNInstanceStep as S
        q = self.db.query(S.id, S.due_at, S.organization_id).filter(S.due_at.isnot(None), S.completed_at.is_(None))
        self._anadir("M1", "bpmn_temporizadores", "bpmn_instance_steps", self._org(q, S).limit(self.limite).all())

    def _aprobaciones(self):
        from app.models.billing_reports import ApprovalRequest as R
        q = self.db.query(R.id, R.step_started_at, R.organization_id).filter(
            R.status == "pending", R.step_started_at.isnot(None))
        # El vencimiento exacto depende del paso (`timeout_hours`); aquí, cuándo empezó a correr.
        self._anadir("M2", "aprobaciones_vencimientos", "approval_requests",
                     self._org(q, R).limit(self.limite).all())

    def _cola(self):
        from app.models.bookings import WorkflowQueueItem as Q
        q = self.db.query(Q.id, Q.execute_at, Q.organization_id).filter(Q.status == "pending")
        self._anadir("M4", "flujos_de_automatizacion_cola", "workflow_queue", self._org(q, Q).limit(self.limite).all())

    def _sd(self):
        from app.models.workflow_designer import WorkflowRun as W, WorkflowRunStatus
        q = self.db.query(W.id, W.wake_at, W.organization_id).filter(
            W.status == WorkflowRunStatus.waiting, W.wake_at.isnot(None))
        self._anadir("M5", "disenador_sd_esperas", "sd_workflow_runs", self._org(q, W).limit(self.limite).all())

    def _demanda(self):
        from app.models.demanda import DemandRequest as D
        q = self.db.query(D.id, D.sla_due_at, D.organization_id).filter(D.sla_due_at.isnot(None))
        self._anadir("M6", "demanda_plazos", "demand_requests", self._org(q, D).limit(self.limite).all())

    def consultas(self) -> tuple:
        return (self._bpmn, self._aprobaciones, self._cola, self._sd, self._demanda)


def vencimientos(db, org_id: Optional[str] = None, limite: int = 500) -> list[Vencimiento]:
    """Todo lo que espera un vencimiento, de los cinco motores, ordenado por cuándo vence.

    Lee las columnas de cada motor (no hay copia). Un motor cuya tabla no está (base a medio
    migrar) se salta. Los vencimientos de aprobaciones se calculan con `plazo()`.
    """
    lector = _LectorDeVencimientos(db, org_id, limite)
    for consulta in lector.consultas():
        try:
            with db.begin_nested():
                consulta()
        except Exception:  # noqa: BLE001 — una tabla que falta no tapa las demás
            logger.warning("vencimientos: no se pudo leer %s", consulta.__name__, exc_info=True)
    lejano = datetime.max.replace(tzinfo=timezone.utc)
    return sorted(lector.salida, key=lambda v: v.vence_en or lejano)[:limite]
