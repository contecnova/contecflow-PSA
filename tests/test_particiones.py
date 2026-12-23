"""Particionado por tiempo (PENDIENTE 79, pieza 3; migración 372; `app/db/particiones.py`).

En SQLite no hay particiones: se prueba la parte pura (periodos, nombres, límites), que todo lo de PostgreSQL no
hace nada en SQLite, la migración (revisiones y tablas) y los modelos. La prueba de verdad (ida y vuelta con
recuento y suma de comprobación, RLS con el rol de aplicación, retención con bloqueo legal) se hizo sobre la demo
×10 en PostgreSQL y está en el CHANGELOG y en docs/RENDIMIENTO.md.
"""
from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine

from app.db import particiones as P

RAIZ = Path(__file__).resolve().parents[1]


def _migracion():
    ruta = RAIZ / "alembic" / "versions" / "372_particionado_por_tiempo.py"
    spec = importlib.util.spec_from_file_location("m372", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_periodos_anual_y_mensual():
    assert P.inicio_del_periodo(date(2026, 12, 14), "anual") == date(2026, 1, 1)
    assert P.inicio_del_periodo(date(2026, 12, 14), "mensual") == date(2026, 12, 1)
    assert P.siguiente(date(2026, 12, 14), "anual") == date(2027, 1, 1)
    assert P.siguiente(date(2026, 12, 1), "mensual") == date(2027, 1, 1)
    assert P.siguiente(date(2026, 3, 1), "mensual") == date(2026, 4, 1)


def test_nombres_de_particion():
    assert P.nombre_de_particion("security_events", date(2027, 1, 1), "anual") == "security_events_p2027"
    assert P.nombre_de_particion("ai_usage_logs", date(2027, 3, 1), "mensual") == "ai_usage_logs_p2027_03"


def test_limites_de_pg_get_expr():
    assert P.limites("FOR VALUES FROM (MINVALUE) TO ('2027-01-01 00:00:00+00')") == (None, "2027-01-01 00:00:00+00")
    assert P.limites("FOR VALUES FROM ('2027-01-01 00:00:00') TO ('2028-01-01 00:00:00')") == (
        "2027-01-01 00:00:00", "2028-01-01 00:00:00")
    assert P.limites("DEFAULT") == (None, None)


def test_periodos_que_faltan_con_antelacion():
    # Hoy en 2026 con 2 de antelación: hasta el final de 2028 (el actual + 2).
    assert P.periodos_que_faltan(date(2027, 1, 1), date(2026, 12, 14), "anual", 2) == [
        (date(2027, 1, 1), date(2028, 1, 1)), (date(2028, 1, 1), date(2029, 1, 1))]
    # Ya cubierto: nada.
    assert P.periodos_que_faltan(date(2029, 1, 1), date(2026, 12, 14), "anual", 2) == []
    # Mensual tras un cambio de anual a mensual: sigue desde donde acaba la última, sin solapes.
    assert P.periodos_que_faltan(date(2027, 1, 1), date(2026, 12, 14), "mensual", 1) == [
        (date(2027, 1, 1), date(2027, 2, 1))]


def test_los_ajustes_mandan(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "PARTICIONES_PERIODO", "mensual")
    monkeypatch.setattr(settings, "PARTICIONES_ANTELACION", 4)
    assert (P.periodo(), P.antelacion()) == ("mensual", 4)
    monkeypatch.setattr(settings, "PARTICIONES_PERIODO", "semanal")  # no válido: el de por defecto
    assert P.periodo() == "anual"


def test_en_sqlite_no_hace_nada(tmp_path):
    motor = create_engine(f"sqlite:///{(tmp_path / 'p.db').as_posix()}")
    with motor.begin() as cx:
        assert P.particionada(cx, "security_events") is False
        assert P.asegurar_futuras(cx) == []
        assert P.purgar_particiones_vencidas(cx) == {}
    assert P.mantener(f"sqlite:///{(tmp_path / 'p.db').as_posix()}") == {}
    motor.dispose()


def test_la_migracion_372_va_tras_la_371_y_coincide_con_el_modulo():
    m = _migracion()
    assert m.revision == "372_particionado_por_tiempo"
    assert m.down_revision == "371_resumen_mensual_de_imputaciones"
    # Las dos primeras de `TABLAS` son las de la 372; las demás, de la 386 (PENDIENTE 148, tests/test_particionado_148.py).
    assert m.TABLAS == tuple((t.tabla, t.clave) for t in P.TABLAS[:2])
    assert "audit_logs" not in {t for t, _ in m.TABLAS}


def test_las_tablas_particionadas_son_de_solo_anadir_con_retencion():
    """Cada tabla particionada con retención tiene su tipo (si no, borrar particiones no tendría regla); las de la 386
    sin retención (`audit_logs`, `imputations`) no se borran nunca por particiones (PENDIENTE 148)."""
    from app.db.bloqueo_legal import TIPOS
    from app.db.base import Base
    import app.models  # noqa: F401
    #: Claves ajenas que en PostgreSQL son disparadores (migración 386); en el modelo siguen declaradas.
    sustituidas = {"imputations"}
    for t in P.TABLAS:
        assert t.tipo_de_retencion is None or t.tipo_de_retencion in TIPOS
        tabla = Base.metadata.tables[t.tabla]
        assert tabla.c[t.clave].nullable is False, f"{t.tabla}.{t.clave}: la columna de partición es NOT NULL"
        if t.tabla in sustituidas:
            continue
        # Nada apunta a ella (PostgreSQL no deja claves ajenas hacia una clave primaria que no sea la suya).
        for otra in Base.metadata.tables.values():
            for fk in otra.foreign_keys:
                assert fk.column.table.name != t.tabla, f"{otra.name} apunta a {t.tabla}"
