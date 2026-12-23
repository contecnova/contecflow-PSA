"""Presupuesto de conexiones a PostgreSQL del stack Docker (PENDIENTE 55 [A1], 09-12-2026).

El 06-12 Docker llegó a «too many clients» (100 de 100) con la API `unhealthy`. Medido el 09-12: solo la API podía
abrir 4 workers × (10 + 20) = 120 conexiones (más 4 × 10 del motor analítico), el worker 4 hijos × 30 y el beat 30,
contra un `max_connections` de 100. Además, la dependencia global `bind_request_timezone` (async) esperaba la conexión
dentro del bucle de eventos y, con el pool lleno, dejaba conexiones «idle in transaction» retenidas.

Este vigilante suma, con los valores por defecto de `docker-compose.yml`, lo máximo que pueden abrir api, worker y
beat y exige que quepa en `max_connections` con margen (el reservado del superusuario, la migración, el exportador
de métricas y una consola de administración).
"""
from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
COMPOSE = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
#: Conexiones que no son de la aplicación: 3 reservadas al superusuario, migrate, postgres-exporter y consola.
FUERA_DE_LA_APP = 10


def _defecto(variable: str) -> int:
    m = re.search(r"\$\{" + variable + r":-(\d+)\}", COMPOSE)
    assert m, f"{variable} no tiene valor por defecto en docker-compose.yml"
    return int(m.group(1))


def _servicio(nombre: str) -> str:
    m = re.search(rf"\n  {nombre}:\n(.*?)(?=\n  [a-z][a-z0-9_-]*:\n|\Z)", COMPOSE, re.S)
    assert m, nombre
    return m.group(1)


def _por_proceso(prefijo: str) -> int:
    return sum(_defecto(f"{prefijo}_{v}") for v in ("DB_POOL_SIZE", "DB_MAX_OVERFLOW", "ANALITICA_POOL_SIZE",
                                                     "ANALITICA_MAX_OVERFLOW"))


def test_api_worker_y_beat_caben_en_max_connections():
    api = _defecto("API_WORKERS") * _por_proceso("API")
    worker = (_defecto("WORKER_CONCURRENCY") + 1) * _por_proceso("WORKER")   # hijos + el proceso padre
    # PENDIENTE 117: el worker de documentos y tareas largas, con el pool del worker.
    pesadas = (_defecto("WORKER_PESADAS_CONCURRENCY") + 1) * _por_proceso("WORKER")
    beat = _por_proceso("BEAT")
    maximo = _defecto("POSTGRES_MAX_CONNECTIONS")
    total = api + worker + pesadas + beat + FUERA_DE_LA_APP
    assert total <= maximo, (f"api {api} + worker {worker} + pesadas {pesadas} + beat {beat} + {FUERA_DE_LA_APP}"
                             f" = {total} > {maximo}")


def test_cada_servicio_usa_su_pool_y_se_presenta_con_su_nombre():
    for servicio, prefijo in (("api", "API"), ("worker", "WORKER"), ("worker-pesadas", "WORKER"), ("beat", "BEAT")):
        bloque = _servicio(servicio)
        assert f"DB_APPLICATION_NAME: contecflow-{servicio}" in bloque, servicio
        for v in ("DB_POOL_SIZE", "DB_MAX_OVERFLOW", "ANALITICA_POOL_SIZE", "ANALITICA_MAX_OVERFLOW"):
            assert f"{v}: ${{{prefijo}_{v}:-" in bloque, f"{servicio}: {v}"
    assert "max_connections=${POSTGRES_MAX_CONNECTIONS:-" in _servicio("postgres")


def test_el_nombre_de_conexion_llega_a_postgresql():
    from app.db import session
    assert session._nombre_de_conexion("contecflow-api") == {"application_name": "contecflow-api"}
    assert session._nombre_de_conexion("x" * 80) == {"application_name": "x" * 63}
    assert session._nombre_de_conexion("") == {}


def test_la_zona_de_la_peticion_no_consulta_la_base_en_el_bucle_de_eventos():
    """`bind_request_timezone` es async (su ContextVar debe fijarse en la tarea de la petición), pero sus lecturas
    van al threadpool: dentro del bucle, la espera de una conexión bloqueaba el worker entero."""
    import ast
    import inspect

    from app.core import timezone_context as tz
    arbol = ast.parse(inspect.getsource(tz.bind_request_timezone))
    llamadas = [n.func for n in ast.walk(arbol) if isinstance(n, ast.Call)]
    assert any(getattr(f, "id", "") == "run_in_threadpool" for f in llamadas)
    sobre_db = [f.attr for f in llamadas if isinstance(f, ast.Attribute) and getattr(f.value, "id", "") == "db"]
    assert not sobre_db, f"consultas a la base dentro del bucle de eventos: {sobre_db}"


def test_la_replica_de_lectura_cabe_en_su_max_connections():
    """PENDIENTE 79 (pieza 8): `DATABASE_READ_URL` abre su pool en la RÉPLICA (perfil `replica`), nunca en la principal
    (si la réplica cae, la ruta usa la sesión de la petición, del pool principal ya contado arriba). En la réplica
    caben, por proceso, el pool de lectura (valores por defecto de `Settings`: los servicios no lo cambian) y el del
    motor analítico, que también va a la réplica si no tiene la suya."""
    from app.core.config import Settings
    campos = Settings.model_fields
    lectura = campos["DATABASE_READ_POOL_SIZE"].default + campos["DATABASE_READ_MAX_OVERFLOW"].default
    for servicio in ("api", "worker", "beat"):
        assert "DATABASE_READ_POOL_SIZE" not in _servicio(servicio), f"{servicio}: contar su valor aquí"

    def _analitica(prefijo):
        return _defecto(f"{prefijo}_ANALITICA_POOL_SIZE") + _defecto(f"{prefijo}_ANALITICA_MAX_OVERFLOW")
    api = _defecto("API_WORKERS") * (lectura + _analitica("API"))
    worker = (_defecto("WORKER_CONCURRENCY") + 1) * (lectura + _analitica("WORKER"))
    beat = lectura + _analitica("BEAT")
    replica = _servicio("postgres-replica")
    m = re.search(r"max_connections=\$\{POSTGRES_MAX_CONNECTIONS:-(\d+)\}", replica)
    assert m, "la réplica debe usar el mismo max_connections que la principal (PostgreSQL lo exige)"
    total = api + worker + beat + FUERA_DE_LA_APP
    assert total <= int(m.group(1)), f"réplica: api {api} + worker {worker} + beat {beat} + {FUERA_DE_LA_APP} = {total}"
