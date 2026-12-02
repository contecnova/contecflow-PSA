"""Corrige traducciones de los textos del servidor (`app/services/textos_de_salida*.py`) (02-12-2026).

Complemento de `frontend/scripts/i18n_corregir.mjs` para el servidor. Localiza el valor con el analizador de Python
(`ast`), así que no le afectan las llaves de las variables (`{n}`) ni el formato: entradas `"clave": {"es": …,
"en": …}` y filas `("sufijo", es, en, zh[, fr, de, pt, it, pl])` de los ayudantes de prefijo (`_g`). Sustituye SOLO
los bytes de ese literal. Al terminar vuelve a importar `TEXTOS` en un proceso nuevo y comprueba que cada texto ha
quedado exactamente como se pidió; si algo no cuadra, lo dice y sale con error.

    python scripts/i18n_corregir_servidor.py <correcciones.json>      # {"en": {"clave": "texto"}, "zh": {...}}
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FICHEROS = sorted((RAIZ / "app" / "services").glob("textos_de_salida*.py"))
ORDEN_TUPLA = ["es", "en", "zh", "fr", "de", "pt", "it", "pl"]


def _offset(lineas: list[bytes], linea: int, col: int) -> int:
    return sum(len(x) for x in lineas[:linea - 1]) + col


def _literales(fuente: bytes):
    """[(clave_o_sufijo, idioma, nodo, es)] de los diccionarios y tuplas de textos del fichero."""
    arbol = ast.parse(fuente)
    for n in ast.walk(arbol):
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and isinstance(k.value, str) and isinstance(v, ast.Dict):
                    pares = {kk.value: vv for kk, vv in zip(v.keys, v.values)
                             if isinstance(kk, ast.Constant) and isinstance(vv, ast.Constant) and isinstance(vv.value, str)}
                    es = pares.get("es")
                    for idioma, nodo in pares.items():
                        yield k.value, idioma, nodo, (es.value if es is not None else None)
        elif isinstance(n, ast.Tuple) and len(n.elts) >= 4 and all(
                isinstance(e, ast.Constant) and isinstance(e.value, str) for e in n.elts):
            for idioma, nodo in zip(ORDEN_TUPLA, n.elts[1:]):
                yield "…" + n.elts[0].value, idioma, nodo, n.elts[1].value


def main() -> int:
    correcciones = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    sys.path.insert(0, str(RAIZ))
    from app.services.textos_de_salida import TEXTOS
    pendientes = {(k, i): t for i, v in correcciones.items() for k, t in v.items()}
    hechas = 0
    for f in FICHEROS:
        fuente = f.read_bytes()
        lineas = fuente.splitlines(keepends=True)
        cambios = []
        for clave, idioma, nodo, es in _literales(fuente):
            for (k, i), nuevo in list(pendientes.items()):
                if i != idioma or TEXTOS.get(k, {}).get(i) != nodo.value or TEXTOS[k].get("es") != es:
                    continue
                if not (clave == k or (clave.startswith("…") and k.endswith("." + clave[1:]))):
                    continue
                ini = _offset(lineas, nodo.lineno, nodo.col_offset)
                fin = _offset(lineas, nodo.end_lineno, nodo.end_col_offset)
                cambios.append((ini, fin, json.dumps(nuevo, ensure_ascii=False).encode("utf-8")))
                del pendientes[(k, i)]
        for ini, fin, texto in sorted(cambios, reverse=True):
            fuente = fuente[:ini] + texto + fuente[fin:]
        if cambios:
            f.write_bytes(fuente)
            hechas += len(cambios)
    comprobar = ("import json,sys; sys.path.insert(0, r'%s'); from app.services.textos_de_salida import TEXTOS; "
                 "c=json.load(open(r'%s',encoding='utf-8')); "
                 "print(json.dumps([f'{k}/{i}' for i,v in c.items() for k,t in v.items() if TEXTOS[k][i]!=t]))") % (RAIZ, sys.argv[1])
    r = subprocess.run([sys.executable, "-c", comprobar], capture_output=True, text=True, encoding="utf-8")
    distintos = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else ["(no se pudo importar)"]
    print(f"servidor: {hechas} corregidas · sin localizar: {len(pendientes)} · comprobación: {len(distintos)} distintas")
    for x in [f"{k}/{i}" for k, i in pendientes] + distintos:
        print("  ", x)
    return 1 if (distintos or pendientes) else 0


if __name__ == "__main__":
    raise SystemExit(main())
