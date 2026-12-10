"""Vigilante (PENDIENTE 71, 10-12-2026): cada clave que puede traer `measured` en el informe de cumplimiento tiene su rótulo
`grc.medido_<clave>` en es, en y zh (frontend/src/i18n/langs). La pantalla (`frontend/src/lib/medidasDelInforme.ts`) pinta el
rótulo, nunca el nombre técnico; una clave nueva en un control sin su rótulo rompe aquí.

Dos fuentes de claves, unidas: las del código (AST de cada llamada a `_control(...)`, las tuplas de `proveedores/grc.controles`
y los diccionarios de `para_el_informe`) y las que de verdad devuelve `generar` sobre una base de pruebas (SQLite, la del fixture
`db`; nunca la del Docker), con los objetos anidados de forma fija.
"""
from __future__ import annotations

import ast
import base64
import os
import re
from pathlib import Path

from app.core.config import settings

RAIZ = Path(__file__).resolve().parents[1]
SERVICIOS = RAIZ / "app" / "services"
LANGS = RAIZ / "frontend" / "src" / "i18n" / "langs"

# Objetos cuyas claves son DATOS (conectores, estados, niveles, módulos…), no nombres de medida: se rotulan por su valor.
CLAVES_DE_DATOS = {"connectors", "metrics_by_state", "documents_by_own_classification", "module_documents",
                   "sensitive_columns", "by_layer_pct_90d"}
# Claves de datos que el AST ve como literales dentro de esos objetos (los conectores) y no son medidas.
VALORES_DE_DATOS = {"teams", "zoom", "meet"}


def _claves_de(nodo, salida: set[str]) -> None:
    for x in ast.walk(nodo):
        if isinstance(x, ast.Dict):
            salida.update(k.value for k in x.keys if isinstance(k, ast.Constant) and isinstance(k.value, str))
        elif isinstance(x, ast.DictComp):
            for g in x.generators:
                if isinstance(g.iter, (ast.Tuple, ast.List)):
                    salida.update(e.value for e in g.iter.elts if isinstance(e, ast.Constant) and isinstance(e.value, str))


def _claves_del_codigo() -> set[str]:
    ficheros = [p for p in SERVICIOS.rglob("cumplimiento.py")] + [
        SERVICIOS / "informe_de_cumplimiento.py", SERVICIOS / "lecturas_de_superadmin.py",
        SERVICIOS / "proveedores" / "grc.py", SERVICIOS / "punto_de_control_de_la_cadena.py"]
    salida: set[str] = set()
    for f in ficheros:
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        for n in ast.walk(arbol):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("_control", "control") \
                    and len(n.args) >= 3:
                _claves_de(n.args[2], salida)
            elif f.name == "grc.py" and isinstance(n, ast.FunctionDef) and n.name == "controles":
                for t in ast.walk(n):
                    if isinstance(t, ast.Tuple) and len(t.elts) == 4 and isinstance(t.elts[2], ast.Dict):
                        _claves_de(t.elts[2], salida)
            elif f.name == "punto_de_control_de_la_cadena.py" and isinstance(n, ast.FunctionDef) \
                    and n.name == "para_el_informe":
                _claves_de(n, salida)
    return salida


def _claves_anidadas(v, padre: str, salida: set[str]) -> None:
    if isinstance(v, dict) and padre not in CLAVES_DE_DATOS:
        for k, x in v.items():
            salida.add(k)
            _claves_anidadas(x, k, salida)
    elif isinstance(v, list):
        for x in v:
            _claves_anidadas(x, padre, salida)


def _claves_con_rotulo(idioma: str) -> set[str]:
    texto = (LANGS / f"{idioma}.mjs").read_text(encoding="utf-8")
    return set(re.findall(r"^\s+medido_([a-z0-9_]+):", texto, re.M))


def test_todas_las_claves_medidas_tienen_rotulo_en_los_tres_idiomas(db, monkeypatch):
    monkeypatch.setattr(settings, "AUDIT_CHAIN_KEYS", base64.b64encode(os.urandom(32)).decode(), raising=False)
    from app.services.informe_de_cumplimiento import generar

    claves = _claves_del_codigo()
    for c in generar(db, "1")["controls"]:
        for k, v in c["measured"].items():
            claves.add(k)
            _claves_anidadas(v, k, claves)
    claves -= VALORES_DE_DATOS
    assert len(claves) > 150, "el recuento de claves no cuadra: ¿cambió la forma del informe?"
    for idioma in ("es", "en", "zh"):
        faltan = sorted(claves - _claves_con_rotulo(idioma))
        assert not faltan, f"claves de «measured» sin rótulo grc.medido_<clave> en {idioma}.mjs: {faltan}"
