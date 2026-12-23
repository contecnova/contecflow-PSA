"""Gunicorn con `--preload` para la API (PENDIENTE 119, 22-12-2026). Solo Linux; se elige con API_SERVIDOR=gunicorn.

Por qué: `uvicorn --workers N` lanza cada worker con *spawn*: cada uno importa la app entera (medido: 804-939 MB por
worker). Con `preload_app` el proceso maestro importa la app UNA vez y los workers nacen con *fork*, compartiendo esas
páginas mientras no se escriban. `gc.freeze()` antes del fork evita que la recolección del GC toque (y copie) los
objetos del arranque.

Lo que no puede cruzar un fork: conexiones abiertas. El maestro no abre ninguna (los motores de SQLAlchemy conectan
al primer uso y el `lifespan` —planificador, vigía, Redis— corre en cada worker), pero por si algo conectó al
importar, cada worker descarta las conexiones heredadas sin cerrarlas (`dispose(close=False)`).
Todo se lee del entorno, igual que el comando de uvicorn en docker-compose.
"""
import gc
import os

bind = "0.0.0.0:8000"
workers = int(os.environ.get("API_WORKERS", "4"))
worker_class = "uvicorn_worker.UvicornWorker"
preload_app = True
# Latido del worker (equivale a `--timeout-worker-healthcheck` de uvicorn, PENDIENTE 67).
timeout = int(os.environ.get("API_TIMEOUT_LATIDO_WORKER", "30"))
graceful_timeout = int(os.environ.get("API_CIERRE_ORDENADO_S", "30"))
keepalive = int(os.environ.get("API_KEEPALIVE_S", "5"))
# Las cabeceras de proxy las interpreta la app (TRUSTED_PROXY_CIDRS), no el servidor: mismo criterio que
# `--no-proxy-headers` en uvicorn.
forwarded_allow_ips = ""
accesslog = None


def when_ready(server):  # noqa: ARG001
    # Lo cargado al importar no es basura: congelarlo para que el GC de los workers no lo recorra ni lo copie.
    gc.collect()
    gc.freeze()


def post_fork(server, worker):  # noqa: ARG001
    try:
        from app.db import session as _sesion
        for nombre in ("engine", "_engine_analitica", "_engine_analitica_replica"):
            motor = getattr(_sesion, nombre, None)
            if motor is not None:
                motor.dispose(close=False)
    except Exception as exc:  # noqa: BLE001  no impide arrancar: el worker conectará de cero
        worker.log.warning("post_fork: no se pudieron soltar las conexiones heredadas: %s", type(exc).__name__)
