"""Firmas de versiones: obligatorias en producción, opcionales en desarrollo (30-11-2026).

Escritas sin ejecutar. Solo prueban las decisiones (entorno, firmantes, negativa) de `scripts/release.py`;
no tocan git ni crean etiquetas.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture()
def release(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("release_script", RAIZ / "scripts" / "release.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "RAIZ", tmp_path)  # .env aislado
    monkeypatch.setattr(mod, "FIRMANTES", tmp_path / "firmantes_permitidos")
    return mod


@pytest.mark.parametrize("valor", ["development", "dev", "local", "test", "testing", "demo", "DEV"])
def test_entornos_de_desarrollo_no_son_produccion(release, monkeypatch, valor):
    monkeypatch.setenv("ENVIRONMENT", valor)
    assert release.es_produccion() is False
    assert release.firmas_obligatorias() is False


@pytest.mark.parametrize("valor", ["production", "prod", "staging", "loquesea"])
def test_cualquier_otro_entorno_es_produccion(release, monkeypatch, valor):
    monkeypatch.setenv("ENVIRONMENT", valor)
    assert release.es_produccion() is True
    assert release.firmas_obligatorias() is True


def test_sin_entorno_es_produccion_como_setup_sh(release, monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    assert release.entorno_actual() == "production"
    assert release.es_produccion() is True


def test_el_entorno_se_lee_de_dot_env(release, monkeypatch, tmp_path):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    (tmp_path / ".env").write_text('ENVIRONMENT="development"\n', encoding="utf-8")
    assert release.entorno_actual() == "development"
    assert release.es_produccion() is False


def test_exigir_firmas_obliga_tambien_en_desarrollo(release, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    assert release.firmas_obligatorias(True) is True


def test_firmantes_solo_comentarios_no_cuentan(release, tmp_path):
    (tmp_path / "firmantes_permitidos").write_text(
        "# ejemplo\n# a@b.com ssh-ed25519 AAAA x\n\n", encoding="utf-8")
    assert release.firmantes_reales() == []


def test_firmante_real_se_reconoce(release, tmp_path):
    (tmp_path / "firmantes_permitidos").write_text(
        "# c\nrevisora@empresa.com ssh-ed25519 AAAAC3Nza revisora\n", encoding="utf-8")
    assert len(release.firmantes_reales()) == 1


def test_produccion_se_niega_sin_firmantes(release, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(release, "hay_clave_de_firma", lambda: True)
    (tmp_path / "firmantes_permitidos").write_text("# nada\n", encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        release.exigir_requisitos_de_firma(True, "publicar")
    assert e.value.code == 2
    err = capsys.readouterr().err
    assert "firmantes_permitidos" in err and "producción" in err


def test_produccion_se_niega_sin_clave(release, monkeypatch, tmp_path):
    monkeypatch.setattr(release, "hay_clave_de_firma", lambda: False)
    (tmp_path / "firmantes_permitidos").write_text("a@b.com ssh-ed25519 AAAA x\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        release.exigir_requisitos_de_firma(True, "revisar")


def test_desarrollo_solo_avisa(release, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(release, "hay_clave_de_firma", lambda: False)
    (tmp_path / "firmantes_permitidos").write_text("# nada\n", encoding="utf-8")
    assert release.exigir_requisitos_de_firma(False, "publicar") is False
    assert "AVISO" in capsys.readouterr().out


def test_con_clave_y_firmantes_se_puede_firmar(release, monkeypatch, tmp_path):
    monkeypatch.setattr(release, "hay_clave_de_firma", lambda: True)
    (tmp_path / "firmantes_permitidos").write_text("a@b.com ssh-ed25519 AAAA x\n", encoding="utf-8")
    assert release.exigir_requisitos_de_firma(True, "publicar") is True


def test_verificacion_usa_el_fichero_de_firmantes(release, monkeypatch):
    llamadas = []
    monkeypatch.setattr(release, "git_rc", lambda *a: (llamadas.append(a) or (0, "", "")))
    release._git_verificar("tag", "-v", "v1.0.0")
    assert any(str(release.FIRMANTES) in x for x in llamadas[0]) and "gpg.format=ssh" in llamadas[0]
