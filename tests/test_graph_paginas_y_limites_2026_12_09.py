"""Microsoft Graph: 429 con Retry-After y `@odata.nextLink` con dobles HTTP fieles (PENDIENTE 47).

Respuestas con la forma documentada (learn.microsoft.com/graph/paging y /throttling):
`{"@odata.context", "value": [...], "@odata.nextLink": "https://graph.microsoft.com/v1.0/...&$skiptoken=..."}`
y 429 `{"error": {"code": "TooManyRequests", ...}}` con `Retry-After` en segundos.
"""
from __future__ import annotations

import asyncio

import httpx
import pytest

BASE = "https://graph.microsoft.com/v1.0"


@pytest.fixture
def graph(monkeypatch):
    from app.core import reintentos_http
    from app.services import m365_service
    esperas, vistas, guion = [], [], []
    monkeypatch.setattr(reintentos_http, "dormir", esperas.append)

    async def dormir_async(s):
        esperas.append(s)
    monkeypatch.setattr(reintentos_http, "dormir_async", dormir_async)
    monkeypatch.setattr(m365_service, "get_graph_token_sync", lambda db=None, org_id=None: "tok")

    async def token(db=None, org_id=None):
        return "tok"
    monkeypatch.setattr(m365_service, "get_graph_token", token)

    def transporte(request):
        vistas.append(str(request.url))
        return guion.pop(0)
    real_c, real_a = httpx.Client, httpx.AsyncClient
    monkeypatch.setattr(m365_service.httpx, "Client",
                        lambda *a, **k: real_c(*a, **{**k, "transport": httpx.MockTransport(transporte)}))
    monkeypatch.setattr(m365_service.httpx, "AsyncClient",
                        lambda *a, **k: real_a(*a, **{**k, "transport": httpx.MockTransport(transporte)}))
    return esperas, vistas, guion


def _pagina(valores, siguiente=None):
    d = {"@odata.context": f"{BASE}/$metadata#Collection(microsoft.graph.plannerTask)", "value": valores}
    if siguiente:
        d["@odata.nextLink"] = siguiente
    return httpx.Response(200, json=d)


THROTTLE = httpx.Response(429, headers={"Retry-After": "4"}, json={"error": {
    "code": "TooManyRequests", "message": "Too many requests", "innerError": {"code": "429"}}})


def test_sync_reintenta_el_429_y_recorre_next_link(graph):
    from app.services import m365_service
    esperas, vistas, guion = graph
    siguiente = f"{BASE}/planner/plans/p1/tasks?$skiptoken=abc"
    guion += [THROTTLE, _pagina([{"title": "A"}], siguiente), _pagina([{"title": "B"}])]
    r = m365_service.todas_las_paginas_sync(m365_service.graph_get_sync, "/planner/plans/p1/tasks")
    assert [t["title"] for t in r["value"]] == ["A", "B"]
    assert esperas == [4.0] and vistas[-1] == siguiente


def test_async_y_un_next_link_de_otro_origen_no_se_sigue(graph):
    from app.services import m365_service
    _, vistas, guion = graph
    guion += [_pagina([{"id": "e1"}], "https://atacante.test/v1.0/robar")]
    r = asyncio.run(m365_service.todas_las_paginas(m365_service.graph_get, "/users/u/calendarView?$top=50"))
    assert r == {"value": [{"id": "e1"}]} and len(vistas) == 1


def test_tope_de_paginas(graph, monkeypatch):
    from app.core.config import settings
    from app.services import m365_service
    _, vistas, guion = graph
    monkeypatch.setattr(settings, "CONECTOR_MAX_PAGINAS", 2)
    guion += [_pagina([1], f"{BASE}/x?$skiptoken=1"), _pagina([2], f"{BASE}/x?$skiptoken=2"), _pagina([3])]
    assert m365_service.todas_las_paginas_sync(m365_service.graph_get_sync, "/x")["value"] == [1, 2]
