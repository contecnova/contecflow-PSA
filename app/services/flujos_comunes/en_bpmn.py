"""Los flujos de automatización (M4) y el diseñador del Service Desk (M5) sobre el motor BPMN común.

FLUJOS_EN_BPM.md, fase P4 (30-11-2026). Lo que hace este módulo:

- **Interruptor** (`usa_bpmn`): ajuste por empresa `FLUJOS_EN_MOTOR_BPMN` (encendido de serie). Con él
  apagado las ejecuciones NUEVAS de esa empresa vuelven al motor viejo, mientras el motor viejo no se
  haya retirado (P6, `retirada.py`); después ya no hay vuelta atrás por ajuste (la hay bajando la
  migración 239, que borra las copias y deja las tablas viejas como estaban).
- **Proceso al día** (`asegurar_proceso`): la traducción ejecutable (`traduccion.py`) se regenera al
  guardar en el editor (enganche del BPM, con huella). Al arrancar se comprueba la huella y, si el
  enganche aún no ha pasado, se sincroniza en ese momento.
- **Arranque**: M4 desde la cola (que queda como entrada de los disparos, con su retraso); M5 desde la
  API del diseñador o un evento de ticket (dentro de la transacción del ticket, sin confirmar, como el
  motor viejo).
- **Acciones BPMN** `flujo_paso` y `sd_nodo` (`bpmn_acciones`): llaman a la MISMA función de paso de M4
  (`cola_de_flujos.resultado_del_paso`) y al MISMO ejecutor de nodo de M5 (`workflow_engine._execute_node`).
- **Vistas con la forma de siempre**: el historial de M4 (`m4_historial`, la forma de
  `WorkflowExecutionOut`) y las ejecuciones del diseñador (`VistaEjecucionSd`, con los atributos de
  `WorkflowRun`; `workflow_engine.serialize_run`/`serialize_step` las pintan igual). Las pantallas no
  cambian.
- **Convivencia**: lo que está en curso en el motor viejo termina allí (la continuación de la cola
  con `execution_id`, la reanudación de un `sd_workflow_runs`); lo nuevo arranca aquí.
- **Al terminar** (`al_terminar`, gancho de `bpmn_engine`): contadores del flujo de automatización y el
  motivo del fallo con el texto del motor viejo.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Optional

from app.core.codigos_de_error import ErrorConCodigo, error
from app.core.paginacion import paginar_y_exponer
from app.models.billing_reports import AutomationWorkflow, WorkflowExecution as E, WorkflowStep
from app.models.bpmn_process import (
    BPMFlujoOrigen as V,
    BPMNInstance,
    BPMNInstance as I,
    BPMNInstanceStep as S,
    BPMNProcess,
)
from app.models.workflow_designer import WorkflowRunStatus as RS, WorkflowRunStepStatus as PS
from app.services.etiquetas_legibles import etiqueta
from app.services.flujos_comunes import aprobaciones as A

logger = logging.getLogger(__name__)

#: Ajuste por empresa: las ejecuciones nuevas de M4 y M5 arrancan en el motor BPMN común.
AJUSTE = "FLUJOS_EN_MOTOR_BPMN"

ORIGEN_M4, ORIGEN_M5 = "automatizacion_flujo", "disenador_sd"
MOTOR_DE = {ORIGEN_M4: "M4", ORIGEN_M5: "M5"}

#: El tope de nodos automáticos seguidos del motor viejo (`workflow_engine.MAX_STEPS_PER_ADVANCE`).
_MAX_NODOS_SEGUIDOS = 50


def _ahora() -> datetime:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def _utc(d: Optional[datetime]) -> Optional[datetime]:
    if d is None:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _json(texto) -> dict:
    try:
        v = json.loads(texto) if texto else {}
    except (TypeError, ValueError):
        return {}
    return v if isinstance(v, dict) else {}


def _variables(inst) -> dict:
    return _json(inst.variables)


def _contexto(variables: dict) -> dict:
    """Las variables que ve el flujo: sin las internas de la traducción (`__…`)."""
    return {k: v for k, v in (variables or {}).items() if not str(k).startswith("__")}


# ── Interruptor ──────────────────────────────────────────────────────────────

def usa_bpmn(db, org: Optional[str], motor: str) -> bool:
    """¿Arranca en BPMN una ejecución nueva de este motor (M4/M5) en esta empresa?"""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.flujos_comunes import retirada
    if retirada.retirado(db, motor):
        return True
    try:
        from app.services.settings_service import get_runtime_bool
        return bool(get_runtime_bool(db, AJUSTE, org, default=True))
    except Exception:  # sin ajuste legible, lo de serie (encendido
        logger.debug("ajuste %s ilegible; se usa el motor BPMN", AJUSTE, exc_info=True)
        return True


# ── Proceso al día ───────────────────────────────────────────────────────────

def _vinculo(db, org: str, tipo: str, origen_id: str):
    return (db.query(V).filter(V.organization_id == org, V.tipo == tipo, V.origen_id == str(origen_id))
            .populate_existing().first())


def _sincronizar_aparte(org: str, tipo: str, origen_id: str) -> None:
    """Sincroniza en una sesión aparte (no confirma la de quien llama). Lo mejor posible: quien llama
    comprueba después la huella en su propia sesión."""
    # import tardío: ciclo con app.services.bpm.flujos
    from app.services.bpm.flujos import registro
    try:
        from app.db.contexto_de_tenant import con_empresa
        from app.db.session import SessionLocal
        otra = SessionLocal()
        try:
            with con_empresa(otra, org):
                registro.sincronizar_origen(otra, org, tipo, str(origen_id))
        finally:
            otra.close()
    except Exception:  # p. ej. SQLite con la escritura bloqueada por la sesión de quien llama
        logger.info("flujos en BPMN: sincronización aparte de %s %s no posible", tipo, origen_id, exc_info=True)


def asegurar_proceso(db, org: str, tipo: str, origen_id: str, *, permitir_confirmar: bool):
    """El proceso BPM del flujo con la traducción ejecutable de la definición de hoy."""
    # import tardío: ciclo con app.services.bpm.flujos
    from app.services.bpm.flujos import registro
    # import tardío: ciclo con app.services.bpm.flujos.adaptadores
    from app.services.bpm.flujos.adaptadores import ADAPTADORES
    defn = ADAPTADORES[tipo].leer(db, org, str(origen_id))
    if defn is None:
        raise ErrorConCodigo("no_encontrado", detail="flujo no encontrado", que="flujo")
    nueva = registro.huella(defn)
    v = _vinculo(db, org, tipo, origen_id)
    if v is None or v.huella != nueva:
        _sincronizar_aparte(org, tipo, origen_id)
        v = _vinculo(db, org, tipo, origen_id)
        if (v is None or v.huella != nueva) and permitir_confirmar:
            # En la misma sesión (confirma): la cola de M4 y la API del diseñador confirman igualmente.
            registro.sincronizar_origen(db, org, tipo, str(origen_id))
            v = _vinculo(db, org, tipo, origen_id)
    if v is None or v.huella != nueva:
        raise ErrorConCodigo("flujo_sin_proceso_ejecutable", detail="el proceso del flujo no está al día")
    proc = (db.query(BPMNProcess).filter(BPMNProcess.id == v.process_id, BPMNProcess.organization_id == org)
            .populate_existing().first())
    if proc is None:
        raise ErrorConCodigo("flujo_sin_proceso_ejecutable", detail="el flujo no tiene proceso en el BPM")
    return proc


# ── Arranque ─────────────────────────────────────────────────────────────────

def _crear_instancia(db, proc, variables: dict, iniciador_id: Optional[str], *, origen_tipo: str,
                     origen_id: str, objetivo_tipo: Optional[str] = None, objetivo_id: Optional[str] = None):
    from app.services import bpmn_engine as motor
    v = motor.version_ejecutable(db, proc)
    if 'isExecutable="true"' not in (v.bpmn_xml or ""):
        # La versión es aún el diagrama de documentación (paso 1): no se ejecuta.
        raise ErrorConCodigo("flujo_sin_proceso_ejecutable", detail="el proceso del flujo aún no es ejecutable")
    g = motor.leer(v.bpmn_xml)
    if g.problemas or not g.inicio:
        raise ErrorConCodigo("flujo_sin_proceso_ejecutable",
                             detail="; ".join(map(str, g.problemas[:5])) or "sin inicio")
    # Sin clave de negocio: sería un id a la vista en el BPM (regla del usuario); el objeto va en
    # `objetivo_tipo`/`objetivo_id` y la pantalla lo pinta con su rótulo legible.
    inst = BPMNInstance(process_id=proc.id, version=v.version, organization_id=proc.organization_id,
                        status="running", variables=json.dumps(variables, default=str),
                        started_by_user_id=iniciador_id, business_key=None,
                        origen_tipo=origen_tipo, origen_id=str(origen_id),
                        objetivo_tipo=objetivo_tipo, objetivo_id=str(objetivo_id) if objetivo_id else None)
    db.add(inst)
    db.flush()
    motor._Corrida(db, inst, g).avanzar([(g.inicio, None)])
    motor._auditar(db, None, "CREATE", inst, proc.name,
                   {"version": v.version, "status": inst.status, "origen": {"tipo": origen_tipo, "id": str(origen_id)},
                    **({"objetivo": {"tipo": objetivo_tipo, "id": str(objetivo_id)}} if objetivo_id else {})})
    return inst


def _seguir(db, inst, confirmar: bool) -> dict:
    """Ejecuta ya lo automático de la instancia (como el motor viejo, en la misma llamada).

    Devuelve el recuento del motor (`jobs_done`, `jobs_failed`)."""
    from app.services import bpmn_engine as motor
    if confirmar:
        db.commit()
        return motor.ejecutar_trabajos(db, instancia_id=inst.id) or {}
    return motor.ejecutar_trabajos(db, instancia_id=inst.id, en_linea=True) or {}


# ── M4 · flujos de automatización ────────────────────────────────────────────

def m4_arrancar(db, item, now) -> bool:
    """Un disparo de la cola arranca una instancia BPMN del proceso del flujo (y confirma).

    Devuelve si algún paso falló ya en esta llamada (o la instancia quedó `failed`): «Ejecutar
    ahora» lo cuenta en `errors`, como con la cola vieja. El elemento de la cola queda `done`
    igualmente: los reintentos son del paso, dentro de la instancia.
    """

    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bookings_service import cola_de_flujos as cola
    from app.services.flujos_comunes import retirada  # import tardío: ídem
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == item.workflow_id).first()
    if not wf or getattr(wf.status, "value", wf.status) != "active":
        # Como el viejo: borrado o desactivado después de encolar → se cierra sin ejecutar ni contar error.
        item.status = "done"
        db.commit()
        return False
    try:
        proc = asegurar_proceso(db, item.organization_id, ORIGEN_M4, wf.id, permitir_confirmar=True)
    except Exception:  # sin traducción: el viejo, mientras exista
        if retirada.retirado(db, "M4"):
            raise
        logger.warning("flujo %s: sin proceso ejecutable; se ejecuta en el motor viejo", wf.id, exc_info=True)
        cola._procesar_un_elemento(db, item, now)
        return False
    contexto = _json(item.trigger_data) if (item.trigger_data or "").strip().startswith("{") else {}
    inst = _crear_instancia(db, proc, contexto, None, origen_tipo=ORIGEN_M4, origen_id=wf.id)
    # Contadores como en el P0: `run_count` al empezar; éxitos y errores al terminar (`al_terminar`).
    wf.run_count = (wf.run_count or 0) + 1
    wf.last_run_at = now
    item.bpmn_instance_id = inst.id
    item.status = "done"
    item.processed_at = now
    cuenta = _seguir(db, inst, confirmar=True)
    db.commit()
    db.refresh(inst)
    return bool(cuenta.get("jobs_failed")) or inst.status == "failed"


def ejecutar_paso_m4(db, inst, paso, cfg: dict, variables: dict) -> dict:
    """Acción BPMN `flujo_paso`: un paso M4 con la función de paso del motor viejo."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bookings_service.cola_de_flujos import resultado_del_paso
    if inst.origen_tipo != ORIGEN_M4:
        raise error(422, "bpm_accion_desconocida", accion="flujo_paso")
    paso_m4 = SimpleNamespace(id=cfg.get("paso"), name=cfg.get("nombre"), step_type=cfg.get("tipo") or "action")
    resultado = resultado_del_paso(db, paso_m4, cfg.get("config") or {}, _contexto(variables),
                                   SimpleNamespace(workflow_id=inst.origen_id))
    if not resultado.get("ok", True):
        # El borde de error (tras los reintentos) lleva la instancia a «fallida», como la cola vieja.
        texto = str(resultado.get("error") or "workflow_step_failed")
        raise ErrorConCodigo("flujo_paso_fallido", detail=texto[:300], error=texto[:300])
    return {"__paso": resultado}


