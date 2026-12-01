"""Secretos de una conexión borrada: fuera del almacén común (D-16 resto completo, 01-12-2026).

Desde las migraciones 253 y 258 los secretos de cada conexión (una fila de `integration_configs`,
`sd_jira_configs`, `collaboration_integrations`, `integration_instances`, `sw_config`,
`ai_providers`, `sso_configs`, `webhooks`, `cmdb_discovery_providers` o de los ajustes JSON de
`app_settings`) viven en `integration_credentials` con `conexion_id` = id de la fila. Medido: al
borrar la fila (borrado físico, también en cascada) sus secretos se quedaban huérfanos y seguían
cifrados en la base: minimización (RGPD art. 5.1.c) y superficie de ataque.

Los servicios que borran una conexión llaman a `borrar_secretos_de_conexion` (con su auditoría).
Esto es la red: tras el borrado físico de cualquiera de esas filas por el ORM, borra en la misma
transacción lo que quede con ese `conexion_id` y ese proveedor. Si la transacción se deshace, no
se borra nada. No importa servicios (un modelo no lo hace; ver `adjuntos_de_modulo`); lo registra
`app/models/__init__.py` con todos los modelos cargados.
"""
from __future__ import annotations

import logging

import sqlalchemy as sa
from sqlalchemy import event

log = logging.getLogger(__name__)

#: (módulo, clase) -> proveedores de sus secretos en el almacén (los de
#: `integration_credentials_service.PROVEEDORES_DE_CONEXION`; aquí sin importar el servicio).
MODELOS = {
    ("app.models.cab", "IntegrationConfig"): ("conexion.integracion",),
    ("app.models.jira_integration", "JiraConfig"): ("conexion.jira",),
    ("app.models.collaboration", "CollaborationIntegration"): ("conexion.colaboracion",),
    ("app.models.marketplace", "IntegrationInstance"): ("conexion.marketplace",),
    ("app.models.cmdb_software", "SoftwareConfig"): ("conexion.cmdb_software",),
    ("app.models.ai_providers", "AIProvider"): ("conexion.ia",),
    ("app.models.enterprise", "SSOConfig"): ("conexion.sso",),
    ("app.models.enterprise", "Webhook"): ("conexion.webhook",),
    ("app.models.cmdb", "CMDBDiscoveryProvider"): ("conexion.cmdb_discovery",),
    ("app.models.settings", "AppSetting"): ("ajuste.bi_etl", "ajuste.bi_o365", "ajuste.reuniones"),
}

_CREDENCIALES = sa.table("integration_credentials", sa.column("provider", sa.String),
                         sa.column("conexion_id", sa.String))


def _al_borrar(proveedores):
    def _borrar(mapper, connection, target) -> None:
        ident = getattr(target, "id", None)
        if not ident:
            return
        hecho = connection.execute(
            sa.delete(_CREDENCIALES).where(_CREDENCIALES.c.conexion_id == str(ident),
                                           _CREDENCIALES.c.provider.in_(proveedores)))
        if hecho.rowcount:
            log.info("secretos de conexión: %d borrados con su fila (%s)", hecho.rowcount, mapper.class_.__name__)
    return _borrar


_OYENTES: dict = {}


def registrar() -> None:
    import importlib
    for (modulo, clase), proveedores in MODELOS.items():
        modelo = getattr(importlib.import_module(modulo), clase)
        oyente = _OYENTES.setdefault((modulo, clase), _al_borrar(proveedores))
        if not event.contains(modelo, "after_delete", oyente):
            event.listen(modelo, "after_delete", oyente)
