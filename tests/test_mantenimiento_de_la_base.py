"""Migraciones con `lock_timeout` y reintentos, y mantenimiento de la base (PENDIENTE 79, piezas 6 y 7).

Lo de PostgreSQL (autovacuum, hinchazón, REINDEX CONCURRENTLY, tamaños, la migración 374 ida y vuelta) se midió en
una base propia con la demo ×10 (docs/RENDIMIENTO.md «Mantenimiento de la base»). Aquí: la lógica pura, que en SQLite
nada hace nada ni rompe, la tarea programada y la guarda del panel.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest
import sqlalchemy as sa

from tests.conftest import auth

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import migrar  # noqa: E402

PG = "postgresql+psycopg2://u:p@h/db"


class _EsperaDeBloqueo(Exception):
    pgcode = "55P03"


def test_opciones_de_bloqueo():
    assert migrar.opciones_de_bloqueo("sqlite:///x.db", 5000) is None
    assert migrar.opciones_de_bloqueo(PG, 0) is None
    assert migrar.opciones_de_bloqueo(PG, 5000) == "-c lock_timeout=5000"
    assert migrar.opciones_de_bloqueo(PG, 5000, "-c search_path=x") == "-c search_path=x -c lock_timeout=5000"


def test_es_espera_de_bloqueo():
    envuelta = sa.exc.OperationalError("ALTER TABLE", {}, _EsperaDeBloqueo("canceling statement"))
    assert migrar.es_espera_de_bloqueo(envuelta)
    assert migrar.es_espera_de_bloqueo(RuntimeError("canceling statement due to lock timeout"))
    assert not migrar.es_espera_de_bloqueo(RuntimeError("column x does not exist"))


def test_reintenta_solo_la_espera_de_bloqueo(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "MIGRATION_LOCK_TIMEOUT_MS", 5000)
    monkeypatch.setattr(settings, "MIGRATION_LOCK_RETRIES", 3)
    monkeypatch.setattr(settings, "MIGRATION_LOCK_RETRY_WAIT_S", 15)
    monkeypatch.delenv("PGOPTIONS", raising=False)
    vistas, esperas = [], []

    def upgrade():
        vistas.append(os.environ.get("PGOPTIONS"))
        if len(vistas) < 3:
            raise _EsperaDeBloqueo("lock timeout")

    assert migrar.migrar_con_reintentos(None, PG, upgrade=upgrade, dormir=esperas.append) == 2
    assert vistas == ["-c lock_timeout=5000"] * 3 and esperas == [15, 30]
    assert "PGOPTIONS" not in os.environ  # se deja como estaba

    def rota():
        raise RuntimeError("column x does not exist")

    with pytest.raises(RuntimeError):
        migrar.migrar_con_reintentos(None, PG, upgrade=rota, dormir=esperas.append)
    assert esperas == [15, 30]  # otro error no se reintenta

    def siempre_bloqueada():
        raise _EsperaDeBloqueo("lock timeout")

    with pytest.raises(_EsperaDeBloqueo):
        migrar.migrar_con_reintentos(None, PG, upgrade=siempre_bloqueada, dormir=esperas.append)
    assert esperas == [15, 30, 15, 30, 60]  # 3 reintentos y se rinde


def test_en_sqlite_no_se_toca_nada(monkeypatch):
    from app.db import estadisticas, mantenimiento
    motor = sa.create_engine("sqlite://")
    with motor.begin() as cx:
        assert mantenimiento.ajustar_autovacuum(cx) == []
        assert mantenimiento.quitar_autovacuum(cx, ["imputations"]) == []
        assert mantenimiento.indices_a_rehacer(cx) == []
        assert mantenimiento.tamanos(cx)["disponible"] is False
    assert mantenimiento.reindexar("sqlite://") == {"omitido": "sqlite"}
    assert estadisticas.analizar_tablas(["exchange_rates"], 10**6, url="sqlite://") is None
    assert migrar.migrar_con_reintentos(None, "sqlite://", upgrade=lambda: None) == 0


def test_migracion_374_ida_y_vuelta_en_sqlite():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    ruta = RAIZ / "alembic" / "versions" / "374_autovacuum_de_tablas_grandes.py"
    spec = importlib.util.spec_from_file_location("migracion_374", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    assert modulo.down_revision == "373_indices_parciales_de_lo_activo"
    motor = sa.create_engine("sqlite://")
    with motor.begin() as cx, Operations.context(MigrationContext.configure(cx)):
        modulo.upgrade()
        modulo.downgrade()


def test_tarea_semanal_de_reindexado():
    from app.core.config import settings
    from app.worker import TAREAS_GLOBALES, celery_app
    entrada = celery_app.conf.beat_schedule["mantenimiento-reindexar"]
    assert entrada["task"] == "app.worker.mantenimiento_reindexar"
    assert entrada["schedule"].day_of_week == {settings.REINDEX_DIA_SEMANA}
    assert entrada["schedule"].hour == {settings.REINDEX_HORA}
    assert "app.worker.mantenimiento_reindexar" in TAREAS_GLOBALES


def test_tamano_de_la_base_solo_superadmin(client, admin_token, superadmin_token):
    assert client.get("/api/v1/settings/db-growth", headers=auth(admin_token)).status_code == 403
    r = client.get("/api/v1/settings/db-growth", headers=auth(superadmin_token))
    assert r.status_code == 200
    assert r.json()["data"]["disponible"] is False  # SQLite: no se mide