def _nombres_de_pasos_m4(db, wf_id: str) -> dict:
    # import tardío: ciclo con app.services.flujos_comunes.traduccion
    from app.services.flujos_comunes.traduccion import sid
    return {f"N_{sid(s.id)}": (s.name or getattr(s.step_type, "value", s.step_type))
            for s in db.query(WorkflowStep).filter(WorkflowStep.workflow_id == wf_id)}


def _m4_como_ejecucion(db, inst, nombres: dict) -> dict:
    """Una instancia BPMN con la forma de `WorkflowExecutionOut` (historial de siempre)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bookings_service.cola_de_flujos import _anotar_metricas_del_flujo
    log: list = []
    hechos = 0
    esperando = False
    for s in db.query(S).filter(S.instance_id == inst.id).order_by(S.created_at, S.id):
        res = _json(s.result)
        if "__paso" in res and isinstance(res["__paso"], dict):
            log.append(res["__paso"])
            hechos += 1
        elif s.element_type == "intermediateCatchEvent" and s.element_id.startswith("N_"):
            entrada = {"step": nombres.get(s.element_id) or s.name, "ok": True,
                       "waiting_until": _utc(s.due_at).isoformat() if s.due_at else None}
            log.append(entrada)
            if s.status == "active":
                esperando = True
            else:
                hechos += 1
        elif s.element_type == "serviceTask" and res.get("detail") and s.status != "active":
            log.append({"step": nombres.get(s.element_id) or s.name, "ok": False, "error": res.get("detail")})
    if log and not any(isinstance(x.get("workflow_metrics"), dict) for x in log):
        _anotar_metricas_del_flujo(log)
    estado = {"completed": "completed", "failed": "failed", "cancelled": "cancelled"}.get(
        inst.status, "waiting" if esperando else "running")
    return {
        "id": inst.id,
        "status": estado,
        "current_step": hechos,
        "steps_log": log,
        "error": inst.error,
        "started_at": str(inst.started_at)[:16],
        "completed_at": str(inst.ended_at)[:16] if inst.ended_at else None,
        "_inicio": _utc(inst.started_at),
    }


def m4_historial(db, wf_id: str, page: int, page_size: int, response=None) -> list[dict]:
    """Historial de un flujo de automatización: instancias BPMN (+ las del motor viejo mientras conviven)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.flujos_comunes import retirada
    q = db.query(I).filter(I.origen_tipo == ORIGEN_M4, I.origen_id == str(wf_id)).order_by(I.started_at.desc())
    nombres = _nombres_de_pasos_m4(db, wf_id)
    if retirada.retirado(db, "M4"):
        filas = paginar_y_exponer(q, page, page_size, response, "workflow_executions").items
        return [{k: v for k, v in _m4_como_ejecucion(db, i, nombres).items() if not k.startswith("_")}
                for i in filas]
    page = max(1, int(page or 1))
    page_size = max(1, int(page_size or 50))
    hasta = page * page_size
    viejas = db.query(E).filter(E.workflow_id == wf_id).order_by(E.started_at.desc())
    total = q.count() + viejas.count()
    filas = [_m4_como_ejecucion(db, i, nombres) for i in q.limit(hasta).all()]
    for e in viejas.limit(hasta).all():
        filas.append({"id": e.id, "status": e.status, "current_step": e.current_step,
                      "steps_log": json.loads(e.steps_log) if e.steps_log else [], "error": e.error,
                      "started_at": str(e.started_at)[:16],
                      "completed_at": str(e.completed_at)[:16] if e.completed_at else None,
                      "_inicio": _utc(e.started_at)})
    minimo = datetime.min.replace(tzinfo=timezone.utc)
    filas.sort(key=lambda f: f["_inicio"] or minimo, reverse=True)
    pagina = filas[(page - 1) * page_size: hasta]
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    return [{k: v for k, v in f.items() if not k.startswith("_")} for f in pagina]


