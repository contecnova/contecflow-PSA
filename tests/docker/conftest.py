"""Emuladores de integraciones (PENDIENTE 47, docs/DECISIONES.md §8).

Cada test de esta carpeta va marcado `docker` y se salta solo si su emulador no escucha:
`pytest -m docker tests/docker` tras `docker compose -f tests/docker/docker-compose.yml up -d`.
Guía: tests/docker/README.md. Los puertos son los del compose (solo 127.0.0.1).
"""
from __future__ import annotations

import socket
import time
from pathlib import Path

import pytest

CARPETA = Path(__file__).parent

PUERTOS = {
    "alertmanager": 19093,
    "greenmail": 13993,
    "openssh": 12222,
    "k3s": 16443,
    "whisper": 18000,
    "vcsim": 18989,
}


def escucha(puerto: int, host: str = "127.0.0.1", espera: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, puerto), timeout=espera):
            return True
    except OSError:
        return False


def exigir(servicio: str, plazo: float = 0.0) -> int:
    """El puerto del emulador; salta el test si no escucha en `plazo` segundos."""
    puerto = PUERTOS[servicio]
    fin = time.monotonic() + plazo
    while not escucha(puerto):
        if time.monotonic() >= fin:
            pytest.skip(f"emulador «{servicio}» no levantado (tests/docker/README.md)")
        time.sleep(1)
    return puerto


def pytest_collection_modifyitems(items):
    for item in items:
        if CARPETA in Path(str(item.fspath)).parents:
            item.add_marker(pytest.mark.docker)
