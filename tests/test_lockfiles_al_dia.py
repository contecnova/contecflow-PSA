"""Vigilante de los lockfiles de Python (PENDIENTE 9, 04-12-2026).

Cada `requirements*.txt` tiene su `requirements*.lock` con hashes y las mismas versiones fijadas; Docker y los
lanzadores instalan con `--require-hashes` desde el lock. Si alguien cambia un pin del `.txt` sin regenerar el lock
(`python scripts/bloquear_dependencias.py`), esto falla. Sin red.
"""
from __future__ import annotations

import importlib.util
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location("bloquear_dependencias", RAIZ / "scripts/bloquear_dependencias.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_cada_txt_casa_con_su_lock():
    assert _script().comprobar() == []


def test_docker_y_lanzadores_instalan_desde_el_lock_con_hashes():
    docker = (RAIZ / "deploy/Dockerfile.backend").read_text(encoding="utf-8")
    assert "--require-hashes -r requirements.lock" in docker
    assert "-r requirements.txt" not in docker
    for lanzador in ("setup.sh", "setup.bat"):
        texto = (RAIZ / lanzador).read_text(encoding="utf-8")
        assert "--require-hashes -r requirements.lock" in texto, lanzador
        assert "-r requirements.txt" not in texto, lanzador


def test_los_lockfiles_no_contienen_rutas_locales():
    for lock in RAIZ.glob("requirements*.lock"):
        texto = lock.read_text(encoding="utf-8")
        assert "Temp" not in texto and ":\\" not in texto and ":/Users" not in texto, lock.name
