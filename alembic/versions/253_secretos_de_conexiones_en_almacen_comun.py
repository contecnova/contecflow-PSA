"""Secretos de las integraciones con varias conexiones, al almacén cifrado común (01-12-2026, D-16 resto).

`integration_credentials` era una fila por (empresa, proveedor, campo). Las integraciones que admiten
VARIAS conexiones por empresa guardaban sus secretos en su propia tabla. Aquí:

1. `integration_credentials` gana `conexion_id` (NULL = credencial de la empresa, como hasta ahora;
   con valor = secreto de UNA conexión: el id de su fila). La única `uq_integration_credential`
   (empresa, proveedor, campo) pasa a índice único parcial de las filas de empresa
   (`conexion_id IS NULL`) y se añade `uq_integration_credential_conexion` (proveedor, campo,
   conexión) para las de conexión.
2. Se copian los secretos (descifrados con la clave actual y vueltos a cifrar con `encrypt_value`, el
   formato del almacén común):

| Origen | Destino (`provider` / `key`, `conexion_id` = id de la fila) |
|---|---|
| `integration_configs.access_token`, `refresh_token` | `conexion.integracion` / `access_token`, `refresh_token` |
| cadenas con nombre sensible de `integration_configs.config` (`secret_utils`: secret, token, password, api_key, webhook, client_secret), en cualquier nivel | `conexion.integracion` / `config.<ruta>`; `config` se queda sin ellas |
| `sd_jira_configs.jira_api_token_enc` | `conexion.jira` / `api_token` |
| `collaboration_integrations.access_token_enc`, `refresh_token_enc` (cifrado propio MultiFernet) | `conexion.colaboracion` / `access_token`, `refresh_token` |
| `integration_instances.encrypted_config` | `conexion.marketplace` / `config` |
| `sw_config.nvd_api_key`, `ghsa_token` | `conexion.cmdb_software` / `nvd_api_key`, `ghsa_token` |

Comprobación valor a valor: lo descifrado del destino es igual a lo descifrado del origen. Un valor de
origen que ya NO se puede descifrar con ninguna clave (la aplicación lo leía como vacío) no se copia y
se cuenta en el log: el comportamiento es el mismo. Si algo no cuadra, para (`MigracionNoCuadra`) y
**no borra nada**. Solo entonces quita las columnas de origen y deja `config` sin secretos.

GRC: misma clave y rotación (`key_management` recifra `integration_credentials.value_encrypted`), la
auditoría de cada cambio posterior es la común (`record_change`, scope «integration»). Sin datos
personales nuevos; sin retención propia (la credencial vive lo que vive su conexión).

Deshacer real: repone las columnas, devuelve cada secreto a su sitio (cifrado como lo guardaba cada
tabla: `encrypt_value`, o el MultiFernet propio en colaboración; los de `config`, cifrados dentro del
JSON como `encrypt_config_secrets`), comprueba, borra las filas de conexión y vuelve a la única
`uq_integration_credential` sin `conexion_id`.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación; usa `app.core.encryption`,
el cifrado común). Idempotente. Destructiva (alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md B.2).

Revision ID: 253_secretos_de_conexiones_en_almacen_comun
Revises: 252_bandeja_comun_de_avisos
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import re
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "253_secretos_de_conexiones_en_almacen_comun"
down_revision = "252_bandeja_comun_de_avisos"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.253")

TABLA = "integration_credentials"
_SENSIBLES = ("secret", "token", "password", "api_key", "webhook", "client_secret")   # = app.core.secret_utils

#: (tabla, columnas, proveedor, clave en el almacén por columna, cifrado del origen)
ORIGENES = (
    ("integration_configs", ("access_token", "refresh_token"), "conexion.integracion",
     {"access_token": "access_token", "refresh_token": "refresh_token"}, "comun"),
    ("sd_jira_configs", ("jira_api_token_enc",), "conexion.jira", {"jira_api_token_enc": "api_token"}, "comun"),
    ("collaboration_integrations", ("access_token_enc", "refresh_token_enc"), "conexion.colaboracion",
     {"access_token_enc": "access_token", "refresh_token_enc": "refresh_token"}, "colab"),
    ("integration_instances", ("encrypted_config",), "conexion.marketplace", {"encrypted_config": "config"}, "comun"),
    ("sw_config", ("nvd_api_key", "ghsa_token"), "conexion.cmdb_software",
     {"nvd_api_key": "nvd_api_key", "ghsa_token": "ghsa_token"}, "comun"),
)


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _cifrado():
    from app.core.encryption import claves_secretas, decrypt_value, encrypt_value
    return claves_secretas, decrypt_value, encrypt_value


def _fernet_colab():
    """El MultiFernet de las integraciones del chat (copia de `collaboration._integrations._fernet`)."""
    from cryptography.fernet import Fernet, MultiFernet
    claves_secretas, _d, _e = _cifrado()
    return MultiFernet([
        Fernet(base64.urlsafe_b64encode(hashlib.sha256(c.encode() + b"|collab-integrations").digest()))
        for c in claves_secretas()
    ])


def _claro(valor, esquema):
    """Texto en claro del valor de origen; None si no se puede descifrar (la app lo leía vacío)."""
    if valor in (None, ""):
        return None
    if esquema == "colab":
        try:
            return _fernet_colab().decrypt(str(valor).encode()).decode()
        except Exception:  # noqa: BLE001
            return None
    _c, decrypt_value, _e = _cifrado()
    return decrypt_value(str(valor))


def _sensible(clave) -> bool:
    k = (str(clave) or "").lower()
    return any(h in k for h in _SENSIBLES)


def _rutas(valor, prefijo=""):
    salida = []
    if isinstance(valor, dict):
        for k, v in valor.items():
            ruta = f"{prefijo}.{k}" if prefijo else str(k)
            if isinstance(v, str) and v and _sensible(k):
                salida.append((ruta, v))
            else:
                salida += _rutas(v, ruta)
    elif isinstance(valor, list):
        for i, v in enumerate(valor):
            salida += _rutas(v, f"{prefijo}[{i}]")
    return salida


def _sin_secretos(valor):
    if isinstance(valor, dict):
        return {k: _sin_secretos(v) for k, v in valor.items() if not (isinstance(v, str) and v and _sensible(k))}
    if isinstance(valor, list):
        return [_sin_secretos(v) for v in valor]
    return valor


def _poner(destino, ruta, valor):
    partes = [p for p in re.split(r"\.|(\[\d+\])", ruta) if p]
    actual = destino
    for i, parte in enumerate(partes):
        ultimo = i == len(partes) - 1
        if parte.startswith("["):
            indice = int(parte[1:-1])
            if not isinstance(actual, list) or indice >= len(actual):
                return
            if ultimo:
                actual[indice] = valor
            else:
                actual = actual[indice]
        else:
            if not isinstance(actual, dict):
                return
            if ultimo:
                actual[parte] = valor
            else:
                actual = actual.setdefault(parte, {})


def _filas(bind, sql, **p):
    return [dict(r) for r in bind.execute(sa.text(sql), p).mappings().all()]


def _credenciales():
    return sa.table(TABLA, sa.column("id", sa.String), sa.column("organization_id", sa.String),
                    sa.column("provider", sa.String), sa.column("key", sa.String), sa.column("value", sa.Text),
                    sa.column("value_encrypted", sa.Text), sa.column("is_secret", sa.Boolean),
                    sa.column("conexion_id", sa.String), sa.column("updated_at", sa.DateTime(timezone=True)),
                    sa.column("updated_by", sa.String))


# ── Esquema del almacén ───────────────────────────────────────────────────────

def _almacen_con_conexion(bind) -> None:
    cols = _columnas(bind, TABLA)
    uniques = {u["name"] for u in sa.inspect(bind).get_unique_constraints(TABLA)}
    indices = {i["name"] for i in sa.inspect(bind).get_indexes(TABLA)}
    with op.batch_alter_table(TABLA) as batch:
        if "conexion_id" not in cols:
            batch.add_column(sa.Column("conexion_id", sa.String(36), nullable=True))
            batch.create_index("ix_integration_credentials_conexion_id", ["conexion_id"])
        if "uq_integration_credential" in uniques:
            batch.drop_constraint("uq_integration_credential", type_="unique")
    if "uq_integration_credential" in indices and "uq_integration_credential" not in uniques:
        op.drop_index("uq_integration_credential", table_name=TABLA)
    op.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS uq_integration_credential ON {TABLA} "
               "(organization_id, provider, key) WHERE conexion_id IS NULL")
    op.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS uq_integration_credential_conexion ON {TABLA} "
               "(provider, key, conexion_id) WHERE conexion_id IS NOT NULL")


# ── Subir ─────────────────────────────────────────────────────────────────────

def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if TABLA not in tablas:
        return
    _almacen_con_conexion(bind)
    _c, decrypt_value, encrypt_value = _cifrado()

    ya = {(r["provider"], r["key"], r["conexion_id"]): r for r in _filas(
        bind, f"SELECT provider, key, conexion_id, value_encrypted FROM {TABLA} WHERE conexion_id IS NOT NULL")}
    esperadas: dict = {}           # (proveedor, clave, conexion) -> claro
    nuevas: list[dict] = []
    ilegibles = 0
    quitar: dict[str, list[str]] = {}
    configs_limpias: dict[str, str] = {}
    ahora = datetime.now(timezone.utc)

    def _anadir(org, proveedor, clave, conexion, claro):
        esperadas[(proveedor, clave, conexion)] = claro
        if (proveedor, clave, conexion) in ya:
            return
        nuevas.append({"id": str(uuid.uuid4()), "organization_id": org, "provider": proveedor, "key": clave,
                       "value": None, "value_encrypted": encrypt_value(claro), "is_secret": True,
                       "conexion_id": conexion, "updated_at": ahora, "updated_by": None})

    for tabla, columnas, proveedor, claves, esquema in ORIGENES:
        if tabla not in tablas:
            continue
        presentes = [c for c in columnas if c in _columnas(bind, tabla)]
        con_config = tabla == "integration_configs" and "config" in _columnas(bind, tabla)
        if not presentes and not con_config:
            continue
        quitar[tabla] = presentes
        lista = ", ".join(["id", "organization_id"] + presentes + (["config"] if con_config else []))
        for f in _filas(bind, f"SELECT {lista} FROM {tabla}"):  # noqa: S608 - tabla y columnas fijas
            for col in presentes:
                if f[col] in (None, ""):
                    continue
                claro = _claro(f[col], esquema)
                if claro is None:
                    ilegibles += 1
                    continue
                _anadir(f["organization_id"], proveedor, claves[col], f["id"], claro)
            if con_config and f.get("config"):
                try:
                    cfg = json.loads(f["config"])
                except (TypeError, ValueError):
                    continue
                rutas = _rutas(cfg)
                if not rutas:
                    continue
                for ruta, valor in rutas:
                    claro = _claro(valor, "comun")
                    if claro is None:
                        ilegibles += 1
                        continue
                    _anadir(f["organization_id"], proveedor, f"config.{ruta}", f["id"], claro)
                configs_limpias[f["id"]] = json.dumps(_sin_secretos(cfg))

    if nuevas:
        op.bulk_insert(_credenciales(), nuevas)
    # Comprobación valor a valor.
    reales = {(r["provider"], r["key"], r["conexion_id"]): r["value_encrypted"] for r in _filas(
        bind, f"SELECT provider, key, conexion_id, value_encrypted FROM {TABLA} WHERE conexion_id IS NOT NULL")}
    fallos = [k for k, claro in esperadas.items() if decrypt_value(reales.get(k) or "") != claro]
    if fallos:
        raise MigracionNoCuadra(f"253: {len(fallos)} secretos no cuadran (no se borra nada): "
                                f"{[(p, c, x) for p, c, x in fallos[:20]]}")
    logger.info("253: %d secretos de conexiones al almacén común (%d ya estaban); %d ilegibles sin copiar",
                len(nuevas), len(esperadas) - len(nuevas), ilegibles)

    for cid, limpia in configs_limpias.items():
        bind.execute(sa.text("UPDATE integration_configs SET config = :c WHERE id = :i"), {"c": limpia, "i": cid})
    for tabla, columnas in quitar.items():
        if not columnas:
            continue
        with op.batch_alter_table(tabla) as batch:
            for col in columnas:
                batch.drop_column(col)
        logger.info("253: %s sin %s (sus secretos están en %s)", tabla, ", ".join(columnas), TABLA)


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _cifrar_colab(claro: str) -> str:
    return _fernet_colab().encrypt(claro.encode()).decode()


def downgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if TABLA not in tablas or "conexion_id" not in _columnas(bind, TABLA):
        return
    _c, decrypt_value, encrypt_value = _cifrado()

    for tabla, columnas, _p, _k, _e in ORIGENES:
        if tabla not in tablas:
            continue
        faltan = [c for c in columnas if c not in _columnas(bind, tabla)]
        if faltan:
            with op.batch_alter_table(tabla) as batch:
                for col in faltan:
                    if tabla == "sd_jira_configs":
                        batch.add_column(sa.Column(col, sa.Text(), nullable=False, server_default=""))
                    else:
                        batch.add_column(sa.Column(col, sa.Text(), nullable=True))

    filas = _filas(bind, f"SELECT id, provider, key, conexion_id, value_encrypted FROM {TABLA} WHERE conexion_id IS NOT NULL")
    configs: dict[str, dict] = {}
    for tabla, columnas, proveedor, claves, esquema in ORIGENES:
        if tabla not in tablas:
            continue
        inversa = {v: k for k, v in claves.items()}
        for f in [x for x in filas if x["provider"] == proveedor]:
            claro = decrypt_value(f["value_encrypted"] or "")
            if claro is None:
                continue
            if f["key"].startswith("config.") and tabla == "integration_configs":
                configs.setdefault(f["conexion_id"], {})[f["key"][len("config."):]] = encrypt_value(claro)
                continue
            col = inversa.get(f["key"])
            if not col:
                continue
            valor = _cifrar_colab(claro) if esquema == "colab" else encrypt_value(claro)
            bind.execute(sa.text(f"UPDATE {tabla} SET {col} = :v WHERE id = :i"),  # noqa: S608 - fijo
                         {"v": valor, "i": f["conexion_id"]})
            vuelta = bind.execute(sa.text(f"SELECT {col} FROM {tabla} WHERE id = :i"),  # noqa: S608
                                  {"i": f["conexion_id"]}).scalar()
            if vuelta is not None and (_claro(vuelta, esquema) != claro):
                raise MigracionNoCuadra(f"253 (deshacer): {tabla}.{col} de {f['conexion_id']} no cuadra")
    if "integration_configs" in tablas:
        for cid, rutas in configs.items():
            actual = bind.execute(sa.text("SELECT config FROM integration_configs WHERE id = :i"), {"i": cid}).scalar()
            try:
                cfg = json.loads(actual or "{}")
            except (TypeError, ValueError):
                cfg = {}
            for ruta, valor in rutas.items():
                _poner(cfg, ruta, valor)
            bind.execute(sa.text("UPDATE integration_configs SET config = :c WHERE id = :i"),
                         {"c": json.dumps(cfg), "i": cid})

    bind.execute(sa.text(f"DELETE FROM {TABLA} WHERE conexion_id IS NOT NULL"))
    op.execute("DROP INDEX IF EXISTS uq_integration_credential_conexion")
    op.execute("DROP INDEX IF EXISTS uq_integration_credential")
    with op.batch_alter_table(TABLA) as batch:
        batch.drop_index("ix_integration_credentials_conexion_id")
        batch.drop_column("conexion_id")
        batch.create_unique_constraint("uq_integration_credential", ["organization_id", "provider", "key"])
    logger.info("253 (deshacer): %d secretos de conexiones devueltos a sus tablas", len(filas))
