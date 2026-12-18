"""PENDIENTE 90 (18-12-2026): «Aprovisionar» a mano desde la ficha del ticket.

`POST /sd/catalog/smart/services/{id}/provision` con `{ticket_id}`:

- Ticket de otra empresa → 404 (no se dice que exista); servicio de otra empresa → 404.
- Ticket que no viene de ese servicio → 422 con código `aprovisionamiento_ticket_de_otro_servicio`.
- Servicio sin aprovisionamiento activado → `skipped` con un código traducible (antes, una frase en inglés).
- Ejecución correcta: pasos ejecutados y una línea `EXECUTE` en la auditoría con los tipos y su resultado (sin la
  configuración de los pasos, que puede llevar credenciales).
"""
from __future__ import annotations

import json

from tests.conftest import auth, organizaciones

BASE = "/api/v1/sd/catalog/smart/services"
AJENA = "org-ajena-aprov-90"


def _org(db) -> str:
    from app.models.user import User
    return db.query(User.organization_id).filter(User.username == "admin").scalar()


def _servicio(db, org_id: str, nombre: str = "Alta de cuenta") -> str:
    from app.models.service_desk import ServiceCategory, ServiceItem
    cat = ServiceCategory(organization_id=org_id, name=f"Cat {nombre}")
    db.add(cat)
    db.flush()
    s = ServiceItem(organization_id=org_id, category_id=cat.id, name=nombre)
    db.add(s)
    db.commit()
    return s.id


def _ticket(db, tid: str, org_id: str, servicio_id: str | None) -> str:
    from app.models.service_desk import Ticket
    db.add(Ticket(id=tid, number=f"REQ-{tid[-4:]}", ticket_type="service_request", title="Alta", description="Alta",
                  organization_id=org_id, requester_user_id="admin-test-id" if org_id == _org(db) else None,
                  requester_name="Ana", service_item_id=servicio_id))
    db.commit()
    return tid


def _activar(client, token, sid: str, pasos: list[dict]) -> None:
    r = client.put(f"{BASE}/{sid}/provisioning", headers=auth(token),
                   json={"enabled": True, "notify_on_provision": False, "steps": pasos})
    assert r.status_code == 200, r.text


def test_ticket_o_servicio_de_otra_empresa_da_404(client, admin_token, db):
    org = _org(db)
    sid = _servicio(db, org)
    _activar(client, admin_token, sid, [{"type": "comment", "content": "Cuenta creada"}])
    organizaciones(db, AJENA)
    _ticket(db, "t-ajeno-0901", AJENA, None)
    ajeno = _servicio(db, AJENA, "Servicio ajeno")
    _ticket(db, "t-propio-0902", org, ajeno)

    r = client.post(f"{BASE}/{sid}/provision", headers=auth(admin_token), json={"ticket_id": "t-ajeno-0901"})
    assert r.status_code == 404, r.text
    r = client.post(f"{BASE}/{ajeno}/provision", headers=auth(admin_token), json={"ticket_id": "t-propio-0902"})
    assert r.status_code == 404, r.text


def test_ticket_de_otro_servicio_da_422_con_codigo(client, admin_token, db):
    org = _org(db)
    sid = _servicio(db, org)
    otro = _servicio(db, org, "Baja de cuenta")
    _activar(client, admin_token, sid, [{"type": "comment", "content": "Cuenta creada"}])
    _ticket(db, "t-otro-0903", org, otro)
    _ticket(db, "t-sin-0904", org, None)

    for tid in ("t-otro-0903", "t-sin-0904"):
        r = client.post(f"{BASE}/{sid}/provision", headers=auth(admin_token), json={"ticket_id": tid})
        assert r.status_code == 422, r.text
        assert r.json().get("code") == "aprovisionamiento_ticket_de_otro_servicio", r.text


def test_sin_activar_se_salta_con_codigo(client, admin_token, db):
    org = _org(db)
    sid = _servicio(db, org)
    _ticket(db, "t-inact-0905", org, sid)
    r = client.post(f"{BASE}/{sid}/provision", headers=auth(admin_token), json={"ticket_id": "t-inact-0905"})
    assert r.status_code == 200, r.text
    assert r.json()["data"] == {"status": "skipped", "reason": "aprovisionamiento_no_activado"}


def test_ejecuta_los_pasos_y_lo_audita(client, admin_token, dev_token, db):
    from app.models.enterprise import AuditLog
    from app.models.service_desk import TicketComment

    org = _org(db)
    sid = _servicio(db, org)
    _activar(client, admin_token, sid, [{"type": "comment", "content": "Cuenta creada"},
                                        {"type": "assign_group", "group": "no-existe"}])
    _ticket(db, "t-ok-0906", org, sid)

    # Sin `sd.administrar` no se ejecuta.
    assert client.post(f"{BASE}/{sid}/provision", headers=auth(dev_token),
                       json={"ticket_id": "t-ok-0906"}).status_code == 403

    r = client.post(f"{BASE}/{sid}/provision", headers=auth(admin_token), json={"ticket_id": "t-ok-0906"})
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    assert datos["status"] == "completed"
    assert [p["status"] for p in datos["steps_executed"]] == ["ok", "error"]

    db.expire_all()
    assert db.query(TicketComment).filter(TicketComment.ticket_id == "t-ok-0906").count() == 1
    rastro = db.query(AuditLog).filter(AuditLog.action == "EXECUTE", AuditLog.resource == "sd.catalog.provisioning").all()
    assert len(rastro) == 1 and rastro[0].resource_id == "t-ok-0906"
    assert json.loads(rastro[0].new_values)["steps"] == [{"type": "comment", "status": "ok"},
                                                         {"type": "assign_group", "status": "error"}]
