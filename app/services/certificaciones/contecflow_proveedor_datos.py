"""Datos del programa «contecflow como proveedor» (`app/data/certificaciones/contecflow_proveedor.yaml`).

Solo la lectura del fichero, sin dependencias de otros servicios: la usan `contecflow_proveedor.py` y
`catalogo.py` (para reservar la clave del marco SOC 1). Vivía en `contecflow_proveedor.py`, que importa
`catalogo`, y `catalogo` la importaba dentro de una función, cerrando un ciclo (auditoría 2026-11 de
arquitectura, #43; 01-12-2026).
"""
from __future__ import annotations

from pathlib import Path

import yaml

DATOS = Path(__file__).resolve().parents[2] / "data" / "certificaciones" / "contecflow_proveedor.yaml"


def datos() -> dict:
    with open(DATOS, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
