"""PENDIENTE 90: facturas recurrentes (`/bookings/recurring`) con pantalla en Facturación.

Permiso de facturación, valores cerrados del servidor, validación sin 500, proyecto de la empresa, auditoría de alta,
edición y baja, y lista con código y nombre del proyecto.
"""
from datetime import timedelta

import pytest

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")

BASE = "/api/v1/bookings/recurring"


def _proyecto(client, token):
    r = client.post("/api/v1/projects", json={
        "name": "Proyecto recurrente", "project_type": "development",
        "start_date": str(timeutil.today()), "end_date": str(timeutil.today() + timedelta(days=90)),
    }, headers=auth(token))
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]["id"]


def test_opciones_alta_edicion_baja_y_auditoria(client, admin_token, pm_token, db):
    from app.models.bookings import RecurringFrequency
    from app.models.enterprise import AuditLog
    op = client.get(f"{BASE}/options", headers=auth(admin_token))
    assert op.status_code == 200, op.text
    op = op.json()["data"]
    assert op["frequencies"] == [f.value for f in RecurringFrequency]
    assert op["default_currency"] in op["currencies"]

    pid = _proyecto(client, pm_token)
    cuerpo = {"name": "Mantenimiento mensual", "project_id": pid, "frequency": "monthly",
              "next_date": str(timeutil.today() + timedelta(days=5)), "client_name": "Cliente A",
              "amount": 1200, "currency": op["default_currency"]}
    r = client.post(BASE, json=cuerpo, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    rid = r.json()["data"]["id"]

    fila = next(x for x in client.get(BASE, headers=auth(admin_token)).json()["items"] if x["id"] == rid)
    assert fila["project_code"] and fila["project_name"] == "Proyecto recurrente"
    assert fila["frequency"] == "monthly" and fila["is_active"] is True

    r = client.patch(f"{BASE}/{rid}", json={"is_active": False, "frequency": "quarterly"}, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert r.json()["data"]["is_active"] is False and r.json()["data"]["frequency"] == "quarterly"

    assert client.delete(f"{BASE}/{rid}", headers=auth(admin_token)).status_code == 200
    assert client.delete(f"{BASE}/{rid}", headers=auth(admin_token)).status_code == 404
    acciones = {a for (a,) in db.query(AuditLog.action).filter(AuditLog.resource == "recurring_invoices",
                                                                 AuditLog.resource_id == rid)}
    assert acciones == {"CREATE", "UPDATE", "DELETE"}


def test_valida_sin_500(client, admin_token):
    base = {"name": "Serie", "next_date": str(timeutil.today() + timedelta(days=1)), "amount": 10}
    malos = [
        {**base, "frequency": "cada_rato"},
        {**base, "amount": -5},
        {**base, "amount": "mucho"},
        {**base, "next_date": "ayer"},
        {**base, "tax_rate": 150},
        {**base, "payment_terms_days": 10 ** 9},
    ]
    for m in malos:
        assert client.post(BASE, json=m, headers=auth(admin_token)).status_code == 422, m
    assert client.post(BASE, json={**base, "currency": "XYZ"}, headers=auth(admin_token)).status_code == 400
    assert client.post(BASE, json={**base, "end_date": str(timeutil.today())}, headers=auth(admin_token)).status_code == 400
    assert client.post(BASE, json={**base, "project_id": "no-existe"}, headers=auth(admin_token)).status_code == 404

    rid = client.post(BASE, json=base, headers=auth(admin_token)).json()["data"]["id"]
    assert client.patch(f"{BASE}/{rid}", json={"frequency": "daily"}, headers=auth(admin_token)).status_code == 422
    assert client.patch(f"{BASE}/{rid}", json={"amount": "x"}, headers=auth(admin_token)).status_code == 422
    assert client.patch(f"{BASE}/no-existe", json={"is_active": True}, headers=auth(admin_token)).status_code == 404


def test_sin_permiso_de_facturacion(client, dev_token):
    assert client.get(BASE, headers=auth(dev_token)).status_code == 403
    assert client.get(f"{BASE}/options", headers=auth(dev_token)).status_code == 403
    assert client.post(BASE, json={"name": "x", "next_date": str(timeutil.today()), "amount": 1},
                       headers=auth(dev_token)).status_code == 403
