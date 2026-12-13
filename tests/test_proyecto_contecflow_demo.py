"""Proyecto de ejemplo «Contecflow» (PENDIENTE 77): el fichero de datos es pequeño y no lleva datos personales.

Sin base de datos: comprueba el JSON versionado que genera `scripts/extraer_proyecto_contecflow.py` (sin correos,
sin los nombres de autor de git, sin rutas de usuario) y que el módulo de siembra `p80` se importa con su ORDEN.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "app" / "data" / "demo" / "proyecto_contecflow.json"
TOPE_BYTES = 1_500_000


@pytest.fixture(scope="module")
def texto() -> str:
    assert DATOS.exists(), "falta el JSON: python scripts/extraer_proyecto_contecflow.py"
    return DATOS.read_text(encoding="utf-8")


def test_existe_es_pequeno_y_tiene_historial(texto):
    assert DATOS.stat().st_size < TOPE_BYTES
    datos = json.loads(texto)
    assert len(datos["commits"]) > 100
    assert datos["pendiente"] and datos["decisiones"] and datos["versiones"]
    assert set(datos["columnas_commits"]) >= {"fecha", "hash", "area", "perfil", "asunto"}


def test_sin_correos_ni_rutas_de_usuario(texto):
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", texto)
    assert not re.search(r"(?i)[a-z]:[\\/]+users[\\/]", texto)
    assert not re.search(r"(?i)/(c/)?users/|/home/", texto)


def test_sin_nombres_de_autor_de_git(texto):
    if not shutil.which("git") or not (RAIZ / ".git").exists():
        pytest.skip("sin git: no se pueden leer los autores")
    salida = subprocess.run(["git", "log", "--format=%an"], cwd=RAIZ, capture_output=True, text=True,  # noqa: S607
                            encoding="utf-8", errors="replace", timeout=120).stdout
    autores = {a.strip() for a in salida.splitlines() if a.strip()}
    minusculas = texto.lower()
    for autor in autores:
        assert not re.search(rf"\b{re.escape(autor.lower())}\b", minusculas), "un nombre de autor de git en el JSON"


def test_modulo_p80_importa_con_su_orden():
    from app.db.seed_parts.historia import p80_proyecto_contecflow as p80
    assert p80.ORDEN == 80
    assert callable(p80.sembrar)
    assert p80.RUTA_DATOS == DATOS
