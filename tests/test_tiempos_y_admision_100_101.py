"""PENDIENTE 100 y 101 (22-12-2026): tiempos límite de PostgreSQL y control de admisión.

Sin base real: el motor PostgreSQL se crea sin conectar y se mira lo que mandaría al conectar; el middleware y los
manejadores se prueban con ASGI directo.
"""
from __future__ import annotations

import asyncio
import json

import pytest
from sqlalchemy import create_engine, event
from starlette.requests import Request

from app.core import admision
from app.core.config import settings
from app.db import tiempos_limite


@pytest.fixture
def perfil_api():
    antes = tiempos_limite._perfil
    tiempos_limite._perfil = tiempos_limite.API
    yield
    tiempos_limite._perfil = antes


# ── 100: tiempos límite ──────────────────────────────────────────────────────

def test_opciones_por_perfil_salen_de_los_ajustes(monkeypatch, perfil_api):
    monkeypatch.setattr(settings, "DB_STATEMENT_TIMEOUT_MS", 30000)
    monkeypatch.setattr(settings, "DB_IDLE_IN_TRANSACTION_TIMEOUT_MS", 300000)
    monkeypatch.setattr(settings, "DB_TAREAS_STATEMENT_TIMEOUT_MS", 900000)
    monkeypatch.setattr(settings, "DB_TAREAS_IDLE_IN_TRANSACTION_TIMEOUT_MS", 0)
    assert tiempos_limite.opciones() == "-c statement_timeout=30000 -c idle_in_transaction_session_timeout=300000"
    # 0 = la aplicación no fija ese tiempo (vale el del servidor o el del rol).
    assert tiempos_limite.opciones(tiempos_limite.TAREAS) == "-c statement_timeout=900000"
    monkeypatch.setattr(settings, "DB_STATEMENT_TIMEOUT_MS", 0)
    monkeypatch.setattr(settings, "DB_IDLE_IN_TRANSACTION_TIMEOUT_MS", 0)
    assert tiempos_limite.opciones() == ""


def test_motor_postgresql_lleva_los_tiempos_al_conectar(monkeypatch, perfil_api):
    monkeypatch.setattr(settings, "DB_STATEMENT_TIMEOUT_MS", 1234)
    monkeypatch.setattr(settings, "DB_IDLE_IN_TRANSACTION_TIMEOUT_MS", 5678)
    motor = create_engine("postgresql+psycopg2://u:p@127.0.0.1:1/nada")   # no conecta: solo se configura
    tiempos_limite.instalar(motor)
    try:
        assert event.contains(motor, "do_connect", tiempos_limite._al_conectar)
        cparams = {"options": "-c search_path=public"}
        tiempos_limite._al_conectar(motor.dialect, None, [], cparams)
        assert cparams["options"] == ("-c search_path=public -c statement_timeout=1234 "
                                      "-c idle_in_transaction_session_timeout=5678")
    finally:
        tiempos_limite._motores.remove(motor)


def test_sqlite_no_se_toca():
    motor = create_engine("sqlite://")
    tiempos_limite.instalar(motor)
    assert not event.contains(motor, "do_connect", tiempos_limite._al_conectar)
    assert motor not in tiempos_limite._motores


def test_el_worker_pasa_a_tareas_y_descarta_conexiones(monkeypatch, perfil_api):
    descartados = []

    class _Motor:
        def dispose(self):
            descartados.append(self)

    motor = _Motor()
    monkeypatch.setattr(tiempos_limite, "_motores", [motor])
    tiempos_limite.fijar_perfil(tiempos_limite.TAREAS)
    assert tiempos_limite.perfil() == tiempos_limite.TAREAS and descartados == [motor]
    with pytest.raises(ValueError):
        tiempos_limite.fijar_perfil("otro")


def test_sesion_de_tareas_en_la_api_fija_sus_tiempos_en_la_transaccion(monkeypatch, perfil_api):
    monkeypatch.setattr(settings, "DB_TAREAS_STATEMENT_TIMEOUT_MS", 900000)
    monkeypatch.setattr(settings, "DB_TAREAS_IDLE_IN_TRANSACTION_TIMEOUT_MS", 3600000)
    ejecutado = []

    class _Dialecto:
        name = "postgresql"

    class _Conexion:
        dialect = _Dialecto()

        def execute(self, sentencia, params):
            ejecutado.append((str(sentencia), params))

    class _Sesion:
        def __init__(self, info):
            self.info = info

    tiempos_limite.en_transaccion(_Sesion({}), _Conexion())
    assert ejecutado == []   # sesión normal de la API: los de la conexión
    tiempos_limite.en_transaccion(_Sesion({tiempos_limite.MARCA_DE_SESION: tiempos_limite.TAREAS}), _Conexion())
    with tiempos_limite.como_tareas():
        tiempos_limite.en_transaccion(_Sesion({}), _Conexion())
    assert len(ejecutado) == 2
    assert "set_config('statement_timeout'" in ejecutado[0][0]
    assert ejecutado[0][1] == {"st": "900000", "idle": "3600000"}


