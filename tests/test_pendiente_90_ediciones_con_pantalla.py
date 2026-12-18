"""PENDIENTE 90: los fallos de servidor que salieron al dar pantalla a lo editable del chat y del service desk.

- Equipo y espacio del chat: el cambio no dejaba rastro; el espacio (de toda la empresa) lo cambiaba cualquiera.
- Borrador: vaciarlo guardaba una fila vacía y enviar el mensaje no lo borraba.
- Ajustes de retención: un `dict` suelto (un texto daba 500), sin tope ni rastro.
- Aprovisionamiento: se guardaba para servicios de otra empresa o inexistentes, con pasos que nadie ejecuta.
- Multicanal: la lectura (de cualquier usuario) devolvía el secreto del correo entrante.
"""
from __future__ import annotations

from tests.conftest import auth

C = "/api/v1/collaboration"


def _datos(r):
    cuerpo = r.json()
    return cuerpo.get("data", cuerpo.get("items"))


def _rastro(db, accion: str) -> int:
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.action == accion).count()


def _equipo(client, token) -> dict:
    client.get(f"{C}/workspace", headers=auth(token))   # crea el espacio con su equipo general
    return _datos(client.get(f"{C}/teams", headers=auth(token)))[0]


def test_editar_un_equipo_deja_rastro(client, admin_token, db):
    equipo = _equipo(client, admin_token)
    r = client.patch(f"{C}/teams/{equipo['id']}", headers=auth(admin_token),
                     json={"name": "Equipo renombrado", "is_archived": True})
    assert r.status_code == 200, r.text
    assert _datos(r)["name"] == "Equipo renombrado" and _datos(r)["is_archived"] is True
    assert _rastro(db, "team.updated") == 1


def test_el_espacio_lo_cambia_quien_administra_el_chat(client, admin_token, dev_token, db):
    client.get(f"{C}/workspace", headers=auth(dev_token))
    assert client.patch(f"{C}/workspace", headers=auth(dev_token), json={"name": "Mío"}).status_code == 403
    r = client.patch(f"{C}/workspace", headers=auth(admin_token), json={"name": "Espacio 90"})
    assert r.status_code == 200, r.text
    assert _rastro(db, "workspace.updated") == 1


def test_el_borrador_se_vacia_y_se_borra_al_enviar(client, admin_token, db):
    from app.models.collaboration import CollaborationDraft
    _equipo(client, admin_token)
    conv = _datos(client.get(f"{C}/channels", headers=auth(admin_token)))[0]["conversation_id"]
    ruta = f"{C}/conversations/{conv}/draft"

    assert client.put(ruta, headers=auth(admin_token), json={"body": "a medias"}).status_code == 200
    assert _datos(client.get(ruta, headers=auth(admin_token)))["body"] == "a medias"

    # Vaciar el cuadro borra la fila (no se guarda un borrador vacío).
    assert client.put(ruta, headers=auth(admin_token), json={"body": "  "}).status_code == 200
    assert db.query(CollaborationDraft).count() == 0

    # Enviar el mensaje borra el borrador, sin otra llamada.
    client.put(ruta, headers=auth(admin_token), json={"body": "hola"})
    r = client.post(f"{C}/messages", headers=auth(admin_token), json={"conversation_id": conv, "body": "hola"})
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.query(CollaborationDraft).count() == 0
    assert _datos(client.get(ruta, headers=auth(admin_token)))["body"] == ""


def test_ajustes_de_retencion_validados_y_con_rastro(client, admin_token, db):
    ruta = f"{C}/retention/settings"
    assert client.put(ruta, headers=auth(admin_token), json={"default_months": "doce", "max_months": 60}).status_code == 422
    r = client.put(ruta, headers=auth(admin_token), json={"default_months": 70, "max_months": 60})
    assert r.status_code == 422 and r.json().get("code") == "retencion_supera_maximo", r.text
    r = client.put(ruta, headers=auth(admin_token), json={"default_months": 24, "max_months": 60})
    assert r.status_code == 200, r.text
    assert _datos(r) == {"default_months": 24, "max_months": 60}
    assert _rastro(db, "retention.settings_updated") == 1