# ── M5 · diseñador del Service Desk ──────────────────────────────────────────

def _motor_sd():
    from app.services.service_desk import workflow_engine as E
    return E


def sd_arrancar(db, bp, *, target_entity_type: Optional[str], target_entity_id: Optional[str],
                context: Optional[dict], user_id: Optional[str], organization_id: Optional[str],
                confirmar: bool) -> str:
    """Arranca una ejecución del blueprint en el motor BPMN. Devuelve el id (el de la instancia).

    Mismas comprobaciones que `workflow_engine.start_run` (versión publicada, nodo de inicio)."""
    E = _motor_sd()
    pub = E._get_published_version(db, bp.id)
    if not pub:
        raise ErrorConCodigo("blueprint_sin_publicar",
                             detail="blueprint sin versión publicada — publica una versión antes de ejecutar")
    if not E._start_node_id(E._graph_of(pub)):
        raise ErrorConCodigo("blueprint_sin_inicio", detail="blueprint sin nodo 'start'")
    org = organization_id or bp.organization_id
    proc = asegurar_proceso(db, org, ORIGEN_M5, bp.id, permitir_confirmar=confirmar)
    variables = {**(context or {}), "__bp_version_id": pub.id, "__bp_version": pub.version}
    inst = _crear_instancia(db, proc, variables, user_id, origen_tipo=ORIGEN_M5, origen_id=bp.id,
                            objetivo_tipo=target_entity_type, objetivo_id=target_entity_id)
    _seguir(db, inst, confirmar)
    return inst.id


