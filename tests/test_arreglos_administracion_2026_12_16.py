"""Arreglos de administración salidos del manual (16-12-2026): nada de identificadores ante personas.

Un bloqueo legal dice a quién bloquea, «Explicar acceso» se elige por lo que hace la acción, una elevación se lee por
el nombre del permiso y las alertas con umbral se crean desde la pantalla.
"""
from __future__ import annotations

import pytest

from app.models.clients import Client
from app.models.user import User
from app.services import retencion
from tests.conftest import auth

GOB = "/api/v1/governance"


@pytest.fixture
def cliente(db):
    c = Client(id="cli-arreglo-adm", organization_id="1", name="Talleres Norte")
    db.add(c)
    db.commit()
    return c


def test_el_bloqueo_legal_se_ve_por_su_nombre_y_no_por_el_identificador(client, db, admin_token, cliente):
    persona = db.query(User).filter(User.username == "dev_test").first()
    for caso, campo, valor in (("C-1", "client_id", cliente.id), ("C-2", "user_id", persona.id),
                               ("C-3", "jira_issue_key", "ABC-1"), ("C-4", "client_id", "no-existe")):
        r = client.post(f"{GOB}/legal-holds", json={"case_reference": caso, "field": campo, "value": valor}, headers=auth(admin_token))
        assert r.status_code == 200, r.text
    nombres = {h["case_reference"]: h["value_label"] for h in client.get(f"{GOB}/legal-holds", headers=auth(admin_token)).json()["data"]}
    assert nombres == {"C-1": "Talleres Norte", "C-2": persona.full_name, "C-3": None, "C-4": None}


def test_cada_campo_de_bloqueo_dice_a_que_apunta(client, admin_token):
    politicas = client.get(f"{GOB}/retention/policies", headers=auth(admin_token)).json()["data"]["policies"]
    tickets = next(p for p in politicas if p["entity"] == "tickets")["hold_field_types"]
    assert tickets["id"] == "ticket" and tickets["client_id"] == "client" and tickets["requester_user_id"] == "user"
    # «Todos los tipos»: `id` es una cosa distinta en cada uno, así que no se ofrece ningún selector.
    assert retencion.tipo_del_campo("*", "id") is None and retencion.tipo_del_campo("*", "project_id") == "project"


def test_explicar_acceso_se_elige_por_lo_que_hace(client, db, admin_token):
    rutas = client.get("/api/v1/grc/access-explainer/routes", headers=auth(admin_token)).json()["data"]
    assert all(r["nombre"] and "grupo" in r for r in rutas)
    crear = next(r for r in rutas if (r["method"], r["path"]) == ("POST", "/api/v1/projects"))
    assert "proyecto" in crear["nombre"].lower()
    persona = db.query(User).filter(User.username == "dev_test").first()
    r = client.get("/api/v1/grc/access-explainer", headers=auth(admin_token),
                   params={"user_id": persona.id, "method": crear["method"], "path": crear["path"]})
    assert r.status_code == 200 and r.json()["data"]["verdict"] in ("allow", "deny", "unknown")


def test_la_elevacion_lleva_el_nombre_del_permiso(client, dev_token):
    from app.core.capacidades import CAPACIDADES
    r = client.post("/api/v1/pam/elevaciones", headers=auth(dev_token),
                    json={"capacidades": ["cifrado.administrar"], "motivo": "Revisar la incidencia mayor", "minutos": 30})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["capacidades_nombres"] == [CAPACIDADES["cifrado.administrar"].descripcion]


def test_una_alerta_con_umbral_se_crea_con_su_valor(client, admin_token):
    datos = {"name": "Ingresos bajos", "metric_key": "revenue", "condition": "threshold_below", "severity": "warning"}
    r = client.post("/api/v1/bi/alerts/rules", json={**datos, "threshold": 1000}, headers=auth(admin_token))
    assert r.status_code in (200, 201), r.text
    reglas = client.get("/api/v1/bi/alerts/rules", headers=auth(admin_token)).json()["data"]["items"]
    assert next(x for x in reglas if x["name"] == "Ingresos bajos")["threshold"] == 1000
