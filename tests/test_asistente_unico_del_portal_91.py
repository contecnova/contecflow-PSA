"""Asistente único del portal de clientes (PENDIENTE 91; docs/portal/PORTAL_DE_VALOR.md §8).

Un solo punto de entrada (`/api/v1/portal/asistente`) en lugar de los tres de antes (`/portal/valor/asistente`,
`/sd/portal-assistant/*` y `/portal/ai-chat`). Lo que se mide:

- pregunta de la cuenta (tarjetas sin IA; respuesta redactada con IA) y pregunta de proyecto (`cuenta_proyectos`);
- propuesta de ticket del catálogo: nada sin confirmar; confirmada crea el ticket; descartada no crea nada;
- otra empresa cliente no ve, no confirma ni valora lo de otra; su conversación no se lee;
- sin permiso de presupuesto no ve las facturas (ni pidiéndolas la IA);
- historial entre páginas, valoración 👍/👎 y rastro en la cadena (`ASK`, `RATE`, sin el texto de la pregunta);
- RGPD: copia y supresión de sus conversaciones; las rutas antiguas ya no existen.
"""
from __future__ import annotations

import json

import pytest

from tests.test_portal_valor_p76 import _cuenta, _entrar, _portal

A = "/api/v1/portal/asistente"


@pytest.fixture
def ia(monkeypatch):
    """IA de la cuenta controlada por el test (`respuestas`); la de soporte, apagada (cae a palabras)."""
    from app.services.portal_valor import asistente as cuenta
    from app.services.service_desk import asistente_del_portal_ia
    estado = {"respuestas": [], "sistemas": []}

    def _ia(db, cliente, mensajes, sistema):
        estado["sistemas"].append(sistema)
        return estado["respuestas"].pop(0) if estado["respuestas"] else None
    monkeypatch.setattr(cuenta, "_ia", _ia)
    monkeypatch.setattr(asistente_del_portal_ia, "_llamar_ia", lambda *a, **k: None)
    return estado


def _preguntar(client, mensaje, **extra):
    r = client.post(A, json={"mensaje": mensaje, **extra})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def _servicio_visible(db):
    from app.models.service_desk import ServiceCategory, ServiceItem
    cat = ServiceCategory(organization_id="1", name="Puesto de trabajo", is_active=True)
    db.add(cat)
    db.flush()
    item = ServiceItem(organization_id="1", category_id=cat.id, name="Portátil",
                       description="portatil nuevo para empleado", is_active=True, is_visible_to_clients=True)
    db.add(item)
    db.commit()
    return item


def test_pregunta_de_la_cuenta_sin_ia_responde_con_tarjetas_y_queda_auditada(client, db, pm_token, ia):
    from app.models.enterprise import AuditLog
    _c, p = _cuenta(db, "Cuenta", "CUE1")
    _portal(client, pm_token, p.id, "cuenta@cli.example")
    d = _preguntar(client, "¿Cuántas incidencias críticas tuvimos este trimestre?")
    assert d["motor"] == "reglas" and d["respuesta"] is None and d["intencion"] == "none"
    assert {"cuenta_incidencias", "cuenta_aprobaciones", "cuenta_valor", "cuenta_proyectos"} <= set(d["herramientas"])
    assert d["datos"]["cuenta_incidencias"]["total"] == 0 and d["sesion"] and d["mensaje"]
    fila = db.query(AuditLog).filter(AuditLog.action == "ASK", AuditLog.resource == "portal_asistente",
                                     AuditLog.resource_id == d["sesion"]).one()
    assert "incidencias críticas" not in json.dumps(fila.new_values or {}, ensure_ascii=False)


def test_pregunta_de_la_cuenta_con_ia_redacta_solo_con_sus_datos(client, db, pm_token, ia):
    _c, p = _cuenta(db, "Cuenta IA", "CIA1")
    _portal(client, pm_token, p.id, "cuentaia@cli.example")
    ia["respuestas"] = [json.dumps({"herramientas": [{"nombre": "cuenta_incidencias", "args": {"dias": 90}}]}),
                        "No habéis tenido incidencias en 90 días."]
    d = _preguntar(client, "¿Cuántas incidencias tuvimos?")
    assert d["motor"] == "ia" and d["respuesta"] == "No habéis tenido incidencias en 90 días."
    assert d["herramientas"] == ["cuenta_incidencias"] and '"total": 0' in ia["sistemas"][-1]


