"""Los conectores del marketplace con código (09-12-2026, PENDIENTE 42). `slug -> módulo`."""
from __future__ import annotations

from importlib import import_module
from types import ModuleType

#: Slug del catálogo -> módulo de `proveedores/`. Salesforce tiene su propio servicio
#: (`app/services/salesforce_service.py`), con entrada, salida y bidireccional.
SLUGS = ("sap_s4", "netsuite", "workday", "bamboohr", "greenhouse", "azure_devops", "google_workspace")


def modulo(slug: str) -> ModuleType:
    if slug not in SLUGS:
        raise KeyError(slug)
    return import_module(f"app.services.conectores_marketplace.proveedores.{slug}")
