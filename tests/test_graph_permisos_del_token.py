"""Diagnóstico de Microsoft 365 / Graph por los permisos que lleva el token (09-12-2026).

Caso real: «Probar conexión» fallaba exigiendo Organization.Read.All aunque la empresa solo usaba el buzón, y el 403
del buzón no distinguía «falta Mail.Read» de «una directiva de acceso de Exchange no deja ese buzón». El token de
credenciales de cliente lleva en el claim `roles` los permisos de APLICACIÓN con consentimiento de administrador.
"""
from __future__ import annotations

import base64
import json

import httpx

ORG = "org-graph"


def _jwt(carga: dict) -> str:
    def b64(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{b64({'alg': 'RS256', 'typ': 'JWT'})}.{b64(carga)}.firma"


def test_permisos_del_token_lee_roles_tid_y_appid():
    from app.services.m365_service import permisos_del_token
    p = permisos_del_token(_jwt({"roles": ["Mail.ReadWrite", "Calendars.ReadWrite"], "tid": "t1", "appid": "a1"}))
    assert p == {"roles": ["Calendars.ReadWrite", "Mail.ReadWrite"], "tid": "t1", "appid": "a1"}
    assert permisos_del_token(_jwt({"tid": "t1"}))["roles"] == []  # delegados o sin consentimiento: sin `roles`
    assert permisos_del_token("no-es-un-jwt")["roles"] == []


def _con_token(monkeypatch, token):
    from app.services import m365_service as m
    monkeypatch.setattr(m, "credenciales_de_graph", lambda db, org: {"tenant_id": "t", "client_id": "c",
                                                                   "client_secret": "s", "origen": "empresa"})
    monkeypatch.setattr(m, "token_de_graph_sync", lambda cred: token)
    return m


def test_la_prueba_no_exige_organization_read_all(monkeypatch):
    m = _con_token(monkeypatch, _jwt({"roles": ["Mail.ReadWrite"]}))
    def _no_debe_llamar(*a, **k):
        raise AssertionError("sin Organization.Read.All no se lee /organization")
    monkeypatch.setattr(m.httpx, "Client", _no_debe_llamar)
    r = m.probar_conexion(None, ORG)
    assert r["ok"] is True and r["verificado"] == "token_y_permisos" and r["roles"] == ["Mail.ReadWrite"]


def test_con_organization_read_all_lee_el_inquilino(monkeypatch):
    m = _con_token(monkeypatch, _jwt({"roles": ["Organization.Read.All"]}))
    transporte = httpx.MockTransport(lambda req: httpx.Response(200, json={"value": [{"displayName": "Ficticia SA"}]}))
    real = httpx.Client
    monkeypatch.setattr(m.httpx, "Client", lambda **kw: real(transport=transporte))
    r = m.probar_conexion(None, ORG)
    assert r["ok"] is True and r["tenant"] == "Ficticia SA" and r["verificado"] == "token_y_organizacion"


def test_token_sin_permisos_de_aplicacion_explica_delegado_o_consentimiento(monkeypatch):
    _con_token(monkeypatch, _jwt({"tid": "t"}))
    from app.services import integration_test_service as its
    r = its._test_ms_graph({}, None)
    assert r["ok"] is False and r["code"] == "graph_sin_permisos_de_aplicacion"


def _buzon_403(monkeypatch, token):
    from app.services.service_desk import buzones
    monkeypatch.setattr(buzones, "get_provider_config",
                        lambda *a, **k: {"protocol": "graph", "mailbox": "servicedesk@example.com"})
    monkeypatch.setattr(buzones, "_token_graph", lambda db, org: token)
    monkeypatch.setattr(buzones.httpx, "get", lambda *a, **k: httpx.Response(403, request=httpx.Request("GET", "https://x")))
    return buzones.probar_buzon(None, ORG)


def test_403_del_buzon_sin_mail_read_es_falta_de_permiso(monkeypatch):
    r = _buzon_403(monkeypatch, _jwt({"roles": ["Calendars.ReadWrite"]}))
    assert r["code"] == "buzon_graph_sin_permiso" and r["params"]["permisos"] == "Calendars.ReadWrite"


def test_403_del_buzon_con_mail_read_es_la_directiva_de_exchange(monkeypatch):
    r = _buzon_403(monkeypatch, _jwt({"roles": ["Mail.ReadWrite"]}))
    assert r["code"] == "buzon_graph_directiva_exchange"
    assert r["params"]["buzon"] == "servicedesk@example.com" and r["params"]["permisos"] == "Mail.ReadWrite"