def test_pregunta_de_proyecto(client, db, pm_token, ia):
    _c, p = _cuenta(db, "Proyecto", "PRY1")
    _portal(client, pm_token, p.id, "proyecto@cli.example")
    ia["respuestas"] = [json.dumps({"herramientas": [{"nombre": "cuenta_proyectos", "args": {}}]}),
                        "El proyecto va según lo previsto."]
    d = _preguntar(client, "¿Qué tal va la implantación?")
    assert d["herramientas"] == ["cuenta_proyectos"]
    assert [x["name"] for x in d["datos"]["cuenta_proyectos"]["projects"]] == ["Implantación Proyecto"]
    assert "Implantación Proyecto" in ia["sistemas"][-1]


def test_propuesta_de_ticket_confirmada_y_descartada(client, db, pm_token, ia):
    from app.models.service_desk import Ticket
    item = _servicio_visible(db)
    _c, p = _cuenta(db, "Ticket", "TIC1")
    _portal(client, pm_token, p.id, "ticket@cli.example")
    antes = db.query(Ticket).count()

    d = _preguntar(client, "Necesito un portatil nuevo para un empleado")
    assert d["intencion"] == "catalog_request" and d["propuesta"]["tipo"] == "catalogo"
    assert d["propuesta"]["titulo"] == item.name and db.query(Ticket).count() == antes   # nada sin confirmar
    r = client.post(f"{A}/acciones/{d['propuesta']['accion']}/confirmar")
    assert r.status_code == 200, r.text
    hecho = r.json()["data"]
    assert hecho["tipo"] == "catalogo" and hecho["codigo"] and "ticket_id" not in hecho
    assert db.query(Ticket).count() == antes + 1
    assert client.post(f"{A}/acciones/{d['propuesta']['accion']}/confirmar").status_code == 409   # ya decidida

    otra = _preguntar(client, "Necesito un portatil nuevo para un empleado", sesion=d["sesion"])
    assert otra["sesion"] == d["sesion"]
    r = client.post(f"{A}/acciones/{otra['propuesta']['accion']}/cancelar")
    assert r.status_code == 200 and r.json()["data"] == {"estado": "cancelled"}
    assert db.query(Ticket).count() == antes + 1


def test_otra_empresa_no_ve_ni_decide_lo_de_otra(client, db, pm_token, ia):
    from app.models.client_portal import ClientUser
    _item = _servicio_visible(db)
    _c1, p1 = _cuenta(db, "Uno", "EMP1")
    _c2, p2 = _cuenta(db, "Dos", "EMP2")
    _portal(client, pm_token, p2.id, "dos@cli.example")
    _portal(client, pm_token, p1.id, "uno@cli.example")
    d = _preguntar(client, "Necesito un portatil nuevo para un empleado")
    accion, sesion, mensaje = d["propuesta"]["accion"], d["sesion"], d["mensaje"]

    _entrar(client, "dos@cli.example")
    assert client.post(f"{A}/acciones/{accion}/confirmar").status_code == 404
    assert client.post(f"{A}/acciones/{accion}/cancelar").status_code == 404
    assert client.post(f"{A}/mensajes/{mensaje}/valoracion", json={"util": False}).status_code == 404
    assert client.get(f"{A}/historial", params={"sesion": sesion}).json()["items"] == []
    # Su conversación no sigue la de la otra empresa: con la sesión ajena se abre una nueva.
    propia = _preguntar(client, "Hola", sesion=sesion)
    assert propia["sesion"] != sesion
    dos = db.query(ClientUser).filter(ClientUser.email == "dos@cli.example").one()
    from app.models.ai_chat import AIClientChatSession
    assert db.query(AIClientChatSession).filter(AIClientChatSession.id == sesion).one().client_user_id != dos.id


