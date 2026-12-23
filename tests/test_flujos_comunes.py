"""Núcleo común de los motores de flujo (D-01 + D-18; docs/propuestas/FLUJOS_EN_BPM.md paso 2).

- P2: un lenguaje de condiciones (con traza y tres valores) y sus adaptadores.
- P1: un reloj (`flujos-reloj`) y un cálculo de plazos sobre el motor SLA.
- P0: el registro de ejecución de los flujos de automatización mide de verdad.
- P3: una forma de decidir (segregación y quórum comunes) y una tabla de votos para los dos CAB.
- P5: un catálogo de acciones.
- Migración 238 y vigilantes: nada vuelve a duplicarse.

La paridad antes/después de cada editor está en `tests/test_flujos_comunes_paridad.py`.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"


def _fuente(rel: str) -> str:
    return (RAIZ / rel).read_text(encoding="utf-8")


# ── P2 · lenguaje común ──────────────────────────────────────────────────────

def test_lenguaje_comun_tres_valores_y_traza():
    from app.services.flujos_comunes import condiciones as C
    arbol = C.grupo("and", [C.condicion("importe", "gt", 100, como="numero"),
                            C.condicion("pais", "eq", "ES")])
    r, traza = C.evaluar(arbol, {"importe": "abc", "pais": "es"})
    assert r is None, "un importe ilegible deja la condición indeterminada, no falsa"
    assert [p["campo"] for p in traza] == ["importe", "pais"] and traza[0]["nota"]
    assert C.cumple(arbol, {"importe": 150, "pais": " es "}) is True, "texto normalizado por defecto"
    assert C.cumple(C.condicion("pais", "eq", "ES", modo="exacto"), {"pais": "es"}) is False


def test_lenguaje_comun_operadores_nuevos_y_constantes():
    from app.services.flujos_comunes import condiciones as C
    assert C.cumple(C.condicion("t", "starts_with", "urg", modo="exacto"), {"t": "urgent"})
    assert C.cumple(C.condicion("f", "truthy"), {"f": "Sí"})
    assert C.cumple(C.condicion("f", "falsy"), {})
    assert C.cumple(C.condicion("f", "tiene_valor"), {"f": [1]})
    assert C.cumple(C.condicion("f", "no_tiene_valor"), {"f": 0})
    assert C.cumple(C.constante(True), {}) and not C.cumple(C.constante(False), {})
    assert C.cumple(C.condicion("a.b", "eq", 3, ruta=True), {"a": {"b": 3}})
    assert C.evaluar(C.condicion("x", "gt", 1, si_falta=C.INDETERMINADO), {})[0] is None


def test_con_dominio_de_politicas_evalua_como_politicas():
    """Con un dominio tipado se usa su evaluador tal cual: nada cambia para las políticas."""
    from app.services.flujos_comunes.condiciones import EvaluadorComun
    from app.services.politicas.condiciones import Evaluador
    assert EvaluadorComun._condicion is not Evaluador._condicion
    fuente = _fuente("app/services/flujos_comunes/condiciones.py")
    assert "return super()._condicion(c, ctx, traza)" in fuente


def test_adaptadores_registrados_para_cada_motor():
    from app.services.flujos_comunes.condiciones import ADAPTADORES
    assert set(ADAPTADORES) == {"bpmn", "automatizacion_regla", "automatizacion_flujo", "disenador_sd",
                                "demanda", "aprobacion", "certificaciones_aplica_si"}


def test_ningun_motor_conserva_su_evaluador_propio():
    """Vigilante: los evaluadores retirados no vuelven (cada motor llama al núcleo)."""
    retirados = {
        "app/services/bookings_service/cola_de_flujos.py": ("_OPERADORES_DE_CONDICION",),
        "app/services/service_desk/workflow_engine.py": ("_EXPR_RE", "def _parse_literal", "_OPERADORES = {"),
        "app/services/approval_engine/requests.py": ("_COMPARACIONES_DE_IMPORTE", "_IGUALDADES"),
        "app/services/bpmn_engine.py": ("_COMPARACION = re.compile",),
        "app/services/bpmn_motor/definicion.py": ("_COMPARACION = re.compile",),
        "app/services/automations_service/catalogo.py": ('if operator == "equals"',),
        "app/services/demanda/definicion.py": ('verdad = actual in (True',),
    }
    for rel, trozos in retirados.items():
        fuente = _fuente(rel)
        assert "flujos_comunes" in fuente, rel
        for t in trozos:
            assert t not in fuente, (rel, t)


def test_formularios_sigue_con_su_gemela_en_typescript():
    """No se fusiona (FLUJOS_EN_BPM.md §6.2): corre también en el navegador sin conexión."""
    assert (APP / "services" / "formularios" / "evaluar.py").exists()
    assert "flujos_comunes" not in _fuente("app/services/formularios/evaluar.py")


# ── P1 · reloj y plazos ──────────────────────────────────────────────────────

def test_un_solo_reloj_en_beat():
    from app.worker import celery_app
    tareas = {e["task"] for e in celery_app.conf.beat_schedule.values()}
    assert "app.worker.flujos_reloj" in tareas
    for vieja in ("app.worker.bpmn_vencer_temporizadores", "app.worker.process_approval_timeouts",
                  "app.worker.sd_flujos_despertar_esperas", "app.worker.automatizaciones_procesar_cola_de_flujos",
                  "app.worker.demanda_plazos"):
        assert vieja not in tareas, vieja
        assert vieja in celery_app.tasks, f"{vieja} sigue registrada para lanzarla a mano"


def test_los_relojes_apuntan_a_funciones_que_existen():
    from app.services.flujos_comunes.reloj import RELOJES
    assert {r.motor for r in RELOJES} == {"M1", "M2", "M4", "M5", "M6"}
    for r in RELOJES:
        assert callable(r.resolver()), r.clave


def test_cada_reloj_a_su_cadencia_de_siempre():
    from app.services.flujos_comunes.reloj import RELOJES
    por = {r.clave: r for r in RELOJES}
    a_las_00 = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
    a_las_10 = a_las_00.replace(minute=10)
    a_las_07 = a_las_00.replace(minute=7)
    assert por["aprobaciones_vencimientos"].toca(a_las_00) and not por["aprobaciones_vencimientos"].toca(a_las_07)
    assert por["demanda_plazos"].toca(a_las_10) and not por["demanda_plazos"].toca(a_las_00)
    for clave in ("bpmn_temporizadores", "flujos_de_automatizacion_cola", "disenador_sd_esperas"):
        assert por[clave].toca(a_las_07)


def test_un_reloj_que_falla_no_para_a_los_demas(monkeypatch):
    from app.services.flujos_comunes import reloj
    llamados = []

    def _falla(db):
        raise RuntimeError("boom")

    def _resolver(self):
        return _falla if self.clave == "bpmn_temporizadores" else (lambda *a: llamados.append(self.clave) or "ok")

    monkeypatch.setattr(reloj.Reloj, "resolver", _resolver)
    r = reloj.latido(datetime(2026, 11, 30, 9, 10, tzinfo=timezone.utc),
                     en_sesion=lambda f: f(None), por_organizacion=lambda nombre, f: f(None, "org"))
    assert r["_errores"] == ["bpmn_temporizadores"] and "error" in r["bpmn_temporizadores"]
    assert set(llamados) == {"flujos_de_automatizacion_cola", "disenador_sd_esperas", "demanda_plazos"}


def test_plazo_de_reloj_por_defecto_y_laborable_con_el_ajuste(monkeypatch, db):
    from app.services.flujos_comunes import reloj
    lunes = datetime(2026, 11, 30, 17, 0, tzinfo=timezone.utc)
    assert reloj.plazo(lunes, 4) == lunes + timedelta(hours=4)
    assert reloj.plazo(lunes, 4, db=db, org_id="1") == lunes + timedelta(hours=4), "apagado de serie"
    monkeypatch.setattr("app.services.settings_service.get_runtime_bool",
                        lambda _db, clave, org=None: clave in (reloj.AJUSTE_LABORABLE, "SLA_BUSINESS_HOURS_ONLY"))
    vence = reloj.plazo(lunes, 4, db=db, org_id="1")
    assert vence > lunes + timedelta(hours=4), "fuera de jornada el plazo se alarga"
    assert reloj.horas_transcurridas(lunes, vence, db=db, org_id="1") == pytest.approx(4, abs=0.01)


def test_vencimientos_lee_los_cinco_motores_sin_copiar(db):
    from app.services.flujos_comunes.reloj import vencimientos
    lista = vencimientos(db)
    assert isinstance(lista, list)
    assert {v.motor for v in lista} <= {"M1", "M2", "M4", "M5", "M6"}


def test_aprobaciones_y_demanda_usan_el_plazo_comun():
    assert "flujos_comunes.reloj import plazo" in _fuente("app/services/approval_engine/timeouts.py")
    assert "flujos_comunes.reloj import plazo" in _fuente("app/services/demanda/motor.py")


# ── P0 · registro de ejecución de los flujos de automatización ───────────────

def _flujo_con_espera(db, org):
    from app.models.billing_reports import AutomationWorkflow, StepType, WorkflowStep
    wf = AutomationWorkflow(id=str(uuid.uuid4()), organization_id=org, name="Con espera", status="active",
                            trigger_type="manual")
    db.add(wf)
    db.flush()
    db.add_all([
        WorkflowStep(id=str(uuid.uuid4()), organization_id=org, workflow_id=wf.id, order=0,
                     step_type=StepType.condition, config=json.dumps({"field": "x", "operator": "equals",
                                                                      "value": "1"})),
        WorkflowStep(id=str(uuid.uuid4()), organization_id=org, workflow_id=wf.id, order=1,
                     step_type=StepType.wait, config=json.dumps({"duration": 1, "unit": "minutes"})),
        WorkflowStep(id=str(uuid.uuid4()), organization_id=org, workflow_id=wf.id, order=2,
                     step_type=StepType.condition, config=json.dumps({"field": "x", "operator": "equals",
                                                                      "value": "1"})),
    ])
    db.commit()
    return wf


def test_la_ejecucion_se_abre_al_empezar_espera_y_se_cierra_al_terminar(db, monkeypatch):
    from app.models.billing_reports import AutomationWorkflow, WorkflowExecution
    from app.models.bookings import WorkflowQueueItem
    from app.models.user import User
    from app.services.bookings_service.cola_de_flujos import process_workflow_queue_record
    from app.services.flujos_comunes import en_bpmn
    # P0 del motor viejo (sigue vivo para lo que ya estaba en curso y con el interruptor apagado; desde
    # la P4 lo nuevo arranca en BPMN, ver tests/test_flujos_p4_paridad.py).
    monkeypatch.setattr(en_bpmn, "usa_bpmn", lambda *a, **k: False)
    org = str(db.query(User.organization_id).filter(User.id == "admin-test-id").scalar())
    wf = _flujo_con_espera(db, org)
    antes = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.add(WorkflowQueueItem(organization_id=org, workflow_id=wf.id, trigger_data='{"x": 1}', execute_at=antes,
                             status="pending"))
    db.commit()

    process_workflow_queue_record(db, workflow_id=wf.id)
    ej = db.query(WorkflowExecution).filter(WorkflowExecution.workflow_id == wf.id).one()
    assert ej.status == "waiting" and ej.wait_until is not None and ej.completed_at is None
    assert db.get(AutomationWorkflow, wf.id).run_count == 1
    assert db.get(AutomationWorkflow, wf.id).success_count in (0, None), "esperar no es terminar"
    cont = db.query(WorkflowQueueItem).filter(WorkflowQueueItem.workflow_id == wf.id,
                                              WorkflowQueueItem.status == "pending").one()
    assert cont.execution_id == ej.id, "la continuación comparte la ejecución"

    cont.execute_at = antes
    db.commit()
    process_workflow_queue_record(db, workflow_id=wf.id)
    db.refresh(ej)
    assert ej.status == "completed" and ej.completed_at is not None
    inicio = ej.started_at if ej.started_at.tzinfo else ej.started_at.replace(tzinfo=timezone.utc)
    fin = ej.completed_at if ej.completed_at.tzinfo else ej.completed_at.replace(tzinfo=timezone.utc)
    assert fin > inicio, "la duración es real (antes inicio = fin)"
    assert len(json.loads(ej.steps_log)) == 3, "los pasos de las dos tandas en una sola ejecución"
    w = db.get(AutomationWorkflow, wf.id)
    assert (w.run_count, w.success_count) == (1, 1), "una ejecución, un éxito (antes contaba dos)"


def test_el_bpm_mide_la_duracion_de_los_flujos_de_automatizacion():
    fuente = _fuente("app/services/bpm/flujos/adaptadores.py")
    assert "no_registrada_por_el_motor" not in fuente


def test_lectura_comun_de_ejecuciones(db):
    from app.services.flujos_comunes.ejecuciones import ESTADOS, Ejecucion, ejecuciones
    lista = ejecuciones(db, None, datetime(2000, 1, 1, tzinfo=timezone.utc))
    assert all(isinstance(e, Ejecucion) and e.estado in ESTADOS for e in lista)
    cero = Ejecucion("M4", "automatizacion_flujo", "w", "e", "terminada",
                     datetime(2026, 1, 1, tzinfo=timezone.utc), datetime(2026, 1, 1, tzinfo=timezone.utc), "1")
    assert cero.duracion_segundos is None, "sin ceros falsos"


# ── P3 · una forma de aprobar; D-18 ──────────────────────────────────────────

def test_quorum_comun():
    from app.services.flujos_comunes import aprobaciones as A
    assert A.necesarias("any", 5) == 1 and A.necesarias("all", 5) == 5 and A.necesarias("majority", 5) == 3
    assert A.necesarias(2, 5) == 2
    c = A.recuento(["approve", "abstain", None], necesarias=2, miembros=3)
    assert (c.a_favor, c.abstenciones, c.pendientes, c.estado) == (1, 1, 1, A.PENDIENTE)
    assert A.recuento(["approve", "abstain", "reject"], necesarias=2, miembros=3).estado == A.RECHAZADO


def test_los_dos_cab_votan_en_la_tabla_comun():
    import app.models.cab as cab
    import app.models.service_desk as sd
    assert not hasattr(cab, "CABVote") and not hasattr(sd, "ChangeApproval")
    for rel in ("app/services/cab_service/cab.py", "app/services/service_desk/cab_workflow_service.py"):
        fuente = _fuente(rel)
        assert "VotoDeComite" in fuente and "flujos_comunes" in fuente, rel


def test_cab_de_proyecto_quien_pide_no_vota(db):
    """D-18: el CAB de proyecto no comprobaba la segregación (el ITIL sí). 403 y registro SoD."""
    from app.core.errores import ErrorDeDominio
    from app.models.project import Project
    from app.models.resources import ChangeRequest
    from app.models.user import User
    from app.services.cab_service.cab import cast_cab_vote
    pm = db.query(User).filter(User.id == "pm-test-id").one()
    # PENDIENTE 94: antes se saltaba sin proyecto en la semilla; ahora se crea el que hace falta.
    from app.models.project import ProjectStatus, ProjectType
    proyecto = Project(code=f"SOD-{uuid.uuid4().hex[:6]}", name="CAB SoD", organization_id=pm.organization_id,
                       project_type=ProjectType.consulting, status=ProjectStatus.active, pm_id=pm.id,
                       created_by=pm.id)
    db.add(proyecto)
    db.flush()
    cr = ChangeRequest(code=f"CR-SOD{uuid.uuid4().hex[:4]}", project_id=proyecto.id, title="t", description="d",
                       status="submitted", requested_by=pm.id, organization_id=proyecto.organization_id)
    db.add(cr)
    db.commit()
    with pytest.raises(ErrorDeDominio):
        cast_cab_vote(cr.id, "approve", None, pm, db)


def test_nodo_de_aprobacion_del_disenador_con_segregacion():
    fuente = _fuente("app/services/service_desk/workflow_engine.py")
    assert 'A.exigir_segregacion(db, run.created_by_user_id' in fuente


def test_demanda_usa_el_recuento_comun():
    fuente = _fuente("app/services/demanda/motor.py")
    assert "A.recuento(" in fuente and "A.necesarias(" in fuente


# ── P5 · catálogo de acciones ────────────────────────────────────────────────

def test_catalogo_de_acciones():
    from app.services.flujos_comunes.acciones import CATALOGO
    assert {"avisar", "webhook", "crear_ticket", "crear_tarea", "aprobacion", "politica", "esperar"} <= set(CATALOGO)


def test_webhook_comun_bloquea_la_red_interna_sin_llamar():
    from app.services.flujos_comunes.acciones import llamar_webhook
    r = llamar_webhook("http://169.254.169.254/latest/meta-data", https_obligatorio=False)
    assert r.bloqueada and not r.ok and r.status is None
    assert llamar_webhook(None).bloqueada


def test_los_motores_llaman_a_las_acciones_comunes():
    usos = {
        "app/services/automations_service/acciones.py": ("llamar_webhook", "crear_tarea"),
        "app/services/bookings_service/cola_de_flujos.py": ("llamar_webhook",),
        "app/services/service_desk/workflow_engine.py": ("llamar_webhook", "crear_ticket"),
        "app/services/bpmn_acciones.py": ("crear_ticket",),
        "app/services/demanda/ejecucion.py": ("crear_tarea",),
    }
    for rel, nombres in usos.items():
        fuente = _fuente(rel)
        for n in nombres:
            assert n in fuente, (rel, n)
    assert "cliente_httpx(" not in _fuente("app/services/service_desk/workflow_engine.py")
    assert "urllib.request" not in _fuente("app/services/automations_service/acciones.py")


# ── Migración 238 ────────────────────────────────────────────────────────────

def test_migracion_238_autonoma_y_destructiva_registrada():
    rel = "alembic/versions/238_flujos_motor_comun.py"
    m = _fuente(rel)
    assert "app.services" not in m.split('"""', 2)[2], "migración autónoma"
    assert 'down_revision = "237_analitica_personas_con_bajas"' in m
    assert "MigracionNoCuadra" in m and "def downgrade" in m
    assert "238_flujos_motor_comun" in _fuente("alembic/NAMING_CONVENTION.md")
    assert "238_flujos_motor_comun" in _fuente("docs/DESPLIEGUE.md")


def test_bpm_documenta_el_nucleo_comun():
    from app.core.procesos_de_modulo import PROCESOS_DE_MODULO
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    assert "workflow_common_core" in {e["key"] for e in PROCESS_CATALOGUE}
    assert "workflow_common_core" in PROCESOS_DE_MODULO["bpmn-processes"]
