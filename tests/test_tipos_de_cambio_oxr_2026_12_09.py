"""OpenExchangeRates con doble HTTP fiel (PENDIENTE 47).

Respuestas con la forma documentada (https://docs.openexchangerates.org/reference/latest-json):
éxito `{disclaimer, license, timestamp, base, rates}` y error `{error, status, message, description}`.
"""
from __future__ import annotations

import httpx
import pytest

LATEST = {"disclaimer": "Usage subject to terms: https://openexchangerates.org/terms",
          "license": "https://openexchangerates.org/license", "timestamp": 1765152000,   # 2025-12-08 00:00 UTC
          "base": "USD", "rates": {"EUR": 0.92, "GBP": 0.79, "JPY": 151.3}}


@pytest.fixture
def oxr(monkeypatch):
    from app.core import reintentos_http
    monkeypatch.setattr(reintentos_http, "dormir", lambda s: None)
    vistas, respuestas = [], []

    def transporte(request: httpx.Request) -> httpx.Response:
        vistas.append(request)
        return respuestas.pop(0)
    real = httpx.Client

    def cliente(*a, **kw):
        kw["transport"] = httpx.MockTransport(transporte)
        return real(*a, **kw)
    monkeypatch.setattr("app.services.exchange_rate_service.httpx.Client", cliente)
    return vistas, respuestas


def test_guarda_con_la_fecha_del_timestamp_y_reintenta_el_429(db, oxr):
    from datetime import date
    from app.services.exchange_rate_service import sync_openexchangerates
    vistas, respuestas = oxr
    respuestas += [httpx.Response(429, headers={"Retry-After": "1"}, json={"error": True, "status": 429,
                                                                          "message": "too_many_requests"}),
                   httpx.Response(200, json=LATEST)]
    r = sync_openexchangerates(db, "app-id-de-prueba")
    assert r["ok"] is True and r["date"] == str(date(2025, 12, 8)) and r["upserted"] == 6
    assert len(vistas) == 2
    assert vistas[-1].headers["Authorization"] == "Token app-id-de-prueba"
    assert "app-id-de-prueba" not in str(vistas[-1].url) and vistas[-1].url.params["base"] == "USD"


@pytest.mark.parametrize("status,mensaje", [(401, "invalid_app_id"), (403, "not_allowed_on_this_plan")])
def test_errores_del_proveedor_con_su_codigo(db, oxr, status, mensaje):
    from app.services.exchange_rate_service import sync_openexchangerates
    _, respuestas = oxr
    respuestas.append(httpx.Response(status, json={"error": True, "status": status, "message": mensaje,
                                                   "description": "texto largo del proveedor"}))
    r = sync_openexchangerates(db, "x", base="EUR")
    assert r == {"ok": False, "error": mensaje, "status": status, "source": "openexchangerates"}
