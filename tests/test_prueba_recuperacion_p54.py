"""Lógica de la prueba de recuperación (PENDIENTE 54) sin Docker: acta, objetivos y selección de copia.

La prueba real (copia, borrado y restauración con PostgreSQL y volúmenes) está en
tests/docker/test_recuperacion_dr_docker.py.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import prueba_recuperacion as dr  # noqa: E402


def _comprobaciones(**cambios):
    base = {"alembic": {"ok": True}, "tablas": {"ok": True, "total": 3, "con_filas": 2, "filas": 9},
            "ficheros": {"ficheros.tar.gz": {"ok": True, "copia": [1, 2], "restaurados": [1, 2]}},
            "cadena_auditoria": {"ok": True, "verificada": True, "empresas": 1, "filas": 5, "empresas_rotas": 0}}
    base.update(cambios)
    return base


def test_todo_cuadra_exige_cada_comprobacion():
    assert dr._todo_cuadra(_comprobaciones())
    assert not dr._todo_cuadra(_comprobaciones(alembic={"ok": False}))
    assert not dr._todo_cuadra(_comprobaciones(ficheros={"f": {"ok": False}}))
    assert not dr._todo_cuadra(_comprobaciones(cadena_auditoria={"ok": False}))
    sin_cadena = _comprobaciones()
    del sin_cadena["cadena_auditoria"]
    assert dr._todo_cuadra(sin_cadena)


def test_objetivos_salen_del_entorno(monkeypatch):
    monkeypatch.setenv("DR_RTO_OBJETIVO_MIN", "15")
    assert dr.ajuste("DR_RTO_OBJETIVO_MIN") == "15"
    monkeypatch.delenv("DR_RPO_OBJETIVO_HORAS", raising=False)
    assert dr.ajuste("DR_RPO_OBJETIVO_HORAS", dr.Env(Path("/no/existe"))) == dr.AJUSTES["DR_RPO_OBJETIVO_HORAS"]


def test_valores_de_partida_iguales_que_env_example():
    texto = (Path(__file__).resolve().parents[1] / ".env.example").read_text(encoding="utf-8")
    for clave, valor in dr.AJUSTES.items():
        assert f"{clave}={valor}" in texto, clave


def test_fecha_de_la_copia_y_rpo():
    assert dr.fecha_de_la_copia({"fecha": "20261209-101500"}) == datetime(2026, 12, 9, 10, 15)
    with pytest.raises(dr.ErrorDePrueba):
        dr.fecha_de_la_copia({"fecha": "ayer"})


def test_copia_mas_reciente_ignora_las_previas(tmp_path):
    for nombre in ("contecflow-docker-20261201-000000", "contecflow-docker-20261208-000000",
                   "contecflow-docker-20261209-000000-antes-de-restaurar"):
        (tmp_path / nombre).mkdir()
    assert dr.copia_mas_reciente(tmp_path).name == "contecflow-docker-20261208-000000"
    with pytest.raises(dr.ErrorDePrueba):
        dr.copia_mas_reciente(tmp_path / "vacia")


def test_acta_con_huella_y_sin_identificadores(tmp_path):
    acta = {"fecha": "2026-12-09T12:00:00", "copia": "contecflow-docker-20261209-110000",
            "manifiesto": {"alembic": "300_x"}, "resultado": "apto",
            "rto": {"medido_min": 1.2, "objetivo_min": 60.0, "cumple": True},
            "rpo": {"medido_h": 1.0, "objetivo_h": 24.0, "cumple": True},
            "pasos": {"verificar_s": 0.1, "base_s": 3.0}, "comprobaciones": _comprobaciones(),
            "filas_por_tabla": {"audit_logs": 5}}
    ruta = dr.guardar_acta(acta, tmp_path)
    texto = ruta.read_text(encoding="utf-8")
    assert "**Resultado: APTO**" in texto and "RTO medido: 1.2 min" in texto
    assert "SHA-256 del JSON" in texto
    assert ruta.with_suffix(".json").exists()
