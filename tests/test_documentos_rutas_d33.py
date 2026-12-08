"""PENDIENTE 32 (07-12-2026, DUPLICADOS D-33): `/documents` en un solo router, con su orden dentro.

Cada ruta literal del gestor (un segmento tras `/documents`) llega a SU manejador, no al detalle
`GET /documents/{doc_id}` del documento; y las tres partes se registran una sola vez, juntas.
"""
from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _manejador(metodo: str, camino: str):
    from starlette.routing import Match

    from app.main import app
    scope = {"type": "http", "method": metodo, "path": camino, "root_path": "", "headers": [], "query_string": b""}
    for r in app.router.routes:
        if getattr(r, "path", None) and r.matches(scope)[0] == Match.FULL:
            return r.endpoint.__module__
    return None


def test_los_literales_del_gestor_no_los_traga_el_detalle():
    for camino in ("carpetas", "tipos", "papelera", "clasificaciones", "papelera/empresa", "papelera/carpetas"):
        assert _manejador("GET", f"/api/v1/documents/{camino}") == "app.api.v1.endpoints.documentos_gestor", camino
    assert _manejador("GET", "/api/v1/documents/3f0c") == "app.api.v1.endpoints.documents"
    assert _manejador("GET", "/api/v1/documents/3f0c/collab/history") == "app.api.v1.endpoints.documents_collab"


def test_registradas_una_sola_vez_y_juntas():
    delivery = (RAIZ / "app/api/v1/routers/delivery.py").read_text(encoding="utf-8")
    assert delivery.count("include_router(documentos_rutas.router)") == 1
    for suelto in ("documents.router", "documents_collab.router", "documentos_gestor.router"):
        assert suelto not in delivery, suelto
