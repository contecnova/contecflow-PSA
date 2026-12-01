"""Los secretos que quedaban fuera, al almacén cifrado común (01-12-2026, D-16 resto completo).

La 253 movió los de las integraciones con varias conexiones. Medido el resto (lo que seguía
fuera de `integration_credentials`), todo pasa aquí:

| Origen | Destino (`provider` / `key`) |
|---|---|
| `ai_providers.api_key` | `conexion.ia` / `api_key`, `conexion_id` = id |
| `sso_configs.oidc_client_secret` | `conexion.sso` / `oidc_client_secret`, `conexion_id` = id |
| `webhooks.secret` (firma de los salientes; la semilla lo dejaba en claro) | `conexion.webhook` / `secret` |
| `cmdb_discovery_providers.config_json` (JSON entero, cifrado o heredado en claro) | `conexion.cmdb_discovery` / `config` |
| `app_settings` `bi.phase2.connector_configs`: cada valor cifrado `<conector>.<campo>` | `ajuste.bi_etl` / `<conector>.<campo>`, `conexion_id` = id del ajuste |
| `app_settings` `bi.o365.config`: `client_secret` | `ajuste.bi_o365` / `client_secret` |
| `app_settings` `reuniones.config`: los 7 secretos de `reuniones/config.SECRETOS` | `ajuste.reuniones` / `<bloque>.<campo>` |
| `app_settings` de e-firma: `esign.docusign_integration_key`, `_secret_key` | `docusign` / `integration_key`, `secret_key` (empresa o global) |
| `esign.adobe_sign_client_id`, `_client_secret` | `adobe_sign` / `client_id` (no secreto en el registro), `client_secret` |
| `esign.docusign_access_token`, `_refresh_token` | `interno.docusign` / `access_token`, `refresh_token` |
| `esign.adobe_sign_access_token`, `_refresh_token` | `interno.adobe_sign` / `access_token`, `refresh_token` |
| `app_settings` `jira_webhook_secret` | `interno.jira` / `webhook_secret` |
| `app_settings` de empresa que leía `secreto_propio_de_la_organizacion` como respaldo (`SLACK_BOT_TOKEN`, `SLACK_WEBHOOK_URL`, `SLACK_SIGNING_SECRET`, `TEAMS_WEBHOOK_URL`, `AZURE_CLIENT_SECRET`, `TWILIO_AUTH_TOKEN`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`) | su credencial de empresa (`slack.bot_token`...; Teams a `microsoft` y a `ms_graph`) |
| Los mismos de la fila GLOBAL (nadie los leía) y `jira_api_token` que la 159 no pudo mover | `interno.heredado` / `app_settings:<clave>` (inerte, se conserva) |

Conflictos (el destino ya existe con OTRO valor): gana el que la aplicación usaba. En e-firma, el
ajuste (la pantalla de e-firma leía `app_settings`; la credencial `docusign.*` solo la usaba «probar
conexión»): el valor de la credencial se conserva en `interno.heredado`
(`integration_credentials:<proveedor>.<clave>`). En los ajustes de respaldo, la credencial (se leía
primero): el ajuste se conserva en `interno.heredado`. Nada se pierde.

Comprobación valor a valor (lo descifrado del destino = lo descifrado del origen). Un valor que ya
no se puede descifrar con ninguna clave (la aplicación lo leía como vacío) no se copia y se cuenta
en el registro: el comportamiento es el mismo. Si algo no cuadra, para (`MigracionNoCuadra`) y **no
borra nada**. Solo entonces borra las columnas y los ajustes de origen y deja los JSON sin secretos.
`integration_credentials.key` pasa de 80 a 255 caracteres (rutas de los JSON) en PostgreSQL (en
SQLite la longitud no se aplica).

Marca: las filas que crea esta migración llevan `updated_by = "migracion_258"`.

GRC: misma clave y rotación (`key_management` recifra `integration_credentials.value_encrypted`,
que ya es lo único), auditoría común de cada cambio posterior (`record_change`), borrado de los
secretos de una conexión al borrarla (`app/db/secretos_de_conexiones.py`). Sin datos personales
nuevos; sin retención propia (vive lo que vive su conexión o su ajuste).

Deshacer real: repone las columnas con cada secreto cifrado como lo guardaba su tabla (la de
discovery, el JSON cifrado entero), vuelve a meter los secretos en sus JSON, recrea los ajustes
(cifrados los de e-firma y Jira, en claro los de respaldo, como estaban), devuelve los valores
conservados en `interno.heredado` a su sitio, borra las filas que creó y vuelve a 80 caracteres si
cabe. Lo que alguien haya cambiado en una credencial después se queda además en la credencial.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación; usa `app.core.encryption`,
el cifrado común). Idempotente. Destructiva (alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md B.2).

Revision ID: 258_secretos_restantes_en_almacen_comun
Revises: 257_adjuntos_en_el_gestor
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "258_secretos_restantes_en_almacen_comun"
down_revision = "257_adjuntos_en_el_gestor"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.258")

TABLA = "integration_credentials"
MARCA = "migracion_258"
HEREDADO = "interno.heredado"
_PREFIJOS = ("v2:", "kmsv1:")

#: (tabla, columna, proveedor, clave, tipo de columna para deshacer)
COLUMNAS = (
    ("ai_providers", "api_key", "conexion.ia", "api_key", sa.String(500)),
    ("sso_configs", "oidc_client_secret", "conexion.sso", "oidc_client_secret", sa.String(500)),
    ("webhooks", "secret", "conexion.webhook", "secret", sa.String(255)),
    ("cmdb_discovery_providers", "config_json", "conexion.cmdb_discovery", "config", sa.Text()),
)

#: Ajustes JSON: clave del ajuste -> proveedor. Qué es secreto dentro, en `_secretos_del_json`.
AJUSTES_JSON = {
    "bi.phase2.connector_configs": "ajuste.bi_etl",
    "bi.o365.config": "ajuste.bi_o365",
    "reuniones.config": "ajuste.reuniones",
}
#: = `app/services/reuniones/config.SECRETOS` (copia: una migración no importa servicios).
SECRETOS_REUNIONES = (("teams", "client_secret"), ("teams", "client_state"), ("zoom", "client_secret"),
                      ("zoom", "webhook_secret"), ("meet", "service_account_key"), ("bots", "api_key"),
                      ("bots", "webhook_secret"))

#: Ajustes sueltos: clave -> (destinos [(proveedor, clave, es_secreto)], gana, formato del ajuste, ámbito).
#: gana = "origen" (lo usaba la aplicación) | "destino" (la credencial se leía antes);
#: formato = "cifrado" | "claro" (como lo guardaba la aplicación, para deshacer);
#: ámbito = "todas" (empresa y global) | "empresa" (solo filas de empresa; la global va a heredado).
AJUSTES_SUELTOS = {
    "esign.docusign_integration_key": ([("docusign", "integration_key", True)], "origen", "cifrado", "todas"),
    "esign.docusign_secret_key": ([("docusign", "secret_key", True)], "origen", "cifrado", "todas"),
    "esign.adobe_sign_client_id": ([("adobe_sign", "client_id", False)], "origen", "cifrado", "todas"),
    "esign.adobe_sign_client_secret": ([("adobe_sign", "client_secret", True)], "origen", "cifrado", "todas"),
    "esign.docusign_access_token": ([("interno.docusign", "access_token", True)], "origen", "cifrado", "todas"),
    "esign.docusign_refresh_token": ([("interno.docusign", "refresh_token", True)], "origen", "cifrado", "todas"),
    "esign.adobe_sign_access_token": ([("interno.adobe_sign", "access_token", True)], "origen", "cifrado", "todas"),
    "esign.adobe_sign_refresh_token": ([("interno.adobe_sign", "refresh_token", True)], "origen", "cifrado", "todas"),
    "jira_webhook_secret": ([("interno.jira", "webhook_secret", True)], "origen", "cifrado", "empresa"),
    "jira_api_token": ([], "destino", "cifrado", "ninguno"),     # nadie lo lee desde la 159: a heredado
    "SLACK_BOT_TOKEN": ([("slack", "bot_token", True)], "destino", "claro", "empresa"),
    "SLACK_WEBHOOK_URL": ([("slack", "webhook_url", True)], "destino", "claro", "empresa"),
    "SLACK_SIGNING_SECRET": ([("slack", "signing_secret", True)], "destino", "claro", "empresa"),
    "TEAMS_WEBHOOK_URL": ([("microsoft", "teams_webhook", True), ("ms_graph", "teams_webhook", True)],
                          "destino", "claro", "empresa"),
    "AZURE_CLIENT_SECRET": ([("ms_graph", "client_secret", True)], "destino", "claro", "empresa"),
    "TWILIO_AUTH_TOKEN": ([("twilio", "auth_token", True)], "destino", "claro", "empresa"),
    "WHATSAPP_ACCESS_TOKEN": ([("whatsapp", "access_token", True)], "destino", "claro", "empresa"),
    "WHATSAPP_APP_SECRET": ([("whatsapp", "app_secret", True)], "destino", "claro", "empresa"),
    "WHATSAPP_VERIFY_TOKEN": ([("whatsapp", "verify_token", True)], "destino", "claro", "empresa"),
    "STRIPE_SECRET_KEY": ([("stripe", "secret_key", True)], "destino", "claro", "empresa"),
    "STRIPE_WEBHOOK_SECRET": ([("stripe", "webhook_secret", True)], "destino", "claro", "empresa"),
}


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Utilidades ────────────────────────────────────────────────────────────────

def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _cifrado():
    from app.core.encryption import decrypt_value, encrypt_value
    return decrypt_value, encrypt_value


def _claro(valor):
    """Texto en claro de un valor guardado; None si no se puede descifrar (la app lo leía vacío).

    `decrypt_value` devuelve tal cual lo que no lleva prefijo de cifrado (lo heredado en claro)."""
    if valor in (None, ""):
        return None
    decrypt_value, _e = _cifrado()
    return decrypt_value(str(valor))


def _claro_de_discovery(valor):
    """Como `cmdb/parser.load_config`: cifrado (o no JSON) se descifra; JSON en claro, tal cual."""
    if valor in (None, ""):
        return None
    texto = str(valor)
    if texto.startswith(("v1:", "v2:", "kms:", "kmsv1:")) or not texto.lstrip().startswith("{"):
        return _claro(texto)
    return texto


def _filas(bind, sql, **p):
    return [dict(r) for r in bind.execute(sa.text(sql), p).mappings().all()]


def _credenciales():
    return sa.table(TABLA, sa.column("id", sa.String), sa.column("organization_id", sa.String),
                    sa.column("provider", sa.String), sa.column("key", sa.String), sa.column("value", sa.Text),
                    sa.column("value_encrypted", sa.Text), sa.column("is_secret", sa.Boolean),
                    sa.column("conexion_id", sa.String), sa.column("updated_at", sa.DateTime(timezone=True)),
                    sa.column("updated_by", sa.String))


def _de_empresa(bind, proveedor, clave, org):
    """La credencial de empresa (`conexion_id` NULL) de `org` (o la global)."""
    filtro = "organization_id = :o" if org else "organization_id IS NULL"
    filas = _filas(bind, f"SELECT id, value, value_encrypted, updated_by FROM {TABLA} WHERE provider = :p "  # noqa: S608
                         f"AND key = :k AND conexion_id IS NULL AND {filtro}", p=proveedor, k=clave, o=org)
    return filas[0] if filas else None


def _de_conexion(bind, proveedor, clave, conexion):
    filas = _filas(bind, f"SELECT id, value_encrypted FROM {TABLA} WHERE provider = :p AND key = :k "  # noqa: S608
                         "AND conexion_id = :c", p=proveedor, k=clave, c=conexion)
    return filas[0] if filas else None


def _valor_de(fila):
    if fila is None:
        return None
    if fila.get("value_encrypted"):
        return _claro(fila["value_encrypted"])
    return fila.get("value") or None


def _insertar(bind, *, org, proveedor, clave, claro, secreto=True, conexion=None):
    _d, encrypt_value = _cifrado()
    op.bulk_insert(_credenciales(), [{
        "id": str(uuid.uuid4()), "organization_id": org, "provider": proveedor, "key": clave,
        "value": None if secreto else claro, "value_encrypted": encrypt_value(claro) if secreto else None,
        "is_secret": bool(secreto), "conexion_id": conexion, "updated_at": datetime.now(timezone.utc),
        "updated_by": MARCA,
    }])


def _poner_en_empresa(bind, *, org, proveedor, clave, claro, secreto):
    """Crea o pisa la credencial de empresa con `claro` (marcada)."""
    _d, encrypt_value = _cifrado()
    actual = _de_empresa(bind, proveedor, clave, org)
    if actual is None:
        _insertar(bind, org=org, proveedor=proveedor, clave=clave, claro=claro, secreto=secreto)
        return
    bind.execute(sa.text(f"UPDATE {TABLA} SET value = :v, value_encrypted = :e, is_secret = :s, "  # noqa: S608
                         "updated_by = :m WHERE id = :i"),
                 {"v": None if secreto else claro, "e": encrypt_value(claro) if secreto else None,
                  "s": bool(secreto), "m": MARCA, "i": actual["id"]})


def _heredar(bind, *, org, nombre, claro, ident):
    """Conserva `claro` (inerte) en `interno.heredado` / `nombre` y devuelve el nombre usado.

    Si ya hay otro valor con ese nombre (dos filas globales con la misma clave: PostgreSQL admite
    NULL repetido en la única de `app_settings`), se le añade `#<id corto>` para no perder ninguno."""
    ya = _de_empresa(bind, HEREDADO, nombre, org)
    if ya is not None and _valor_de(ya) == claro:
        return nombre
    if ya is not None:
        nombre = f"{nombre}#{str(ident)[:8]}"
        if _de_empresa(bind, HEREDADO, nombre, org) is not None:
            return nombre
    _insertar(bind, org=org, proveedor=HEREDADO, clave=nombre, claro=claro)
    return nombre


# ── Esquema ───────────────────────────────────────────────────────────────────

def _clave_ancha(bind, ancho: int) -> None:
    if bind.dialect.name != "postgresql":
        return   # SQLite no aplica la longitud de VARCHAR
    if ancho < 255:
        mas_larga = bind.execute(sa.text(f"SELECT MAX(LENGTH(key)) FROM {TABLA}")).scalar() or 0  # noqa: S608
        if mas_larga > ancho:
            logger.warning("258 (deshacer): hay claves de %d caracteres; %s.key se queda en 255", mas_larga, TABLA)
            return
    op.alter_column(TABLA, "key", type_=sa.String(ancho), existing_nullable=False)


# ── Subir ─────────────────────────────────────────────────────────────────────

def _secretos_del_json(clave_ajuste, datos):
    """[(ruta, valor)] de los secretos de un ajuste JSON, según su forma."""
    salida = []
    if not isinstance(datos, dict):
        return salida
    if clave_ajuste == "bi.phase2.connector_configs":
        for cid, cfg in datos.items():
            if isinstance(cfg, dict):
                for campo, v in cfg.items():
                    if isinstance(v, str) and v.startswith(_PREFIJOS):   # solo los secretos se cifraban
                        salida.append((f"{cid}.{campo}", v))
    elif clave_ajuste == "bi.o365.config":
        if isinstance(datos.get("client_secret"), str) and datos["client_secret"]:
            salida.append(("client_secret", datos["client_secret"]))
    elif clave_ajuste == "reuniones.config":
        for bloque, campo in SECRETOS_REUNIONES:
            v = (datos.get(bloque) or {}).get(campo) if isinstance(datos.get(bloque), dict) else None
            if isinstance(v, str) and v:
                salida.append((f"{bloque}.{campo}", v))
    return salida


def _quitar(datos, ruta):
    if "." not in ruta:
        datos.pop(ruta, None)
        return
    padre, campo = ruta.rsplit(".", 1)
    if isinstance(datos.get(padre), dict):
        datos[padre].pop(campo, None)


def _poner(datos, ruta, valor):
    if "." not in ruta:
        datos[ruta] = valor
        return
    padre, campo = ruta.rsplit(".", 1)
    if not isinstance(datos.get(padre), dict):
        datos[padre] = {}
    datos[padre][campo] = valor


def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if TABLA not in tablas or "conexion_id" not in _columnas(bind, TABLA):
        return
    _clave_ancha(bind, 255)

    esperadas: list[tuple] = []     # (tipo, proveedor, clave, org|conexion, claro, secreto)
    puestos: dict = {}              # (proveedor, clave, org) -> claro puesto en esta pasada
    ilegibles = 0
    columnas_a_quitar: list[tuple[str, str]] = []
    ajustes_a_borrar: list[str] = []
    jsons_limpios: dict[str, str] = {}

    # 1. Columnas -> filas de conexión.
    for tabla, columna, proveedor, clave, _tipo in COLUMNAS:
        if tabla not in tablas or columna not in _columnas(bind, tabla):
            continue
        org_col = "organization_id" if "organization_id" in _columnas(bind, tabla) else "NULL AS organization_id"
        for f in _filas(bind, f"SELECT id, {org_col}, {columna} AS valor FROM {tabla}"):  # noqa: S608 - fijo
            if f["valor"] in (None, ""):
                continue
            claro = _claro_de_discovery(f["valor"]) if tabla == "cmdb_discovery_providers" else _claro(f["valor"])
            if claro is None:
                ilegibles += 1
                continue
            if _de_conexion(bind, proveedor, clave, f["id"]) is None:
                _insertar(bind, org=f["organization_id"], proveedor=proveedor, clave=clave, claro=claro,
                          conexion=f["id"])
            esperadas.append(("conexion", proveedor, clave, f["id"], claro, True))
        columnas_a_quitar.append((tabla, columna))

    if "app_settings" in tablas:
        # 2. Ajustes JSON -> filas del ajuste (`conexion_id` = id de la fila de `app_settings`).
        for clave_ajuste, proveedor in AJUSTES_JSON.items():
            for f in _filas(bind, "SELECT id, organization_id, value FROM app_settings WHERE key = :k", k=clave_ajuste):
                try:
                    datos = json.loads(f["value"] or "{}")
                except (TypeError, ValueError):
                    continue
                secretos = _secretos_del_json(clave_ajuste, datos)
                if not secretos:
                    continue
                for ruta, valor in secretos:
                    claro = _claro(valor)
                    _quitar(datos, ruta)
                    if claro is None:
                        ilegibles += 1
                        continue
                    if _de_conexion(bind, proveedor, ruta, f["id"]) is None:
                        _insertar(bind, org=f["organization_id"], proveedor=proveedor, clave=ruta, claro=claro,
                                  conexion=f["id"])
                    esperadas.append(("conexion", proveedor, ruta, f["id"], claro, True))
                jsons_limpios[f["id"]] = json.dumps(datos, ensure_ascii=False)

        # 3. Ajustes sueltos -> credencial de empresa (o global) o `interno.heredado`.
        for clave_ajuste, (destinos, gana, _formato, ambito) in AJUSTES_SUELTOS.items():
            for f in _filas(bind, "SELECT id, organization_id, value FROM app_settings WHERE key = :k", k=clave_ajuste):
                ajustes_a_borrar.append(f["id"])
                if f["value"] in (None, ""):
                    continue
                claro = _claro(f["value"])
                if claro is None:
                    ilegibles += 1
                    continue
                org = f["organization_id"]
                activo = destinos and (ambito == "todas" or (ambito == "empresa" and org))
                if not activo:
                    nombre = _heredar(bind, org=org, nombre=f"app_settings:{clave_ajuste}", claro=claro, ident=f["id"])
                    esperadas.append(("empresa", HEREDADO, nombre, org, claro, True))
                    continue
                for proveedor, clave, secreto in destinos:
                    actual = _de_empresa(bind, proveedor, clave, org)
                    valor_actual = _valor_de(actual)
                    if actual is not None and valor_actual == claro:
                        puestos.setdefault((proveedor, clave, org), claro)
                        esperadas.append(("empresa", proveedor, clave, org, claro, secreto))
                        continue
                    # Destino que manda (respaldo) o ya puesto en esta pasada (filas globales repetidas):
                    # el valor del ajuste se conserva aparte.
                    if actual is not None and valor_actual and (gana == "destino" or (proveedor, clave, org) in puestos):
                        nombre = _heredar(bind, org=org, nombre=f"app_settings:{clave_ajuste}", claro=claro,
                                          ident=f["id"])
                        esperadas.append(("empresa", HEREDADO, nombre, org, claro, True))
                        continue
                    if actual is not None and valor_actual:
                        nombre = _heredar(bind, org=org, nombre=f"integration_credentials:{proveedor}.{clave}",
                                          claro=valor_actual, ident=actual["id"])
                        esperadas.append(("empresa", HEREDADO, nombre, org, valor_actual, True))
                    _poner_en_empresa(bind, org=org, proveedor=proveedor, clave=clave, claro=claro, secreto=secreto)
                    puestos[(proveedor, clave, org)] = claro
                    esperadas.append(("empresa", proveedor, clave, org, claro, secreto))

    # Comprobación valor a valor.
    fallos = []
    for tipo, proveedor, clave, ambito, claro, _secreto in esperadas:
        fila = _de_conexion(bind, proveedor, clave, ambito) if tipo == "conexion" \
            else _de_empresa(bind, proveedor, clave, ambito)
        if _valor_de(fila) != claro:
            fallos.append((tipo, proveedor, clave))
    if fallos:
        raise MigracionNoCuadra(f"258: {len(fallos)} secretos no cuadran (no se borra nada): {fallos[:20]}")
    logger.info("258: %d secretos comprobados en el almacén común; %d ilegibles sin copiar", len(esperadas), ilegibles)

    # Solo ahora se borra el origen.
    for ident, limpio in jsons_limpios.items():
        bind.execute(sa.text("UPDATE app_settings SET value = :v WHERE id = :i"), {"v": limpio, "i": ident})
    for ident in ajustes_a_borrar:
        bind.execute(sa.text("DELETE FROM app_settings WHERE id = :i"), {"i": ident})
    for tabla, columna in columnas_a_quitar:
        with op.batch_alter_table(tabla) as batch:
            batch.drop_column(columna)
        logger.info("258: %s sin %s (su secreto está en %s)", tabla, columna, TABLA)


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _ajuste(bind, *, org, clave, valor):
    filtro = "organization_id = :o" if org else "organization_id IS NULL"
    ya = _filas(bind, f"SELECT id FROM app_settings WHERE key = :k AND {filtro}", k=clave, o=org)  # noqa: S608
    if ya:
        bind.execute(sa.text("UPDATE app_settings SET value = :v WHERE id = :i"), {"v": valor, "i": ya[0]["id"]})
    else:
        bind.execute(sa.text("INSERT INTO app_settings (id, organization_id, key, value, description) "
                             "VALUES (:i, :o, :k, :v, :d)"),
                     {"i": str(uuid.uuid4()), "o": org, "k": clave, "v": valor, "d": "Restaurado (deshacer 258)"})


def _formato(clave_ajuste, claro):
    _d, encrypt_value = _cifrado()
    return encrypt_value(claro) if AJUSTES_SUELTOS[clave_ajuste][2] == "cifrado" else claro


def downgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if TABLA not in tablas or "conexion_id" not in _columnas(bind, TABLA):
        return
    decrypt_value, encrypt_value = _cifrado()

    # 1. Columnas.
    for tabla, columna, proveedor, clave, tipo in COLUMNAS:
        if tabla not in tablas:
            continue
        if columna not in _columnas(bind, tabla):
            with op.batch_alter_table(tabla) as batch:
                batch.add_column(sa.Column(columna, tipo, nullable=True))
        for f in _filas(bind, f"SELECT conexion_id, value_encrypted FROM {TABLA} WHERE provider = :p AND key = :k "  # noqa: S608
                              "AND conexion_id IS NOT NULL", p=proveedor, k=clave):
            claro = _claro(f["value_encrypted"])
            if claro is None:
                continue
            bind.execute(sa.text(f"UPDATE {tabla} SET {columna} = :v WHERE id = :i"),  # noqa: S608 - fijo
                         {"v": encrypt_value(claro), "i": f["conexion_id"]})
            vuelta = bind.execute(sa.text(f"SELECT {columna} FROM {tabla} WHERE id = :i"),  # noqa: S608
                                  {"i": f["conexion_id"]}).scalar()
            if vuelta is not None and _claro(vuelta) != claro:
                raise MigracionNoCuadra(f"258 (deshacer): {tabla}.{columna} de {f['conexion_id']} no cuadra")
        bind.execute(sa.text(f"DELETE FROM {TABLA} WHERE provider = :p AND conexion_id IS NOT NULL"),  # noqa: S608
                     {"p": proveedor})

    if "app_settings" in tablas:
        # 2. Ajustes JSON.
        for clave_ajuste, proveedor in AJUSTES_JSON.items():
            filas = _filas(bind, f"SELECT conexion_id, key, value_encrypted FROM {TABLA} WHERE provider = :p "  # noqa: S608
                                 "AND conexion_id IS NOT NULL", p=proveedor)
            por_ajuste: dict = {}
            for f in filas:
                claro = _claro(f["value_encrypted"])
                if claro is not None:
                    por_ajuste.setdefault(f["conexion_id"], []).append((f["key"], claro))
            for ident, rutas in por_ajuste.items():
                actual = bind.execute(sa.text("SELECT value FROM app_settings WHERE id = :i"), {"i": ident}).scalar()
                try:
                    datos = json.loads(actual or "{}")
                except (TypeError, ValueError):
                    datos = {}
                for ruta, claro in rutas:
                    _poner(datos, ruta, encrypt_value(claro))
                bind.execute(sa.text("UPDATE app_settings SET value = :v WHERE id = :i"),
                             {"v": json.dumps(datos, ensure_ascii=False), "i": ident})
            bind.execute(sa.text(f"DELETE FROM {TABLA} WHERE provider = :p AND conexion_id IS NOT NULL"),  # noqa: S608
                         {"p": proveedor})

        # 3. Ajustes sueltos: lo de las credenciales que se leían del ajuste (e-firma y Jira), todo;
        #    lo de los respaldos, lo que creó esta migración. Se borra lo marcado y lo interno.
        for clave_ajuste, (destinos, gana, _formato_, _ambito) in AJUSTES_SUELTOS.items():
            for proveedor, clave, _secreto in destinos[:1]:
                filas = _filas(bind, f"SELECT id, organization_id, value, value_encrypted, updated_by FROM {TABLA} "  # noqa: S608
                                     "WHERE provider = :p AND key = :k AND conexion_id IS NULL", p=proveedor, k=clave)
                for f in filas:
                    if gana == "destino" and f["updated_by"] != MARCA:
                        continue
                    claro = _valor_de(f)
                    if claro is None:
                        continue
                    _ajuste(bind, org=f["organization_id"], clave=clave_ajuste, valor=_formato(clave_ajuste, claro))
            for proveedor, clave, _secreto in destinos:
                interno = proveedor.startswith("interno.")
                bind.execute(sa.text(f"DELETE FROM {TABLA} WHERE provider = :p AND key = :k AND conexion_id IS NULL"  # noqa: S608
                                     + ("" if interno else " AND updated_by = :m")),
                             {"p": proveedor, "k": clave, "m": MARCA})

        # 4. Lo conservado en `interno.heredado`, a su sitio.
        for f in _filas(bind, f"SELECT id, organization_id, key, value_encrypted FROM {TABLA} "  # noqa: S608
                              "WHERE provider = :p AND conexion_id IS NULL", p=HEREDADO):
            claro = _claro(f["value_encrypted"])
            if claro is None:
                continue
            origen, nombre = f["key"].split("#", 1)[0].split(":", 1)
            if origen == "app_settings" and nombre in AJUSTES_SUELTOS:
                _ajuste(bind, org=f["organization_id"], clave=nombre, valor=_formato(nombre, claro))
            elif origen == "integration_credentials":
                proveedor, clave = nombre.split(".", 1)
                secreto = not (proveedor == "adobe_sign" and clave == "client_id")
                if _de_empresa(bind, proveedor, clave, f["organization_id"]) is None:
                    op.bulk_insert(_credenciales(), [{
                        "id": str(uuid.uuid4()), "organization_id": f["organization_id"], "provider": proveedor,
                        "key": clave, "value": None if secreto else claro,
                        "value_encrypted": encrypt_value(claro) if secreto else None, "is_secret": secreto,
                        "conexion_id": None, "updated_at": datetime.now(timezone.utc), "updated_by": None}])
            bind.execute(sa.text(f"DELETE FROM {TABLA} WHERE id = :i"), {"i": f["id"]})  # noqa: S608

    _clave_ancha(bind, 80)
    logger.info("258 (deshacer): secretos devueltos a sus tablas y ajustes")