def test_worker_db_session_se_marca_como_tareas():
    from app.db.session import worker_db_session
    with worker_db_session() as db:
        assert db.info[tiempos_limite.MARCA_DE_SESION] == tiempos_limite.TAREAS


def test_alembic_no_usa_el_motor_de_la_app():
    """Las migraciones (índices CONCURRENTLY largos) no heredan el límite de la API: Alembic crea su motor."""
    import pathlib
    env = (pathlib.Path(__file__).resolve().parents[1] / "alembic" / "env.py").read_text(encoding="utf-8")
    assert "engine_from_config" in env and "app.db.session" not in env


# ── manejadores ──────────────────────────────────────────────────────────────

def _peticion(ruta="/api/v1/x"):
    return Request({"type": "http", "method": "GET", "path": ruta, "headers": [], "query_string": b""})


def test_pool_agotado_es_503_con_retry_after_y_codigo(monkeypatch):
    from sqlalchemy.exc import TimeoutError as PoolAgotado
    monkeypatch.setattr(settings, "ADMISION_REINTENTAR_TRAS_S", 3)
    r = asyncio.run(admision.pool_agotado(_peticion(), PoolAgotado("QueuePool limit of size 10 overflow 20 reached")))
    cuerpo = json.loads(r.body)
    assert r.status_code == 503 and r.headers["retry-after"] == "3"
    assert cuerpo["code"] == "servidor_ocupado" and cuerpo["params"] == {"segundos": 3}
    assert "QueuePool" not in r.body.decode()


class _ErrorPg(Exception):
    def __init__(self, pgcode):
        super().__init__("canceling statement due to statement timeout")
        self.pgcode = pgcode


def test_statement_timeout_es_503_traducible_y_lo_demas_sigue_igual():
    from sqlalchemy.exc import OperationalError
    r = asyncio.run(admision.operacion_de_base(_peticion(), OperationalError("SELECT 1", {}, _ErrorPg("57014"))))
    cuerpo = json.loads(r.body)
    assert r.status_code == 503 and cuerpo["code"] == "operacion_demasiado_larga"
    assert "SELECT" not in r.body.decode() and "retry-after" not in r.headers
    otro = OperationalError("SELECT 1", {}, _ErrorPg("08006"))
    with pytest.raises(OperationalError):
        asyncio.run(admision.operacion_de_base(_peticion(), otro))


def test_los_manejadores_estan_registrados():
    from sqlalchemy.exc import OperationalError, TimeoutError as PoolAgotado
    from app.main import app
    assert app.exception_handlers[PoolAgotado] is admision.pool_agotado
    assert app.exception_handlers[OperationalError] is admision.operacion_de_base
    assert any(m.cls is admision.ControlDeAdmision for m in app.user_middleware)


# ── 101: control de admisión ─────────────────────────────────────────────────

def _aplicacion_que_espera(soltar: asyncio.Event, dentro: list):
    """Las rutas de la API esperan a `soltar` (ocupan su hueco); el resto responde en el acto."""
    async def app(scope, receive, send):
        dentro.append(scope["path"])
        if scope["path"].startswith("/api/"):
            await soltar.wait()
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})
    return app


async def _pedir(middleware, ruta="/api/v1/x", tipo="http"):
    enviados = []

    async def receive():
        return {"type": "http.request", "body": b""}

    async def send(mensaje):
        enviados.append(mensaje)

    await middleware({"type": tipo, "path": ruta, "headers": []}, receive, send)
    return enviados


def _cabeceras(enviados):
    return {k.decode(): v.decode() for k, v in enviados[0]["headers"]}


def test_sin_hueco_da_503_con_retry_after(monkeypatch):
    monkeypatch.setattr(settings, "ADMISION_ACTIVA", True)
    monkeypatch.setattr(settings, "ADMISION_MAX_PETICIONES", 1)
    monkeypatch.setattr(settings, "ADMISION_ESPERA_MAX_MS", 20)
    monkeypatch.setattr(settings, "ADMISION_REINTENTAR_TRAS_S", 2)

    async def escenario():
        soltar, dentro = asyncio.Event(), []
        mw = admision.ControlDeAdmision(_aplicacion_que_espera(soltar, dentro))
        primera = asyncio.create_task(_pedir(mw))
        await asyncio.sleep(0)
        segunda = await _pedir(mw)              # no cabe: espera 20 ms y 503
        soltar.set()
        return await primera, segunda, dentro

    primera, segunda, dentro = asyncio.run(escenario())
    assert primera[0]["status"] == 200 and dentro == ["/api/v1/x"]
    assert segunda[0]["status"] == 503
    assert _cabeceras(segunda)["retry-after"] == "2"
    cuerpo = json.loads(segunda[1]["body"])
    assert cuerpo["code"] == "servidor_ocupado" and cuerpo["params"] == {"segundos": 2}