def _pasos_automaticos_seguidos(db, inst) -> int:
    n = 0
    for tipo, espera in (db.query(S.element_type, S.wait_kind).filter(S.instance_id == inst.id)
                         .order_by(S.created_at.desc()).limit(_MAX_NODOS_SEGUIDOS * 3)):
        if espera in ("decision", "timer", "task") or tipo == "startEvent":
            break
        if tipo == "serviceTask":
            n += 1
    return n


def ejecutar_nodo_m5(db, inst, paso, cfg: dict, variables: dict) -> dict:
    """Acción BPMN `sd_nodo`: un nodo automático del diseñador con el ejecutor del motor viejo."""
    if inst.origen_tipo != ORIGEN_M5:
        raise error(422, "bpm_accion_desconocida", accion="sd_nodo")
    # import tardío: ciclo con app.services.flujos_comunes.traduccion
    from app.services.flujos_comunes.traduccion import var_rama
    E = _motor_sd()
    if _pasos_automaticos_seguidos(db, inst) > _MAX_NODOS_SEGUIDOS:
        raise ErrorConCodigo("flujo_posible_bucle",
                             detail="límite de pasos alcanzado en un solo avance (posible bucle)")
    nodo, tipo = str(cfg.get("nodo")), str(cfg.get("tipo") or "")
    antes = _contexto(variables)
    ejecucion = SimpleNamespace(id=inst.id, organization_id=inst.organization_id,
                                target_entity_type=inst.objetivo_tipo, target_entity_id=inst.objetivo_id,
                                context_json=dict(antes), created_by_user_id=inst.started_by_user_id,
                                blueprint_id=inst.origen_id)
    rama, carga, _espera = E._execute_node(tipo, cfg.get("config") or {}, ejecucion, db)
    despues = ejecucion.context_json or {}
    salida = {k: v for k, v in despues.items() if antes.get(k) != v}
    salida.update({var_rama(nodo): rama, "__rama": rama, "__pago": carga, "__nodo": nodo, "__tipo": tipo})
    return salida


