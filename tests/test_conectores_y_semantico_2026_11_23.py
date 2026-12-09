"""Lo traído del producto de origen (23-11-2026, migración 207).

Cubre lo crítico de cada punto del encargo:
- motor semántico: corregir una asignación (sin el `manager_confirm:<uuid>` en una
  columna de 36), rechazo al reasignar (también si ya estaba confirmada), caché del
  historial al cerrar, veredicto decidido por el servidor, cola de casos dudosos y
  aislamiento por empresa;
- la CSP de la SPA sin orígenes incrustables;
- preguntas sin respuesta → tarea → cierre al publicar el artículo;
- memoria de conversación de Ask-the-Data, borrado, aislamiento y supresión RGPD.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.db.contexto_de_tenant import con_empresa
from app.models.semantic_engine import SemAssignment, SemEmbeddingCache, SemFeedback
from app.models.service_desk.tickets import Ticket
from app.models.user import User, UserRole, UserStatus
from tests.conftest import HASH_DE_PRUEBA, auth

ORG = "1"
OTRA = "org-otra-207"


# ── Utilidades ────────────────────────────────────────────────────────────────

def _usuario(db, uid, org, rol=UserRole.employee):
    u = User(id=uid, username=uid, email=f"{uid}@x.test", full_name=uid.upper(), role=rol,
             status=UserStatus.active, is_active=True, hashed_password=HASH_DE_PRUEBA, organization_id=org,
             weekly_capacity_hours=40.0, currency="EUR")
    db.add(u)
    db.flush()
    return u


def _otra_empresa(db):
    from app.models.mfa import Organization
    if db.get(Organization, OTRA) is None:
        db.add(Organization(id=OTRA, name="Otra", slug="otra-207"))
        db.flush()


def _ticket(db, tid="t-207", org=ORG, asignado=None):
    t = Ticket(id=tid, number=f"INC-{tid}", ticket_type="incident", title="La VPN no conecta",
               description="Desde casa no entra", organization_id=org, assigned_to_user_id=asignado)
    db.add(t)
    db.flush()
    return t


def _proyecto(db, pid="p-207", org=ORG):
    from app.models.project import Project, ProjectStatus, ProjectType
    db.add(Project(id=pid, code=f"PRJ-{pid}", name="Proyecto 207", status=ProjectStatus.active,
                   project_type=ProjectType.development, organization_id=org))
    db.flush()
    return pid


def _sugerencia(uid, conf=0.4):
    return {"suggested_user_id": uid, "confidence": conf, "engine_mode": "semantic", "top_scores": {uid: conf},
            "needs_review": conf < 0.5, "reasoning": "prueba"}


# ── Motor semántico: bucle de aprendizaje ────────────────────────────────────

def test_corregir_asignacion_guarda_el_id_y_el_tipo_no_el_texto_de_52(db):
    from app.services import semantic_engine_service as svc
    _usuario(db, "ana-207", ORG)
    _usuario(db, "luis-207", ORG)
    t = _ticket(db, asignado="ana-207")
    svc.registrar_sugerencia_automatica(db, item_type="ticket", item_id=t.id, item_title=t.title,
                                        sugerencia=_sugerencia("ana-207"))
    db.commit()
    jefe = db.get(User, "admin-test-id")
    with con_empresa(db, ORG):
        r = svc.corregir_asignacion(db, jefe, {"item_type": "ticket", "item_id": t.id, "correct_user_id": "luis-207",
                                               "original_engine_mode": "llm", "confirmed": True})
    assert r["correction_kind"] == "correccion" and r["was_accepted"] is False
    fb = db.query(SemFeedback).one()
    assert fb.corrected_by == "admin-test-id" and len(fb.corrected_by) <= 36
    assert fb.correction_kind == "correccion" and fb.correct_user_id == "luis-207"
    sa = db.query(SemAssignment).one()
    assert sa.was_accepted is False and sa.accepted_user_id == "luis-207"
    # La persona correcta entra en el historial del nivel 3 y la corrección queda auditada.
    assert db.query(SemEmbeddingCache).filter(SemEmbeddingCache.assigned_user_id == "luis-207").count() == 1
    from app.models.enterprise import AuditLog
    assert db.query(AuditLog).filter(AuditLog.resource == "sem_assignment").count() == 1


def test_confirmar_una_propuesta_del_modelo_de_lenguaje(db):
    from app.services import semantic_engine_service as svc
    _usuario(db, "ana-207", ORG)
    t = _ticket(db, asignado="ana-207")
    svc.registrar_sugerencia_automatica(db, item_type="ticket", item_id=t.id, item_title=t.title,
                                        sugerencia={**_sugerencia("ana-207"), "engine_mode": "llm"})
    db.commit()
    with con_empresa(db, ORG):
        r = svc.corregir_asignacion(db, db.get(User, "admin-test-id"),
                                    {"item_type": "ticket", "item_id": t.id, "correct_user_id": "ana-207",
                                     "original_engine_mode": "llm", "confirmed": True})
    assert r == {"ok": True, "persisted_as_expert": True, "correction_kind": "confirmacion_responsable",
                 "was_accepted": True}
    assert db.query(SemFeedback).one().corrected_by == "admin-test-id"


def test_corregir_con_una_persona_de_otra_empresa_es_no_encontrado(db):
    from app.core.errores import ErrorDeDominio
    from app.services import semantic_engine_service as svc
    _otra_empresa(db)
    _usuario(db, "ajeno-207", OTRA)
    t = _ticket(db)
    db.commit()
    with con_empresa(db, ORG), pytest.raises(ErrorDeDominio) as e:
        svc.corregir_asignacion(db, db.get(User, "admin-test-id"),
                                {"item_type": "ticket", "item_id": t.id, "correct_user_id": "ajeno-207"})
    assert e.value.status_code == 404
    assert db.query(SemFeedback).count() == 0


def test_reasignar_rechaza_aunque_ya_estuviera_confirmada_y_volver_a_la_sugerida_no(db):
    from app.services import semantic_engine_service as svc
    t = _ticket(db, asignado="dev-test-id")
    sa = svc.registrar_sugerencia_automatica(db, item_type="ticket", item_id=t.id, item_title=t.title,
                                             sugerencia=_sugerencia("dev-test-id"))
    db.commit()
    # Volver a la sugerida: ni rechaza ni confirma.
    assert svc.resolver_por_reasignacion(db, "ticket", t.id, "dev-test-id") is None
    assert sa.was_accepted is None
    # Ya confirmada (True) y luego reasignada a otra persona: pasa a False.
    sa.was_accepted = True
    db.commit()
    assert svc.resolver_por_reasignacion(db, "ticket", t.id, "pm-test-id") is False
    db.commit()
    db.refresh(sa)
    assert sa.was_accepted is False and sa.accepted_user_id == "pm-test-id"


def test_cerrar_guarda_el_historial_y_decide_el_veredicto(db):
    from app.services import semantic_engine_service as svc
    t1 = _ticket(db, "t-207a", asignado="dev-test-id")
    t2 = _ticket(db, "t-207b", asignado="pm-test-id")
    for t in (t1, t2):
        svc.registrar_sugerencia_automatica(db, item_type="ticket", item_id=t.id, item_title=t.title,
                                            sugerencia=_sugerencia("dev-test-id"))
    db.commit()
    with con_empresa(db, ORG):
        r1 = svc.cerrar_item(db, "ticket", t1.id, texto="La VPN no conecta desde casa", user_id="dev-test-id")
        r2 = svc.cerrar_item(db, "ticket", t2.id, texto="La impresora no imprime", user_id="pm-test-id")
        db.commit()
    assert r1 == {"historial": True, "veredicto": True} and r2 == {"historial": True, "veredicto": False}
    cache = {c.item_id: c.assigned_user_id for c in db.query(SemEmbeddingCache).all()}
    assert cache == {t1.id: "dev-test-id", t2.id: "pm-test-id"}
    assert all(c.organization_id == ORG for c in db.query(SemEmbeddingCache).all())
    # El historial del nivel 3 ya devuelve algo para esa persona.
    hist = svc.get_assigner(db)._get_history_embeddings("dev-test-id", "ticket")
    assert len(hist) == 1


def test_la_precision_cuenta_aceptadas_y_rechazadas_reales(db):
    from app.services import semantic_engine_service as svc
    for i, (quien, cierra) in enumerate((("dev-test-id", "dev-test-id"), ("dev-test-id", "pm-test-id"),
                                         ("dev-test-id", None))):
        t = _ticket(db, f"t-207p{i}", asignado=quien)
        svc.registrar_sugerencia_automatica(db, item_type="ticket", item_id=t.id, item_title=t.title,
                                            sugerencia=_sugerencia(quien))
        db.commit()
        if cierra:
            svc.cerrar_item(db, "ticket", t.id, texto=f"texto {i}", user_id=cierra)
            db.commit()
    s = svc.get_stats(db)
    assert (s["accepted"], s["rejected"], s["pending"], s["accuracy_pct"], s["resolved"]) == (1, 1, 1, 50, 2)


def test_registrar_asignacion_el_veredicto_lo_pone_el_servidor(client, db, pm_token):
    from app.models.task import Task
    pid = _proyecto(db)
    db.add(Task(id="tk-207", code="TSK-207", title="Montar VPN", project_id=pid, organization_id=ORG))
    db.commit()
    base = {"item_type": "task", "item_id": "tk-207", "suggested_user_id": "dev-test-id", "was_accepted": True}
    r = client.post("/api/v1/semantic/record-assignment", headers=auth(pm_token), json=base)
    assert r.status_code == 200
    r = client.post("/api/v1/semantic/record-assignment", headers=auth(pm_token),
                    json={**base, "accepted_user_id": "pm-test-id"})
    assert r.status_code == 200
    estados = [a.was_accepted for a in db.query(SemAssignment).order_by(SemAssignment.created_at).all()]
    assert sorted(estados, key=lambda v: str(v)) == [False, None]   # nunca el True que manda el cliente
    # Un elemento que no existe (o de otra empresa) no deja rastro.
    r = client.post("/api/v1/semantic/record-assignment", headers=auth(pm_token), json={**base, "item_id": "nada"})
    assert r.status_code == 404


def test_el_alta_de_ticket_con_autoasignacion_registra_la_sugerencia_pendiente(db, monkeypatch):
    from app.services.service_desk import ticket_creation_service as tcs
    t = _ticket(db, "t-207auto")
    t._sugerencia_semantica = _sugerencia("dev-test-id")
    t.assigned_to_user_id = "dev-test-id"
    tcs._registrar_sugerencia_semantica(db, t)
    db.commit()
    sa = db.query(SemAssignment).one()
    assert (sa.item_id, sa.suggested_user_id, sa.was_accepted) == ("t-207auto", "dev-test-id", None)


def test_cola_de_casos_dudosos_ordena_y_no_cruza_empresas(db):
    from app.services import semantic_engine_service as svc
    _otra_empresa(db)
    t_poca = _ticket(db, "t-207q1")
    t_mucha = _ticket(db, "t-207q2")
    t_ajeno = _ticket(db, "t-207q3", org=OTRA)
    svc.registrar_sugerencia_automatica(db, item_type="ticket", item_id=t_poca.id, item_title="a",
                                        sugerencia=_sugerencia("dev-test-id", 0.2))
    svc.registrar_sugerencia_automatica(db, item_type="ticket", item_id=t_mucha.id, item_title="b",
                                        sugerencia=_sugerencia("dev-test-id", 0.95))
    db.add(SemAssignment(item_type="ticket", item_id=t_ajeno.id, item_title="ajeno", organization_id=OTRA,
                         suggested_user_id="dev-test-id", confidence=0.1))
    db.commit()
    with con_empresa(db, ORG):
        cola = svc.cola_de_revision(db, 10)
    assert [c["item_id"] for c in cola] == [t_poca.id, t_mucha.id]
    assert cola[0]["priority_score"] > cola[1]["priority_score"]


def test_toca_reentrenar_segun_el_intervalo():
    from app.services.semantic_engine_service import toca_reentrenar
    medianoche = datetime(2026, 11, 23, 0, 23, tzinfo=timezone.utc)
    una = datetime(2026, 11, 23, 1, 23, tzinfo=timezone.utc)
    assert toca_reentrenar(24, medianoche) and not toca_reentrenar(24, una)
    assert toca_reentrenar(1, una) and not toca_reentrenar(0, medianoche)


def test_no_queda_el_nombre_del_cliente_en_el_codigo():
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    for ruta in ("app/models/semantic_engine.py", "app/services/semantic_classifier.py",
                 "app/services/semantic_engine_service.py"):
        assert "ficosa" not in (raiz / ruta).read_text(encoding="utf-8").lower(), ruta


# ── CSP sin orígenes incrustables ────────────────────────────────────────────

def test_la_csp_de_la_spa_solo_conecta_consigo_misma(client):
    # F0 del motor analítico (29-11-2026): se retiró el origen incrustable del conector externo.
    csp = client.get("/health").headers.get("content-security-policy", "")
    connect = next(d for d in csp.split(";") if d.strip().startswith("connect-src")).split()
    # PENDIENTE 54 (CAPA ZAP 10055): ni `ws:` ni `wss:` sueltos (WebSocket a cualquier host).
    assert "'self'" in connect and "ws:" not in connect and "wss:" not in connect
    assert "form-action 'self'" in csp


def test_connect_src_sale_de_backend_url(monkeypatch):
    from app import main
    monkeypatch.setattr(main.settings, "BACKEND_URL", "https://api.ejemplo.test")
    assert main._connect_src() == "'self' https://api.ejemplo.test wss://api.ejemplo.test"
    monkeypatch.setattr(main.settings, "BACKEND_URL", "")
    assert main._connect_src() == "'self'"


# ── Preguntas sin respuesta como tareas ──────────────────────────────────────

def test_pregunta_sin_respuesta_a_tarea_y_se_cierra_al_publicar_el_articulo(db):
    from app.models.enterprise import Notification
    from app.models.service_desk import KBArticle, KBStatus
    from app.models.service_desk.kb_calidad import KBGap
    from app.models.task import Task
    from app.services.service_desk import kb_calidad
    from app.services.service_desk.kb_service import apply_kb_article_update
    from app.schemas.service_desk import KBArticleUpdate
    pid = _proyecto(db)
    hueco = KBGap(id="g-207", question_key="vpn casa", question="¿Cómo conecto la VPN desde casa?",
                  source="portal_chat", organization_id=ORG)
    db.add(hueco)
    db.commit()
    admin = db.get(User, "admin-test-id")
    with con_empresa(db, ORG):
        r = kb_calidad.convertir_en_tarea(db, admin, "g-207", pid, owner_id="dev-test-id",
                                          due_date=datetime(2026, 12, 1).date())
        tarea = db.get(Task, r["task_id"])
        assert tarea.assignee_id == "dev-test-id" and tarea.project_id == pid
        assert r["follow_status"] == "en_curso"
        assert db.query(Notification).filter(Notification.user_id == "dev-test-id",
                                             Notification.resource == "kb_gap").count() == 1
        # Enlazar un artículo en borrador no la cierra; publicarlo sí (y su tarea).
        art = KBArticle(id="kb-207", number="KB-0207", title="VPN desde casa", body="Pasos…",
                        status=KBStatus.draft, organization_id=ORG, author_id="admin-test-id")
        db.add(art)
        db.commit()
        kb_calidad.enlazar_articulo(db, admin, "g-207", "kb-207")
        assert db.get(KBGap, "g-207").status == "open"
        apply_kb_article_update(db, art, KBArticleUpdate(status="published"), changed_by_user_id="admin-test-id")
        db.commit()
    hueco = db.get(KBGap, "g-207")
    assert (hueco.status, hueco.follow_status, hueco.closed_by) == ("answered", "hecho", "admin-test-id")
    assert getattr(db.get(Task, r["task_id"]).status, "value", None) == "done"


def test_seguimiento_valida_estado_y_responsable_de_la_empresa(db):
    from app.core.errores import ErrorDeDominio
    from app.models.service_desk.kb_calidad import KBGap
    from app.services.service_desk import kb_calidad
    _otra_empresa(db)
    _usuario(db, "ajeno-207", OTRA)
    db.add(KBGap(id="g-207b", question_key="otra", question="Otra pregunta larga", source="assistant",
                 organization_id=ORG))
    db.commit()
    admin = db.get(User, "admin-test-id")
    with con_empresa(db, ORG):
        with pytest.raises(ErrorDeDominio):
            kb_calidad.actualizar_seguimiento(db, admin, "g-207b", {"follow_status": "inventado"})
        with pytest.raises(ErrorDeDominio):
            kb_calidad.actualizar_seguimiento(db, admin, "g-207b", {"owner_id": "ajeno-207"})
        r = kb_calidad.actualizar_seguimiento(db, admin, "g-207b", {"owner_id": "pm-test-id",
                                                                    "follow_status": "en_curso"})
    assert (r["owner_id"], r["follow_status"]) == ("pm-test-id", "en_curso")


def test_las_preguntas_de_otra_empresa_no_se_tocan(db):
    from app.core.errores import ErrorDeDominio
    from app.models.service_desk.kb_calidad import KBGap
    from app.services.service_desk import kb_calidad
    _otra_empresa(db)
    db.add(KBGap(id="g-207c", question_key="ajena", question="Pregunta de otra empresa", source="assistant",
                 organization_id=OTRA))
    db.commit()
    with con_empresa(db, ORG), pytest.raises(ErrorDeDominio):
        kb_calidad.actualizar_seguimiento(db, db.get(User, "admin-test-id"), "g-207c", {"follow_status": "hecho"})


# ── Ask-the-Data con memoria: retirado en la F4 del motor analítico (29-11-2026) ──
# Las conversaciones y su memoria son ahora del motor (`tests/test_motor_analitico_f2.py`) y la
# compatibilidad de `POST /analytics/ask`, de `tests/test_motor_analitico_f4.py`.

def test_las_conversaciones_tienen_retencion_y_bloqueo_legal():
    import app.db.bloqueo_legal as bl
    assert "ask_data_conversations" not in bl.TIPOS
    tipo = bl.TIPOS["analitica_conversaciones"]
    assert tipo.modelo().__tablename__ == "analitica_conversaciones" and set(tipo.campos) == {"id", "user_id"}
    assert {"owner_id", "task_id"} <= set(bl.TIPOS["sd_kb_gaps"].campos)
