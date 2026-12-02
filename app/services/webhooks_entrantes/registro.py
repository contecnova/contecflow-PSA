"""Registro de los procesadores de los webhooks entrantes (D-17): `@procesador("proveedor")`.

Vivía en `recepciones.py`; `procesadores.py` lo importaba de allí arriba y `recepciones.py` cargaba
`procesadores.py` dentro de una función, cerrando un ciclo (auditoría 2026-11 de arquitectura, #43;
01-12-2026). Aquí no depende de ninguno de los dos: `procesadores` registra y `recepciones` consulta.
"""
from __future__ import annotations

from typing import Callable

from sqlalchemy.orm import Session

from app.models.webhooks_entrantes import WebhookEntranteRecepcion

_PROCESADORES: dict[str, Callable[[Session, WebhookEntranteRecepcion], None]] = {}


def procesador(proveedor: str):
    """Registra la función que procesa (y reprocesa) las recepciones de `proveedor`."""
    def _registrar(funcion):
        _PROCESADORES[proveedor] = funcion
        return funcion
    return _registrar