@dataclass
class VistaPasoSd:
    """Un paso de la instancia con los atributos de `WorkflowRunStep`."""
    id: str
    node_id: str
    node_type: str
    status: Any
    branch_taken: Optional[str]
    payload_json: dict
    error: Optional[str]
    created_at: Optional[datetime]
    completed_at: Optional[datetime]


@dataclass
class VistaEjecucionSd:
    """Una instancia BPMN de un flujo del diseñador con los atributos de `WorkflowRun`."""
    id: str
    organization_id: str
    blueprint_id: str
    blueprint_version_id: Optional[str]
    blueprint_version: int
    target_entity_type: Optional[str]
    target_entity_id: Optional[str]
    status: Any
    current_node_id: Optional[str]
    wake_at: Optional[datetime]
    last_error: Optional[str]
    context_json: dict
    created_by_user_id: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    steps: list = field(default_factory=list)
    _instancia_id: str = ""
    _db: Any = field(default=None, repr=False, compare=False)


def rotulos_de_vista(vista: "VistaEjecucionSd", calculado: Optional[dict] = None) -> dict:
    """Los rótulos legibles de `workflow_engine.serialize_run` (sin ids a la vista) para una vista. `calculado`:
    `{"rotulo": …}` si la lista ya lo ha buscado (PENDIENTE 89)."""
    tipo_nodo = next((s.node_type for s in reversed(vista.steps)
                      if s.node_id == vista.current_node_id and s.node_type != "(engine)"), None) \
        if vista.current_node_id else None
    if vista._db is None:
        return {"target_entity_label": None, "current_node_type": tipo_nodo}
    if calculado is not None:
        return {"target_entity_label": calculado["rotulo"], "current_node_type": tipo_nodo}
    return {"target_entity_label": etiqueta(vista._db, vista.organization_id, vista.target_entity_type,
                                            vista.target_entity_id),
            "current_node_type": tipo_nodo}


class _Traducciones:
    """Traducción del grafo de cada versión del blueprint, una vez por llamada."""

    def __init__(self, db):
        self.db, self._cache = db, {}

    def de(self, version_id: Optional[str]):
        if not version_id:
            return None, {}
        if version_id not in self._cache:
            from app.models.workflow_designer import WorkflowBlueprintVersion as V
            # import tardío: ciclo con app.services.flujos_comunes.traduccion
            from app.services.flujos_comunes.traduccion import traducir_disenador
            v = self.db.query(V).filter(V.id == version_id).first()
            grafo = _json(v.graph_json) if v is not None else {}
            self._cache[version_id] = (traducir_disenador(grafo) if grafo else None, grafo)
        return self._cache[version_id]


def _config_de_nodo(grafo: dict, nodo_id: Optional[str]) -> dict:
    E = _motor_sd()
    n = E._node_by_id(grafo, nodo_id) if nodo_id else None
    return E._node_config(n) if n else {}


def _es_nodo_fallido(s, res: dict) -> bool:
    """El paso de servicio que falló: el motor viejo no lo anotaba (anotaba el error del motor)."""
    return bool(s.element_type == "serviceTask" and res.get("detail") and "__rama" not in res
                and s.status != "active")


