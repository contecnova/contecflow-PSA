"""Medir el almacén local no hace esperar a quien sube (15-12-2026: una subida tardó 51 s recorriendo `uploads/`)."""
import threading
import time
from pathlib import Path

import pytest

from app.core.errores import ErrorDeDominio
from app.services import almacen_local


@pytest.fixture
def almacen(monkeypatch):
    """El módulo sin medida previa y con una cuota de 1 MB."""
    monkeypatch.setattr(almacen_local, "_cache", {"bytes": None, "caduca": 0.0, "durante": 0})
    monkeypatch.setattr(almacen_local, "_medida", threading.Event())
    monkeypatch.setattr(almacen_local, "_hilo", None)
    monkeypatch.setattr(almacen_local, "_ESPERA_PRIMERA_S", 0.2)
    monkeypatch.setattr(almacen_local.settings, "ALMACEN_LOCAL_CUOTA_MB", 1)
    yield almacen_local
    if almacen_local._hilo is not None:
        almacen_local._hilo.join(5)


def test_un_recorrido_lento_no_retiene_la_subida_y_luego_cuenta(almacen, monkeypatch):
    acabar = threading.Event()
    veces = []

    def lento():
        veces.append(1)
        acabar.wait(5)
        return 1024 * 1024

    monkeypatch.setattr(almacen, "_medir", lento)
    inicio = time.monotonic()
    almacen.comprobar(1024, "nota.txt")          # sin medida todavía: entra
    almacen.sumar(1024)
    almacen.comprobar(1024, "nota.txt")
    assert time.monotonic() - inicio < 2
    assert veces == [1], "dos recorridos a la vez"
    assert almacen.uso_bytes() is None

    acabar.set()
    almacen._hilo.join(5)
    assert almacen.uso_bytes() == 1024 * 1024 + 1024   # lo escrito mientras se medía no se pierde
    with pytest.raises(ErrorDeDominio) as e:
        almacen.comprobar(1024, "nota.txt")
    assert e.value.code == "almacen_local_lleno"
    assert veces == [1], "la medida reciente se reutiliza"


def test_la_carpeta_sale_del_ajuste():
    from app.core.config import settings
    from app.services import s3_service
    from app.services.reuniones import almacen as reuniones
    raiz = Path(s3_service.__file__).resolve().parents[2] / settings.UPLOAD_DIR
    assert s3_service._LOCAL_UPLOAD_ROOT == raiz
    assert reuniones.RAIZ == raiz / "reuniones"
