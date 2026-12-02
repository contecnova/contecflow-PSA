"""Valores de `ENVIRONMENT`: los que se admiten y los seguros para borrar datos.

Solo datos, sin dependencias (ni siquiera os/sys): la usan `Settings` (app/core/config.py),
`app/core/entorno.py` (la puerta de las operaciones que borran datos) y los scripts de
setup.bat y setup.sh (`preparar_local.py`, `docker_stack.py`, `release.py`). Vivía en
`entorno.py`, que necesita `Settings` y `Settings` la necesitaba a ella: el ciclo se rompe
sacando las tablas aquí (auditoría 2026-11 de arquitectura, #43; 01-12-2026).
"""
from __future__ import annotations

ENTORNOS_SEGUROS = frozenset({"development", "dev", "local", "test", "testing", "demo"})

# Valores de ENVIRONMENT que se admiten y su valor canónico. Fuente única (01-12-2026): la usan
# `Settings` (app/core/config.py) y `scripts/preparar_local.py` (setup.bat y setup.sh), que antes
# llevaban cada uno su lista escrita a mano.
ALIAS_DE_ENTORNO: dict[str, str] = {
    "development": "development", "dev": "development", "local": "development",
    "demo": "development",
    "test": "test", "testing": "test",
    "staging": "staging", "stage": "staging", "pre": "staging", "preprod": "staging",
    "production": "production", "prod": "production", "prd": "production",
}