def test_sin_permiso_de_presupuesto_no_ve_facturas(client, db, pm_token, ia):
    _c, p = _cuenta(db, "Presupuesto", "PRE1")
    plan = json.dumps({"herramientas": [{"nombre": "cuenta_facturas", "args": {}},
                                        {"nombre": "cuenta_valor", "args": {}}]})
    _portal(client, pm_token, p.id, "sinpresu@cli.example", can_view_budget=False)
    ia["respuestas"] = [plan, "Resumen."]
    d = _preguntar(client, "¿Cuánto tenemos pendiente de pagar?")
    assert "cuenta_facturas" not in d["datos"] and d["herramientas"] == ["cuenta_valor"]
    assert "cuenta_facturas" not in ia["sistemas"][0]          # ni siquiera se le ofrece a la IA

    _portal(client, pm_token, p.id, "conpresu@cli.example", can_view_budget=True)
    ia["respuestas"] = [plan, "Resumen."]
    d = _preguntar(client, "¿Cuánto tenemos pendiente de pagar?")
    assert "cuenta_facturas" in d["datos"] and "cuenta_facturas" in d["herramientas"]


def test_historial_valoracion_y_auditoria(client, db, pm_token, ia):
    from app.models.ai_chat import AIAnswerFeedback
    from app.models.enterprise import AuditLog
    _c, p = _cuenta(db, "Valora", "VAL9")
    _portal(client, pm_token, p.id, "valora@cli.example")
    d = _preguntar(client, "¿Cómo vamos con los resultados?")
    historial = client.get(f"{A}/historial", params={"sesion": d["sesion"]}).json()["items"]
    assert [m["role"] for m in historial] == ["user", "assistant"]
    assert historial[0]["content"] == "¿Cómo vamos con los resultados?"
    r = client.post(f"{A}/mensajes/{d['mensaje']}/valoracion", json={"util": False, "comentario": "No me sirve"})
    assert r.status_code == 200 and r.json()["data"] == {"util": False}
    assert db.query(AIAnswerFeedback).filter(AIAnswerFeedback.message_id == d["mensaje"]).one().helpful is False
    fila = db.query(AuditLog).filter(AuditLog.action == "RATE", AuditLog.resource == "portal_asistente").one()
    assert "No me sirve" not in json.dumps(fila.new_values or {}, ensure_ascii=False)
    assert client.post(A, json={"mensaje": "   "}).json()["code"] == "mensaje_vacio"


def test_rgpd_copia_y_supresion_de_sus_conversaciones(client, db, pm_token, ia):
    from app.models.ai_chat import AIClientChatMessage, AIClientChatSession
    from app.models.client_portal import ClientUser
    from app.services.portal_valor import asistente_unico
    _c, p = _cuenta(db, "Rgpd", "RGP1")
    _portal(client, pm_token, p.id, "rgpd@cli.example")
    d = _preguntar(client, "¿Qué decidimos en la última reunión?")
    cu = db.query(ClientUser).filter(ClientUser.email == "rgpd@cli.example").one()
    copia = asistente_unico.rgpd_copia(db, [cu], "1")
    assert copia["portal_assistant"][0]["mensajes"][0]["texto"] == "¿Qué decidimos en la última reunión?"
    assert asistente_unico.rgpd_suprimir(db, [cu], "1") == {"erased": 1, "retained_by_legal_hold": 0}
    db.commit()
    assert db.query(AIClientChatSession).filter(AIClientChatSession.id == d["sesion"]).count() == 0
    assert db.query(AIClientChatMessage).filter(AIClientChatMessage.session_id == d["sesion"]).count() == 0


def test_las_rutas_de_los_tres_asistentes_antiguos_ya_no_existen(client, db, pm_token):
    _c, p = _cuenta(db, "Rutas", "RUT1")
    _portal(client, pm_token, p.id, "rutas@cli.example")
    for ruta, cuerpo in (("/api/v1/portal/valor/asistente", {"mensaje": "x"}),
                         ("/api/v1/sd/portal-assistant/intent", {"message": "x"}),
                         ("/api/v1/portal/ai-chat", {"message": "x"}),
                         ("/api/v1/portal-ai/chat", {"message": "x"})):
        assert client.post(ruta, json=cuerpo).status_code in (404, 405), ruta
