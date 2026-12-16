"""Arreglos salidos del manual, zona «negocio» (16-12-2026): tickets resueltos en el portal, botones de la base de
conocimiento y evaluaciones propias."""
from tests.conftest import auth

ORG = "1"
PERF = "/api/v1/performance"


def _usuarios(db):
    from app.models.user import User
    return {u.username: u for u in db.query(User).filter(User.username.in_(("pm_test", "dev_test", "hr_test", "admin")))}


def _ticket_resuelto(db):
    from app.models.client_portal import ClientUser
    from app.models.service_desk import Ticket
    from app.services.service_desk.ticket_update_service import cambiar_estado_por_automatismo

    c = ClientUser(full_name="Ana Cliente", email="ana@cliente.com", organization_id=ORG, is_active=True)
    db.add(c)
    db.flush()
    t = Ticket(number="INC-0900", ticket_type="incident", title="No carga el informe", description="x", organization_id=ORG, requester_client_id=c.id)
    db.add(t)
    db.flush()
    cambiar_estado_por_automatismo(db, t, "resolved", origen="prueba")
    db.commit()
    return c, t


def test_responder_desde_el_portal_reabre_el_resuelto_con_su_rastro(db):
    from app.models.enterprise import AuditLog
    from app.services.service_desk.comment_service import add_client_comment

    c, t = _ticket_resuelto(db)
    add_client_comment(db, t, t.id, "Sigue igual", c.id)
    db.commit()
    assert t.status.value == "in_progress"
    from app.services.service_desk.historial_del_ticket import cambios_de_campo
    assert cambios_de_campo(db, t.id, "status")[-1] == ("resolved", "in_progress")
    assert "respuesta_del_cliente" in str([a.metadata_ for a in
                                           db.query(AuditLog).filter(AuditLog.resource_id == t.id)])


def test_si_la_empresa_no_reabre_la_respuesta_no_cambia_el_estado(db, monkeypatch):
    from app.services import settings_service
    from app.services.service_desk.comment_service import add_client_comment

    original = settings_service.get_runtime_bool
    monkeypatch.setattr(settings_service, "get_runtime_bool",
                        lambda d, k, *a, **kw: False if k == "SD_REOPEN_ON_REPLY" else original(d, k, *a, **kw))
    c, t = _ticket_resuelto(db)
    add_client_comment(db, t, t.id, "Gracias", c.id)
    db.commit()
    assert t.status.value == "resolved"


def test_el_cliente_valora_un_resuelto_y_queda_cerrado(db):
    from app.services.service_desk.csat_service import submit_ticket_csat

    c, t = _ticket_resuelto(db)
    submit_ticket_csat(db, t.id, c.id, 5)
    db.commit()
    assert (t.status.value, t.csat_score) == ("closed", 5)


def test_la_lista_de_articulos_dice_quien_puede_publicar(client, db, monkeypatch, dev_token, pm_token, admin_token):
    from app.models.service_desk import AgentGroup, AgentGroupMember, KBArticle
    from app.services import settings_service

    u = _usuarios(db)
    g = AgentGroup(name="Revisores", support_level="l1", organization_id=ORG)
    db.add(g)
    db.flush()
    db.add(AgentGroupMember(group_id=g.id, user_id=u["pm_test"].id))
    for n, autor in (("KB-901", "pm_test"), ("KB-902", "dev_test")):
        db.add(KBArticle(number=n, title=n, body="x", status="in_review", organization_id=ORG, author_id=u[autor].id))
    db.commit()
    b, s = settings_service.get_runtime_bool, settings_service.get_runtime_str
    monkeypatch.setattr(settings_service, "get_runtime_bool",
                        lambda d, k, *a, **kw: True if k == "SD_KB_REQUIRE_REVIEW" else b(d, k, *a, **kw))
    monkeypatch.setattr(settings_service, "get_runtime_str",
                        lambda d, k, *a, **kw: g.id if k == "SD_KB_REVIEWER_GROUP_ID" else s(d, k, *a, **kw))

    def ve(token):
        items = client.get("/api/v1/sd/kb", headers=auth(token)).json()["items"]
        return {a["number"]: (a["puede_publicar"], a["puede_revisar"]) for a in items}

    assert ve(dev_token) == {"KB-901": (False, False), "KB-902": (False, False)}
    assert ve(pm_token) == {"KB-901": (False, True), "KB-902": (True, True)}, "el revisor no publica lo suyo"
    assert ve(admin_token) == {"KB-901": (True, True), "KB-902": (True, True)}
    assert "puede_publicar" not in client.get("/api/v1/sd/kb?public_only=true", headers=auth(admin_token)).text


def _ciclo_con_evaluaciones(client, db, admin_token):
    from app.models.performance import PerformanceReview

    u = _usuarios(db)
    u["dev_test"].manager_id = u["pm_test"].id
    cid = client.post(f"{PERF}/cycles", headers=auth(admin_token), json={"name": "C"}).json()["data"]["id"]
    client.post(f"{PERF}/cycles/{cid}/activate", headers=auth(admin_token))
    for sobre, por, tipo, estado in (("dev_test", "pm_test", "manager", "submitted"),
                                     ("dev_test", "hr_test", "peer", "submitted"),
                                     ("hr_test", "admin", "manager", "submitted")):
        db.add(PerformanceReview(cycle_id=cid, reviewee_id=u[sobre].id, reviewer_id=u[por].id, review_type=tipo,
                                 status=estado, score_overall=4, strengths="muy bien", organization_id=ORG))
    db.commit()
    return cid, u


def test_cada_persona_ve_solo_sus_evaluaciones_y_la_de_un_companero_es_anonima(client, db, admin_token, dev_token):
    cid, u = _ciclo_con_evaluaciones(client, db, admin_token)
    r = client.get(f"{PERF}/cycles/{cid}/reviews", headers=auth(dev_token))
    filas = {f["review_type"]: f for f in r.json()}
    assert r.headers["X-Total-Count"] == "2" and len(r.json()) == 2
    assert {f["reviewee_id"] for f in r.json()} == {u["dev_test"].id}
    assert filas["manager"]["reviewer_name"] and filas["manager"]["score_overall"] == 4
    assert filas["peer"]["reviewer_name"] is None and filas["peer"]["reviewer_id"] is None
    assert filas["peer"]["score_overall"] is None and filas["peer"]["answers"] == {}

    historial = client.get(f"{PERF}/users/{u['dev_test'].id}/history", headers=auth(dev_token)).json()["items"]
    assert [h["reviewer_name"] for h in historial if h["review_type"] == "peer"] == [None]
    assert client.get(f"{PERF}/users/{u['hr_test'].id}/history", headers=auth(dev_token)).status_code == 403
    assert len(client.get(f"{PERF}/cycles/{cid}/reviews", headers=auth(admin_token)).json()) == 3


def test_el_borrador_de_una_evaluacion_no_lo_ve_la_persona_evaluada(client, db, admin_token, dev_token, pm_token):
    from app.models.performance import PerformanceReview

    cid, _ = _ciclo_con_evaluaciones(client, db, admin_token)
    db.query(PerformanceReview).filter(PerformanceReview.review_type == "manager").update({"status": "pending"})
    db.commit()

    def la_del_responsable(token):
        return next(f for f in client.get(f"{PERF}/cycles/{cid}/reviews", headers=auth(token)).json()
                    if f["review_type"] == "manager")
    assert la_del_responsable(dev_token)["strengths"] is None
    assert la_del_responsable(pm_token)["strengths"] == "muy bien"
