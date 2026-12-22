"""PENDIENTE 99: un correo o usuario que ya tiene alguien de otra empresa da 409, no 500.

Las comprobaciones previas solo ven a las personas de la empresa de la sesión; el de otra
empresa lo frena el índice único al escribir (`user_service.guardar_usuario`).
"""
from __future__ import annotations

from tests.conftest import auth


def _alta(client, token, **campos):
    datos = {"username": "nueva99", "email": "nueva99@ejemplo.com", "full_name": "Nueva Persona",
             "role": "employee", "password": "Contecflow!2026-ok"}
    datos.update(campos)
    return client.post("/api/v1/users", headers=auth(token), json=datos)


def test_correo_de_otra_empresa_da_409_sin_decir_de_quien(client, db, seed_multitenant, admin_token):
    r = _alta(client, admin_token, email="outsider@example.com")
    assert r.status_code == 409, r.text
    assert "email_ya_registrado" in r.text
    assert "Outsider" not in r.text and "org-b" not in r.text


def test_usuario_de_otra_empresa_da_409(client, db, seed_multitenant, admin_token):
    r = _alta(client, admin_token, username="outsider")
    assert r.status_code == 409, r.text
    assert "usuario_ya_existe" in r.text


def test_tras_el_409_la_sesion_sigue_sirviendo(client, db, seed_multitenant, admin_token):
    assert _alta(client, admin_token, email="outsider@example.com").status_code == 409
    r = _alta(client, admin_token)
    assert r.status_code in (200, 201), r.text


def test_cambiar_al_correo_de_otra_empresa_da_409(client, db, seed_multitenant, admin_token):
    r = client.patch("/api/v1/users/pm-test-id", json={"email": "outsider@example.com"}, headers=auth(admin_token))
    assert r.status_code == 409, r.text
    assert "email_ya_registrado" in r.text
