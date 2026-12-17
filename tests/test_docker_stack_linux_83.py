"""Arranque en un Linux recién instalado (PENDIENTE 83, 17-12-2026).

Al instalar Docker, la persona entra en el grupo `docker`, pero la sesión abierta no lo nota hasta cerrarla. El
lanzador sigue solo con `sg docker` en vez de pedir que se repita la orden. Se comprueba sin Linux: se simula el
sistema y se mira qué orden se relanza.
"""
from __future__ import annotations

import subprocess
import sys
import types

import pytest

from scripts import docker_stack as ds


class _Relevo(Exception):
    """`os.execvp` no vuelve nunca: aquí se corta igual."""


@pytest.fixture
def linux(monkeypatch):
    """Linux con Docker en marcha, sin permiso en esta sesión. Devuelve los miembros del grupo y lo relanzado."""
    miembros: list[str] = ["ana"]
    relanzado: list[list[str]] = []

    def _exec(_fichero, argumentos):
        relanzado.append(argumentos)
        raise _Relevo

    monkeypatch.setitem(sys.modules, "pwd", types.SimpleNamespace(getpwuid=lambda _u: types.SimpleNamespace(pw_name="ana")))
    monkeypatch.setitem(sys.modules, "grp", types.SimpleNamespace(getgrnam=lambda _g: types.SimpleNamespace(gr_mem=miembros)))
    monkeypatch.setattr(ds.platform, "system", lambda: "Linux")
    monkeypatch.setattr(ds.os, "geteuid", lambda: 1000, raising=False)
    monkeypatch.setattr(ds.os, "execvp", _exec)
    monkeypatch.setattr(ds.shutil, "which", lambda nombre: f"/usr/bin/{nombre}")
    monkeypatch.setattr(ds.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(
        a, 1, "", "permission denied while trying to connect to the Docker daemon socket"))
    # setenv + delenv: así monkeypatch también retira la marca que deja el propio lanzador.
    monkeypatch.setenv("CONTECFLOW_CON_GRUPO_DOCKER", "x")
    monkeypatch.delenv("CONTECFLOW_CON_GRUPO_DOCKER")
    monkeypatch.setattr(ds.sys, "argv", ["scripts/docker_stack.py", "demo"])
    return types.SimpleNamespace(miembros=miembros, relanzado=relanzado)


def test_sigue_con_la_misma_orden_y_el_grupo_activado(linux):
    with pytest.raises(_Relevo):
        ds.asegurar_docker()
    assert linux.relanzado[0][:3] == ["sg", "docker", "-c"]
    assert linux.relanzado[0][3].endswith("scripts/docker_stack.py demo")


def test_no_se_relanza_dos_veces(linux, monkeypatch, capsys):
    monkeypatch.setenv("CONTECFLOW_CON_GRUPO_DOCKER", "1")
    with pytest.raises(SystemExit):
        ds.asegurar_docker()
    assert not linux.relanzado
    salida = capsys.readouterr()
    assert "Cierra la sesión" in salida.out + salida.err


def test_sin_grupo_dice_que_orden_lo_arregla(linux, capsys):
    linux.miembros.clear()
    with pytest.raises(SystemExit):
        ds.asegurar_docker()
    assert not linux.relanzado
    salida = capsys.readouterr()
    assert "usermod -aG docker" in salida.out + salida.err


@pytest.mark.parametrize(("plataforma", "esperado"), [("win32", "setup.bat demo"), ("linux", "./setup.sh demo"),
                                                      ("darwin", "./setup.sh demo")])
def test_las_ordenes_se_escriben_como_en_cada_sistema(monkeypatch, plataforma, esperado):
    monkeypatch.setattr(ds.sys, "platform", plataforma)
    assert ds.orden("demo") == esperado
