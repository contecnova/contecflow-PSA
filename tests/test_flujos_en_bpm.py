"""Flujos de otros editores en el BPM (migración 227, docs/BPM.md §12).

Lo que se prueba:
- cada tipo de flujo registrado da un proceso con su diagrama BPMN (válido, con dibujo);
- huella: sincronizar dos veces no crea versiones; cambiar la definición sí; borrar o desactivar
  archiva y volver a activar reactiva; todo queda en la auditoría;
- cifras de uso medidas (ejecuciones, duraciones, atasco) y «sin datos» (None) cuando no hay;
- la API: `origen` en el listado, solo lectura (409 con código), uso por proceso;
- multitenant: los flujos de otra empresa no aparecen;
- el enganche: apunta al confirmar y olvida al deshacer;
- la medida `procesos_documentados` de Certificaciones.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models.bpmn_process import BPMFlujoOrigen, BPMNProcess, BPMNProcessStatus, BPMNProcessVersion
from app.services.bpm import flujos
from app.services.bpm.flujos import grafo as G
from app.services.bpm.flujos.registro import clave_de_proceso, sincronizar_origen
from tests.conftest import auth


def _org(db) -> str:
    from app.models.user import User
    return str(db.query(User.organization_id).filter(User.id == "admin-test-id").scalar())


def _uid() -> str:
    return str(uuid.uuid4())


def _aprobacion(db, org, *, nombre="Gastos > 1000", pasos=("Responsable", "Dirección"), activo=True):
    from app.models.billing_reports import ApprovalStep, ApprovalWorkflow
    w = ApprovalWorkflow(id=_uid(), organization_id=org, name=nombre, entity_type="expense", is_active=activo)
    db.add(w)
    db.flush()
    for i, n in enumerate(pasos, start=1):
        db.add(ApprovalStep(organization_id=org, workflow_id=w.id, step_order=i, name=n, approver_type="role",
                            approver_role="pm", timeout_hours=48))
    db.commit()
    return w


def _proceso_de(db, org, tipo, origen_id):
    v = db.query(BPMFlujoOrigen).filter(BPMFlujoOrigen.organization_id == org, BPMFlujoOrigen.tipo == tipo,
                                        BPMFlujoOrigen.origen_id == origen_id).first()
    return v, (db.query(BPMNProcess).filter(BPMNProcess.id == v.process_id).first() if v else None)


# ── Grafo → BPMN ──────────────────────────────────────────────────────────────

def test_el_grafo_da_un_bpmn_valido_con_dibujo_y_fichas_escapadas():
    from app.services import bpmn_engine as motor
    g = G.Grafo()
    g.nodo("a", "inicio", G.ficha("bpm_flujos.d_inicio"))
    g.nodo("b", "usuario", 'Revisar "importe" <1000> & más')
    g.nodo("c", "decision", G.ficha("bpm_flujos.d_si_cumple", c="importe > 1000"))
    g.nodo("d", "fin", G.ficha("bpm_flujos.d_fin"))
    g.arista("a", "b")
    g.arista("b", "c")
    g.arista("c", "d", G.ficha("bpm_flujos.d_si"))
    g.arista("c", "b", G.ficha("bpm_flujos.d_no"))      # vuelta atrás: se dibuja por debajo
    xml = G.a_bpmn("flujo_prueba", "Prueba", g)
    from defusedxml.ElementTree import fromstring
    raiz = fromstring(xml)
    ns = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
    proc = raiz.find(f"{ns}process")
    assert proc.get("isExecutable") == "false"
    assert len(raiz.findall(".//{http://www.omg.org/spec/BPMN/20100524/DI}BPMNShape")) == 4
    assert len(raiz.findall(".//{http://www.omg.org/spec/BPMN/20100524/DI}BPMNEdge")) == 4
    nombres = [e.get("name") for e in proc if e.get("name")]
    assert 'Revisar "importe" <1000> & más' in nombres
    assert any(n.startswith("⟦bpm_flujos.d_si_cumple|c=importe > 1000⟧") for n in nombres)
    assert motor.leer(xml) is not None   # el motor lo lee (aunque no se ejecute)


def test_el_grafo_sin_inicio_ni_fin_los_completa_y_la_ficha_no_se_rompe():
    g = G.Grafo()
    g.nodo("x", "tarea", "Solo")
    xml = G.a_bpmn("k", "K", g)
    assert "startEvent" in xml and "endEvent" in xml
    assert G.ficha("c", v="a|b⟧c\nd") == "⟦c|v=a b c d⟧"


def test_mismo_grafo_mismo_xml():
    def hacer():
        g = G.Grafo()
        for i in range(5):
            g.nodo(f"n{i}", "tarea", f"P{i}")
        for i in range(4):
            g.arista(f"n{i}", f"n{i + 1}")
        return G.a_bpmn("k", "K", g)
    assert hacer() == hacer()


# ── Registro: crear, huella, versión, archivar ───────────────────────────────

def test_un_flujo_de_aprobacion_aparece_en_el_bpm_y_la_huella_evita_versiones(db):
    from app.models.enterprise import AuditLog
    org = _org(db)
    w = _aprobacion(db, org)
    r = flujos.sincronizar_empresa(db, org)
    assert r.get("creado", 0) >= 1
    v, proc = _proceso_de(db, org, "aprobacion", w.id)
    assert proc is not None and proc.source_kind == "flujo" and proc.source_ref == f"aprobacion:{w.id}"
    assert proc.key == clave_de_proceso("aprobacion", w.id) and proc.organization_id == org
    assert proc.latest_version == 1 and v.estado == "activo" and len(v.huella) == 64
    xml = db.query(BPMNProcessVersion.bpmn_xml).filter(BPMNProcessVersion.process_id == proc.id).scalar()
    assert "Responsable" in xml and "Dirección" in xml and "⟦bpm_flujos.d_aprobado_pregunta⟧" in xml
    assert db.query(AuditLog).filter(AuditLog.resource == "bpmn_process", AuditLog.resource_id == proc.id,
                                     AuditLog.action == "SYNC_CREATE").count() == 1

    # Idempotente: sin cambios no hay versión nueva.
    assert sincronizar_origen(db, org, "aprobacion", w.id) == "sin_cambios"
    flujos.sincronizar_empresa(db, org)
    db.refresh(proc)
    assert proc.latest_version == 1

    # Cambia la definición: versión nueva, auditada.
    from app.models.billing_reports import ApprovalStep
    paso = db.query(ApprovalStep).filter(ApprovalStep.workflow_id == w.id, ApprovalStep.step_order == 2).one()
    paso.name = "Dirección financiera"
    db.commit()
    assert sincronizar_origen(db, org, "aprobacion", w.id) == "version"
    db.refresh(proc)
    assert proc.latest_version == 2
    assert db.query(AuditLog).filter(AuditLog.resource_id == proc.id, AuditLog.action == "SYNC_VERSION").count() == 1

    # Desactivar archiva (no borra: las versiones son evidencia); reactivar vuelve.
    w.is_active = False
    db.commit()
    assert sincronizar_origen(db, org, "aprobacion", w.id) == "archivado"
    db.refresh(proc)
    assert proc.status == BPMNProcessStatus.archived and proc.is_active
    w.is_active = True
    db.commit()
    assert sincronizar_origen(db, org, "aprobacion", w.id) == "reactivado"
    db.refresh(proc)
    assert proc.status == BPMNProcessStatus.draft

    # Borrar el origen archiva el proceso.
    db.delete(w)
    db.commit()
    assert sincronizar_origen(db, org, "aprobacion", w.id) == "archivado"
    assert db.query(BPMNProcessVersion).filter(BPMNProcessVersion.process_id == proc.id).count() == 2


def test_un_origen_inactivo_sin_proceso_no_lo_crea(db):
    org = _org(db)
    w = _aprobacion(db, org, activo=False)
    assert sincronizar_origen(db, org, "aprobacion", w.id) == "omitido"
    assert _proceso_de(db, org, "aprobacion", w.id)[0] is None


def _todos_los_tipos(db, org) -> dict[str, str]:
    """Una definición mínima de cada tipo; devuelve {tipo: origen_id}."""
    from app.models.automations import AutomationRule
    from app.models.billing_reports import AutomationWorkflow, StepType, WorkflowStep
    from app.models.custom_fields import WorkflowState, WorkflowTransition
    from app.models.demanda import DemandFlow
    from app.models.politicas import Politica, ReglaDePolitica
    from app.models.project import Project
    from app.models.service_desk.mercado import TicketLifecycle, TicketLifecycleState, TicketLifecycleTransition
    from app.models.workflow_designer import WorkflowBlueprint, WorkflowBlueprintVersion

    ids: dict[str, str] = {"aprobacion": _aprobacion(db, org).id}
    regla = AutomationRule(id=_uid(), organization_id=org, name="Avisar al vencer", trigger_type="task_overdue",
                           trigger_conditions=json.dumps({"field": "priority", "operator": "eq", "value": "high"}),
                           actions=json.dumps([{"type": "send_alert", "params": {}},
                                               {"type": "conditional_branch", "params": {
                                                   "condition": {"field": "x", "operator": "eq", "value": 1},
                                                   "if_true": [{"type": "assign", "params": {}}], "if_false": []}}]),
                           created_by="admin-test-id")
    db.add(regla)
    wf = AutomationWorkflow(id=_uid(), organization_id=org, name="Alta de cliente", trigger_type="project_created",
                            created_by="pm-test-id")
    db.add(wf)
    db.flush()
    p1 = WorkflowStep(id=_uid(), organization_id=org, workflow_id=wf.id, order=0, step_type=StepType.condition,
                      name="¿Es grande?", config="{}")
    p2 = WorkflowStep(id=_uid(), organization_id=org, workflow_id=wf.id, order=1, step_type=StepType.notify,
                      name="Avisar", config="{}")
    db.add_all([p1, p2])
    defn = {"phases": [
        {"key": "estudio", "name": {"es": "Estudio", "en": "Study", "zh": "研究"}, "kind": "work",
         "steps": [{"key": "s1", "mode": "task"}], "on_approve": "next"},
        {"key": "cab", "name": {"es": "CAB", "en": "CAB", "zh": "CAB"}, "kind": "approval",
         "steps": [{"key": "s2", "mode": "approval"}], "decisions": ["approve", "reject"], "on_approve": "end:approved"},
    ]}
    flujo = DemandFlow(id=_uid(), organization_id=org, name="Demanda estándar", definition=json.dumps(defn), version=3,
                       created_by="admin-test-id")
    db.add(flujo)
    proyecto = Project(id=_uid(), organization_id=org, code="PRJ-FB", name="Proyecto flujos", project_type="consulting",
                       pm_id="pm-test-id")
    db.add(proyecto)
    db.flush()
    s1 = WorkflowState(id=_uid(), organization_id=org, project_id=proyecto.id, name="Por hacer", value="todo",
                       is_initial=True, sort_order=0)
    s2 = WorkflowState(id=_uid(), organization_id=org, project_id=proyecto.id, name="Hecho", value="done",
                       is_final=True, sort_order=1)
    db.add_all([s1, s2])
    db.flush()
    db.add(WorkflowTransition(organization_id=org, project_id=proyecto.id, from_state_id=s1.id, to_state_id=s2.id,
                              label="Terminar", required_role="pm"))
    bp = WorkflowBlueprint(id=_uid(), organization_id=org, name="Triaje", process_type="ticket",
                           created_by_user_id="admin-test-id")
    db.add(bp)
    db.flush()
    grafo = {"nodes": [{"id": "n1", "type": "start", "data": {"label": "Nuevo"}},
                       {"id": "n2", "type": "approval", "data": {"label": "Confirmar"}},
                       {"id": "n3", "type": "end", "data": {"label": "Cerrado"}}],
             "edges": [{"source": "n1", "target": "n2", "branch": "next"},
                       {"source": "n2", "target": "n3", "branch": "approved"},
                       {"source": "n2", "target": "n1", "branch": "rejected"}]}
    db.add(WorkflowBlueprintVersion(organization_id=org, blueprint_id=bp.id, version=1, graph_json=json.dumps(grafo),
                                    is_published=True))
    familia = _uid()
    pol = Politica(id=familia, organization_id=org, familia_id=familia, version=1, estado="publicada", dominio="gastos",
                   nombre="Gastos de viaje", created_by="admin-test-id")
    db.add(pol)
    db.flush()
    db.add(ReglaDePolitica(organization_id=org, politica_id=pol.id, orden=1, nombre="Importe alto",
                           resultados=json.dumps([{"tipo": "review"}]), detener=True))
    ciclo = TicketLifecycle(id=_uid(), organization_id=org, ticket_type="incident", name="Incidencias")
    db.add(ciclo)
    db.flush()
    db.add_all([TicketLifecycleState(organization_id=org, lifecycle_id=ciclo.id, key="nuevo", label="Nuevo",
                                     base_status="new", is_initial=True, sort_order=0),
                TicketLifecycleState(organization_id=org, lifecycle_id=ciclo.id, key="cerrado", label="Cerrado",
                                     base_status="closed", sort_order=1),
                TicketLifecycleTransition(organization_id=org, lifecycle_id=ciclo.id, from_key="nuevo", to_key="cerrado")])
    db.commit()
    ids.update({"automatizacion_regla": regla.id, "automatizacion_flujo": wf.id, "demanda": flujo.id,
                "estados_proyecto": proyecto.id, "disenador_sd": bp.id, "politica": familia, "ciclo_ticket": ciclo.id})
    return ids


def test_cada_tipo_de_flujo_da_su_proceso_con_responsable_y_editor(db):
    org = _org(db)
    ids = _todos_los_tipos(db, org)
    assert set(ids) == set(flujos.TIPOS)
    flujos.sincronizar_empresa(db, org)
    procesos = []
    for tipo, origen_id in ids.items():
        v, proc = _proceso_de(db, org, tipo, origen_id)
        assert proc is not None, tipo
        assert proc.source_kind == "flujo" and v.estado == "activo", tipo
        xml = db.query(BPMNProcessVersion.bpmn_xml).filter(BPMNProcessVersion.process_id == proc.id).scalar()
        assert "startEvent" in xml and "endEvent" in xml and "BPMNShape" in xml, tipo
        procesos.append(proc)
    assert _proceso_de(db, org, "demanda", ids["demanda"])[0].version_origen == 3
    assert _proceso_de(db, org, "estados_proyecto", ids["estados_proyecto"])[0].responsable_user_id == "pm-test-id"
    assert _proceso_de(db, org, "automatizacion_regla", ids["automatizacion_regla"])[0].responsable_user_id == "admin-test-id"
    origenes = flujos.origenes_de(db, procesos)
    editores = {o["tipo"]: o["editor"] for o in origenes.values()}
    assert editores["aprobacion"] == {"seccion": "approval-workflows"}
    assert editores["politica"] == {"seccion": "policies", "consulta": "dominio=gastos"}
    assert editores["disenador_sd"]["ruta"].startswith("/sd/workflow-designer?id=")
    assert editores["automatizacion_flujo"] == {"ruta": "/automations"}


def test_una_regla_de_politica_nueva_versiona_la_familia(db):
    from app.models.politicas import ReglaDePolitica
    org = _org(db)
    ids = _todos_los_tipos(db, org)
    flujos.sincronizar_empresa(db, org)
    _v, proc = _proceso_de(db, org, "politica", ids["politica"])
    db.add(ReglaDePolitica(organization_id=org, politica_id=ids["politica"], orden=2, nombre="Sin ticket",
                           resultados=json.dumps([{"tipo": "block"}])))
    db.commit()
    assert flujos.sincronizar_en_fondo.__name__  # la función que encola el enganche existe
    from app.services.bpm.flujos.adaptadores import ADAPTADORES
    assert ADAPTADORES["politica"].resolver(db, f"v:{ids['politica']}") == ids["politica"]
    assert sincronizar_origen(db, org, "politica", ids["politica"]) == "version"
    db.refresh(proc)
    assert proc.latest_version == 2


# ── Uso medido ───────────────────────────────────────────────────────────────

def test_uso_de_aprobacion_medido_y_el_paso_que_mas_atasca(db):
    from app.models.billing_reports import ApprovalDecision, ApprovalRequest
    org = _org(db)
    w = _aprobacion(db, org)
    flujos.sincronizar_empresa(db, org)
    _v, proc = _proceso_de(db, org, "aprobacion", w.id)
    t0 = datetime.now(timezone.utc) - timedelta(days=2)
    for i in range(3):
        r = ApprovalRequest(id=_uid(), organization_id=org, workflow_id=w.id, entity_type="expense", entity_id=_uid(),
                            requested_by="dev-test-id", status="approved", current_step=2, created_at=t0,
                            completed_at=t0 + timedelta(hours=10))
        db.add(r)
        db.flush()
        db.add(ApprovalDecision(organization_id=org, request_id=r.id, step_order=1, approver_id="pm-test-id",
                                decision="approved", decided_at=t0 + timedelta(hours=1)))
        db.add(ApprovalDecision(organization_id=org, request_id=r.id, step_order=2, approver_id="admin-test-id",
                                decision="approved", decided_at=t0 + timedelta(hours=10)))
    db.commit()
    uso = flujos.uso_del_proceso(db, proc, 30)
    assert uso["con_ejecuciones"] is True and uso["ejecuciones"] == 3 and uso["terminadas"] == 3
    assert uso["duracion_media_horas"] == pytest.approx(10.0, abs=0.01)
    assert uso["duracion_p90_horas"] == pytest.approx(10.0, abs=0.01)
    assert uso["atasco"]["paso"] == "Dirección" and uso["atasco"]["casos"] == 3
    assert uso["atasco"]["espera_media_horas"] == pytest.approx(9.0, abs=0.01)


def test_sin_ejecuciones_no_se_inventa_un_cero_en_duracion_ni_atasco(db):
    org = _org(db)
    ids = _todos_los_tipos(db, org)
    flujos.sincronizar_empresa(db, org)
    _v, proc = _proceso_de(db, org, "automatizacion_regla", ids["automatizacion_regla"])
    uso = flujos.uso_del_proceso(db, proc)
    assert uso["ejecuciones"] == 0
    assert uso["duracion_media_horas"] is None and uso["duracion_p90_horas"] is None and uso["atasco"] is None
    propio = BPMNProcess(organization_id=org, key="propio_x", name="Propio", category="admin", source_kind="custom")
    db.add(propio)
    db.commit()
    assert flujos.uso_del_proceso(db, propio) is None


# ── API ──────────────────────────────────────────────────────────────────────

def test_api_origen_en_el_listado_solo_lectura_y_uso(client, pm_token, db):
    org = _org(db)
    w = _aprobacion(db, org)
    flujos.sincronizar_empresa(db, org)
    _v, proc = _proceso_de(db, org, "aprobacion", w.id)
    r = client.get("/api/v1/bpmn-processes", headers=auth(pm_token), params={"include_xml": True})
    assert r.status_code == 200
    item = next(i for i in r.json()["items"] if i["id"] == proc.id)
    assert item["origen"]["tipo"] == "aprobacion" and item["origen"]["editor"] == {"seccion": "approval-workflows"}
    assert item["latest_xml"]
    h = auth(pm_token)
    intentos = [
        client.patch(f"/api/v1/bpmn-processes/{proc.id}", headers=h, json={"name": "otro"}),
        client.post(f"/api/v1/bpmn-processes/{proc.id}/versions", headers=h, json={"bpmn_xml": item["latest_xml"]}),
        client.post(f"/api/v1/bpmn-processes/{proc.id}/versions/1/publish", headers=h),
        client.post(f"/api/v1/bpmn-processes/{proc.id}/versions/1/retire", headers=h),
        client.delete(f"/api/v1/bpmn-processes/{proc.id}", headers=h),
        client.post(f"/api/v1/bpmn-processes/{proc.id}/instances", headers=h, json={}),
    ]
    for resp in intentos:
        assert resp.status_code == 409, resp.text
        assert "bpm_proceso_de_flujo_solo_lectura" in resp.text
    # Duplicar sí: la copia es un proceso propio, editable.
    copia = client.post(f"/api/v1/bpmn-processes/{proc.id}/duplicate", headers=h, json={"new_name": "Mi copia"})
    assert copia.status_code == 200 and copia.json()["data"]["source_kind"] == "custom"
    uso = client.get(f"/api/v1/bpmn-processes/{proc.id}/uso-de-flujo", headers=h)
    assert uso.status_code == 200 and uso.json()["data"]["ejecuciones"] == 0
    assert client.get(f"/api/v1/bpmn-processes/{copia.json()['data']['id']}/uso-de-flujo",
                      headers=h).json()["data"] is None


def test_sincronizar_ya_exige_gestionar(client, pm_token, dev_token, db):
    org = _org(db)
    _aprobacion(db, org)
    assert client.post("/api/v1/bpmn-processes/flujos/sincronizar", headers=auth(dev_token)).status_code == 403
    r = client.post("/api/v1/bpmn-processes/flujos/sincronizar", headers=auth(pm_token))
    assert r.status_code == 200 and r.json()["data"].get("creado", 0) >= 1


def test_los_flujos_de_otra_empresa_no_aparecen(client, pm_token, db):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.mfa import Organization
    org = _org(db)
    db.add(Organization(id="org-flujos-b", name="Org B flujos", slug="org-flujos-b", is_active=True))
    db.commit()
    ajeno = _aprobacion(db, "org-flujos-b", nombre="Ajeno")
    flujos.sincronizar_empresa(db, org)
    assert _proceso_de(db, org, "aprobacion", ajeno.id)[0] is None
    with con_empresa(db, "org-flujos-b"):
        flujos.sincronizar_empresa(db, "org-flujos-b")
    v, proc = _proceso_de(db, "org-flujos-b", "aprobacion", ajeno.id)
    assert proc is not None and proc.organization_id == "org-flujos-b" and v.organization_id == "org-flujos-b"
    ids = [i["id"] for i in client.get("/api/v1/bpmn-processes", headers=auth(pm_token)).json()["items"]]
    assert proc.id not in ids
    assert client.get(f"/api/v1/bpmn-processes/{proc.id}/uso-de-flujo", headers=auth(pm_token)).status_code == 404


# ── Enganche ─────────────────────────────────────────────────────────────────

def test_el_enganche_encola_al_confirmar_y_olvida_al_deshacer(db, monkeypatch):
    from app.db import flujos_en_bpm
    from app.core import segundo_plano
    llamadas = []
    monkeypatch.setattr(flujos_en_bpm, "SINCRONIZAR_EN_PRUEBAS", True)
    monkeypatch.setattr(segundo_plano, "encolar", lambda f, *a, **k: llamadas.append((f.__name__, a, k)))
    org = _org(db)
    w = _aprobacion(db, org)
    assert ("sincronizar_en_fondo", ("aprobacion", w.id), {"_organizacion": org}) in llamadas
    llamadas.clear()
    from app.models.billing_reports import ApprovalStep
    paso = db.query(ApprovalStep).filter(ApprovalStep.workflow_id == w.id).first()
    paso.name = "Cambio que se deshace"
    db.flush()
    db.rollback()
    assert llamadas == []


# ── Certificaciones ──────────────────────────────────────────────────────────

def test_resumen_para_la_evidencia_de_procesos_documentados(db):
    org = _org(db)
    ids = _todos_los_tipos(db, org)
    flujos.sincronizar_empresa(db, org)
    r = flujos.resumen_de_procesos(db, org)
    assert r["de_flujos"] == len(ids)
    assert r["de_flujos_por_tipo"]["aprobacion"] == 1
    # Aprobación y ciclo de ticket no guardan quién los creó: se cuentan sin responsable (medido).
    assert r["de_flujos_sin_responsable"] == 2
    from app.services.certificaciones.catalogo import MEDIDAS
    assert "procesos_documentados" in MEDIDAS


def test_migracion_227_cuelga_de_la_226_y_es_la_unica_cabeza():
    import re
    from pathlib import Path
    carpeta = Path(__file__).resolve().parents[1] / "alembic" / "versions"
    revisiones, padres = set(), set()
    for f in carpeta.glob("*.py"):
        texto = f.read_text(encoding="utf-8")
        r = re.search(r'^revision\s*=\s*["\']([^"\']+)', texto, re.M)
        d = re.search(r'^down_revision\s*=\s*(.+)$', texto, re.M)
        if r:
            revisiones.add(r.group(1))
        if d:
            padres.update(re.findall(r'["\']([^"\']+)["\']', d.group(1)))
    assert "227_flujos_en_bpm" in revisiones
    texto = (carpeta / "227_flujos_en_bpm.py").read_text(encoding="utf-8")
    assert 'down_revision = "226_fusion_de_conocimiento"' in texto
    assert len(revisiones - padres) == 1
