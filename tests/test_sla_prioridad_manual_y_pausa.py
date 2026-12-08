"""SLA: la prioridad a mano recalcula plazos y «volver al estado anterior» no pierde la pausa.

Auditoria 2026-11: solo la matriz de urgencia e impacto recalculaba los
vencimientos; y restaurar el estado previo a «pendiente» quitaba la pausa sin
sumar sus minutos, que contaban contra el SLA.
"""
from datetime import datetime, timedelta, timezone

from app.models.service_desk import Ticket
from tests.conftest import auth


def _ticket(client, token, prioridad="p4_low"):
    r = client.post("/api/v1/sd/tickets", headers=auth(token), json={
        "title": "Plazo", "description": "x", "priority": prioridad, "ticket_type": "incident"})
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]["id"]


def _due(db, tid):
    db.expire_all()
    t = db.query(Ticket).filter(Ticket.id == tid).one()
    return t.sla_response_due, t.sla_resolution_due


def test_fijar_la_prioridad_a_mano_acorta_los_plazos(client, admin_token, db):
    tid = _ticket(client, admin_token)
    resp_baja, res_baja = _due(db, tid)
    assert res_baja is not None
    r = client.patch(f"/api/v1/sd/tickets/{tid}", headers=auth(admin_token), json={"priority": "p1_critical"})
    assert r.status_code == 200, r.text
    resp_alta, res_alta = _due(db, tid)
    assert res_alta < res_baja and resp_alta < resp_baja


def test_volver_al_estado_anterior_suma_los_minutos_en_pausa(client, admin_token, db):
    tid = _ticket(client, admin_token)
    client.patch(f"/api/v1/sd/tickets/{tid}", headers=auth(admin_token), json={"status": "in_progress"})
    client.patch(f"/api/v1/sd/tickets/{tid}", headers=auth(admin_token), json={"status": "pending_client"})
    # Auditoria 22-11-2026 (A-SD2): la pausa se mide en minutos del CALENDARIO
    # del SLA, no de pared. Para que los 90 minutos cuenten enteros a cualquier
    # hora en que corra la prueba, el ticket va con una politica 24x7.
    from app.models.service_desk import SLAPolicy
    politica = SLAPolicy(name="24x7", organization_id="1", business_hours_only=False)
    db.add(politica)
    db.flush()
    # La pausa empezo hace 90 minutos.
    db.query(Ticket).filter(Ticket.id == tid).update(
        {"sla_paused_at": datetime.now(timezone.utc) - timedelta(minutes=90), "sla_pause_minutes": 0,
         "sla_policy_id": politica.id})
    db.commit()
    r = client.post(f"/api/v1/sd/tickets/{tid}/restore-pending", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    db.expire_all()
    t = db.query(Ticket).filter(Ticket.id == tid).one()
    assert t.sla_paused_at is None
    assert 89 <= (t.sla_pause_minutes or 0) <= 91


def test_pausa_de_facturacion_no_cuenta_dos_veces(client, admin_token, db):
    """PENDIENTE 3 (04-12-2026): al reanudar desde facturación los vencimientos NO se corren; la pausa va
    solo en `sla_pause_minutes` (la suman los lectores) y queda en el historial del ticket."""
    from app.models.service_desk import SLAPolicy
    tid = _ticket(client, admin_token)
    politica = SLAPolicy(name="24x7 fact", organization_id="1", business_hours_only=False)
    db.add(politica)
    db.flush()
    db.query(Ticket).filter(Ticket.id == tid).update({"sla_policy_id": politica.id})
    db.commit()
    _, due_antes = _due(db, tid)
    url = f"/api/v1/billing-reports/itsm-metrics/pause-sla/{tid}"
    r = client.post(url, headers=auth(admin_token), json={"action": "pause"})
    assert r.status_code == 200, r.text
    db.query(Ticket).filter(Ticket.id == tid).update(
        {"sla_paused_at": datetime.now(timezone.utc) - timedelta(minutes=60)})
    db.commit()
    r = client.post(url, headers=auth(admin_token), json={"action": "resume"})
    assert r.status_code == 200, r.text
    db.expire_all()
    t = db.query(Ticket).filter(Ticket.id == tid).one()
    assert t.sla_paused_at is None
    assert 59 <= (t.sla_pause_minutes or 0) <= 61
    assert t.sla_resolution_due == due_antes   # el vencimiento guardado no se mueve