def _servicio(db, org_id: str) -> str:
    from app.models.service_desk import ServiceCategory, ServiceItem
    cat = ServiceCategory(organization_id=org_id, name="Cat 90")
    db.add(cat)
    db.flush()
    s = ServiceItem(organization_id=org_id, category_id=cat.id, name="Alta de cuenta")
    db.add(s)
    db.commit()
    return s.id


def test_aprovisionamiento_solo_de_servicios_de_la_empresa_y_pasos_conocidos(client, admin_token, db):
    from app.models.user import User
    org = db.query(User.organization_id).filter(User.username == "admin").scalar()
    sid = _servicio(db, org)
    base = "/api/v1/sd/catalog/smart/services"

    assert client.put(f"{base}/no-existe/provisioning", headers=auth(admin_token),
                      json={"enabled": True}).status_code == 404
    assert client.put(f"{base}/{sid}/provisioning", headers=auth(admin_token),
                      json={"enabled": True, "steps": [{"type": "borrar_todo"}]}).status_code == 422

    pasos = [{"type": "comment", "content": "Cuenta creada"}, {"type": "status_change", "target_status": "resolved"}]
    r = client.put(f"{base}/{sid}/provisioning", headers=auth(admin_token), json={"enabled": True, "steps": pasos})
    assert r.status_code == 200, r.text
    leido = _datos(client.get(f"{base}/{sid}/provisioning", headers=auth(admin_token)))
    assert leido["config"]["steps"] == pasos
    assert "comment" in leido["step_types"]
    assert _rastro(db, "UPDATE") >= 1


def test_el_paso_de_asignar_grupo_asigna_el_grupo_de_la_empresa(client, admin_token, db):
    """18-12-2026: el paso asignaba un texto a la relación `assigned_group` y fallaba siempre."""
    from app.models.service_desk import Ticket
    from app.models.service_desk.agents import AgentGroup
    from app.models.service_desk._enums import SupportLevel
    from app.models.user import User
    org = db.query(User.organization_id).filter(User.username == "admin").scalar()
    sid = _servicio(db, org)
    grupo = AgentGroup(organization_id=org, name="Identidades", support_level=SupportLevel.l1)
    db.add(grupo)
    db.add(Ticket(id="t-aprov", number="REQ-0090", ticket_type="service_request", title="Alta", description="Alta",
                  organization_id=org, requester_user_id="admin-test-id", service_item_id=sid))
    db.commit()
    base = "/api/v1/sd/catalog/smart/services"
    pasos = [{"type": "assign_group", "group": grupo.id}, {"type": "assign_group", "group": "no-existe"}]
    assert client.put(f"{base}/{sid}/provisioning", headers=auth(admin_token), json={"enabled": True, "steps": pasos}).status_code == 200
    r = client.post(f"{base}/{sid}/provision", headers=auth(admin_token), json={"ticket_id": "t-aprov", "service_item_id": sid})
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.get(Ticket, "t-aprov").assigned_group_id == grupo.id
    assert [p["status"] for p in _datos(r)["steps_executed"]] == ["ok", "error"]


def test_la_configuracion_multicanal_no_ensena_el_secreto(client, admin_token, dev_token):
    r = client.put("/api/v1/sd/multichannel/config", headers=auth(admin_token),
                   json={"email": {"enabled": True, "inbound_secret": "s3creto"}})
    assert r.status_code == 200, r.text
    assert "s3creto" not in r.text
    r = client.get("/api/v1/sd/multichannel/config", headers=auth(dev_token))
    assert r.status_code == 200, r.text
    assert "s3creto" not in r.text and "inbound_secret" not in _datos(r)["email"]
