"""Los datos no secretos de la e-firma, en una sola fuente: el registro de credenciales (06-12-2026, PENDIENTE 29).

D-16 (migración 258) llevó las credenciales de DocuSign y Adobe Sign al almacén común, pero el id de cuenta y las URL
base seguían en `app_settings` mientras la pantalla de credenciales tenía, sin uso, los mismos campos del registro
(`docusign.account_id`/`base_url`, `adobe_sign.base_url`). Ahora la e-firma los lee del registro
(`esign_service.SECRETOS_EN_EL_ALMACEN`) y las dos pantallas escriben en el mismo sitio.

| Origen (`app_settings`, empresa o global) | Destino (`integration_credentials`, misma empresa o global; en claro, no son secretos) |
|---|---|
| `esign.docusign_account_id` | `docusign` / `account_id` |
| `esign.docusign_base_url` | `docusign` / `base_url` |
| `esign.adobe_sign_base_url` | `adobe_sign` / `base_url` |

Gana el ajuste (era lo que la e-firma usaba); si la credencial ya tenía OTRO valor, ese se conserva cifrado e inerte en
`interno.heredado` / `integration_credentials:<proveedor>.<clave>` (nada se pierde; deshacer lo devuelve). Se comprueba
valor a valor antes de borrar los ajustes (`MigracionNoCuadra`). El modo demo (`esign.docusign_is_demo`) se queda en
`app_settings`: no está en el registro, no hay duplicado.

Deshacer: los valores del registro vuelven a `app_settings`, se borran las credenciales que creó o pisó esta migración
(marca `migracion_269`) y lo conservado vuelve a la credencial.

Compatible con SQLite y PostgreSQL; autónoma (no importa servicios; usa `app.core.encryption`, como la 258).
Idempotente. Cambia datos de sitio (alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md).

Revision ID: 269_datos_de_efirma_en_el_registro
Revises: 268_documentos_de_demanda_al_gestor
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "269_datos_de_efirma_en_el_registro"
down_revision = "268_documentos_de_demanda_al_gestor"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.269")

TABLA = "integration_credentials"
MARCA = "migracion_269"
HEREDADO = "interno.heredado"
#: Ajuste -> (proveedor, clave) del registro. Copia congelada de `esign_service.SECRETOS_EN_EL_ALMACEN`.
DATOS = {
    "esign.docusign_account_id": ("docusign", "account_id"),
    "esign.docusign_base_url": ("docusign", "base_url"),
    "esign.adobe_sign_base_url": ("adobe_sign", "base_url"),
}


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


def _cifrado():
    from app.core.encryption import decrypt_value, encrypt_value
    return decrypt_value, encrypt_value


def _claro(valor):
    """El valor en claro (un ajuste no secreto está en claro; `decrypt_value` deja igual lo que no va cifrado)."""
    if valor in (None, ""):
        return None
    decrypt_value, _e = _cifrado()
    try:
        return decrypt_value(valor) or None
    except Exception:  # noqa: BLE001 - un valor ilegible no se copia (se cuenta)
        return None


def _filas(bind, sql, **p):
    return [dict(r) for r in bind.execute(sa.text(sql), p).mappings().all()]


def _credencial(bind, proveedor, clave, org):
    filtro = "organization_id = :o" if org else "organization_id IS NULL"
    filas = _filas(bind, f"SELECT id, value, value_encrypted, updated_by FROM {TABLA} WHERE provider = :p "  # noqa: S608
                         f"AND key = :k AND conexion_id IS NULL AND {filtro}", p=proveedor, k=clave, o=org)
    return filas[0] if filas else None


def _valor(fila):
    if fila is None:
        return None
    return _claro(fila["value_encrypted"]) if fila.get("value_encrypted") else (fila.get("value") or None)


def _insertar(bind, *, org, proveedor, clave, claro, secreto):
    _d, encrypt_value = _cifrado()
    tabla = sa.table(TABLA, *[sa.column(c) for c in ("id", "organization_id", "provider", "key", "value",
                                                     "value_encrypted", "is_secret", "conexion_id", "updated_at",
                                                     "updated_by")])
    op.bulk_insert(tabla, [{"id": str(uuid.uuid4()), "organization_id": org, "provider": proveedor, "key": clave,
                            "value": None if secreto else claro,
                            "value_encrypted": encrypt_value(claro) if secreto else None, "is_secret": secreto,
                            "conexion_id": None, "updated_at": datetime.now(timezone.utc), "updated_by": MARCA}])


def _poner(bind, *, org, proveedor, clave, claro, secreto=False):
    _d, encrypt_value = _cifrado()
    actual = _credencial(bind, proveedor, clave, org)
    if actual is None:
        _insertar(bind, org=org, proveedor=proveedor, clave=clave, claro=claro, secreto=secreto)
        return
    bind.execute(sa.text(f"UPDATE {TABLA} SET value = :v, value_encrypted = :e, is_secret = :s, updated_by = :m "  # noqa: S608
                         "WHERE id = :i"),
                 {"v": None if secreto else claro, "e": encrypt_value(claro) if secreto else None, "s": secreto,
                  "m": MARCA, "i": actual["id"]})


def upgrade() -> None:
    bind = op.get_bind()
    tablas = set(sa.inspect(bind).get_table_names())
    if TABLA not in tablas or "app_settings" not in tablas:
        return
    esperadas, a_borrar, ilegibles = [], [], 0
    for ajuste, (proveedor, clave) in DATOS.items():
        for f in _filas(bind, "SELECT id, organization_id, value FROM app_settings WHERE key = :k", k=ajuste):
            a_borrar.append(f["id"])
            if f["value"] in (None, ""):
                continue
            claro = _claro(f["value"])
            if claro is None:
                ilegibles += 1
                a_borrar.pop()
                continue
            org = f["organization_id"]
            previo = _valor(_credencial(bind, proveedor, clave, org))
            if previo and previo != claro:
                nombre = f"integration_credentials:{proveedor}.{clave}"
                if _credencial(bind, HEREDADO, nombre, org) is None:
                    _insertar(bind, org=org, proveedor=HEREDADO, clave=nombre, claro=previo, secreto=True)
                esperadas.append((HEREDADO, nombre, org, previo))
            if previo != claro:
                _poner(bind, org=org, proveedor=proveedor, clave=clave, claro=claro)
            esperadas.append((proveedor, clave, org, claro))
    fallos = [(p, k, o) for p, k, o, v in esperadas if _valor(_credencial(bind, p, k, o)) != v]
    if fallos:
        raise MigracionNoCuadra(f"269: {len(fallos)} valores no cuadran (no se borra nada): {fallos[:10]}")
    for i in range(0, len(a_borrar), 500):
        bind.execute(sa.text("DELETE FROM app_settings WHERE id IN :ids").bindparams(
            sa.bindparam("ids", expanding=True)), {"ids": a_borrar[i:i + 500]})
    logger.info("269: %d datos de e-firma en el registro; %d ajustes borrados; %d ilegibles se quedan",
                len(esperadas), len(a_borrar), ilegibles)


def downgrade() -> None:
    bind = op.get_bind()
    tablas = set(sa.inspect(bind).get_table_names())
    if TABLA not in tablas or "app_settings" not in tablas:
        return
    for ajuste, (proveedor, clave) in DATOS.items():
        for f in _filas(bind, f"SELECT id, organization_id, value, value_encrypted, updated_by FROM {TABLA} "  # noqa: S608
                              "WHERE provider = :p AND key = :k AND conexion_id IS NULL", p=proveedor, k=clave):
            claro, org = _valor(f), f["organization_id"]
            if claro is None:
                continue
            filtro = "organization_id = :o" if org else "organization_id IS NULL"
            if not _filas(bind, f"SELECT id FROM app_settings WHERE key = :k AND {filtro}", k=ajuste, o=org):  # noqa: S608
                bind.execute(sa.text("INSERT INTO app_settings (id, organization_id, key, value, description) "
                                     "VALUES (:i, :o, :k, :v, :d)"),
                             {"i": str(uuid.uuid4()), "o": org, "k": ajuste, "v": claro,
                              "d": f"E-firma config: {ajuste}"})
            if f["updated_by"] == MARCA:
                heredado = _credencial(bind, HEREDADO, f"integration_credentials:{proveedor}.{clave}", org)
                if heredado is not None and heredado["updated_by"] == MARCA:
                    bind.execute(sa.text(f"UPDATE {TABLA} SET value = :v, value_encrypted = NULL, "  # noqa: S608
                                         "is_secret = :s, updated_by = NULL WHERE id = :i"),
                                 {"v": _valor(heredado), "s": False, "i": f["id"]})
                    bind.execute(sa.text(f"DELETE FROM {TABLA} WHERE id = :i"), {"i": heredado["id"]})  # noqa: S608
                else:
                    bind.execute(sa.text(f"DELETE FROM {TABLA} WHERE id = :i"), {"i": f["id"]})  # noqa: S608
    logger.info("269 (deshacer): datos de e-firma devueltos a app_settings")
