"""PENDIENTE 135 (22-12-2026): WebSocket de avisos con plazo de envío y suscriptor de Redis que se reinicia.

Sin red: sockets dobles y la escucha de Redis sustituida.
"""
from __future__ import annotations

import asyncio

import pytest

from app.services.ws_manager import ConnectionManager


class _WS:
    def __init__(self, tarda: float = 0.0, falla: bool = False) -> None:
        self.tarda, self.falla = tarda, falla
        self.recibido: list[str] = []
        self.cerrado = False

    async def send_text(self, texto: str) -> None:
        if self.falla:
            raise RuntimeError("roto")
        await asyncio.sleep(self.tarda)
        self.recibido.append(texto)

    async def close(self, code: int = 1000) -> None:
        self.cerrado = True


@pytest.fixture
def ajustes(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "WS_ENVIO_PLAZO_S", 0.05)
    monkeypatch.setattr(settings, "WS_SUSCRIPTOR_ESPERA_INICIAL_S", 1.0)
    monkeypatch.setattr(settings, "WS_SUSCRIPTOR_ESPERA_MAX_S", 3.0)
    return settings


def test_el_cliente_lento_se_desconecta_y_los_demas_reciben(ajustes):
    m = ConnectionManager()
    rapido, lento, roto = _WS(), _WS(tarda=1.0), _WS(falla=True)
    m.connections["u1"] = [rapido, lento, roto]

    async def _probar():
        inicio = asyncio.get_running_loop().time()
        await m.send_to_user("u1", {"tipo": "aviso"})
        return asyncio.get_running_loop().time() - inicio

    tardado = asyncio.run(_probar())
    assert rapido.recibido == ['{"tipo": "aviso"}']
    assert m.connections["u1"] == [rapido]
    assert lento.cerrado and roto.cerrado
    assert tardado < 0.5                      # no espera al lento (1 s), solo el plazo


def test_sin_sesiones_no_hace_nada(ajustes):
    m = ConnectionManager()
    asyncio.run(m.send_to_user("nadie", {"x": 1}))
    assert m.connections == {}


def test_el_suscriptor_se_reinicia_con_espera_creciente_acotada(ajustes, monkeypatch):
    m = ConnectionManager()
    m.connections["u1"] = [_WS()]
    esperas: list[float] = []
    intentos = {"n": 0}

    async def _dormir(s):
        esperas.append(s)

    async def _escuchar():
        intentos["n"] += 1
        if intentos["n"] == 4:                 # llega a suscribirse y luego se corta
            m._suscripcion_establecida = True
            raise ConnectionError("cortado")
        if intentos["n"] >= 6:
            m.connections.clear()              # sin sesiones: el suscriptor termina
        raise ConnectionError("redis caído")

    monkeypatch.setattr(m, "_escuchar_redis", _escuchar)
    monkeypatch.setattr("app.services.ws_manager.asyncio.sleep", _dormir)
    asyncio.run(m._redis_subscriber())
    # 1, 2, 3 (tope), tras suscribirse vuelve a 1, luego 2; el sexto intento sale sin sesiones.
    assert esperas == [1.0, 2.0, 3.0, 1.0, 2.0]
    assert m._redis_sub_task is None


def test_connect_rearranca_el_suscriptor_si_termino(ajustes, monkeypatch):
    import app.services.ws_manager as wsm
    monkeypatch.setattr(wsm, "_REDIS_URL", "redis://doble")
    m = ConnectionManager()
    arrancados = []

    async def _suscriptor():
        arrancados.append(1)

    monkeypatch.setattr(m, "_redis_subscriber", _suscriptor)

    class _Acepta(_WS):
        async def accept(self):
            return None

    async def _probar():
        await m.connect(_Acepta(), "u1")
        await asyncio.sleep(0)
        await m._redis_sub_task               # termina (como si Redis hubiera caído sin sesiones)
        await m.connect(_Acepta(), "u2")
        await asyncio.sleep(0)

    asyncio.run(_probar())
    assert len(arrancados) == 2