def _rama_tomada(res: dict, activo: bool, tipo: str, rama_de_flujo: dict) -> Optional[str]:
    rama = res.get("__rama")
    if rama is not None or activo:
        return rama
    if res.get("flow_ids"):
        return rama_de_flujo.get(res["flow_ids"][0], "next")
    return "end" if tipo == "end" else "next"


def _carga_del_paso(s, res: dict, grafo, nodo: str, tipo: str) -> dict:
    """La carga que el diseñador guardaba en el paso (la anotada o, si no, la de la configuración del nodo)."""
    carga = res.get("__pago")
    if carga is None:
        cfg = _config_de_nodo(grafo, nodo)
        if tipo == "approval":
            carga = {"approver_role": cfg.get("approver_role"), "deadline_hours": cfg.get("deadline_hours")}
        elif tipo == "wait":
            carga = {"wait_minutes": cfg.get("wait_minutes"), "until_field": cfg.get("until_field"),
                     **({"wake_at": _utc(s.due_at).isoformat()} if s.due_at else {})}
        else:
            carga = {}
    if res.get("resume"):
        carga = {**carga, "resume": res["resume"]}
    return carga


def _paso_de_vista(s, res: dict, nodo: str, tipo: str, activo: bool, inst, grafo, rama_de_flujo: dict,
                   PS) -> VistaPasoSd:
    """Un paso BPMN en la forma de un paso del diseñador."""
    rama = _rama_tomada(res, activo, tipo, rama_de_flujo)
    carga = _carga_del_paso(s, res, grafo, nodo, tipo)
    return VistaPasoSd(id=s.id, node_id=nodo, node_type=tipo,
                       status=PS.waiting if activo else (PS.error if res.get("error") and inst.importado_de
                                                         else PS.done),
                       branch_taken=None if activo else rama, payload_json=carga or {},
                       error=res.get("error") if inst.importado_de else None,
                       created_at=s.created_at, completed_at=s.completed_at)


def _vista(db, inst, traducciones: Optional[_Traducciones] = None) -> VistaEjecucionSd:
    traducciones = traducciones or _Traducciones(db)
    variables = _variables(inst)
    trad, grafo = traducciones.de(variables.get("__bp_version_id"))
    nodo_de = trad.nodo if trad else {}
    tipos = trad.tipos if trad else {}
    rama_de_flujo = {fid: rama for flujos in (trad.ramas_de_aprobacion.values() if trad else [])
                     for (rama, _d, fid) in flujos}
    pasos: list[VistaPasoSd] = []
    actual = espera_hasta = None
    esperando = False
    ultimo_nodo = None
    for s in db.query(S).filter(S.instance_id == inst.id).order_by(S.created_at, S.id):
        res = _json(s.result)
        nodo = res.get("__nodo") or nodo_de.get(s.element_id)
        if nodo is None:
            continue   # compuertas de rama, bordes y fines de error de la traducción
        if _es_nodo_fallido(s, res):
            ultimo_nodo = nodo
            continue
        tipo = res.get("__tipo") or tipos.get(s.element_id) or s.element_type
        activo = s.status == "active"
        pasos.append(_paso_de_vista(s, res, nodo, tipo, activo, inst, grafo, rama_de_flujo, PS))
        ultimo_nodo = nodo
        if activo and s.wait_kind in ("decision", "timer", "task", "job", "retry", "incident"):
            actual = nodo
            if s.wait_kind in ("decision", "timer", "task"):
                esperando = True
            if s.wait_kind == "timer":
                espera_hasta = _utc(s.due_at)
    if inst.status == "failed" and not inst.importado_de:
        pasos.append(VistaPasoSd(id=f"{inst.id}:motor", node_id=str(ultimo_nodo or ""), node_type="(engine)",
                                 status=PS.error, branch_taken=None, payload_json={}, error=inst.error,
                                 created_at=inst.ended_at, completed_at=None))
    estado = {"completed": RS.completed, "cancelled": RS.cancelled, "failed": RS.error}.get(
        inst.status, RS.waiting if (esperando or inst.status == "suspended") else RS.running)
    if estado == RS.error:
        actual = ultimo_nodo
    return VistaEjecucionSd(
        id=inst.id, organization_id=inst.organization_id, blueprint_id=inst.origen_id,
        blueprint_version_id=variables.get("__bp_version_id"), blueprint_version=int(variables.get("__bp_version") or 0),
        target_entity_type=inst.objetivo_tipo, target_entity_id=inst.objetivo_id, status=estado,
        current_node_id=None if estado in (RS.completed, RS.cancelled) else actual,
        wake_at=espera_hasta, last_error=inst.error, context_json=_contexto(variables),
        created_by_user_id=inst.started_by_user_id, started_at=inst.started_at, completed_at=inst.ended_at,
        steps=pasos, _instancia_id=inst.id, _db=db,
    )


