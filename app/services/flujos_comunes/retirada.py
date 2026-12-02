"""Retirada del motor viejo de M4 y M5 (FLUJOS_EN_BPM.md, fase P6).

Cuándo: cuando **no queda nada en curso** en el motor viejo (ni ejecuciones `running`/`waiting` ni
continuaciones en la cola) y **ninguna empresa** tiene el interruptor `FLUJOS_EN_MOTOR_BPMN` apagado.
Lo comprueba el reloj común cada hora (`retirar_si_vacio`, reloj `flujos_retirada`); también se
puede lanzar a mano (`retirar`).

Qué hace, por motor y sin pérdida:

1. Pone al día el BPM de cada empresa (`registro.sincronizar_empresa`): cada flujo tiene su proceso.
2. **Copia** cada ejecución terminada del motor viejo a `bpmn_instances` (mismo id: los enlaces y las
   pantallas siguen encontrándola), con sus pasos (`bpmn_instance_steps`), el origen
   (`origen_tipo`/`origen_id`), el objeto (ticket…) y `importado_de` con la tabla de donde viene.
3. **Comprueba fila a fila** (empresa, estado, origen, inicio, fin y número de pasos de cada una). Si
   una sola no cuadra, deshace todo y no retira (queda anotado en el log y en la auditoría).
4. Marca el motor como `retirado` (`flujos_motor_viejo`) y lo deja en la auditoría (`FLUJOS_RETIRADA`).

Sus tablas de ejecución (`workflow_executions`, `sd_workflow_runs`, `sd_workflow_run_steps`) se
quedan como **histórico de solo lectura**: ninguna ruta escribe ya en ellas y el uso del BPM, el
historial de M4 y las ejecuciones del diseñador leen solo las instancias. La ejecución sin proceso
(flujo borrado: no hay a qué proceso colgarla) no se copia y queda solo en el histórico (se anota).

Vuelta atrás real: `deshacer(db, motor)` borra las copias (`importado_de`) y vuelve a «convivencia»;
bajar la migración 239 hace lo mismo para los dos motores. Las tablas viejas nunca se tocaron.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

MOTORES = ("M4", "M5")
_TABLA = {"M4": "workflow_executions", "M5": "sd_workflow_runs"}
_TIPO = {"M4": "automatizacion_flujo", "M5": "disenador_sd"}

#: «retirado» no vuelve atrás sin `deshacer` (que limpia esto) o bajar la migración (reinicio).
_RETIRADOS: set = set()
#: «convivencia» se vuelve a mirar pasado un minuto.
_CONVIVENCIA: dict = {}
_TTL = 60.0


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _utc(d):
    if d is None:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def retirado(db, motor: str) -> bool:
    """¿Está retirado el motor viejo (M4/M5)? Sin la tabla (base sin migrar): no."""
    if motor in _RETIRADOS:
        return True
    visto = _CONVIVENCIA.get(motor)
    if visto is not None and time.monotonic() - visto < _TTL:
        return False
    from app.models.bpmn_process import FlujoMotorViejo
    try:
        with db.begin_nested():
            estado = db.query(FlujoMotorViejo.estado).filter(FlujoMotorViejo.motor == motor).scalar()
    except Exception:  # noqa: BLE001 — tabla aún no creada: el motor viejo sigue
        logger.debug("flujos_motor_viejo no legible", exc_info=True)
        estado = None
    if estado == "retirado":
        _RETIRADOS.add(motor)
        return True
    _CONVIVENCIA[motor] = time.monotonic()
    return False


def en_curso(db, motor: str) -> int:
    """Ejecuciones del motor viejo que aún no han terminado (todas las empresas)."""
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        if motor == "M4":
            from app.models.billing_reports import WorkflowExecution as E
            from app.models.bookings import WorkflowQueueItem as Q
            return (db.query(E.id).filter(E.status.in_(("running", "waiting"))).count()
                    + db.query(Q.id).filter(Q.execution_id.isnot(None),
                                            Q.status.in_(("pending", "processing"))).count())
        from app.models.workflow_designer import WorkflowRun as R, WorkflowRunStatus as RS
        return db.query(R.id).filter(R.status.in_((RS.running, RS.waiting))).count()


def empresas_con_interruptor_apagado(db) -> list[str]:
    from app.services.flujos_comunes.en_bpmn import AJUSTE
    from app.services.settings_service import get_runtime_bool
    from app.services.trabajos_de_fondo import organizaciones_activas
    apagadas = []
    for org in organizaciones_activas(db):
        try:
            if not get_runtime_bool(db, AJUSTE, org, default=True):
                apagadas.append(org)
        except Exception:  # noqa: BLE001 — ajuste ilegible: lo de serie (encendido)
            logger.debug("empresas_con_interruptor_apagado: excepcion ignorada", exc_info=True)
            continue
    return apagadas


def retirar_si_vacio(db) -> dict:
    """Reloj `flujos_retirada` (cada hora): retira cada motor viejo en cuanto se puede."""
    salida: dict = {}
    for motor in MOTORES:
        if retirado(db, motor):
            salida[motor] = "retirado"
            continue
        n = en_curso(db, motor)
        if n:
            salida[motor] = {"en_curso": n}
            continue
        apagadas = empresas_con_interruptor_apagado(db)
        if apagadas:
            salida[motor] = {"interruptor_apagado": len(apagadas)}
            continue
        try:
            salida[motor] = retirar(db, motor)
        except Exception as exc:  # noqa: BLE001 — un motor no para al otro
            db.rollback()
            logger.exception("retirada del motor viejo %s", motor)
            salida[motor] = {"error": str(exc)[:300]}
    return salida


# ── Copia ────────────────────────────────────────────────────────────────────

def _fecha(texto, defecto=None):
    if isinstance(texto, datetime):
        return _utc(texto)
    try:
        return _utc(datetime.fromisoformat(str(texto).replace("Z", "+00:00"))) if texto else defecto
    except ValueError:
        return defecto


def _proceso(db, org: str, tipo: str, origen_id: str):
    from app.models.bpmn_process import BPMFlujoOrigen as V, BPMNProcess as P
    v = db.query(V).filter(V.organization_id == org, V.tipo == tipo, V.origen_id == str(origen_id)).first()
    if v is None:
        return None
    return db.query(P).filter(P.id == v.process_id, P.organization_id == org).first()


_ESTADO_M4 = {"completed": "completed", "failed": "failed", "cancelled": "cancelled"}
_ESTADO_M5 = {"completed": "completed", "cancelled": "cancelled", "error": "failed"}


def _copiar_m4(db, org: str, saltadas: list) -> list[tuple]:
    """Copia las ejecuciones de `workflow_executions` de la empresa. Devuelve [(fila, nº de pasos)]."""
    from app.models.billing_reports import WorkflowExecution as E
    from app.models.bpmn_process import BPMNInstance, BPMNInstanceStep
    copiadas = []
    for e in db.query(E).filter(E.organization_id == org).order_by(E.started_at):
        if db.query(BPMNInstance.id).filter(BPMNInstance.id == e.id).first() is not None:
            copiadas.append((e, None))       # ya copiada (repetir es seguro)
            continue
        estado = _ESTADO_M4.get(e.status or "")
        if estado is None:
            saltadas.append({"tabla": "workflow_executions", "id": e.id, "motivo": "en_curso"})
            continue
        proc = _proceso(db, org, "automatizacion_flujo", e.workflow_id)
        if proc is None:
            saltadas.append({"tabla": "workflow_executions", "id": e.id, "motivo": "sin_proceso"})
            continue
        try:
            contexto = json.loads(e.trigger_context) if e.trigger_context else {}
        except (TypeError, ValueError):
            contexto = {"trigger_context": e.trigger_context}
        if not isinstance(contexto, dict):
            contexto = {"value": contexto}
        inicio = _utc(e.started_at) or _ahora()
        db.add(BPMNInstance(id=e.id, organization_id=org, process_id=proc.id, version=proc.latest_version or 1,
                            status=estado, variables=json.dumps({**contexto, "__cerrada": True}, default=str),
                            error=e.error, started_at=inicio, ended_at=_utc(e.completed_at),
                            origen_tipo="automatizacion_flujo", origen_id=e.workflow_id,
                            importado_de="workflow_executions"))
        try:
            log = json.loads(e.steps_log) if e.steps_log else []
        except (TypeError, ValueError):
            log = []
        log = [x for x in log if isinstance(x, dict)] if isinstance(log, list) else []
        for i, entrada in enumerate(log):
            db.add(BPMNInstanceStep(
                instance_id=e.id, organization_id=org, element_id=f"H_{i + 1}", element_type="serviceTask",
                name=str(entrada.get("step") or "")[:255] or None, status="completed", wait_kind="job",
                result=json.dumps({"automatic": True, "action": "flujo_paso", "__paso": entrada}, default=str),
                created_at=_fecha(entrada.get("started_at"), inicio),
                completed_at=_fecha(entrada.get("completed_at"), _utc(e.completed_at) or inicio)))
        copiadas.append((e, len(log)))
    return copiadas


_ELEMENTO_M5 = {"start": ("startEvent", None), "end": ("endEvent", None), "approval": ("exclusiveGateway", "decision"),
                "wait": ("intermediateCatchEvent", "timer")}


def _copiar_m5(db, org: str, saltadas: list) -> list[tuple]:
    from app.models.bpmn_process import BPMNInstance, BPMNInstanceStep
    from app.models.workflow_designer import WorkflowBlueprintVersion as V, WorkflowRun as R
    from app.services.flujos_comunes.traduccion import sid
    copiadas = []
    etiquetas: dict = {}
    for r in db.query(R).filter(R.organization_id == org).order_by(R.started_at):
        if db.query(BPMNInstance.id).filter(BPMNInstance.id == r.id).first() is not None:
            copiadas.append((r, None))
            continue
        estado = _ESTADO_M5.get(getattr(r.status, "value", r.status) or "")
        if estado is None:
            saltadas.append({"tabla": "sd_workflow_runs", "id": r.id, "motivo": "en_curso"})
            continue
        proc = _proceso(db, org, "disenador_sd", r.blueprint_id)
        if proc is None:
            saltadas.append({"tabla": "sd_workflow_runs", "id": r.id, "motivo": "sin_proceso"})
            continue
        if r.blueprint_version_id not in etiquetas:
            v = db.query(V).filter(V.id == r.blueprint_version_id).first() if r.blueprint_version_id else None
            try:
                grafo = json.loads(v.graph_json or "{}") if v is not None else {}
            except (TypeError, ValueError):
                grafo = {}
            etiquetas[r.blueprint_version_id] = {
                str(n.get("id")): (n.get("data") or {}).get("label") for n in grafo.get("nodes", []) or []
                if isinstance(n, dict)}
        nombres = etiquetas[r.blueprint_version_id]
        contexto = r.context_json if isinstance(r.context_json, dict) else {}
        inicio = _utc(r.started_at) or _ahora()
        db.add(BPMNInstance(
            id=r.id, organization_id=org, process_id=proc.id, version=proc.latest_version or 1, status=estado,
            variables=json.dumps({**contexto, "__bp_version_id": r.blueprint_version_id,
                                  "__bp_version": r.blueprint_version, "__cerrada": True}, default=str),
            error=r.last_error, started_by_user_id=r.created_by_user_id, started_at=inicio,
            ended_at=_utc(r.completed_at),
            origen_tipo="disenador_sd", origen_id=r.blueprint_id, objetivo_tipo=r.target_entity_type,
            objetivo_id=r.target_entity_id, importado_de="sd_workflow_runs"))
        pasos = list(r.steps)
        for s in pasos:
            tipo = s.node_type or ""
            elemento, espera = _ELEMENTO_M5.get(tipo, ("serviceTask", "job"))
            nombre = nombres.get(str(s.node_id)) or (f"⟦bpm_flujos.d_nodo_{tipo}|_={tipo}⟧" if tipo != "(engine)"
                                                     else "⟦bpm_flujos.d_fallo⟧")
            db.add(BPMNInstanceStep(
                id=s.id, instance_id=r.id, organization_id=org,
                element_id=(f"N_{sid(s.node_id)}" if tipo != "(engine)" else "E_motor")[:120],
                element_type=elemento, name=str(nombre)[:255], status="completed", wait_kind=espera,
                result=json.dumps({"__nodo": s.node_id, "__tipo": tipo, "__rama": s.branch_taken,
                                   "__pago": s.payload_json or {}, "error": s.error,
                                   "estado_original": getattr(s.status, "value", s.status)}, default=str),
                created_at=_utc(s.created_at) or inicio, completed_at=_utc(s.completed_at)))
        copiadas.append((r, len(pasos)))
    return copiadas


def _mismo(a, b) -> bool:
    a, b = _utc(a), _utc(b)
    if a is None or b is None:
        return a is None and b is None
    return abs((a - b).total_seconds()) < 1


def _comprobar(db, motor: str, org: str, copiadas: list) -> list[str]:
    """Fila a fila: la copia existe y dice lo mismo que el original. Devuelve los ids que no cuadran."""
    from app.models.bpmn_process import BPMNInstance, BPMNInstanceStep
    malas = []
    db.flush()
    for fila, pasos in copiadas:
        inst = db.query(BPMNInstance).filter(BPMNInstance.id == fila.id).populate_existing().first()
        if inst is None:
            malas.append(fila.id)
            continue
        if motor == "M4":
            esperado = (_ESTADO_M4.get(fila.status or ""), fila.workflow_id, fila.started_at, fila.completed_at)
        else:
            esperado = (_ESTADO_M5.get(getattr(fila.status, "value", fila.status) or ""), fila.blueprint_id,
                        fila.started_at, fila.completed_at)
        ok = (inst.organization_id == org and inst.status == esperado[0] and inst.origen_id == str(esperado[1])
              and inst.origen_tipo == _TIPO[motor] and _mismo(inst.started_at, esperado[2] or inst.started_at)
              and _mismo(inst.ended_at, esperado[3]))
        if ok and pasos is not None:
            ok = db.query(BPMNInstanceStep.id).filter(BPMNInstanceStep.instance_id == inst.id).count() == pasos
        if not ok:
            malas.append(fila.id)
    return malas


def retirar(db, motor: str) -> dict:
    """Copia, comprueba y retira un motor viejo. Todo o nada."""
    from app.db.contexto_de_tenant import con_empresa
    from app.models.bpmn_process import FlujoMotorViejo
    from app.services.audit import audit_log
    from app.services.bpm.flujos import registro
    from app.services.trabajos_de_fondo import organizaciones_activas
    from app.db.session import sin_filtro_de_tenant

    if motor not in MOTORES:
        from app.core.codigos_de_error import ErrorConCodigo
        raise ErrorConCodigo("valor_no_valido", detail=motor, valor=motor)
    if en_curso(db, motor):
        return {"retirado": False, "motivo": "en_curso"}
    tabla_modelo = _modelo(motor)
    with sin_filtro_de_tenant(db):
        orgs = sorted({o for (o,) in db.query(tabla_modelo.organization_id).distinct() if o})
    # 1. Cada flujo con su proceso (confirma por su cuenta, antes de copiar nada).
    for org in sorted(set(orgs) | set(organizaciones_activas(db))):
        try:
            with con_empresa(db, org):
                registro.sincronizar_empresa(db, org)
        except Exception:  # noqa: BLE001 — una empresa que no sincroniza deja sus filas sin copiar (se anota)
            db.rollback()
            logger.warning("retirada %s: no se pudo sincronizar el BPM de %s", motor, org, exc_info=True)
    # 2 y 3. Copia y comprobación, empresa a empresa, en una sola transacción.
    saltadas: list = []
    total = comprobadas = 0
    try:
        for org in orgs:
            with con_empresa(db, org):
                copiadas = (_copiar_m4 if motor == "M4" else _copiar_m5)(db, org, saltadas)
                malas = _comprobar(db, motor, org, copiadas)
            if malas:
                db.rollback()
                logger.error("retirada %s: %d filas no cuadran tras copiar (p. ej. %s); no se retira",
                             motor, len(malas), malas[:5])
                return {"retirado": False, "motivo": "comprobacion", "filas": malas[:20]}
            total += len(copiadas)
            comprobadas += len(copiadas)
        # 4. Marca y auditoría.
        fila = db.get(FlujoMotorViejo, motor)
        if fila is None:
            fila = FlujoMotorViejo(motor=motor)
            db.add(fila)
        fila.estado = "retirado"
        fila.retirado_at = fila.updated_at = _ahora()
        fila.copiadas, fila.comprobadas = total, comprobadas
        fila.detalle = json.dumps({"saltadas": saltadas[:500], "n_saltadas": len(saltadas)}, default=str)
        audit_log(db, None, "FLUJOS_RETIRADA", "flujos_motor_viejo", motor, _TABLA[motor],
                  new_values={"copiadas": total, "comprobadas": comprobadas, "saltadas": len(saltadas)},
                  metadata={"fase": "FLUJOS_EN_BPM P6"})
        db.commit()
    except Exception:
        db.rollback()
        raise
    _RETIRADOS.add(motor)
    _CONVIVENCIA.pop(motor, None)
    logger.info("motor viejo %s retirado: %d copiadas y comprobadas, %d sin copiar", motor, total, len(saltadas))
    return {"retirado": True, "copiadas": total, "comprobadas": comprobadas, "saltadas": len(saltadas)}


def deshacer(db, motor: str) -> dict:
    """Vuelta atrás: borra las copias del motor viejo y vuelve a «convivencia» (las tablas viejas están intactas)."""
    from app.db.session import sin_filtro_de_tenant
    from app.models.bpmn_process import BPMNInstance, BPMNInstanceStep, FlujoMotorViejo
    from app.services.audit import audit_log
    with sin_filtro_de_tenant(db):
        ids = [i for (i,) in db.query(BPMNInstance.id).filter(BPMNInstance.importado_de == _TABLA[motor])]
        for k in range(0, len(ids), 500):
            parte = ids[k:k + 500]
            db.query(BPMNInstanceStep).filter(BPMNInstanceStep.instance_id.in_(parte)).delete(synchronize_session=False)
            db.query(BPMNInstance).filter(BPMNInstance.id.in_(parte)).delete(synchronize_session=False)
        fila = db.get(FlujoMotorViejo, motor)
        if fila is not None:
            fila.estado, fila.retirado_at, fila.updated_at = "convivencia", None, _ahora()
        audit_log(db, None, "FLUJOS_RETIRADA_DESHECHA", "flujos_motor_viejo", motor, _TABLA[motor],
                  new_values={"copias_borradas": len(ids)}, metadata={"fase": "FLUJOS_EN_BPM P6"})
        db.commit()
    _RETIRADOS.discard(motor)
    _CONVIVENCIA.pop(motor, None)
    return {"copias_borradas": len(ids)}


def _modelo(motor: str):
    if motor == "M4":
        from app.models.billing_reports import WorkflowExecution
        return WorkflowExecution
    from app.models.workflow_designer import WorkflowRun
    return WorkflowRun


def estado(db) -> dict:
    """Estado de la retirada de los dos motores (para la pantalla y los informes)."""
    from app.models.bpmn_process import FlujoMotorViejo
    salida = {}
    for motor in MOTORES:
        try:
            with db.begin_nested():
                fila = db.get(FlujoMotorViejo, motor)
        except Exception:  # noqa: BLE001
            logger.warning("estado: excepcion ignorada", exc_info=True)
            fila = None
        salida[motor] = {"estado": fila.estado if fila else "convivencia",
                         "retirado_at": fila.retirado_at.isoformat() if fila and fila.retirado_at else None,
                         "copiadas": fila.copiadas if fila else 0}
    return salida
