"""Twilio: cada empresa envía con su credencial (PENDIENTE 47), con el SDK real y un doble HTTP fiel.

El doble sustituye `TwilioHttpClient.request` (lo único que sale a red del SDK) y responde
como la API 2010-04-01: `POST /2010-04-01/Accounts/{AccountSid}/Messages.json` con
autenticación Basic `AccountSid:AuthToken`, 201 y el recurso Message (`sid` «SM…»).
"""
from __future__ import annotations

import json

import pytest


@pytest.fixture
def twilio_http(monkeypatch):
    from twilio.http.http_client import TwilioHttpClient
    from twilio.http.response import Response
    vistas = []

    def request(self, method, url, params=None, data=None, headers=None, auth=None, timeout=None,
                allow_redirects=False):
        vistas.append({"method": method, "url": url, "data": data, "auth": auth})
        sid = url.split("/Accounts/")[1].split("/")[0]
        return Response(201, json.dumps({
            "account_sid": sid, "api_version": "2010-04-01", "body": data.get("Body"),
            "from": data.get("From"), "to": data.get("To"), "status": "queued", "direction": "outbound-api",
            "sid": "SM" + "0" * 32, "num_segments": "1", "uri": f"/2010-04-01/Accounts/{sid}/Messages/SM{'0' * 32}.json"}))
    monkeypatch.setattr(TwilioHttpClient, "request", request)
    return vistas


def test_envia_con_la_credencial_de_su_empresa(db, twilio_http, monkeypatch):
    from app.core.config import settings
    from app.services.integration_credentials_service import invalidate_cache, set_credential
    from app.services.service_desk.sms_service import send_sms
    from tests.conftest import organizaciones
    organizaciones(db, "1", "org-sms-b")
    monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", "AC" + "f" * 32, raising=False)
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "token-plataforma", raising=False)
    monkeypatch.setattr(settings, "TWILIO_FROM_NUMBER", "+15550000000", raising=False)
    for clave, valor in (("account_sid", "AC" + "a" * 32), ("auth_token", "token-empresa-a"),
                         ("from_number", "+34600000001")):
        set_credential(db, "twilio", clave, valor, org_id="1")
    db.commit()
    invalidate_cache("twilio")

    assert send_sms("+34611111111", "Aviso de guardia", db=db, org_id="1") is True
    v = twilio_http[-1]
    assert v["method"] == "POST" and v["url"].endswith(f"/2010-04-01/Accounts/AC{'a' * 32}/Messages.json")
    assert v["auth"] == ("AC" + "a" * 32, "token-empresa-a")
    assert v["data"]["From"] == "+34600000001" and v["data"]["To"] == "+34611111111"

    # La otra empresa no tiene credencial: la de la plataforma (`.env`), nunca la de la empresa 1.
    assert send_sms("+34622222222", "Otro aviso", db=db, org_id="org-sms-b") is True
    assert twilio_http[-1]["auth"] == ("AC" + "f" * 32, "token-plataforma")


def test_sin_ninguna_credencial_no_envia(db, twilio_http, monkeypatch):
    from app.core.config import settings
    from app.services.integration_credentials_service import invalidate_cache
    from app.services.service_desk.sms_service import send_sms
    invalidate_cache("twilio")
    for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER"):
        monkeypatch.setattr(settings, k, None, raising=False)
    assert send_sms("+34611111111", "x", db=db, org_id="1") is False and twilio_http == []