def sd_vista(db, run_id: str, org: Optional[str] = None) -> Optional[VistaEjecucionSd]:
    q = db.query(I).filter(I.id == run_id, I.origen_tipo == ORIGEN_M5)
    if org:
        q = q.filter(I.organization_id == org)
    inst = q.populate_existing().first()
    return _vista(db, inst) if inst is not None else None


def sd_listar(db, org: Optional[str], *, blueprint_id: Optional[str] = None, status: Optional[str] = None,
              limit: int = 50) -> list[VistaEjecucionSd]:
    q = db.query(I).filter(I.origen_tipo == ORIGEN_M5)
    if org:
        q = q.filter(I.organization_id == org)
    if blueprint_id:
        q = q.filter(I.origen_id == str(blueprint_id))
    estados = {"completed": ("completed",), "cancelled": ("cancelled",), "error": ("failed",),
               "running": ("running", "suspended"), "waiting": ("running", "suspended")}
    if status:
        q = q.filter(I.status.in_(estados.get(status, (status,))))
    traducciones = _Traducciones(db)
    salida = []
    for inst in q.order_by(I.started_at.desc()).limit(max(1, limit) * (3 if status in ("running", "waiting") else 1)):
        v = _vista(db, inst, traducciones)
        if status and getattr(v.status, "value", v.status) != status:
            continue
        salida.append(v)
        if len(salida) >= limit:
            break
    return salida


def mezclar_por_inicio(a: list, b: list, limit: int) -> list:
    minimo = datetime.min.replace(tzinfo=timezone.utc)
    return sorted(list(a) + list(b), key=lambda r: _utc(r.started_at) or minimo, reverse=True)[:limit]


def sd_hay_viva(db, org: str, blueprint_id: str, objetivo_tipo: str, objetivo_id: str) -> bool:
    return db.query(I.id).filter(
        I.organization_id == org, I.origen_tipo == ORIGEN_M5, I.origen_id == str(blueprint_id),
        I.objetivo_tipo == objetivo_tipo, I.objetivo_id == str(objetivo_id),
        I.status.in_(("running", "suspended"))).first() is not None


def _instancia(db, vista: VistaEjecucionSd):
    return db.query(I).filter(I.id == vista._instancia_id, I.organization_id == vista.organization_id).first()


def _fallar(db, inst, motivo: str, codigo: str = "sin_transicion") -> None:
    """La instancia termina con error (lo activo se cancela), como `_record_error` del viejo."""
    from app.services import bpmn_engine as motor
    g = motor._grafo(db, inst)
    corrida = motor._Corrida(db, inst, g)
    corrida.cancelar_ambito(None)
    corrida.pendientes.clear()
    motor._fallar(inst, "bpmn_error", motivo, code=codigo)
    inst.error = motivo[:500]
    motor._auditar(db, None, "FAIL", inst, None, {"error": motivo[:300]})
    db.flush()
    al_terminar(db, inst)


def sd_reanudar(db, vista: VistaEjecucionSd, *, branch: Optional[str], payload: Optional[dict], user) -> None:
    """`resume` del diseñador sobre la instancia: aprobación (rama elegida) o espera adelantada."""
    from app.services import bpmn_engine as motor
    E = _motor_sd()
    inst = _instancia(db, vista)
    if inst is None:
        raise error(404, "no_encontrado", detail="Run not found", que="ejecucion")
    paso = (db.query(S).filter(S.instance_id == inst.id, S.status == "active",
                               S.wait_kind.in_(("decision", "timer", "task")))
            .order_by(S.created_at.desc()).first())
    if paso is None or inst.status != "running":
        raise ErrorConCodigo("ejecucion_no_en_espera", detail=f"run no está en waiting (estado actual: {inst.status})",
                             estado=getattr(vista.status, "value", vista.status))
    trad, grafo = _Traducciones(db).de(_variables(inst).get("__bp_version_id"))
    nodo = (trad.nodo.get(paso.element_id) if trad else None) or vista.current_node_id
    rama = branch or "next"
    if paso.wait_kind == "timer":
        g = motor._grafo(db, inst)
        n = g.nodos.get(paso.element_id)
        motor._cerrar_paso(paso, "completed")
        corrida = motor._Corrida(db, inst, g)
        corrida.salir(n)
        corrida.avanzar([])
        motor._auditar(db, user, "COMPLETE", inst, None, {"step": paso.element_id, "step_id": paso.id})
        db.commit()
        motor.ejecutar_trabajos(db, instancia_id=inst.id)
        return
    E._exigir_aprobador(db, _config_de_nodo(grafo, nodo), getattr(user, "id", None))
    flujos = trad.ramas_de_aprobacion.get(nodo, []) if trad else []
    fid = next((f for (r, _d, f) in flujos if r == rama), None) or next((f for (r, _d, f) in flujos if r == "*"), None)
    if fid is None:
        _fallar(db, inst, f"sin transición desde {nodo!r} branch={rama!r}")
        return
    paso_id = paso.id
    motor.completar(db, inst, paso_id, user, variables={"__rama": rama}, flow_id=fid)
    if payload:
        p = db.query(S).filter(S.id == paso_id).first()
        if p is not None:
            p.result = json.dumps({**_json(p.result), "resume": {"by": getattr(user, "id", None), "payload": payload}},
                                  default=str)
            db.flush()


