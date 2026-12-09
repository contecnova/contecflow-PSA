"""Jira Cloud: `POST /rest/api/3/search/jql` con `nextPageToken` y 429 con Retry-After (PENDIENTE 47).

Doble HTTP fiel (`httpx.MockTransport` detrás de `cliente_jira`) con la forma documentada de
la búsqueda actual: `{"issues": [...], "nextPageToken": "...", "isLast": false}`, y el 429 de
Atlassian con `Retry-After` (developer.atlassian.com/cloud/jira/platform/rate-limiting/).
"""
from __future__ import annotations

import json

import httpx
import pytest


@pytest.fixture
def jira(monkeypatch):
    from app.core import reintentos_http
    from app.services import jira_service
    esperas, cuerpos, guion = [], [], []
    monkeypatch.setattr(reintentos_http, "dormir", esperas.append)

    def transporte(request):
        cuerpos.append((request.method, request.url.path, json.loads(request.content or b"{}"),
                        request.headers.get("Authorization")))
        return guion.pop(0)
    monkeypatch.setattr(jira_service, "cliente_jira", lambda url, email, token, **kw: httpx.Client(
        base_url=url, headers=jira_service.jira_headers(email, token), transport=httpx.MockTransport(transporte)))
    return esperas, cuerpos, guion


def _issue(k):
    return {"id": str(10000 + k), "key": f"PRJ-{k}", "fields": {"summary": f"Tarea {k}",
                                                              "status": {"name": "In Progress"}}}


def test_pagina_con_next_page_token_y_reintenta_el_429(jira):
    from app.services import jira_service
    esperas, cuerpos, guion = jira
    guion += [httpx.Response(429, headers={"Retry-After": "5"}),
              httpx.Response(200, json={"issues": [_issue(1), _issue(2)], "nextPageToken": "tok-2", "isLast": False}),
              httpx.Response(200, json={"issues": [_issue(3)], "isLast": True})]
    cfg = {"jira_url": "https://empresa.atlassian.net", "jira_email": "a@empresa.test", "jira_api_token": "t"}
    issues = jira_service.buscar_incidencias(cfg, "project = PRJ", ["summary", "status"], por_pagina=2)
    assert [i["key"] for i in issues] == ["PRJ-1", "PRJ-2", "PRJ-3"]
    assert esperas == [5.0]
    assert all(p == jira_service.RUTA_DE_BUSQUEDA for _, p, _, _ in cuerpos)
    assert "nextPageToken" not in cuerpos[1][2] and cuerpos[2][2]["nextPageToken"] == "tok-2"
    assert cuerpos[1][3].startswith("Basic ")


def test_un_401_no_se_reintenta_y_sale_como_error_de_dominio(jira):
    from app.services import jira_service
    esperas, cuerpos, guion = jira
    guion += [httpx.Response(401, json={"errorMessages": ["Client must be authenticated"]})]
    with pytest.raises(Exception) as e:
        jira_service.llamar_a_jira({"jira_url": "https://empresa.atlassian.net"}, "GET", "/rest/api/3/myself")
    assert getattr(e.value, "status_code", None) == 502 and len(cuerpos) == 1 and esperas == []
