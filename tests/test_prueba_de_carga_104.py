"""PENDIENTE 104 (22-12-2026): la parte pura de `scripts/prueba_de_carga.py` y su configuración."""
from __future__ import annotations

import random

from scripts.prueba_de_carga import CONFIG, cargar_config, clasificar, elegir_ruta, evaluar, percentiles


def test_la_configuracion_esta_completa():
    cfg = cargar_config(CONFIG)
    assert cfg["lectura"] and all(r["ruta"].startswith("/api/v1/") and r["peso"] > 0 for r in cfg["lectura"])
    assert 0 <= cfg["escritura"]["proporcion"] < 1
    assert cfg["niveles"] == sorted(cfg["niveles"]) and cfg["segundos_por_nivel"] > 0
    assert set(cfg["umbrales"]) == {"p95_ms", "p99_ms", "errores_pct", "rechazados_503_pct"}
    e = cfg["entorno_aislado"]
    # Puertos propios, nunca los de la pila de Docker (5434 PostgreSQL, 6381 Redis).
    assert e["puerto_postgres"] not in (5432, 5434) and e["puerto_redis"] not in (6379, 6381)


def test_percentiles():
    assert percentiles([]) == {"p50": 0, "p95": 0, "p99": 0, "max": 0}
    p = percentiles([float(i) for i in range(1, 101)])
    assert (p["p50"], p["max"]) == (50, 100) and 94 <= p["p95"] <= 96 and 98 <= p["p99"] <= 100


def test_clasificar():
    assert [clasificar(c) for c in (200, 302, 503, 404, 500, "ConnectTimeout")] == \
        ["ok", "ok", "rechazo", "cliente", "error", "error"]


def test_evaluar_dice_lo_que_incumple():
    umbrales = {"p95_ms": 1000, "p99_ms": 2000, "errores_pct": 1.0, "rechazados_503_pct": 5.0}
    bien = {"peticiones": 1000, "p95": 900, "p99": 1500, "errores": 5, "cliente": 0, "rechazos": 10}
    assert evaluar(bien, umbrales) == []
    mal = {"peticiones": 1000, "p95": 1200, "p99": 2500, "errores": 20, "cliente": 5, "rechazos": 80}
    assert len(evaluar(mal, umbrales)) == 4


def test_elegir_ruta_respeta_los_pesos():
    rnd = random.Random(1)
    lectura = [{"ruta": "/a", "peso": 9}, {"ruta": "/b", "peso": 1}]
    elegidas = [elegir_ruta(rnd, lectura) for _ in range(2000)]
    assert 0.85 < elegidas.count("/a") / 2000 < 0.95
