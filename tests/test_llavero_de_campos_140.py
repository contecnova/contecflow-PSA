"""PENDIENTE 140: el cifrado de campos tiene su propio llavero, independiente de SECRET_KEY."""
import base64
import os

from app.core import encryption as cifrado
from app.core.config import settings


def _clave() -> str:
    return base64.b64encode(os.urandom(32)).decode()


def test_con_llavero_cifra_en_v3_y_no_depende_de_secret_key(monkeypatch):
    monkeypatch.setattr(settings, "KMS_PROVIDER", "")
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEYS", _clave())
    valor = cifrado.encrypt_value("secreto")
    assert valor.startswith("v3:") and cifrado.esta_cifrado(valor)
    monkeypatch.setattr(settings, "SECRET_KEY", "otra-" + "x" * 40)          # cambiar SECRET_KEY no afecta
    monkeypatch.setattr(settings, "SECRET_KEY_PREVIOUS", "")
    assert cifrado.decrypt_value(valor) == "secreto"


def test_lo_anterior_se_sigue_leyendo_y_se_marca_para_recifrar(monkeypatch):
    monkeypatch.setattr(settings, "KMS_PROVIDER", "")
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEYS", "")
    viejo = cifrado.encrypt_value("antiguo")
    assert viejo.startswith("v2:") and not cifrado.necesita_recifrar(viejo)   # sin llavero no hay a dónde pasar
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEYS", _clave())
    assert cifrado.decrypt_value(viejo) == "antiguo"
    assert cifrado.necesita_recifrar(viejo)
    assert not cifrado.necesita_recifrar(cifrado.encrypt_value("nuevo"))


def test_rotar_el_llavero(monkeypatch):
    monkeypatch.setattr(settings, "KMS_PROVIDER", "")
    vieja, nueva = _clave(), _clave()
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEYS", vieja)
    con_vieja = cifrado.encrypt_value("dato")
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEYS", f"{nueva},{vieja}")
    assert cifrado.decrypt_value(con_vieja) == "dato"
    assert cifrado.necesita_recifrar(con_vieja)
    monkeypatch.setattr(settings, "FIELD_ENCRYPTION_KEYS", nueva)               # sin la vieja: ilegible, nunca otro
    assert cifrado.decrypt_value(con_vieja) is None


def test_un_solo_sitio_enumera_los_prefijos():
    from app.db import texto_cifrado
    from app.services import key_management
    assert texto_cifrado._PREFIJOS is cifrado.PREFIJOS_CIFRADOS
    assert key_management._PREFIJOS_CIFRADOS is cifrado.PREFIJOS_CIFRADOS
    assert "v3:" in cifrado.PREFIJOS_CIFRADOS
