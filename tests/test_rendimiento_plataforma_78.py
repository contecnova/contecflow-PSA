"""Plataforma de rendimiento (PENDIENTE 78, 13-12-2026; docs/RENDIMIENTO.md).

- Compresión gzip de las respuestas de texto de la API y `Cache-Control: no-store` por defecto en /api/.
- Caché común con TTL por empresa (`app/core/cache_compartida.py`), con y sin Redis.
- `ANALYZE` al final de la siembra demo (`app/db/estadisticas.py`).
- Parámetros de PostgreSQL por ajuste en docker-compose.yml y nginx con `gzip_static` y caché inmutable solo en /assets/.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.testclient import TestClient

from app.core import cache_compartida as cache
from app.core.compresion import CompresionYCacheMiddleware
from app.core.config import settings

RAIZ = Path(__file__).resolve().parent.parent
GRANDE = {"filas": [{"id": i, "nombre": f"Proyecto {i}", "estado": "activo"} for i in range(400)]}


def _app() -> FastAPI:
    app = FastAPI()

    @app.get("/api/v1/grande")
    def grande():
        return GRANDE

    @app.get("/api/v1/pequena")
    def pequena():
        return {"ok": True}

    @app.get("/api/v1/con-cache")
    def con_cache():
        return JSONResponse(GRANDE, headers={"Cache-Control": "private, max-age=300"})

    @app.get("/api/v1/pdf")
    def pdf():
        return Response(b"%PDF-1.7 " + b"x" * 5000, media_type="application/pdf")

    @app.get("/api/v1/flujo")
    def flujo():
        return StreamingResponse(iter([b'{"a":1}\n' * 500]), media_type="application/x-ndjson",
                                 headers={"X-Accel-Buffering": "no"})

    @app.get("/fuera")
    def fuera():
        return GRANDE

    app.add_middleware(CompresionYCacheMiddleware)
    return app


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setattr(settings, "RESPUESTA_GZIP_MIN_BYTES", 1024)
    monkeypatch.setattr(settings, "RESPUESTA_GZIP_NIVEL", 5)
    monkeypatch.setattr(settings, "RESPUESTA_API_CACHE_CONTROL", "no-store")
    return TestClient(_app())


def test_json_grande_va_comprimido_y_sin_cache(cliente):
    r = cliente.get("/api/v1/grande", headers={"Accept-Encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip"
    assert r.json() == GRANDE                                  # httpx lo descomprime: mismo contenido
    assert int(r.headers["content-length"]) < len(r.content) / 3
    assert r.headers["cache-control"] == "no-store"
    assert "accept-encoding" in r.headers["vary"].lower()


def test_lo_pequeno_lo_binario_y_los_flujos_no_se_comprimen(cliente):
    for ruta in ("/api/v1/pequena", "/api/v1/pdf", "/api/v1/flujo"):
        r = cliente.get(ruta, headers={"Accept-Encoding": "gzip"})
        assert "content-encoding" not in r.headers, ruta
    assert cliente.get("/api/v1/pdf").content.startswith(b"%PDF")


def test_se_respeta_el_cache_control_propio_y_fuera_de_api_no_se_pone(cliente):
    r = cliente.get("/api/v1/con-cache", headers={"Accept-Encoding": "gzip"})
    assert r.headers["cache-control"] == "private, max-age=300"
    assert "cache-control" not in cliente.get("/fuera").headers


def test_con_min_bytes_cero_no_comprime_nada(cliente, monkeypatch):
    monkeypatch.setattr(settings, "RESPUESTA_GZIP_MIN_BYTES", 0)
    r = cliente.get("/api/v1/grande", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in r.headers
    assert r.headers["cache-control"] == "no-store"


def test_la_api_registra_el_middleware_y_docker_lo_deja_a_nginx():
    from app.main import app
    assert any(m.cls is CompresionYCacheMiddleware for m in app.user_middleware)
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    assert 'RESPUESTA_GZIP_MIN_BYTES: "0"' in compose


# ── Caché común ───────────────────────────────────────────────────────────────

@pytest.fixture
def en_memoria(monkeypatch):
    monkeypatch.setattr(settings, "REDIS_URL", None)
    monkeypatch.setattr(settings, "CACHE_COMPARTIDA_ACTIVA", True)
    monkeypatch.setattr(cache, "_redis", None)
    cache.vaciar_memoria()
    yield
    cache.vaciar_memoria()


def test_cache_por_empresa_con_ttl_e_invalidacion_por_prefijo(en_memoria, monkeypatch):
    llamadas = []

    def calcular():
        llamadas.append(1)
        return {"total": 7}

    a = cache.obtener_o_calcular("dashboard.kpis", "org-a", calcular, ttl_s=60, partes={"idioma": "es"})
    b = cache.obtener_o_calcular("dashboard.kpis", "org-a", calcular, ttl_s=60, partes={"idioma": "es"})
    assert a == b == {"total": 7} and len(llamadas) == 1
    # Otra empresa u otras partes: otra clave (nunca se cruzan datos entre empresas).
    assert cache.obtener("dashboard.kpis", "org-b", {"idioma": "es"}) is None
    assert cache.obtener("dashboard.kpis", "org-a", {"idioma": "en"}) is None
    cache.guardar("dashboard.salud", "org-a", [1, 2])
    cache.guardar("dashboard.salud", "org-b", [3])
    assert cache.invalidar("dashboard", "org-a") == 2
    assert cache.obtener("dashboard.salud", "org-a") is None
    assert cache.obtener("dashboard.salud", "org-b") == [3]
    assert cache.invalidar("dashboard") == 1                    # todas las empresas
    # TTL: caducado, no se devuelve.
    cache.guardar("x", "org-a", 1, ttl_s=5)
    reloj = cache.time.monotonic() + 10
    monkeypatch.setattr(cache.time, "monotonic", lambda: reloj)
    assert cache.obtener("x", "org-a") is None


def test_cache_con_tope_de_memoria_y_apagable(en_memoria, monkeypatch):
    monkeypatch.setattr(settings, "CACHE_COMPARTIDA_MAX_MEMORIA", 3)
    for i in range(5):
        cache.guardar(f"k{i}", "org", i)
    assert cache.obtener("k0", "org") is None and cache.obtener("k4", "org") == 4
    monkeypatch.setattr(settings, "CACHE_COMPARTIDA_ACTIVA", False)
    assert cache.obtener("k4", "org") is None
    assert cache.obtener_o_calcular("k9", "org", lambda: 9) == 9


class _RedisDoble:
    """Lo justo de redis-py que usa la caché (get/set con ex/ttl/scan_iter/unlink); fakeredis no es dependencia."""

    def __init__(self):
        self.datos: dict[str, tuple[str, int]] = {}

    def get(self, k):
        return self.datos.get(k, (None, 0))[0]

    def set(self, k, v, ex=None):
        self.datos[k] = (v, ex)

    def ttl(self, k):
        return self.datos[k][1]

    def scan_iter(self, match="*", count=None):
        import fnmatch
        return [k for k in list(self.datos) if fnmatch.fnmatchcase(k, match)]

    def unlink(self, *ks):
        return sum(1 for k in ks if self.datos.pop(k, None) is not None)


def test_cache_con_redis(en_memoria, monkeypatch):
    falso = _RedisDoble()
    monkeypatch.setattr(settings, "REDIS_URL", "redis://falso:6379/0")
    monkeypatch.setattr(cache, "_redis", falso)
    cache.guardar("informes.cartera", "org-a", {"n": 1}, ttl_s=30)
    k = cache.clave("informes.cartera", "org-a")
    assert falso.ttl(k) == 30                                   # siempre con TTL (Redis va con noeviction)
    assert cache.obtener("informes.cartera", "org-a") == {"n": 1}
    assert cache.invalidar("informes", "org-a") == 1
    assert cache.obtener("informes.cartera", "org-a") is None
    assert cache.clave("x", None).startswith("cf:cache:plataforma:x")


# ── ANALYZE tras la siembra ───────────────────────────────────────────────────

def test_analyze_tras_la_siembra(tmp_path):
    from app.db.estadisticas import analizar_todo
    base = tmp_path / "e.db"
    import sqlite3
    con = sqlite3.connect(base)
    con.execute("create table t (a int)")
    con.executemany("insert into t values (?)", [(i,) for i in range(50)])
    con.execute("create index i on t(a)")
    con.commit()
    con.close()
    assert analizar_todo(f"sqlite:///{base}") is not None
    assert sqlite3.connect(base).execute("select count(*) from sqlite_stat1").fetchone()[0] >= 1
    assert analizar_todo("postgresql+psycopg2://nadie:nada@127.0.0.1:1/nada") is None   # nunca rompe la siembra
    assert "analizar_todo()" in (RAIZ / "app" / "db" / "seed.py").read_text(encoding="utf-8")


# ── Docker: PostgreSQL y nginx ────────────────────────────────────────────────

def test_postgres_con_parametros_de_rendimiento_por_ajuste():
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    bloque = re.search(r"\n  postgres:\n(.*?)\n  redis:\n", compose, re.S).group(1)
    for parametro, variable in (("shared_buffers", "POSTGRES_SHARED_BUFFERS"),
                                ("effective_cache_size", "POSTGRES_EFFECTIVE_CACHE_SIZE"),
                                ("work_mem", "POSTGRES_WORK_MEM"),
                                ("maintenance_work_mem", "POSTGRES_MAINTENANCE_WORK_MEM"),
                                ("random_page_cost", "POSTGRES_RANDOM_PAGE_COST"),
                                ("jit", "POSTGRES_JIT"),
                                ("log_min_duration_statement", "POSTGRES_LOG_LENTAS_MS")):
        assert f'"{parametro}=${{{variable}:-' in bloque, parametro
    assert "shared_preload_libraries=pg_stat_statements" in bloque
    assert "shm_size: ${POSTGRES_SHM_SIZE:-" in bloque
    ejemplo = (RAIZ / ".env.example").read_text(encoding="utf-8")
    for variable in re.findall(r"\$\{(POSTGRES_[A-Z_]+):-", bloque):
        assert variable in ejemplo, variable


def test_nginx_precomprimido_e_inmutable_solo_con_hash():
    conf = (RAIZ / "frontend" / "nginx.frontend.conf").read_text(encoding="utf-8")
    assert "gzip_static on;" in conf and "gzip_comp_level 5;" in conf
    inmutable = re.search(r"location \^~ /assets/ \{(.*?)\}", conf, re.S).group(1)
    assert "immutable" in inmutable
    # Fuera de /assets/ nada es inmutable (favicon, iconos y manifiesto no llevan hash).
    resto = conf.replace(inmutable, "")
    assert "immutable" not in re.sub(r"#.*", "", resto)
    assert "location ~* ^/(?!api/)" in conf
    docker = (RAIZ / "deploy" / "Dockerfile.frontend").read_text(encoding="utf-8")
    assert "node scripts/comprimir_estaticos.mjs dist" in docker
