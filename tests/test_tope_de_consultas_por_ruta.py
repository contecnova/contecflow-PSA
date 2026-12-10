"""Tope de consultas a la base por ruta (PENDIENTE 13, 04-12-2026).

Las consultas en bucle (Previsión de recursos: 990 consultas; ajustes de la empresa: 105) solo se veían cuando una
pantalla ya iba lenta. Este vigilante recorre TODAS las rutas GET sin parámetros de ruta, como administrador de la
empresa, y falla si alguna pasa de `DB_QUERIES_WARN_PER_REQUEST` (el mismo umbral que avisa en producción) salvo las
justificadas abajo con su tope propio. Cuenta con el mismo contador que la métrica `contecflow_http_db_queries`.
"""
from __future__ import annotations

import pytest

from app.core import consultas_por_peticion as cpp
from app.core.config import settings
from tests.conftest import auth, engine

#: Rutas con tope propio y su motivo. Vacía de partida: cada entrada necesita justificación.
TOPES_PROPIOS: dict[str, int] = {
    # 10-12-2026: informe de cumplimiento firmable (solo admin, a petición): mide en el momento ~60 controles de ~20
    # módulos, una o dos consultas cada uno. Medido: 137 consultas con la empresa vacía, sin ninguna sentencia en bucle
    # (las repetidas, ≤4 cada una, son módulos distintos que leen lo mismo: CMDB de software y su índice de riesgo).
    "/api/v1/grc/compliance-report": 150,
    # La misma medida (`informe_de_cumplimiento.generar`) cruzada con las evidencias de un marco: 138 medidas.
    "/api/v1/governance/compliance/controls/status": 150,
}

#: Rutas que no se llaman: abren flujos largos o de red (no son pantallas).
SIN_LLAMAR = (
    "/api/v1/ws", "/api/v1/auth/sso", "/api/v1/auth/saml", "/api/v1/auth/oauth", "/metrics", "/api/v1/events",
    "/api/v1/stream", "/api/v1/sse",
)


def _rutas_get() -> list[str]:
    from app.main import app
    salida = set()
    for r in app.routes:
        ruta = getattr(r, "path", "")
        if "GET" not in (getattr(r, "methods", None) or set()) or "{" in ruta or not ruta.startswith("/api/"):
            continue
        if any(ruta.startswith(p) for p in SIN_LLAMAR) or "stream" in ruta or "export" in ruta:
            continue
        salida.add(ruta)
    return sorted(salida)


@pytest.fixture()
def contador():
    cpp.registrar_motor(engine)   # el motor de los tests (en producción lo registra app/db/session.py)
    return cpp


def _consultas(client, token, ruta) -> int:
    from app.core.metrics import http_db_queries
    h = http_db_queries.labels(method="GET", route=ruta)
    antes = h._sum.get()
    client.get(ruta, headers=auth(token))
    return int(h._sum.get() - antes)


def test_ninguna_ruta_get_pasa_del_tope_de_consultas(client, admin_token, contador):
    tope = int(settings.DB_QUERIES_WARN_PER_REQUEST or 100)
    rutas = _rutas_get()
    assert len(rutas) > 100, "no se han encontrado las rutas de la API"
    excesos = []
    for ruta in rutas:
        n = _consultas(client, admin_token, ruta)
        limite = TOPES_PROPIOS.get(ruta, tope)
        if n > limite:
            excesos.append(f"{ruta}: {n} consultas (tope {limite})")
    assert not excesos, "rutas con consultas en bucle (o justificar en TOPES_PROPIOS):\n" + "\n".join(excesos)


def test_el_contador_ve_las_consultas_de_una_ruta(client, admin_token, contador):
    assert _consultas(client, admin_token, "/api/v1/users") >= 1
