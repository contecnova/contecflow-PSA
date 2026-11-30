"""F0 del motor analítico (29-11-2026) y del gestor documental (30-11-2026): ningún rastro de los productos de origen.

El conector, sus rutas, ajustes, credencial, CSP, pantalla y textos se retiraron. Este test
falla si el nombre vuelve a aparecer en `app/`, `frontend/src` o `docs/` (sin distinguir
mayúsculas ni el guion bajo). Solo la migración que borra sus datos
(`alembic/versions/216_*`) y este test lo nombran, y ninguno de los dos está en lo que se
recorre. `LISTA_BLANCA` queda vacía a propósito: añadir aquí una ruta exige justificarla.

F0 del gestor documental (30-11-2026): se vigila también el nombre del gestor documental externo
(retirado, patrón partido más abajo) en `app/`, `frontend/src`, `docs/`, `tests/`, `scripts/`, `alembic/`
y los ficheros de arranque (`setup.*`, `Makefile`, `.env.example`, `docker-compose*.yml`,
`frontend/vite.config.js`). Solo lo nombran la migración que borra sus datos
(`alembic/versions/223_*`) y este test (que lo arma por trozos).

Estructural (lee ficheros; no usa base de datos).
"""
from __future__ import annotations

import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parent.parent
# Armado por trozos para que este fichero no se delate a sí mismo.
NOMBRE = re.compile("contec_?" + "intelligence", re.IGNORECASE)
CARPETAS = ("app", "frontend/src", "docs")
EXTENSIONES = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".css", ".md", ".yaml", ".yml", ".json", ".txt", ".html"}
SALTAR = {"node_modules", "__pycache__", ".git", "dist"}
LISTA_BLANCA: set[str] = set()   # rutas relativas (con /) que pueden nombrarlo, justificadas una a una


def _ficheros():
    for carpeta in CARPETAS:
        base = RAIZ / carpeta
        for ruta in base.rglob("*"):
            if ruta.is_file() and ruta.suffix in EXTENSIONES and not (SALTAR & set(ruta.parts)):
                yield ruta


def test_el_producto_de_origen_no_aparece_en_app_frontend_ni_docs():
    hallazgos = []
    for ruta in _ficheros():
        rel = ruta.relative_to(RAIZ).as_posix()
        if rel in LISTA_BLANCA:
            continue
        try:
            texto = ruta.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for n, linea in enumerate(texto.splitlines(), 1):
            if NOMBRE.search(linea):
                hallazgos.append(f"{rel}:{n}")
    assert not hallazgos, "El producto de origen ya no existe en contecflow; quita el rastro: " + ", ".join(hallazgos[:20])


def test_no_queda_el_cliente_del_conector_retirado():
    assert not (RAIZ / "app/services/conectores" / ("contec" + "intelligence.py")).exists()



# ── Gestor documental externo (F0, 30-11-2026) ───────────────────────────────

NOMBRE_GESTOR = re.compile("contec_?" + "mind", re.IGNORECASE)
CARPETAS_GESTOR = ("app", "frontend/src", "docs", "tests", "scripts", "alembic")
FICHEROS_GESTOR = ("setup.sh", "setup.bat", "Makefile", ".env.example", "frontend/vite.config.js")
EXTENSIONES_GESTOR = EXTENSIONES | {".sh", ".bat", ".toml", ".ini", ".cfg", ".env"}
# Rutas relativas (con /) que pueden nombrarlo, justificadas una a una.
LISTA_BLANCA_GESTOR = {
    # La migración que borra los datos del conector retirado: necesita el nombre de su credencial.
    "alembic/versions/223_retira_gestor_documental_externo.py",
}


def _ficheros_gestor():
    for carpeta in CARPETAS_GESTOR:
        for ruta in (RAIZ / carpeta).rglob("*"):
            if ruta.is_file() and ruta.suffix in EXTENSIONES_GESTOR and not (SALTAR & set(ruta.parts)):
                yield ruta
    for nombre in FICHEROS_GESTOR:
        if (RAIZ / nombre).is_file():
            yield RAIZ / nombre
    for ruta in RAIZ.glob("docker-compose*.yml"):
        yield ruta


def test_el_gestor_documental_externo_no_aparece_en_ningun_sitio():
    hallazgos = []
    for ruta in _ficheros_gestor():
        rel = ruta.relative_to(RAIZ).as_posix()
        if rel in LISTA_BLANCA_GESTOR:
            continue
        try:
            texto = ruta.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for n, linea in enumerate(texto.splitlines(), 1):
            if NOMBRE_GESTOR.search(linea):
                hallazgos.append(f"{rel}:{n}")
    assert not hallazgos, "El gestor documental externo ya no existe en contecflow; quita el rastro: " + ", ".join(hallazgos[:20])


def test_no_queda_el_conector_con_el_gestor_documental_externo():
    assert not (RAIZ / "app/services/conectores").exists()
    assert not (RAIZ / "app/api/v1/endpoints/conectores.py").exists()
    assert not (RAIZ / "frontend/src/components/conectores").exists()
    assert not (RAIZ / "frontend/src/services/api/conectores.ts").exists()
