"""Vigilante del PENDIENTE 156 (22-12-2026): ficheros enormes e imports dentro de funciones.

Dos cuotas que solo pueden bajar:

1. **Ficheros por encima del tope**: ningún `.py` de `app/` pasa de 1.500 líneas ni
   ningún `.ts`/`.tsx` de `frontend/src/` de 1.200, salvo los de `JUSTIFICADOS` (datos o
   textos, no lógica). Fuera de la cuenta: `frontend/src/i18n/langs/*` y las migraciones.
   Para partir uno: paquete o módulos hermanos que la ruta antigua reexporta (ejemplo:
   `app/services/bpmn_engine.py` → `app/services/bpmn_motor/`).
2. **Imports tardíos sin motivo**: un import dentro de una función se sube a la cabecera
   salvo que haga falta; si hace falta, lleva un comentario `# import tardío: <motivo>`
   en su línea o justo encima (ciclo con X, X no se carga al arrancar, los tests
   sustituyen X...). No cuentan los de dentro de `try` (dependencias opcionales).

Al bajar una cifra, bájese aquí la cuota (y el motivo en CHANGELOG).
"""
from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

TOPE_APP = 1500
TOPE_FRONTEND = 1200

#: Ficheros que pueden pasar del tope, con su motivo (datos o textos, no lógica).
JUSTIFICADOS = {
    "app/core/codigos_de_error.py": "catálogo de códigos de error; sus bloques los genera "
                                    "scripts/codemods/errores_con_codigo (--sincronizar)",
    "app/db/seed_parts/historia/p64_conocimiento.py": "datos de la historia de la demo",
    "app/db/seed_parts/historia/p66_cmdb.py": "datos de la historia de la demo",
    "app/db/seed_parts/historia/p67_colaboracion.py": "datos de la historia de la demo",
    **{f"frontend/src/i18n/portal/{i}.ts": "diccionario del portal de clientes"
       for i in ("es", "en", "zh", "de", "fr", "it", "pl", "pt")},
    **{f"frontend/src/pages/bpm/catalogo/textosLineales/{i}.ts": "textos del catálogo BPM"
       for i in ("es", "en", "zh")},
}

#: Cuota: ficheros no justificados por encima del tope (22-12-2026: 1 → 0).
CUOTA_FICHEROS = 0
#: Cuota: imports dentro de funciones, fuera de `try`, sin `# import tardío: <motivo>`.
#: 22-12-2026: 10.651 → 1.487 (7.360 subidos a la cabecera; 1.757 anotados con su motivo; el resto
#: está en ficheros que tocaban otros encargos a la vez —worker, main, particionado, resúmenes— o
#: choca con un nombre del módulo).
CUOTA_IMPORTS_SIN_MOTIVO = 1487


def _lineas(p: Path) -> int:
    with p.open("rb") as f:
        return sum(1 for _ in f)


def _ficheros_app():
    for p in (RAIZ / "app").rglob("*.py"):
        if "migrations" not in p.parts:
            yield p


def _ficheros_frontend():
    src = RAIZ / "frontend" / "src"
    langs = src / "i18n" / "langs"
    for patron in ("*.ts", "*.tsx"):
        for p in src.rglob(patron):
            if langs in p.parents or "node_modules" in p.parts:
                continue
            yield p


def ficheros_por_encima() -> list[tuple[str, int]]:
    out = []
    for ficheros, tope in ((_ficheros_app(), TOPE_APP), (_ficheros_frontend(), TOPE_FRONTEND)):
        for p in ficheros:
            n = _lineas(p)
            rel = p.relative_to(RAIZ).as_posix()
            if n > tope and rel not in JUSTIFICADOS:
                out.append((rel, n))
    return sorted(out)


def _con_motivo(lineas: list[str], n: ast.AST) -> bool:
    if "import tardío" in lineas[n.lineno - 1]:
        return True
    i = n.lineno - 2
    while i >= 0 and lineas[i].strip().startswith("#"):
        if "import tardío" in lineas[i]:
            return True
        i -= 1
    return False


def imports_sin_motivo() -> dict[str, int]:
    out: dict[str, int] = {}
    for p in _ficheros_app():
        fuente = p.read_text(encoding="utf-8-sig")
        lineas = fuente.splitlines()
        arbol = ast.parse(fuente)
        padres = {h: n for n in ast.walk(arbol) for h in ast.iter_child_nodes(n)}
        cuenta = 0
        for n in ast.walk(arbol):
            if not isinstance(n, (ast.Import, ast.ImportFrom)):
                continue
            x, en_funcion, en_try = padres.get(n), False, False
            while x is not None:
                if isinstance(x, (ast.Try, ast.ExceptHandler)) and not en_funcion:
                    en_try = True
                if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    en_funcion = True
                x = padres.get(x)
            if en_funcion and not en_try and not _con_motivo(lineas, n):
                cuenta += 1
        if cuenta:
            out[p.relative_to(RAIZ).as_posix()] = cuenta
    return out


def test_justificados_existen_y_siguen_por_encima():
    """Un justificado que ya no existe o que ya cabe sale de la lista."""
    for rel in JUSTIFICADOS:
        p = RAIZ / rel
        assert p.exists(), f"{rel} ya no existe: quítalo de JUSTIFICADOS"
        tope = TOPE_APP if rel.startswith("app/") else TOPE_FRONTEND
        assert _lineas(p) > tope, f"{rel} ya está por debajo del tope: quítalo de JUSTIFICADOS"


def test_ficheros_por_encima_del_tope_no_suben():
    encima = ficheros_por_encima()
    assert len(encima) <= CUOTA_FICHEROS, (
        f"{len(encima)} ficheros por encima del tope (cuota {CUOTA_FICHEROS}): {encima}. "
        "Pártelos en módulos que la ruta antigua reexporte.")


def test_imports_tardios_sin_motivo_no_suben():
    por_fichero = imports_sin_motivo()
    total = sum(por_fichero.values())
    peores = sorted(por_fichero.items(), key=lambda x: -x[1])[:15]
    assert total <= CUOTA_IMPORTS_SIN_MOTIVO, (
        f"{total} imports dentro de funciones sin `# import tardío: <motivo>` (cuota "
        f"{CUOTA_IMPORTS_SIN_MOTIVO}). Súbelos a la cabecera o di por qué no. Los que más: {peores}")
