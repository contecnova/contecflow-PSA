"""FLUJOS_EN_BPM P4: el mismo resultado en el motor viejo y en el motor BPMN común, tipo de paso a tipo de paso.

Para cada tipo de paso de los flujos de automatización (M4: `action`, `condition`, `webhook`, `wait`,
tipo desconocido, paso que falla) y de nodo del diseñador del Service Desk (M5: `state`, `decision`,
`notify`, `http_call`, `create_ticket`, `wait`, `approval`, tipo que el motor no ejecuta, rama sin
salida) se ejecuta la MISMA definición en el motor viejo (`cola_de_flujos` / `workflow_engine`) y en
el BPMN (`flujos_comunes.en_bpmn`, con la traducción de `flujos_comunes.traduccion`) y se compara lo
que ven las pantallas: estado final, nodos recorridos con su rama, contexto, contadores y el historial.

Escritas el 30-11-2026 sin ejecutar (orden del usuario: la prueba general va al final).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

ORG = "1"


# ── Utilidades ───────────────────────────────────────────────────────────────

def _usuario(db, uid):
    from app.models.user import User
    return db.get(User, uid)


def _sincronizar(db, tipo, origen_id):
    from app.services.bpm.flujos import registro
    assert registro.sincronizar_origen(db, ORG, tipo, origen_id) in ("creado", "version", "sin_cambios", "reactivado")


def _vencer_todo(db):
    """Adelanta los temporizadores y reintentos de BPMN y las continuaciones de la cola vieja."""
    from app.models.bookings import WorkflowQueueItem
    from app.models.bpmn_process import BPMNInstanceStep
    pasado = datetime.now(timezone.utc) - timedelta(seconds=5)
    for s in db.query(BPMNInstanceStep).filter(BPMNInstanceStep.status == "active",
                                                BPMNInstanceStep.due_at.isnot(None)):
        s.due_at = pasado
    for q in db.query(WorkflowQueueItem).filter(WorkflowQueueItem.status == "pending"):
        q.execute_at = pasado
    db.commit()


# ── M5 · diseñador del Service Desk ──────────────────────────────────────────

def _blueprint(db, grafo: dict):
    from app.services.service_desk.workflow_designer_service import create_blueprint, publish_version
    bp = create_blueprint(db, name="Paridad P4", process_type="ticket", graph=grafo,
                          created_by_user_id="admin-test-id", organization_id=ORG)
    db.flush()
    publish_version(db, bp, bp.versions[0])
    db.commit()
    _sincronizar(db, "disenador_sd", bp.id)
    return bp


def _nodo(nid, tipo, **config):
    return {"id": nid, "type": tipo, "config": config, "data": {"label": nid}}


def _arista(a, b, rama=None, **extra):
    return {"source": a, "target": b, **({"branch": rama} if rama else {}), **extra}


def _pasos(run) -> list[tuple]:
    return sorted((s.node_id, s.node_type, getattr(s.status, "value", s.status), s.branch_taken)
                  for s in run.steps if s.node_type != "(engine)")


def _correr_los_dos(db, grafo, contexto=None, usuario="pm-test-id"):
    """(ejecución vieja, vista BPMN) del mismo blueprint y el mismo contexto."""
    from app.services.flujos_comunes import en_bpmn
    from app.services.service_desk import workflow_engine as E
    bp = _blueprint(db, grafo)
    viejo = E.start_run(db, blueprint_id=bp.id, context=dict(contexto or {}), user_id=usuario, organization_id=ORG)
    db.commit()
    nuevo_id = en_bpmn.sd_arrancar(db, bp, target_entity_type=None, target_entity_id=None,
                                   context=dict(contexto or {}), user_id=usuario, organization_id=ORG, confirmar=True)
    db.commit()
    return bp, viejo, en_bpmn.sd_vista(db, nuevo_id, ORG)


def _iguales(viejo, nuevo):
    assert getattr(nuevo.status, "value", nuevo.status) == getattr(viejo.status, "value", viejo.status)
    assert _pasos(nuevo) == _pasos(viejo)
    assert nuevo.current_node_id == viejo.current_node_id
    assert nuevo.context_json == (viejo.context_json or {})


def _lineal(*medio):
    """start → medio… → end, con aristas sin rama."""
    nodos = [_nodo("s", "start")] + list(medio) + [_nodo("e", "end")]
    ids = [n["id"] for n in nodos]
    return {"nodes": nodos, "edges": [_arista(a, b) for a, b in zip(ids, ids[1:])]}


def test_m5_estado_cambia_el_contexto_igual(db):
    viejo, nuevo = _correr_los_dos(db, _lineal(_nodo("st", "state", status="in_progress")), {"x": 1})[1:]
    _iguales(viejo, nuevo)
    assert nuevo.context_json["status"] == "in_progress"


@pytest.mark.parametrize("prioridad,rama", [("p1_critical", "true"), ("p3_medium", "false")])
def test_m5_decision_toma_la_misma_rama(db, prioridad, rama):
    grafo = {"nodes": [_nodo("s", "start"), _nodo("d", "decision", expression="priority == 'p1_critical'"),
                       _nodo("si", "state", status="in_progress"), _nodo("no", "state", status="on_hold"),
                       _nodo("e", "end")],
             "edges": [_arista("s", "d"), _arista("d", "si", "true"), _arista("d", "no", "false"),
                       _arista("si", "e"), _arista("no", "e")]}
    viejo, nuevo = _correr_los_dos(db, grafo, {"priority": prioridad})[1:]
    _iguales(viejo, nuevo)
    assert ("d", "decision", "done", rama) in _pasos(nuevo)


def test_m5_decision_sin_arista_para_la_rama_acaba_en_error_igual(db):
    grafo = {"nodes": [_nodo("s", "start"), _nodo("d", "decision", expression="x == 1"), _nodo("e", "end")],
             "edges": [_arista("s", "d"), _arista("d", "e", "true")]}
    viejo, nuevo = _correr_los_dos(db, grafo, {"x": 2})[1:]
    assert getattr(viejo.status, "value", viejo.status) == "error"
    _iguales(viejo, nuevo)
    assert "sin transición" in (nuevo.last_error or "")


def test_m5_aviso_a_un_rol(db, monkeypatch):
    import app.services.notifications as N
    monkeypatch.setattr(N, "notify_role", lambda *a, **k: 2)
    viejo, nuevo = _correr_los_dos(db, _lineal(_nodo("n", "notify", recipients="admin", title="Hola")))[1:]
    _iguales(viejo, nuevo)


@pytest.mark.parametrize("ok,rama", [(True, "success"), (False, "failure")])
def test_m5_llamada_http_toma_la_misma_rama(db, monkeypatch, ok, rama):
    from app.services.flujos_comunes import acciones
    monkeypatch.setattr(acciones, "llamar_webhook",
                        lambda *a, **k: acciones.RespuestaWebhook(ok=ok, status=200 if ok else 500, texto="r"))
    grafo = {"nodes": [_nodo("s", "start"), _nodo("h", "http_call", url="https://ejemplo.test/x"),
                       _nodo("e", "end"), _nodo("f", "state", status="on_hold")],
             "edges": [_arista("s", "h"), _arista("h", "e", "success"), _arista("h", "f", "failure"),
                       _arista("f", "e")]}
    viejo, nuevo = _correr_los_dos(db, grafo)[1:]
    _iguales(viejo, nuevo)
    assert ("h", "http_call", "done", rama) in _pasos(nuevo)


def test_m5_crear_ticket(db):
    viejo, nuevo = _correr_los_dos(db, _lineal(_nodo("t", "create_ticket", title="Desde flujo")))[1:]
    _iguales(viejo, nuevo)
    carga = next(s.payload_json for s in nuevo.steps if s.node_id == "t")
    assert carga["created"] is True and carga["ticket_number"]


def test_m5_tipo_que_el_motor_no_ejecuta_acaba_en_error_igual(db):
    viejo, nuevo = _correr_los_dos(db, _lineal(_nodo("a", "action")))[1:]
    assert getattr(viejo.status, "value", viejo.status) == "error"
    _iguales(viejo, nuevo)
    assert "executor action falló" in (nuevo.last_error or "")


def test_m5_espera_y_despertar(db):
    from app.services import bpmn_engine as motor
    from app.services.flujos_comunes import en_bpmn
    from app.services.service_desk import workflow_engine as E
    bp, viejo, nuevo = _correr_los_dos(db, _lineal(_nodo("w", "wait", wait_minutes=5)))
    _iguales(viejo, nuevo)
    assert getattr(nuevo.status, "value", nuevo.status) == "waiting" and nuevo.current_node_id == "w"
    assert nuevo.wake_at is not None
    _vencer_todo(db)
    viejo.wake_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    db.commit()
    E.tick_waiting(db)
    motor.vencer_temporizadores(db)
    db.commit()
    db.refresh(viejo)
    _iguales(viejo, en_bpmn.sd_vista(db, nuevo.id, ORG))


@pytest.mark.parametrize("rama,destino", [("approved", "ok"), ("rejected", "ko")])
def test_m5_aprobacion_y_reanudar(db, rama, destino):
    from app.services.flujos_comunes import en_bpmn
    from app.services.service_desk import workflow_engine as E
    grafo = {"nodes": [_nodo("s", "start"), _nodo("ap", "approval", approver_role="admin"),
                       _nodo("ok", "state", status="in_progress"), _nodo("ko", "state", status="on_hold"),
                       _nodo("e", "end")],
             "edges": [_arista("s", "ap"), _arista("ap", "ok", "approved"), _arista("ap", "ko", "rejected"),
                       _arista("ok", "e"), _arista("ko", "e")]}
    bp, viejo, nuevo = _correr_los_dos(db, grafo)
    _iguales(viejo, nuevo)
    assert nuevo.current_node_id == "ap"
    E.resume(db, viejo, branch=rama, user_id="admin-test-id")
    db.commit()
    en_bpmn.sd_reanudar(db, nuevo, branch=rama, payload=None, user=_usuario(db, "admin-test-id"))
    db.commit()
    db.refresh(viejo)
    despues = en_bpmn.sd_vista(db, nuevo.id, ORG)
    _iguales(viejo, despues)
    assert (destino, "state", "done", "next") in _pasos(despues)


def test_m5_aprobacion_la_segregacion_es_la_misma(db):
    """Quien lanzó la ejecución no la aprueba, en los dos motores (403)."""
    from app.core.errores import ErrorDeDominio
    from app.services.flujos_comunes import en_bpmn
    from app.services.service_desk import workflow_engine as E
    grafo = {"nodes": [_nodo("s", "start"), _nodo("ap", "approval"), _nodo("e", "end")],
             "edges": [_arista("s", "ap"), _arista("ap", "e", "approved")]}
    bp, viejo, nuevo = _correr_los_dos(db, grafo, usuario="admin-test-id")
    with pytest.raises(ErrorDeDominio):
        E.resume(db, viejo, branch="approved", user_id="admin-test-id")
    db.rollback()
    with pytest.raises(ErrorDeDominio):
        en_bpmn.sd_reanudar(db, en_bpmn.sd_vista(db, nuevo.id, ORG), branch="approved", payload=None,
                            user=_usuario(db, "admin-test-id"))


def test_m5_aprobacion_rama_sin_salida_acaba_en_error_igual(db):
    from app.services.flujos_comunes import en_bpmn
    from app.services.service_desk import workflow_engine as E
    grafo = {"nodes": [_nodo("s", "start"), _nodo("ap", "approval"), _nodo("ok", "end")],
             "edges": [_arista("s", "ap"), _arista("ap", "ok", "approved")]}
    bp, viejo, nuevo = _correr_los_dos(db, grafo)
    E.resume(db, viejo, branch="rejected", user_id="admin-test-id")
    db.commit()
    en_bpmn.sd_reanudar(db, nuevo, branch="rejected", payload=None, user=_usuario(db, "admin-test-id"))
    db.commit()
    db.refresh(viejo)
    assert getattr(viejo.status, "value", viejo.status) == "error"
    despues = en_bpmn.sd_vista(db, nuevo.id, ORG)
    assert getattr(despues.status, "value", despues.status) == "error"


def test_m5_cancelar_igual(db):
    from app.services.flujos_comunes import en_bpmn
    from app.services.service_desk import workflow_engine as E
    bp, viejo, nuevo = _correr_los_dos(db, _lineal(_nodo("w", "wait", wait_minutes=60)))
    E.cancel_run(db, viejo, reason="ya no")
    db.commit()
    en_bpmn.sd_cancelar(db, nuevo, reason="ya no", user=_usuario(db, "admin-test-id"))
    db.commit()
    db.refresh(viejo)
    despues = en_bpmn.sd_vista(db, nuevo.id, ORG)
    assert getattr(despues.status, "value", despues.status) == getattr(viejo.status, "value", viejo.status) == "cancelled"
    assert despues.last_error == viejo.last_error == "ya no"


def test_m5_la_vista_se_pinta_igual_que_un_run(db):
    from app.services.service_desk import workflow_engine as E
    viejo, nuevo = _correr_los_dos(db, _lineal(_nodo("st", "state", status="open")))[1:]
    a, b = E.serialize_run(viejo), E.serialize_run(nuevo)
    assert set(a) == set(b)
    assert {k for k in a if k not in ("id", "started_at", "completed_at")} <= set(b)
    assert set(E.serialize_step(viejo.steps[0])) == set(E.serialize_step(nuevo.steps[0]))


# ── M4 · flujos de automatización ────────────────────────────────────────────

def _flujo(db, pasos: list[tuple]):
    from app.models.billing_reports import AutomationWorkflow, WorkflowStep
    wf = AutomationWorkflow(organization_id=ORG, name="Paridad M4", status="active", trigger_type="manual",
                            created_by="admin-test-id")
    db.add(wf)
    db.flush()
    for i, (tipo, nombre, config) in enumerate(pasos):
        db.add(WorkflowStep(organization_id=ORG, workflow_id=wf.id, order=i, step_type=tipo, name=nombre,
                            config=json.dumps(config)))
    db.commit()
    _sincronizar(db, "automatizacion_flujo", wf.id)
    return wf


def _ejecutar_m4(db, monkeypatch, wf, en_bpmn_activo: bool, contexto=None):
    from app.services.bookings_service import cola_de_flujos as cola
    from app.services.flujos_comunes import en_bpmn
    monkeypatch.setattr(en_bpmn, "usa_bpmn", lambda *a, **k: en_bpmn_activo)
    cola.enqueue_workflow_record({"workflow_id": wf.id, "context": contexto or {}}, None, db)
    cola.process_workflow_queue_record(db, workflow_id=wf.id)
    db.commit()


def _historial(db, wf_id):
    from app.services.flujos_comunes import en_bpmn
    return en_bpmn.m4_historial(db, wf_id, 1, 50, None)


def _resumen(fila: dict) -> tuple:
    return (fila["status"],
            [(p.get("step"), p.get("ok"), p.get("condition_met"), bool(p.get("waiting_until")))
             for p in fila["steps_log"]])


def _comparar_m4(db, monkeypatch, pasos, contexto=None):
    viejo_wf = _flujo(db, pasos)
    nuevo_wf = _flujo(db, pasos)
    _ejecutar_m4(db, monkeypatch, viejo_wf, False, contexto)
    _ejecutar_m4(db, monkeypatch, nuevo_wf, True, contexto)
    viejo, nuevo = _historial(db, viejo_wf.id), _historial(db, nuevo_wf.id)
    assert len(viejo) == len(nuevo) == 1
    db.refresh(viejo_wf)
    db.refresh(nuevo_wf)
    return viejo_wf, nuevo_wf, viejo[0], nuevo[0]


def test_m4_accion_y_condicion(db, monkeypatch):
    pasos = [("action", "Alerta", {"type": "create_alert", "message": "hola"}),
             ("condition", "¿Grande?", {"field": "importe", "operator": "greater_than", "value": 100}),
             ("condition", "¿Pequeño?", {"field": "importe", "operator": "less_than", "value": 100})]
    viejo_wf, nuevo_wf, viejo, nuevo = _comparar_m4(db, monkeypatch, pasos, {"importe": 500})
    assert _resumen(viejo) == _resumen(nuevo)
    assert viejo["status"] == "completed"
    assert (viejo_wf.run_count, viejo_wf.success_count, viejo_wf.error_count) == \
        (nuevo_wf.run_count, nuevo_wf.success_count, nuevo_wf.error_count) == (1, 1, 0)


def test_m4_tipo_desconocido_pasa_igual(db, monkeypatch):
    _w1, _w2, viejo, nuevo = _comparar_m4(db, monkeypatch, [("notify", "Aviso", {})])
    assert _resumen(viejo) == _resumen(nuevo)


def test_m4_webhook_que_responde(db, monkeypatch):
    from app.services.flujos_comunes import acciones
    monkeypatch.setattr(acciones, "llamar_webhook",
                        lambda *a, **k: acciones.RespuestaWebhook(ok=False, status=500, texto="x", error="HTTP 500"))
    _w1, _w2, viejo, nuevo = _comparar_m4(db, monkeypatch, [("webhook", "Gancho", {"url": "https://ejemplo.test"})])
    # Como siempre: una respuesta no 2xx no hace fallar el paso; queda su estado.
    assert _resumen(viejo) == _resumen(nuevo)
    assert nuevo["steps_log"][0]["http_status"] == viejo["steps_log"][0]["http_status"] == 500


def test_m4_paso_que_falla_deja_la_ejecucion_fallida_igual(db, monkeypatch):
    """Webhook sin URL: el paso falla. Con los reintentos agotados (los 3 intentos de la cola y los
    2 reintentos BPMN, aquí a cero en los dos) la ejecución queda fallida y suma un error."""
    from app.services import bpmn_engine as motor
    from app.services.bookings_service import cola_de_flujos as cola
    monkeypatch.setattr(cola, "_MAX_INTENTOS", 1)
    monkeypatch.setattr(motor, "_reintentos", lambda *a, **k: 0)
    viejo_wf, nuevo_wf, viejo, nuevo = _comparar_m4(db, monkeypatch, [("webhook", "Sin URL", {})])
    assert viejo["status"] == nuevo["status"] == "failed"
    assert "url" in (nuevo["error"] or "") and "url" in (viejo["error"] or "")
    assert viejo_wf.error_count == nuevo_wf.error_count == 1


def test_m4_espera_y_continuacion(db, monkeypatch):
    from app.services import bpmn_engine as motor
    from app.services.bookings_service import cola_de_flujos as cola
    from app.services.flujos_comunes import en_bpmn
    pasos = [("action", "Antes", {"type": "create_alert"}), ("wait", "Espera", {"duration": 2, "unit": "hours"}),
             ("action", "Después", {"type": "create_alert"})]
    viejo_wf, nuevo_wf, viejo, nuevo = _comparar_m4(db, monkeypatch, pasos)
    assert viejo["status"] == nuevo["status"] == "waiting"
    _vencer_todo(db)
    monkeypatch.setattr(en_bpmn, "usa_bpmn", lambda *a, **k: False)
    cola.process_workflow_queue_record(db, workflow_id=viejo_wf.id)
    motor.vencer_temporizadores(db)
    db.commit()
    viejo, nuevo = _historial(db, viejo_wf.id)[0], _historial(db, nuevo_wf.id)[0]
    assert viejo["status"] == nuevo["status"] == "completed"
    assert [p.get("ok") for p in viejo["steps_log"]] == [p.get("ok") for p in nuevo["steps_log"]]


def test_m4_traduccion_de_la_espera():
    from app.services.flujos_comunes.traduccion import minutos_de_espera
    assert minutos_de_espera({"duration": 2, "unit": "hours"}) == 120
    assert minutos_de_espera({"duration": 3, "unit": "days"}) == 3 * 1440
    assert minutos_de_espera({}) == 60
    assert minutos_de_espera({"duration": "5"}) == 5      # arreglo documentado (antes reventaba)


# ── Traducción, convivencia, interruptor y retirada ──────────────────────────

def test_la_traduccion_es_ejecutable_y_determinista():
    from app.services.bpm.flujos.grafo import a_bpmn
    from app.services.bpmn_engine import leer
    from app.services.flujos_comunes.traduccion import ERRORES, traducir_disenador
    grafo = {"nodes": [_nodo("s", "start"), _nodo("d", "decision", expression="x == 1"),
                       _nodo("ap", "approval", approver_role="pm"), _nodo("w", "wait", wait_minutes=3),
                       _nodo("e", "end")],
             "edges": [_arista("s", "d"), _arista("d", "ap", "true"), _arista("d", "w", "false"),
                       _arista("ap", "e", "approved"), _arista("ap", "w", "rejected"), _arista("w", "e")]}
    xml = a_bpmn("flujo_disenador_sd_x", "X", traducir_disenador(grafo).grafo, ejecutable=True, errores=ERRORES)
    assert xml == a_bpmn("flujo_disenador_sd_x", "X", traducir_disenador(grafo).grafo, ejecutable=True,
                         errores=ERRORES)
    g = leer(xml)
    assert not g.problemas, g.problemas
    assert 'isExecutable="true"' in xml and "contecflow:action=\"sd_nodo\"" in xml
    assert g.nodos["N_ap"].decision is True
    assert g.nodos["N_ap"].ext["candidateGroups"] == "role:pm"


def test_la_huella_de_los_otros_tipos_no_cambia():
    """Los campos de ejecución solo entran en la huella cuando existen (el resto de flujos no versiona)."""
    from app.services.bpm.flujos.grafo import Grafo
    g = Grafo()
    g.nodo("a", "inicio", "A")
    g.nodo("b", "fin", "B")
    g.arista("a", "b", "x")
    assert g.normalizado() == {"nodos": [["a", "inicio", "A"], ["b", "fin", "B"]], "aristas": [["a", "b", "x"]]}


def test_lo_que_corre_en_el_viejo_termina_en_el_viejo(db, monkeypatch):
    """Una continuación de la cola vieja (`execution_id`) no se pasa a BPMN aunque el interruptor esté encendido."""
    from app.models.bpmn_process import BPMNInstance
    from app.services.bookings_service import cola_de_flujos as cola
    from app.services.flujos_comunes import en_bpmn
    wf = _flujo(db, [("wait", "Espera", {"duration": 1}), ("action", "Después", {"type": "create_alert"})])
    _ejecutar_m4(db, monkeypatch, wf, False)
    _vencer_todo(db)
    monkeypatch.setattr(en_bpmn, "usa_bpmn", lambda *a, **k: True)
    cola.process_workflow_queue_record(db, workflow_id=wf.id)
    db.commit()
    assert db.query(BPMNInstance).filter(BPMNInstance.origen_id == wf.id).count() == 0
    assert _historial(db, wf.id)[0]["status"] == "completed"


def test_el_interruptor_de_la_empresa(db):
    from app.services.flujos_comunes import en_bpmn, retirada
    from app.services.settings_service.runtime import invalidate_cache, set_runtime_value
    retirada._RETIRADOS.discard("M4")
    retirada._CONVIVENCIA.clear()
    assert en_bpmn.usa_bpmn(db, ORG, "M4") is True                 # de serie: encendido
    set_runtime_value(db, "automations", en_bpmn.AJUSTE, False, ORG)
    db.commit()
    invalidate_cache()
    assert en_bpmn.usa_bpmn(db, ORG, "M4") is False
    retirada._RETIRADOS.add("M4")                                   # retirado: ya no hay vuelta por ajuste
    try:
        assert en_bpmn.usa_bpmn(db, ORG, "M4") is True
    finally:
        retirada._RETIRADOS.discard("M4")


def test_la_retirada_copia_comprueba_y_se_deshace(db, monkeypatch):
    from app.models.bpmn_process import BPMNInstance, FlujoMotorViejo
    from app.services.flujos_comunes import retirada
    from app.services.service_desk import workflow_engine as E
    retirada._RETIRADOS.clear()
    retirada._CONVIVENCIA.clear()
    for m in retirada.MOTORES:
        if db.get(FlujoMotorViejo, m) is None:
            db.add(FlujoMotorViejo(motor=m, estado="convivencia"))
    bp = _blueprint(db, _lineal(_nodo("st", "state", status="open")))
    run = E.start_run(db, blueprint_id=bp.id, context={"a": 1}, user_id="pm-test-id", organization_id=ORG)
    db.commit()
    assert retirada.en_curso(db, "M5") == 0
    r = retirada.retirar(db, "M5")
    assert r["retirado"] is True and r["copiadas"] == r["comprobadas"] >= 1
    copia = db.get(BPMNInstance, run.id)
    assert copia is not None and copia.importado_de == "sd_workflow_runs" and copia.status == "completed"
    assert retirada.retirado(db, "M5")
    from app.services.flujos_comunes import en_bpmn
    vista = en_bpmn.sd_vista(db, run.id, ORG)
    assert _pasos(vista) == _pasos(run)
    retirada.deshacer(db, "M5")
    assert db.get(BPMNInstance, run.id) is None and not retirada.retirado(db, "M5")


def test_la_retirada_espera_a_que_no_quede_nada_en_curso(db):
    from app.services.flujos_comunes import retirada
    from app.services.service_desk import workflow_engine as E
    retirada._RETIRADOS.clear()
    retirada._CONVIVENCIA.clear()
    bp = _blueprint(db, _lineal(_nodo("w", "wait", wait_minutes=60)))
    E.start_run(db, blueprint_id=bp.id, context={}, user_id="pm-test-id", organization_id=ORG)
    db.commit()
    assert retirada.en_curso(db, "M5") == 1
    assert retirada.retirar_si_vacio(db)["M5"] == {"en_curso": 1}
    assert not retirada.retirado(db, "M5")


def test_la_migracion_240_es_autonoma_y_una_sola_cabeza():
    from pathlib import Path
    texto = (Path(__file__).resolve().parents[1] / "alembic" / "versions" / "240_flujos_en_motor_bpmn.py").read_text(
        encoding="utf-8")
    assert "app.services" not in texto.split('"""', 2)[2]
    assert 'down_revision = "239_auditorias_f6"' in texto
