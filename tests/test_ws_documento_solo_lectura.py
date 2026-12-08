"""PENDIENTE 2 (04-12-2026): en `/ws/doc` quien solo puede leer no reenvía cambios a los demás.

Antes `_bucle_de_documento` reenviaba cualquier `update`: un lector editaba el documento de los demás.
"""
import asyncio
import json

from fastapi import WebSocketDisconnect

from app.api.v1.endpoints import ws


class _Socket:
    def __init__(self, mensajes):
        self._mensajes = list(mensajes)
        self.enviados = []

    async def receive_text(self):
        if not self._mensajes:
            raise WebSocketDisconnect()
        return self._mensajes.pop(0)

    async def send_text(self, texto):
        self.enviados.append(texto)

    async def close(self, code=None, reason=None):
        pass


def _reenviados(monkeypatch, puede_editar):
    reenviados = []

    async def _broadcast(sala, msg, exclude=None):
        reenviados.append(msg["type"])

    monkeypatch.setattr(ws, "_broadcast_doc", _broadcast)
    sock = _Socket([json.dumps({"type": "update", "data": "x"}), json.dumps({"type": "awareness", "data": "y"})])
    asyncio.run(ws._bucle_de_documento(sock, "doc-1", "u-1", puede_editar))
    return reenviados


def test_el_lector_solo_comparte_el_cursor(monkeypatch):
    assert _reenviados(monkeypatch, False) == ["awareness"]


def test_el_editor_reenvia_sus_cambios(monkeypatch):
    assert _reenviados(monkeypatch, True) == ["update", "awareness"]
