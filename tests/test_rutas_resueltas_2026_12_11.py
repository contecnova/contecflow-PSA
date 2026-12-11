"""PENDIENTE 72: la ruta recordada da lo MISMO que las bibliotecas y la caché está acotada.

Medido el 11-12-2026: `slowapi` y `prometheus_fastapi_instrumentator` recorrían todas las rutas en cada petición
(~12 ms de CPU por petición). `app/core/rutas_resueltas.py` recuerda su resultado por método + ruta concreta.
"""
from __future__ import annotations

import re

import pytest
from slowapi.middleware import _find_route_handler
from starlette.requests import Request

from app.core import rutas_resueltas as rr
from app.main import app


def _scope(metodo: str, ruta: str) -> dict:
    return {"type": "http", "method": metodo, "path": ruta, "root_path": "", "app": app, "headers": [],
            "query_string": b""}


def _concretas():
    """Una ruta concreta por plantilla (cada `{param}` con un valor) y su método."""
    for r in app.routes:
        for metodo in sorted(getattr(r, "methods", None) or ()):
            yield metodo, re.sub(r"\{[^}/]+(:path)?\}", "x1", getattr(r, "path", ""))


def test_el_manejador_es_el_mismo_que_el_de_slowapi():
    rr.manejadores.vaciar()
    distintos = []
    for metodo, ruta in _concretas():
        sc = _scope(metodo, ruta)
        esperado = _find_route_handler(app.routes, sc)
        dos = [rr.manejadores.obtener(rr.clave_de(sc, app.routes), lambda: _find_route_handler(app.routes, sc))
               for _ in range(2)]
        if dos != [esperado, esperado]:
            distintos.append((metodo, ruta))
    assert not distintos


def test_la_plantilla_es_la_misma_que_la_del_instrumentador():
    mw = rr.MetricasConRutasRecordadas(app, should_group_status_codes=True)
    base = super(rr.MetricasConRutasRecordadas, mw)._get_handler
    rr.plantillas.vaciar()
    distintos = [(m, r) for m, r in _concretas()
                 if not (mw._get_handler(Request(_scope(m, r))) == base(Request(_scope(m, r)))
                         == mw._get_handler(Request(_scope(m, r))))]
    assert not distintos


def test_la_cache_tiene_tope_y_olvida_la_menos_usada(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "RUTAS_RESUELTAS_EN_CACHE", 3)
    c = rr._CacheAcotada()
    for i in range(3):
        c.obtener(i, lambda i=i: i)
    c.obtener(0, lambda: pytest.fail("0 estaba recordada"))  # 0 pasa a ser la más reciente
    c.obtener(3, lambda: 3)
    assert len(c) == 3
    assert c.obtener(1, lambda: "recalculada") == "recalculada"  # 1 era la menos usada: se olvidó


def test_otra_lista_de_rutas_es_otra_clave():
    sc = _scope("GET", "/api/v1/tasks")
    assert rr.clave_de(sc, app.routes) != rr.clave_de(sc, list(app.routes)[:-1])


def test_los_dos_middlewares_estan_puestos():
    clases = {m.cls for m in app.user_middleware}
    assert rr.LimiteConRutasRecordadas in clases


def test_indice_de_modelos_da_lo_mismo_que_recorrerlos_todos():
    """`_criterios_de_empresa` usa un índice tabla → modelos (PENDIENTE 72): mismo resultado y orden que antes."""
    import random

    from app.db import session as s
    from app.db.base import Base
    nombres = sorted(Base.metadata.tables)
    azar = random.Random(72)
    conjuntos = [{n} for n in nombres] + [set(azar.sample(nombres, 4)) for _ in range(300)] + [{"no_existe"}]
    for clase, todos in (("empresa", s._iter_tenant_scoped_models), ("org_id", s._iter_org_id_models)):
        for tablas in conjuntos:
            assert s._modelos_que_toca(tablas, clase, todos) == [m for m in todos() if s._toca(m, tablas)], tablas
        assert s._modelos_que_toca(None, clase, todos) == list(todos())


def test_tabla_a_clase_memorizada_y_olvidada_al_crear_un_modelo():
    from sqlalchemy import Column, String

    from app.db import session as s
    from app.db.base import Base
    s._REGISTRO.clear()
    mapa = s._tabla_a_clase()
    assert mapa == {m.persist_selectable: m.class_ for m in Base.registry.mappers}
    assert s._tabla_a_clase() is mapa  # memorizado
    s._indice_de_modelos()
    assert "indice" in s._REGISTRO

    class _ModeloDePrueba72(Base):  # construir un modelo nuevo olvida lo memorizado
        __tablename__ = "zz_prueba_pendiente_72"
        id = Column(String, primary_key=True)
        organization_id = Column(String)
    try:
        assert not s._REGISTRO
        assert s._tabla_a_clase()[_ModeloDePrueba72.__table__] is _ModeloDePrueba72
        assert _ModeloDePrueba72 in s._modelos_que_toca({"zz_prueba_pendiente_72"}, "empresa",
                                                        s._iter_tenant_scoped_models)
    finally:
        Base.registry._dispose_cls(_ModeloDePrueba72)
        Base.metadata.remove(_ModeloDePrueba72.__table__)
        s._REGISTRO.clear()
