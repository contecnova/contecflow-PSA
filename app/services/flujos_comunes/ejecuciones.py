"""UNA forma de leer las ejecuciones de todos los flujos, con su duración (FLUJOS_EN_BPM.md P0 y P6).

Cada motor sigue escribiendo su propio registro (es la auditoría de su dominio y lo leen sus
pantallas): `bpmn_instances`, `approval_requests`, `automation_executions`, `workflow_executions`,
`sd_workflow_runs` y `demand_requests`. Lo que faltaba era una forma común de leerlas, y que todas
midieran: hasta el 30-11-2026 `workflow_executions` se escribía al terminar con inicio = fin y
siempre «completed» (P0 lo arregla: se abre al empezar, pasa por «waiting» en las esperas y se
cierra al terminar o fallar).

`ejecuciones()` devuelve la misma forma para todos (`Ejecucion`): motor, definición, estado común
(`en_curso`, `esperando`, `terminada`, `fallida`, `cancelada`), inicio, fin y duración en
segundos. No copia nada: lee cada tabla. Un motor cuya tabla no está se salta.

P4/P6 (30-11-2026): las ejecuciones nuevas de M4 y M5 son instancias BPMN (`origen_tipo`); salen con
motor M1 y el tipo y la definición de su editor. Retirado el motor viejo, su tabla ya no se lee (su
historial está copiado en `bpmn_instances`).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

ESTADOS = ("en_curso", "esperando", "terminada", "fallida", "cancelada")

_COMUN = {
    "running": "en_curso", "in_progress": "en_curso", "pending": "esperando", "waiting": "esperando",
    "on_hold": "esperando", "completed": "terminada", "approved": "terminada", "rejected": "terminada",
    "done": "terminada", "success": "terminada", "ok": "terminada", "failed": "fallida", "error": "fallida",
    "closed": "terminada", "incident": "fallida", "cancelled": "cancelada", "canceled": "cancelada", "withdrawn": "cancelada",
}


def estado_comun(estado) -> str:
    if isinstance(estado, bool):  # reglas de automatización: `success`
        return "terminada" if estado else "fallida"
    valor = str(getattr(estado, "value", estado) or "").lower()
    return _COMUN.get(valor, "en_curso")


def _utc(d: Optional[datetime]) -> Optional[datetime]:
    if d is None:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class Ejecucion:
    motor: str
    tipo: str               # el tipo de flujo del BPM (bpmn, aprobacion, automatizacion_regla…)
    definicion_id: Optional[str]
    ejecucion_id: str
    estado: str             # uno de ESTADOS
    inicio: Optional[datetime]
    fin: Optional[datetime]
    organization_id: Optional[str]

    @property
    def duracion_segundos(self) -> Optional[float]:
        """Solo de las que acabaron y con un fin posterior al inicio (sin ceros falsos)."""
        if self.inicio is None or self.fin is None or self.estado not in ("terminada", "fallida", "cancelada"):
            return None
        segundos = (_utc(self.fin) - _utc(self.inicio)).total_seconds()
        return segundos if segundos > 0 else None


def _fuentes():
    """(motor, tipo, modelo, definición, inicio, fin, estado) de cada registro de ejecución."""
    from app.models.automations import AutomationExecution
    from app.models.billing_reports import ApprovalRequest, WorkflowExecution
    from app.models.bpmn_process import BPMNInstance
    from app.models.demanda import DemandRequest
    from app.models.workflow_designer import WorkflowRun
    return (
        ("M1", "bpmn", BPMNInstance, "process_id", "started_at", "ended_at", "status"),
        ("M2", "aprobacion", ApprovalRequest, "workflow_id", "created_at", "completed_at", "status"),
        ("M3", "automatizacion_regla", AutomationExecution, "rule_id", "executed_at", "executed_at", "success"),
        ("M4", "automatizacion_flujo", WorkflowExecution, "workflow_id", "started_at", "completed_at", "status"),
        ("M5", "disenador_sd", WorkflowRun, "blueprint_id", "started_at", "completed_at", "status"),
        ("M6", "demanda", DemandRequest, "flow_id", "created_at", "closed_at", "status"),
    )


#: Motor viejo → el `origen_tipo` con el que sus ejecuciones nuevas salen como instancias BPMN (P4).
_ORIGEN_DE_MOTOR = {"M4": "automatizacion_flujo", "M5": "disenador_sd"}


def _de_otro_motor(motor: Optional[str], m: str) -> bool:
    """La fuente `m` no se lee si se pidió otro motor (la de M1 sí sirve para M4 y M5)."""
    return bool(motor and m != motor and not (m == "M1" and motor in ("M4", "M5")))


def _leer_filas(db, modelo, cols, columnas: tuple, desde: datetime, org_id: Optional[str],
                limite: int) -> tuple[Optional[list], bool]:
    """(filas, de_flujo) de una fuente; filas None si la tabla no se pudo leer (no tapa las demás)."""
    col_def, col_ini, col_fin, col_est = columnas
    ini_c = getattr(modelo, col_ini)
    campos = [modelo.id, getattr(modelo, col_def) if col_def in cols else modelo.id, ini_c,
              getattr(modelo, col_fin) if col_fin in cols else ini_c,
              getattr(modelo, col_est) if col_est in cols else ini_c, modelo.organization_id]
    de_flujo = "origen_tipo" in cols
    if de_flujo:
        campos += [modelo.origen_tipo, modelo.origen_id]
    try:
        with db.begin_nested():
            q = db.query(*campos).filter(ini_c >= desde)
            if org_id:
                q = q.filter(modelo.organization_id == org_id)
            return q.order_by(ini_c.desc()).limit(limite).all(), de_flujo
    except Exception:  # noqa: BLE001 — una tabla que falta no tapa las demás
        logger.warning("ejecuciones: no se pudo leer %s", modelo.__tablename__, exc_info=True)
        return None, de_flujo


def _ejecucion_de_fila(fila, m: str, tipo: str, motor: Optional[str], de_flujo: bool, cols,
                       col_fin: str, col_est: str) -> Optional[Ejecucion]:
    """La fila en la forma común; None si es de otro motor que el pedido."""
    eid, def_id, ini, fin, est, org = fila[:6]
    tipo_fila, motor_fila = tipo, m
    if de_flujo and fila[6]:
        # FLUJOS_EN_BPM P4: una instancia BPMN de un flujo de automatización o del diseñador;
        # el motor que la ejecuta es M1 y la definición es la de su editor.
        tipo_fila, def_id = fila[6], fila[7]
    if motor and motor != motor_fila and not (de_flujo and fila[6] and _ORIGEN_DE_MOTOR.get(motor) == fila[6]):
        return None
    return Ejecucion(motor=motor_fila, tipo=tipo_fila, definicion_id=None if def_id == eid else def_id,
                     ejecucion_id=str(eid), estado=estado_comun(est) if col_est in cols else "terminada",
                     inicio=_utc(ini), fin=_utc(fin) if col_fin in cols else None,
                     organization_id=org)


def ejecuciones(db, org_id: Optional[str], desde: datetime, *, motor: Optional[str] = None,
                limite: int = 2000) -> list[Ejecucion]:
    """Las ejecuciones de todos los motores (o de uno) desde una fecha, en la forma común."""
    salida: list[Ejecucion] = []
    try:
        fuentes = _fuentes()
    except Exception:  # noqa: BLE001 — sin modelos (instalación parcial) no hay nada que leer
        logger.warning("ejecuciones: no se pudieron cargar los modelos", exc_info=True)
        return salida
    from app.services.flujos_comunes import retirada
    for m, tipo, modelo, col_def, col_ini, col_fin, col_est in fuentes:
        if _de_otro_motor(motor, m):
            continue
        # FLUJOS_EN_BPM P6: retirado el motor viejo, su historial está copiado en `bpmn_instances`
        # (se lee abajo como M1 con su tipo de origen): su tabla ya no se lee, o saldría dos veces.
        if m in ("M4", "M5") and retirada.retirado(db, m):
            continue
        cols = modelo.__table__.columns
        if col_ini not in cols:
            continue
        filas, de_flujo = _leer_filas(db, modelo, cols, (col_def, col_ini, col_fin, col_est), desde, org_id, limite)
        if filas is None:
            continue
        for fila in filas:
            e = _ejecucion_de_fila(fila, m, tipo, motor, de_flujo, cols, col_fin, col_est)
            if e is not None:
                salida.append(e)
    return salida
