"""PENDIENTE 130: Redis de caché aparte del broker y exportador de PostgreSQL con rol acotado."""
from pathlib import Path

from app.core import cache_compartida
from app.core.config import settings

RAIZ = Path(__file__).resolve().parents[1]
COMPOSE = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")


def test_redis_de_cache_expulsa_y_el_broker_no():
    assert "--maxmemory-policy allkeys-lru" in COMPOSE and "--maxmemory-policy noeviction" in COMPOSE
    assert "REDIS_CACHE_URL: redis://redis-cache:6379/0" in COMPOSE


def test_la_cache_usa_su_redis(monkeypatch):
    usadas = []

    class _Redis:
        @staticmethod
        def from_url(url, **_k):
            usadas.append(url)
            raise ConnectionError("sin red en el test")

    import sys
    monkeypatch.setitem(sys.modules, "redis", _Redis)
    monkeypatch.setattr(settings, "REDIS_URL", "redis://broker:6379/0")
    monkeypatch.setattr(settings, "REDIS_CACHE_URL", "redis://cache:6379/0")
    monkeypatch.setattr(cache_compartida, "_redis", None)
    monkeypatch.setattr(cache_compartida, "_redis_fallo_en", 0.0)
    assert cache_compartida.cliente() is None
    assert usadas == ["redis://cache:6379/0"]


def test_exportador_con_rol_de_monitorizacion_y_no_superusuario():
    bloque = COMPOSE.split("\n  postgres-exporter:\n", 1)[1].split("\n  redis-exporter:\n", 1)[0]
    assert "${MONITOR_DB_USER:-contecflow_monitor}" in bloque
    assert "POSTGRES_USER" not in bloque and "POSTGRES_PASSWORD" not in bloque


def test_rol_de_monitorizacion_con_topes():
    from app.db import rls
    sentencias = []

    class _Res:
        def first(self):
            return None

        def scalar(self):
            return "cf"

    class _Conexion:
        def execute(self, sql, params=None):
            sentencias.append(str(sql))
            return _Res()

    rls.crear_rol_de_monitorizacion(_Conexion(), "contecflow_monitor", "x")
    texto = " | ".join(sentencias)
    assert "GRANT pg_monitor TO contecflow_monitor" in texto
    assert f"statement_timeout = {settings.MONITOR_DB_STATEMENT_TIMEOUT_MS}" in texto
    assert f"temp_file_limit = '{settings.MONITOR_DB_TEMP_FILE_LIMIT_MB}MB'" in texto
    assert "SUPERUSER " not in texto.replace("NOSUPERUSER", "")
