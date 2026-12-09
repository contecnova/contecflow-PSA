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


# ── PENDIENTE 53: firma del manifiesto para las actualizaciones desde Configuración ──

def _clave_de_prueba(tmp_path) -> Path:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    ruta = tmp_path / "id_prueba"
    ruta.write_bytes(Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH, serialization.NoEncryption()))
    return ruta


def _config_git(release, monkeypatch, clave: Path) -> None:
    valores = {("config", "user.signingkey"): str(clave), ("config", "gpg.format"): "ssh"}
    monkeypatch.setattr(release, "git", lambda *a, comprobar=True: valores.get(a, ""))
    monkeypatch.setattr(release.shutil, "which", lambda _n: None)  # sin ssh-keygen: firma con cryptography


def test_publicar_firma_el_manifiesto_y_lo_verifica(release, monkeypatch, tmp_path):
    from app.services.actualizaciones import firma as fir
    clave = _clave_de_prueba(tmp_path)
    (tmp_path / "firmantes_permitidos").write_text(fir.linea_de_firmante("publica@contecflow.local", clave.read_bytes()) + "\n",
                                                   encoding="utf-8")
    _config_git(release, monkeypatch, clave)
    manifiesto = tmp_path / "MANIFIESTO.json"
    manifiesto.write_text('{"version": "v1.0.0"}\n', encoding="utf-8")
    assert release.firmar_manifiesto(manifiesto, True) is True
    firma = (tmp_path / "MANIFIESTO.json.sig").read_text(encoding="utf-8")
    assert fir.verificar(manifiesto.read_bytes(), firma, (tmp_path / "firmantes_permitidos").read_text()) == \
        "publica@contecflow.local"


def test_publicar_se_para_si_el_firmante_no_esta_permitido(release, monkeypatch, tmp_path, capsys):
    clave = _clave_de_prueba(tmp_path)
    (tmp_path / "firmantes_permitidos").write_text("# nadie\n", encoding="utf-8")
    _config_git(release, monkeypatch, clave)
    manifiesto = tmp_path / "MANIFIESTO.json"
    manifiesto.write_text("{}\n", encoding="utf-8")
    assert release.firmar_manifiesto(manifiesto, False) is False  # desarrollo: aviso y sin .sig
    assert not (tmp_path / "MANIFIESTO.json.sig").exists() and "AVISO" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        release.firmar_manifiesto(manifiesto, True)
