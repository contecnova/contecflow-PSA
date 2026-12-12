"""Librerías pesadas opcionales: saber si están sin importarlas (PENDIENTE 72, segunda parte).

Medido el 12-12-2026 con ``python -X importtime -c "import app.main"``: comprobar «¿está sklearn / prophet /
statsmodels?» con ``try: import ...`` arrastraba sklearn, scipy, prophet, pandas, matplotlib y statsmodels en CADA
worker de la API al arrancar (≈9 s de importación y su memoria residente), aunque solo los usan el entrenamiento del
modelo de sobrecostes y dos métodos opcionales de la analítica.

``instalado()`` responde con ``importlib.util.find_spec`` (mira el disco, no ejecuta el paquete) y ``modulo()`` lo
importa la primera vez que de verdad hace falta. Si el paquete existe pero no se puede importar (instalación rota),
``modulo()`` devuelve ``None`` y quien llama sigue con su alternativa, como antes hacía el ``except ImportError``.
"""
from __future__ import annotations

import importlib
import importlib.util
import logging
from functools import lru_cache
from types import ModuleType
from typing import Optional

logger = logging.getLogger("contecflow.perezoso")


@lru_cache(maxsize=None)
def instalado(*paquetes: str) -> bool:
    """True si todos los paquetes de primer nivel están instalados (sin importarlos)."""
    try:
        return all(importlib.util.find_spec(p) is not None for p in paquetes)
    except (ImportError, ValueError):
        return False


@lru_cache(maxsize=None)
def modulo(nombre: str) -> Optional[ModuleType]:
    """El módulo importado la primera vez que se pide; ``None`` si no se puede importar."""
    try:
        return importlib.import_module(nombre)
    except ImportError:
        logger.warning("No se pudo importar %s; se usa la alternativa", nombre, exc_info=True)
        return None
