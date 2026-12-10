"""PENDIENTE 70 (10-12-2026): deuda menor de la auditoría 55 a cero y vigilada.

- Marcas de trabajo pendiente en comentarios (``# TODO``, ``// FIXME``, ``/* XXX``) en ``app`` y
  ``frontend/src``: 0. Lo pendiente de verdad va a ``docs/auditoria/PENDIENTE.md``, no al código. El recuento
  ingenuo ``grep "TODO\\|FIXME\\|XXX"`` daba 106, todos falsos positivos (``METODOS``, ``TODOS``, el «TODO»
  castellano en mayúsculas y el prefijo ``"TODO"`` de valores de ejemplo en ``config.py``); este vigilante
  busca la marca tras el inicio de un comentario.
- ``ruff check app``: 0 avisos (los patrones deliberados van en ``ruff.toml`` con su motivo y los ``noqa``
  sueltos llevan el suyo en la línea).
"""
from __future__ import annotations

import importlib.util
import re
import sys
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
_MARCA = re.compile(r"(#|//|/\*|\*)\s*(TODO|FIXME|XXX)\b")
_EXTENSIONES = {".py", ".ts", ".tsx", ".js", ".mjs"}


def _ficheros():
    for base in (RAIZ / "app", RAIZ / "frontend" / "src"):
        for p in base.rglob("*"):
            if p.suffix in _EXTENSIONES and "__pycache__" not in p.parts and "node_modules" not in p.parts:
                yield p


def test_sin_marcas_de_trabajo_pendiente_en_comentarios():
    encontradas = []
    for p in _ficheros():
        for n, linea in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if _MARCA.search(linea):
                encontradas.append(f"{p.relative_to(RAIZ)}:{n}: {linea.strip()[:100]}")
    assert encontradas == [], "Lo pendiente va a PENDIENTE.md:\n" + "\n".join(encontradas)


def test_la_regla_caza_las_marcas_y_no_el_castellano():
    assert _MARCA.search("x = 1  # TODO: quitar")
    assert _MARCA.search("// FIXME roto")
    assert _MARCA.search("/* XXX */")
    assert not _MARCA.search("METODOS = ('a', 'b')")
    assert not _MARCA.search("# deshace todo el envío")
    assert not _MARCA.search('_PLACEHOLDER_PREFIXES = ("CHANGE_ME", "TODO")')


@pytest.mark.skipif(importlib.util.find_spec("ruff") is None, reason="ruff no está instalado en el entorno del proyecto")
def test_ruff_sin_avisos_en_app():
    # El ruff del propio entorno (no el primero del PATH, que puede ser de otro proyecto y de otra versión).
    r = subprocess.run([sys.executable, "-m", "ruff", "check", "app", "--output-format", "concise"], cwd=RAIZ,
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]
