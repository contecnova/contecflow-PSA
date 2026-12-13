"""Demo ×N con presupuesto de `scripts/datos_de_volumen.py` (PENDIENTE 79, pieza 1): la parte pura: sin base ni Docker."""
from __future__ import annotations

import datetime as dt
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("datos_de_volumen", RAIZ / "scripts" / "datos_de_volumen.py")
pv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pv)


def test_desplazamiento_en_semanas_enteras():
    d = pv.dias_de_desplazamiento(dt.date(2016, 12, 13), dt.date(2027, 3, 26))
    assert d % 7 == 0 and d >= (dt.date(2027, 3, 26) - dt.date(2016, 12, 13)).days + 1
    lunes = dt.date(2026, 12, 7)
    assert (lunes - dt.timedelta(days=d)).weekday() == 0


def test_sql_de_copia():
    cols = [("id", "character varying"), ("date", "date"), ("created_at", "timestamp with time zone"),
            ("timer_session_id", "character varying"), ("hours", "double precision")]
    sql = pv.sql_de_copia("imputations", cols, pv.PLANES["imputations"], 3, 70)
    assert "generate_series(1, 2)" in sql and "ON CONFLICT DO NOTHING" in sql
    assert "md5(id || ':volumen:' || s.j)::uuid::text" in sql
    assert "(date - s.j * 70)" in sql and "interval '1 day'" in sql
    assert ", NULL, hours FROM imputations" in sql
    assert pv.sql_de_copia("imputations", cols, pv.PLANES["imputations"], 1, 70) is None


def test_avisos_copiados_leidos_y_clave_unica_con_sufijo():
    plan = pv.PLANES["notifications"]
    assert pv.expresion("is_read", "boolean", plan, "s.j", 7) == "(true)"
    assert "coalesce(read_at, created_at) - (s.j * 7)" in pv.expresion("read_at", "timestamp", plan, "s.j", 7)
    assert pv.expresion("resuelta", "boolean", plan, "s.j", 7) == "(true)"
    assert pv.expresion("clave_unica", "character varying", plan, "s.j", 7) == "clave_unica || ':volumen:' || s.j"


def test_la_historia_copiada_esta_cerrada():
    assert pv.expresion("is_approved", "boolean", pv.PLANES["imputations"], "s.j", 7) == "(true)"
    estado = pv.expresion("status", "USER-DEFINED", pv.PLANES["timesheets"], "s.j", 7)
    assert "'submitted'" in estado and "'approved'" in estado


def test_lee_la_linea_del_middleware():
    texto = ("✅ GET    /api/v1/projects                              200 [12ms] · 4 consultas | user:abc\n"
             "✅ GET    /api/v1/tasks                                 200 [340ms] · 31 consultas\n"
             "✅ GET    /api/v1/auth/me                               200 [3ms]\n")
    assert pv.leer_linea(texto, "GET", "/api/v1/tasks") == (200, 340, 31)
    assert pv.leer_linea(texto, "GET", "/api/v1/auth/me") == (200, 3, 0)
    assert pv.leer_linea(texto, "GET", "/api/v1/otra") is None


def test_presupuesto_configurable_y_evaluacion():
    base = {"ms": 300, "consultas": 30}
    assert pv.presupuesto_de("/a", base) == ("/a", base)
    assert pv.presupuesto_de({"ruta": "/b", "ms": 900, "motivo": "x"}, base) == ("/b", {"ms": 900, "consultas": 30})
    assert pv.evaluar({"estado": 200, "ms": 300, "consultas": 30}, base) == []
    assert len(pv.evaluar({"estado": 200, "ms": 301, "consultas": 31}, base)) == 2
    assert pv.evaluar({"estado": 500, "ms": 1, "consultas": 1}, base) == ["estado 500"]


def test_config_del_repo():
    cfg = pv.cargar_config()
    assert set(cfg["presupuesto"]) == {"ms", "consultas"}
    assert cfg["peticiones"] and all(str(p if isinstance(p, str) else p["ruta"]).startswith("/api/")
                                     for p in cfg["peticiones"])
    variables = {"hoy": "2026-12-13", "mes_desde": "2026-12-01", "mes_hasta": "2026-12-31", "yo": "u", "org": "o"}
    for p in cfg["peticiones"]:
        pv.preparar_url(p if isinstance(p, str) else p["ruta"], variables)
    # Nunca la base del usuario: el puerto de la prueba no es el de contecflow-postgres.
    assert cfg["entorno"]["puerto_postgres"] != 5434
