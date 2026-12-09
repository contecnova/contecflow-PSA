"""`RouterAgregado` da las mismas rutas que `include_router` anidado, construyéndolas una vez (PENDIENTE 55 [A1]).

Medido el 09-12-2026 en la app real: mismas 3.241 rutas y OpenAPI idéntica byte a byte; importación de `app.main`
de ~24 s a ~17 s y memoria de un proceso de ~1.024 MB a ~793 MB (docs/auditoria/55_RENDIMIENTO.md).
"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI

from app.api.v1.routers._agregado import RouterAgregado

RAIZ = Path(__file__).resolve().parent.parent


def _guarda():
    return None


def _otra():
    return None


def _hojas() -> tuple[APIRouter, APIRouter]:
    a, b = APIRouter(), APIRouter()

    @a.get("/x", tags=["propia"])
    def x():
        return {}

    @a.post("/x")
    def x_post():
        return {}

    @b.get("/y", dependencies=[Depends(_otra)])
    def y():
        return {}
    return a, b


def _firma(app: FastAPI) -> list:
    return [(r.path, sorted(r.methods), r.name, list(r.tags), [d.dependency for d in r.dependencies], r.unique_id)
            for r in app.routes if hasattr(r, "tags")]


def test_mismas_rutas_que_include_router_anidado():
    a, b = _hojas()
    dominio, raiz = APIRouter(), APIRouter()
    dominio.include_router(a, prefix="/a", tags=["A"])
    dominio.include_router(b, prefix="/b")
    raiz.include_router(dominio)
    antes = FastAPI()
    antes.include_router(raiz, prefix="/api/v1", dependencies=[Depends(_guarda)])

    a, b = _hojas()
    dominio_ag, raiz_ag = RouterAgregado(), RouterAgregado()
    dominio_ag.include_router(a, prefix="/a", tags=["A"])
    dominio_ag.include_router(b, prefix="/b")
    raiz_ag.include_router(dominio_ag)
    despues = FastAPI()
    raiz_ag.incluir_en(despues, prefix="/api/v1", dependencies=[Depends(_guarda)])

    assert _firma(antes) == _firma(despues)
    assert [f[0] for f in _firma(despues)] == ["/api/v1/a/x", "/api/v1/a/x", "/api/v1/b/y"]
    assert _firma(despues)[2][4] == [_guarda, _otra]   # la guarda de la app, delante
    assert _firma(despues)[0][3] == ["A", "propia"]
    assert antes.openapi()["paths"] == despues.openapi()["paths"]


def test_los_dominios_y_la_raiz_de_la_api_son_agregadores():
    for f in ("core", "delivery", "ai_domain", "platform", "framework"):
        assert "router = RouterAgregado()" in (RAIZ / "app/api/v1/routers" / f"{f}.py").read_text(encoding="utf-8"), f
    assert "api_router = RouterAgregado()" in (RAIZ / "app/api/v1/router.py").read_text(encoding="utf-8")
    assert "api_router.incluir_en(app," in (RAIZ / "app/main.py").read_text(encoding="utf-8")