def sd_cancelar(db, vista: VistaEjecucionSd, *, reason: Optional[str], user) -> None:
    """`cancel_run` sobre la instancia (lo terminado no cambia; una con error pasa a cancelada, como antes)."""
    from app.services import bpmn_engine as motor
    inst = _instancia(db, vista)
    if inst is None or inst.status in ("completed", "cancelled"):
        return
    if inst.status == "failed":
        inst.status = "cancelled"
        inst.ended_at = _ahora()
        if reason:
            inst.error = reason[:500]
        motor._auditar(db, user, "CANCEL", inst, None, {"status": "cancelled"})
        db.flush()
        return
    motor.cancelar(db, inst, user)
    if reason:
        inst.error = reason[:500]
        db.flush()


# ── Ganchos del motor BPMN ───────────────────────────────────────────────────

def antes_de_completar(db, inst, paso, user) -> None:
    """La aprobación de un flujo del diseñador: segregación común (quien lanzó no aprueba)."""
    if inst.origen_tipo == ORIGEN_M5 and paso.wait_kind == "decision":
        A.exigir_segregacion(db, inst.started_by_user_id, user, "sd_workflow_run", inst.id)


def _motivo_del_fallo(db, inst) -> Optional[str]:
    """El texto del fallo con las palabras del motor viejo (lo que pintan sus pantallas)."""
    codigo = _json(inst.error_params).get("code")
    pasos = db.query(S).filter(S.instance_id == inst.id).order_by(S.created_at.desc(), S.id.desc()).all()
    if codigo == "ejecutor_fallo":
        for s in pasos:
            res = _json(s.result)
            if s.element_type == "serviceTask" and res.get("detail"):
                if inst.origen_tipo == ORIGEN_M4:
                    return str(res["detail"])[:500]
                cfg = _json(_cfg_de_accion(db, inst, s.element_id))
                return f"executor {cfg.get('tipo') or s.element_type} falló: {res['detail']}"[:500]
    if codigo == "sin_transicion":
        for s in pasos:
            res = _json(s.result)
            if "__rama" in res:
                return f"sin transición desde {res.get('__nodo')!r} branch={res['__rama']!r}"[:500]
    return None


def _cfg_de_accion(db, inst, element_id: str) -> str:
    from app.services import bpmn_engine as motor
    try:
        n = motor._grafo(db, inst).nodos.get(element_id)
        return n.ext.get("actionConfig") or "{}" if n is not None else "{}"
    except Exception:  # solo para el texto del motivo
        logger.warning("_cfg_de_accion: excepcion ignorada", exc_info=True)
        return "{}"


def al_terminar(db, inst) -> None:
    """Gancho de `bpmn_engine` al terminar una instancia de flujo (una sola vez por instancia)."""
    variables = _variables(inst)
    if variables.get("__cerrada") or inst.importado_de:
        return
    inst.variables = json.dumps({**variables, "__cerrada": True}, default=str)
    if inst.status == "failed":
        # El texto genérico del motor («Error BPMN «…» sin capturar») se cambia por el del motor viejo;
        # el que ya puso `_fallar` (rama de aprobación sin salida) se respeta.
        motivo = _motivo_del_fallo(db, inst) if (inst.error or "").startswith("Error BPMN") else None
        if motivo:
            inst.error = motivo
        codigo = _json(inst.error_params).get("code")
        if codigo in ("ejecutor_fallo", "sin_transicion"):
            # En el BPM se lee traducido (`bpm.error_flujo_*`), no como «error de negocio <código>».
            inst.error_code = f"flujo_{codigo}"
    if inst.origen_tipo == ORIGEN_M4:
        wf = db.get(AutomationWorkflow, inst.origen_id)
        if wf is not None:
            if inst.status == "completed":
                wf.success_count = (wf.success_count or 0) + 1
                wf.last_run_at = _ahora()
            elif inst.status == "failed":
                wf.error_count = (wf.error_count or 0) + 1
