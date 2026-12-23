"""PENDIENTE 118 (PgBouncer en modo transaction) y 119 (gunicorn con --preload)."""
import ast
import re
from pathlib import Path

from app.core.config import settings
from app.db import tiempos_limite

RAIZ = Path(__file__).resolve().parents[1]
COMPOSE = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
#: `SET x = …` / `SET x TO …` de sesión (no `SET LOCAL`, ni `ON DELETE SET NULL`).
_SET_DE_SESION = re.compile(r"^\s*SET\s+(?!LOCAL\b)[a-z_][a-z0-9_.]*\s*(=|TO\s)", re.I)


def test_con_pgbouncer_la_api_no_manda_options(monkeypatch):
    params = {}
    monkeypatch.setattr(settings, "DB_A_TRAVES_DE_PGBOUNCER", True)
    monkeypatch.setattr(tiempos_limite, "_perfil", tiempos_limite.API)
    tiempos_limite._al_conectar(None, None, None, params)
    assert "options" not in params
    monkeypatch.setattr(tiempos_limite, "_perfil", tiempos_limite.TAREAS)   # el worker va directo: sí los manda
    tiempos_limite._al_conectar(None, None, None, params)
    assert "statement_timeout" in params.get("options", "")


def test_servicio_pgbouncer_en_modo_transaction_con_los_tiempos_de_la_api():
    assert "pool_mode = transaction" in COMPOSE
    assert "connect_query='SET statement_timeout = $$PGB_SENTENCIA_MS" in COMPOSE
    assert "PGB_SENTENCIA_MS: ${DB_STATEMENT_TIMEOUT_MS:-" in COMPOSE
    assert "edoburu/pgbouncer:latest@sha256:" in COMPOSE          # imagen fijada por digest
    assert "@${API_DB_DIRECCION:-postgres:5432}/" in COMPOSE
    assert "DATABASE_DIRECT_URL: postgresql+psycopg2://" in COMPOSE


def test_la_app_no_usa_estado_de_sesion_incompatible_con_pgbouncer():
    """Modo transaction: nada de SET de sesión ni cerrojos de sesión fuera de `solo_uno` (que va directo)."""
    malos = []
    for f in (RAIZ / "app").rglob("*.py"):
        texto = f.read_text(encoding="utf-8")
        if "pg_advisory_lock(" in texto or "pg_try_advisory_lock(" in texto:
            if f.name != "solo_uno.py":
                malos.append(f"{f.name}: cerrojo de sesión")
        arbol = ast.parse(texto)
        # Una f-string se lee entera (`ALTER ROLE x SET statement_timeout = …` configura el ROL, no la sesión).
        dentro_de_fstring = {id(c) for j in ast.walk(arbol) if isinstance(j, ast.JoinedStr) for c in j.values}
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.JoinedStr):
                valor = "".join(c.value if isinstance(c, ast.Constant) else "{}" for c in nodo.values)
            elif isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and id(nodo) not in dentro_de_fstring:
                valor = nodo.value
            else:
                continue
            if _SET_DE_SESION.match(valor):
                malos.append(f"{f.name}: {valor[:40]}")
            if valor.lstrip().upper().startswith("LISTEN "):
                malos.append(f"{f.name}: LISTEN")
    assert not malos, malos


def test_gunicorn_precarga_y_suelta_conexiones_heredadas():
    conf = (RAIZ / "deploy" / "gunicorn_conf.py").read_text(encoding="utf-8")
    assert "preload_app = True" in conf and "gc.freeze()" in conf and "dispose(close=False)" in conf
    assert 'worker_class = "uvicorn_worker.UvicornWorker"' in conf
    assert 'if [ "${API_SERVIDOR:-uvicorn}" = gunicorn ]' in COMPOSE
    lock = (RAIZ / "requirements.lock").read_text(encoding="utf-8")
    assert "gunicorn==" in lock and "uvicorn-worker==" in lock
