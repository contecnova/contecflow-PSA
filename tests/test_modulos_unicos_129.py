"""Vigilante del PENDIENTE 129 (22-12-2026): módulos «duplicados» es/en con una sola implementación.

Medido antes de unificar (docs/auditoria/PENDIENTE.md, fila 129): los pares es/en son capas (la API de siempre
sobre el paquete nuevo), no copias; los duplicados reales eran dos `get_rate` (más facturas y la política de
gastos leyendo las filas de tipos por su cuenta), una caché propia de la analítica junto a la común y código muerto
de ausencias que repetía lo de Configuración. Esto impide que vuelvan.

Estático (AST y texto): no toca la base ni importa la aplicación.
"""
from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"

#: Pares es/en: ninguna función pública puede estar definida en los dos lados.
PARES = {
    "ausencias": (["app/services/absence_service.py"], ["app/services/ausencias"]),
    "analitica": (["app/services/analytics_service.py", "app/services/adhoc_analytics_service.py"],
                  ["app/services/analitica"]),
    "documentos": (["app/services/documents_service.py", "app/services/documents_collab_service.py"],
                   ["app/services/documentos"]),
    "jira": (["app/services/jira_service.py"], ["app/services/service_desk/jira_sync_service.py"]),
    "divisas": (["app/services/exchange_rate_service.py"], ["app/services/currency_rates_service.py"]),
}

RESOLUTOR = "app/services/currency_rates_service.py"


def _ficheros(rutas):
    for r in rutas:
        p = RAIZ / r
        if p.suffix == ".py":
            yield p
        else:
            yield from (f for f in p.rglob("*.py") if "__pycache__" not in f.parts)


def _arbol(p: Path) -> ast.Module:
    return ast.parse(p.read_text(encoding="utf-8"), filename=str(p))


def _funciones_de_modulo(p: Path) -> dict[str, ast.AST]:
    return {n.name: n for n in _arbol(p).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _todo_app():
    return (f for f in APP.rglob("*.py") if "__pycache__" not in f.parts)


def test_ninguna_funcion_publica_en_los_dos_lados_de_un_par():
    repetidas = {}
    for par, (en, es) in PARES.items():
        uno = {n for f in _ficheros(en) for n in _funciones_de_modulo(f) if not n.startswith("_")}
        otro = {n for f in _ficheros(es) for n in _funciones_de_modulo(f) if not n.startswith("_")}
        if uno & otro:
            repetidas[par] = sorted(uno & otro)
    assert not repetidas, f"Funciones definidas en los dos módulos del par (unificar en uno): {repetidas}"


def test_no_vuelve_get_rate():
    """Antes había dos `get_rate` (y `get_rate_inverse`); ahora ninguno: se lee con el resolutor único."""
    con_get_rate = []
    for f in _todo_app():
        for n in ast.walk(_arbol(f)):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in ("get_rate", "get_rate_inverse"):
                con_get_rate.append(f"{f.relative_to(RAIZ).as_posix()}:{n.lineno} {n.name}")
    assert not con_get_rate, f"Vuelve un `get_rate`; usar currency_rates_service.tipo_exacto/tipo_de_cambio: {con_get_rate}"


def test_un_solo_resolutor_de_tipos_de_cambio_y_en_decimal():
    definidos = {}
    for f in _todo_app():
        for nombre in ("tipo_exacto", "tipo_de_cambio", "_fila_vigente"):
            if nombre in _funciones_de_modulo(f):
                definidos.setdefault(nombre, []).append(f.relative_to(RAIZ).as_posix())
    assert definidos == {"tipo_exacto": [RESOLUTOR], "tipo_de_cambio": [RESOLUTOR], "_fila_vigente": [RESOLUTOR]}, definidos
    exacto = _funciones_de_modulo(RAIZ / RESOLUTOR)["tipo_exacto"]
    assert "Decimal" in ast.unparse(exacto.returns), "El resolutor devuelve Decimal (app/core/dinero.py)"


def test_nadie_lee_las_filas_de_tipos_fuera_del_resolutor():
    """`_fila_vigente` es interna: quien convierte pasa por el resolutor (directo, inverso y cruzado por EUR)."""
    fuera = [f.relative_to(RAIZ).as_posix() for f in _todo_app()
             if f.relative_to(RAIZ).as_posix() != RESOLUTOR and "_fila_vigente" in f.read_text(encoding="utf-8")]
    assert not fuera, fuera


def test_la_analitica_usa_la_cache_comun():
    texto = (RAIZ / "app/services/analytics_service.py").read_text(encoding="utf-8")
    assert "cache_compartida" in texto
    for propio in ("import redis", "redis.from_url", "_ANALYTICS_CACHE_LOCK", "_ANALYTICS_CACHE:"):
        assert propio not in texto, f"analytics_service vuelve a tener caché propia ({propio}); usar app.core.cache_compartida"


def test_un_solo_cliente_http_de_jira():
    """El cliente (URL validada contra SSRF y credenciales) solo lo abre `jira_service`."""
    texto = (RAIZ / "app/services/service_desk/jira_sync_service.py").read_text(encoding="utf-8")
    assert "httpx.Client(" not in texto and "Authorization" not in texto
    assert "jira_headers" in _funciones_de_modulo(RAIZ / "app/services/jira_service.py")