def test_el_hueco_se_suelta_al_responder_y_la_siguiente_entra(monkeypatch):
    monkeypatch.setattr(settings, "ADMISION_ACTIVA", True)
    monkeypatch.setattr(settings, "ADMISION_MAX_PETICIONES", 1)
    monkeypatch.setattr(settings, "ADMISION_ESPERA_MAX_MS", 2000)

    async def escenario():
        soltar, dentro = asyncio.Event(), []
        mw = admision.ControlDeAdmision(_aplicacion_que_espera(soltar, dentro))
        primera = asyncio.create_task(_pedir(mw))
        await asyncio.sleep(0)
        segunda = asyncio.create_task(_pedir(mw))   # espera su hueco
        await asyncio.sleep(0.01)
        soltar.set()
        return await primera, await segunda

    primera, segunda = asyncio.run(escenario())
    assert primera[0]["status"] == 200 and segunda[0]["status"] == 200


def test_health_websocket_y_desactivado_no_pasan_por_el_control(monkeypatch):
    monkeypatch.setattr(settings, "ADMISION_ACTIVA", True)
    monkeypatch.setattr(settings, "ADMISION_MAX_PETICIONES", 1)
    monkeypatch.setattr(settings, "ADMISION_ESPERA_MAX_MS", 0)

    async def escenario():
        soltar, dentro = asyncio.Event(), []
        mw = admision.ControlDeAdmision(_aplicacion_que_espera(soltar, dentro))
        ocupada = asyncio.create_task(_pedir(mw))   # se queda con el único hueco
        await asyncio.sleep(0)
        salud = await _pedir(mw, "/health")
        metricas = await _pedir(mw, "/metrics")
        estatico = await _pedir(mw, "/static/app.js")
        ws = await _pedir(mw, "/ws/x", tipo="websocket")
        api = await _pedir(mw, "/healthz")          # no excluida: sin hueco y sin espera, 503
        soltar.set()
        await ocupada
        return salud, metricas, estatico, ws, api

    salud, metricas, estatico, ws, api = asyncio.run(escenario())
    for enviados in (salud, metricas, estatico, ws):
        assert enviados[0]["status"] == 200
    assert api[0]["status"] == 503
    assert admision._excluida("/health") and admision._excluida("/static/x.css")
    assert not admision._excluida("/healthz") and not admision._excluida("/statistics")

    monkeypatch.setattr(settings, "ADMISION_ACTIVA", False)

    async def sin_control():
        soltar, dentro = asyncio.Event(), []
        soltar.set()
        mw = admision.ControlDeAdmision(_aplicacion_que_espera(soltar, dentro))
        return await asyncio.gather(_pedir(mw), _pedir(mw))

    assert all(e[0]["status"] == 200 for e in asyncio.run(sin_control()))


def test_limite_por_defecto_es_el_pool_y_los_hilos_lo_cubren(monkeypatch):
    monkeypatch.setattr(settings, "ADMISION_MAX_PETICIONES", 0)
    monkeypatch.setattr(settings, "DB_POOL_SIZE", 5)
    monkeypatch.setattr(settings, "DB_MAX_OVERFLOW", 15)
    monkeypatch.setattr(settings, "API_HILOS", 0)
    assert admision.limite() == 20
    assert admision.hilos_deseados(40) == 40
    monkeypatch.setattr(settings, "ADMISION_MAX_PETICIONES", 60)
    assert admision.hilos_deseados(40) == 60
    monkeypatch.setattr(settings, "API_HILOS", 80)
    assert admision.hilos_deseados(40) == 80


def test_avisos_agrupados(monkeypatch, caplog):
    monkeypatch.setattr(settings, "ADMISION_AVISO_CADA_S", 3600)
    monkeypatch.setattr(admision, "_avisos", {})
    with caplog.at_level("WARNING", logger="app.core.admision"):
        for _ in range(5):
            admision.registrar_rechazo("admision", "/api/v1/x")
    assert len([r for r in caplog.records if "rechazada" in r.getMessage()]) == 1
