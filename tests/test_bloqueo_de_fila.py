"""Bloquear una fila no pierde lo que aún no se ha escrito (15-12-2026, `app/db/bloqueo_de_fila.py`).

En PostgreSQL, la demanda perdía al crearse lo que la persona había escrito, y los cambios de estado
hechos justo antes de apuntar la transición. SQLite no bloquea filas: aquí se fuerza el camino de PostgreSQL.
"""
import re
from pathlib import Path

import pytest

from app.services.demanda.acceso import de_usuario
from app.services.demanda.registro import datos_de, registrar
from tests.test_flujo_de_demanda import _crear, _usuario, piloto  # noqa: F401 — `piloto` es fixture

APP = Path(__file__).resolve().parents[1] / "app"


@pytest.fixture
def como_postgres(monkeypatch):
    monkeypatch.setattr("app.db.bloqueo_de_fila.is_postgres", lambda: True)


def test_la_solicitud_conserva_lo_escrito_y_el_cambio_de_estado(piloto, como_postgres):  # noqa: F811
    actor = de_usuario(_usuario(piloto, "dev-test-id"))
    req = _crear(piloto, actor)
    piloto.expire_all()
    assert datos_de(req) and req.status != "draft"
    req.status = "on_hold"
    registrar(piloto, req, actor, "hold", estado_previo="in_progress")
    piloto.commit()
    piloto.expire_all()
    assert req.status == "on_hold"


def test_el_bloqueo_de_filas_se_pide_siempre_por_el_mismo_sitio():
    sueltos = [str(f.relative_to(APP)) for f in APP.rglob("*.py") if f.name != "bloqueo_de_fila.py"
               and re.search(r"\.refresh\([^)]*with_for_update", f.read_text(encoding="utf-8"))]
    assert not sueltos, f"usa bloquear_fila(db, fila): {sueltos}"
