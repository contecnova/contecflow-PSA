"""Duplicados dudosos y restos (30-11-2026, docs/propuestas/DUPLICADOS.md D-04, D-16, D-28).

Una fuente por dato. Se copia con los MISMOS ids, se **comprueba fila a fila** y solo entonces se
borra el origen; si algo no cuadra, no se borra nada de ese origen (patrón de 225 y 229).

- **D-04 residual (decidido).** Columna nueva `sla_calendars.cuenta_festivos_empresa` (`NOT NULL`,
  por defecto verdadero): los festivos de la empresa (`holidays` de toda ella) cuentan como no
  laborables en el SLA salvo que el calendario diga que no. Sin datos que mover.
- **D-16 residual.** El token del bot y la URL del webhook de `slack_configs` pasan a la credencial
  cifrada de la empresa (`integration_credentials`): Slack → `slack.bot_token` y `slack.webhook_url`;
  Teams → `microsoft.teams_webhook`. Si la empresa ya tenía esa credencial con OTRO valor, no se
  pisa: hay conflicto y **no se borran las columnas** (queda en el registro; el código lee ya la
  credencial). Sin conflictos se borran `slack_configs.bot_token` y `slack_configs.webhook_url`.
  Las credenciales creadas aquí llevan `updated_by = "migracion_232"` (para deshacer).
- **D-28.** `notifications.resource_id` pasa de 36 a 120 (la clave de un panel de BI). Las filas de
  `dashboard_notifications` CON destinatario pasan a `notifications` (mismos ids; `type = system`,
  `resource = "bi_dashboard.<evento>"`, `resource_id` = clave del panel). Las filas SIN destinatario
  (comentario, versión, comentario resuelto) no se veían en ninguna pantalla y no caben en la bandeja
  (que es de una persona): se quedan donde están y la tabla **solo se borra si queda vacía**.

Nada de los servicios de la aplicación (migración autónoma); el cifrado usa `app.core.encryption`, como 170, 174
y 200. Las tablas y columnas se leen con `inspect`: una base creada subiendo una a una desde cero
no tiene por qué tener todas las de los modelos. Compatible con SQLite y PostgreSQL. Idempotente.
Destructiva (alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md B.2).

Deshacer real: recrea `dashboard_notifications` y le devuelve los avisos de panel de `notifications`
(mismos ids), devuelve `resource_id` a 36 si todo cabe, recrea las columnas de `slack_configs` y
las rellena con la credencial vigente de su empresa, borra las credenciales creadas por la subida y
quita `cuenta_festivos_empresa`.

Revision ID: 232_duplicados_dudosos
Revises: 231_auditorias_f3
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "232_duplicados_dudosos"
down_revision = "231_auditorias_f3"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.232")

MARCA = "migracion_232"
RECURSO_PANEL = "bi_dashboard"
#: (plataforma, columna de `slack_configs`) → (proveedor, clave) de `integration_credentials`.
SECRETOS = {
    ("slack", "bot_token"): ("slack", "bot_token"),
    ("slack", "webhook_url"): ("slack", "webhook_url"),
    ("teams", "webhook_url"): ("microsoft", "teams_webhook"),
}


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Inspección ───────────────────────────────────────────────────────────────

def _bind():
    return op.get_bind()


def _tablas() -> set:
    return set(sa.inspect(_bind()).get_table_names())


def _columnas(tabla: str) -> list:
    return [c["name"] for c in sa.inspect(_bind()).get_columns(tabla)] if tabla in _tablas() else []


def _es_sqlite() -> bool:
    return _bind().dialect.name == "sqlite"


def _filas(sql: str, **params) -> list:
    return list(_bind().execute(sa.text(sql), params).mappings())


def _ahora():
    return datetime.now(timezone.utc)


# ── Cifrado (como 170/174/200: `app.core.encryption`, nunca los servicios de la aplicación) ──

def _cifrar(valor: str) -> str:
    from app.core.encryption import encrypt_value
    return encrypt_value(valor)


def _descifrar(valor):
    """El texto claro; si no se puede (clave distinta, valor antiguo en claro), el valor tal cual."""
    if valor in (None, ""):
        return valor
    try:
        from app.core.encryption import decrypt_value
        return decrypt_value(valor)
    except Exception:  # noqa: BLE001  se compara en bruto
        return valor


def _parece_cifrado(valor: str) -> bool:
    return str(valor).startswith(("v2:", "kmsv1:", "gAAAA"))


# ── D-04 residual ────────────────────────────────────────────────────────────

def _subir_festivos_de_empresa() -> None:
    if "sla_calendars" not in _tablas() or "cuenta_festivos_empresa" in _columnas("sla_calendars"):
        return
    with op.batch_alter_table("sla_calendars") as t:
        t.add_column(sa.Column("cuenta_festivos_empresa", sa.Boolean(), nullable=False, server_default=sa.true()))


def _bajar_festivos_de_empresa() -> None:
    if "cuenta_festivos_empresa" in _columnas("sla_calendars"):
        with op.batch_alter_table("sla_calendars") as t:
            t.drop_column("cuenta_festivos_empresa")


# ── D-16 residual: secretos de Slack/Teams a la credencial ───────────────────

def _credencial(proveedor: str, clave: str, org):
    if org is None:
        filas = _filas("SELECT id, value, value_encrypted FROM integration_credentials "
                       "WHERE provider = :p AND key = :k AND organization_id IS NULL", p=proveedor, k=clave)
    else:
        filas = _filas("SELECT id, value, value_encrypted FROM integration_credentials "
                       "WHERE provider = :p AND key = :k AND organization_id = :o", p=proveedor, k=clave, o=org)
    return filas[0] if filas else None


def _subir_secretos_de_slack() -> None:
    cols = _columnas("slack_configs")
    if not cols or not ({"bot_token", "webhook_url"} & set(cols)) or "integration_credentials" not in _tablas():
        return
    cred_cols = set(_columnas("integration_credentials"))
    campos = [c for c in ("bot_token", "webhook_url") if c in cols]
    filas = _filas(f"SELECT id, organization_id, platform, {', '.join(campos)} FROM slack_configs")
    conflictos, copiadas = [], []
    for f in filas:
        plataforma = (f.get("platform") or "slack").strip().lower()
        for campo in campos:
            valor = f.get(campo)
            if valor in (None, ""):
                continue
            destino = SECRETOS.get((plataforma, campo))
            if destino is None:
                # Un token de bot en una configuración de Teams no lo usaba nadie: se descarta.
                logger.warning("232: slack_configs %s (%s) tenía %s y esa plataforma no lo usa; se descarta",
                               f["id"], plataforma, campo)
                continue
            claro = _descifrar(valor)
            org = f.get("organization_id")
            existente = _credencial(destino[0], destino[1], org)
            if existente is not None:
                actual = _descifrar(existente.get("value_encrypted")) or existente.get("value")
                if (actual or "") != (claro or ""):
                    conflictos.append((f["id"], campo, destino))
                continue
            cifrado = valor if (campo == "bot_token" and _parece_cifrado(valor)) else _cifrar(claro)
            datos = {"id": str(uuid.uuid4()), "organization_id": org, "provider": destino[0], "key": destino[1],
                     "value": None, "value_encrypted": cifrado, "is_secret": True}
            if "updated_by" in cred_cols:
                datos["updated_by"] = MARCA
            if "updated_at" in cred_cols:
                datos["updated_at"] = _ahora()
            nombres = ", ".join(datos)
            _bind().execute(sa.text(f"INSERT INTO integration_credentials ({nombres}) VALUES "
                                    f"({', '.join(':' + k for k in datos)})"), datos)
            copiadas.append((f["id"], campo, destino, org, claro))
    # Comprobación fila a fila: lo que se lee de la credencial es lo que había en la columna.
    for sid, campo, destino, org, claro in copiadas:
        fila = _credencial(destino[0], destino[1], org)
        if fila is None or (_descifrar(fila.get("value_encrypted")) or "") != (claro or ""):
            raise MigracionNoCuadra(f"232: la credencial {destino} de slack_configs {sid}.{campo} no cuadra")
    if conflictos:
        logger.warning("232: %s secretos de slack_configs difieren de la credencial ya guardada de su empresa "
                       "(%s); NO se borran las columnas: revísalos y bórralos a mano (el código lee la credencial)",
                       len(conflictos), ", ".join(f"{s}.{c}" for s, c, _ in conflictos))
        return
    with op.batch_alter_table("slack_configs") as t:
        for campo in campos:
            t.drop_column(campo)


def _bajar_secretos_de_slack() -> None:
    cols = _columnas("slack_configs")
    if not cols:
        return
    faltan = [c for c in ("bot_token", "webhook_url") if c not in cols]
    if faltan:
        with op.batch_alter_table("slack_configs") as t:
            for c in faltan:
                t.add_column(sa.Column(c, sa.Text(), nullable=True))
    if "integration_credentials" not in _tablas():
        return
    for f in _filas("SELECT id, organization_id, platform, bot_token, webhook_url FROM slack_configs"):
        plataforma = (f.get("platform") or "slack").strip().lower()
        cambios = {}
        for campo in ("bot_token", "webhook_url"):
            destino = SECRETOS.get((plataforma, campo))
            if destino is None or f.get(campo):
                continue
            cred = _credencial(destino[0], destino[1], f.get("organization_id"))
            if cred is None:
                continue
            claro = _descifrar(cred.get("value_encrypted")) or cred.get("value")
            if claro:
                # Como antes de la subida: el token cifrado y la URL en claro.
                cambios[campo] = _cifrar(claro) if campo == "bot_token" else claro
        if cambios:
            sets = ", ".join(f"{k} = :{k}" for k in cambios)
            _bind().execute(sa.text(f"UPDATE slack_configs SET {sets} WHERE id = :id"), {**cambios, "id": f["id"]})
    if "updated_by" in _columnas("integration_credentials"):
        _bind().execute(sa.text("DELETE FROM integration_credentials WHERE updated_by = :m"), {"m": MARCA})


# ── D-28: avisos de paneles de BI a la bandeja común ─────────────────────────

def _cambiar_largo_de_resource_id(largo: int) -> None:
    if "resource_id" not in _columnas("notifications"):
        return
    with op.batch_alter_table("notifications") as t:
        t.alter_column("resource_id", type_=sa.String(largo), existing_nullable=True)


def _tipo_enum_de_notifications():
    """En PostgreSQL, el tipo enumerado de `notifications.type` (`notificationtype`) para el CAST; si no, None."""
    if _es_sqlite() or _bind().dialect.name != "postgresql":
        return None
    r = _filas("SELECT udt_name FROM information_schema.columns "
               "WHERE table_name = 'notifications' AND column_name = 'type' AND table_schema = current_schema()")
    udt = r[0]["udt_name"] if r else None
    return udt if udt and udt not in ("varchar", "text", "bpchar") else None


def _subir_avisos_de_paneles() -> None:
    if "notifications" not in _tablas():
        return
    _cambiar_largo_de_resource_id(120)
    if "dashboard_notifications" not in _tablas():
        return
    ncols = set(_columnas("notifications"))
    filas = _filas("SELECT d.id, d.organization_id, d.dashboard_key, d.event_type, d.recipient_user_id, "
                   "d.is_read, d.read_at, d.created_at, u.organization_id AS org_usuario "
                   "FROM dashboard_notifications d LEFT JOIN users u ON u.id = d.recipient_user_id "
                   "WHERE d.recipient_user_id IS NOT NULL")
    ya = {r["id"] for r in _filas("SELECT id FROM notifications WHERE resource LIKE :r", r=RECURSO_PANEL + ".%")}
    tipo_enum = _tipo_enum_de_notifications()
    movidas = []
    for f in filas:
        org = f.get("organization_id") or f.get("org_usuario")
        if not org:
            logger.warning("232: aviso de panel %s sin empresa ni la de su destinatario: se queda", f["id"])
            continue
        if f["id"] in ya:
            movidas.append(f)
            continue
        evento = (f.get("event_type") or "otro")[:80]
        datos = {"id": f["id"], "user_id": f["recipient_user_id"], "type": "system",
                 "title": f"{f['dashboard_key']}: {evento.replace('_', ' ')}"[:255],
                 "resource": f"{RECURSO_PANEL}.{evento}"[:100], "resource_id": (f.get("dashboard_key") or "")[:120],
                 "action_url": f"/executive?dashboard={f['dashboard_key']}"[:500],
                 "is_read": bool(f.get("is_read")), "read_at": f.get("read_at"),
                 "created_at": f.get("created_at") or _ahora()}
        if "organization_id" in ncols:
            datos["organization_id"] = org
        if "is_active" in ncols:
            datos["is_active"] = True
        if "icon" in ncols:
            datos["icon"] = "🔔"
        if "color" in ncols:
            datos["color"] = "#7a8aaa"
        valores = ", ".join(f"CAST(:{k} AS {tipo_enum})" if (k == "type" and tipo_enum) else ":" + k for k in datos)
        _bind().execute(sa.text(f"INSERT INTO notifications ({', '.join(datos)}) VALUES ({valores})"), datos)
        movidas.append(f)
    # Comprobación fila a fila antes de borrar del origen.
    for f in movidas:
        r = _filas("SELECT user_id, resource_id, is_read FROM notifications WHERE id = :i", i=f["id"])
        if (not r or r[0]["user_id"] != f["recipient_user_id"]
                or (r[0]["resource_id"] or "") != (f.get("dashboard_key") or "")[:120]
                or bool(r[0]["is_read"]) != bool(f.get("is_read"))):
            raise MigracionNoCuadra(f"232: el aviso de panel {f['id']} no cuadra en notifications")
    for f in movidas:
        _bind().execute(sa.text("DELETE FROM dashboard_notifications WHERE id = :i"), {"i": f["id"]})
    quedan = _filas("SELECT COUNT(*) AS n FROM dashboard_notifications")[0]["n"]
    if quedan:
        logger.warning("232: quedan %s avisos de panel sin destinatario (nadie los veía); "
                       "la tabla dashboard_notifications NO se borra", quedan)
        return
    op.drop_table("dashboard_notifications")


def _crear_dashboard_notifications() -> None:
    op.create_table(
        "dashboard_notifications",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("organization_id", sa.String(36), nullable=True),
        sa.Column("dashboard_key", sa.String(120), nullable=False),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("recipient_user_id", sa.String(36), nullable=True),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recipient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    for col in ("dashboard_key", "event_type", "organization_id", "recipient_user_id"):
        op.create_index(f"ix_dashboard_notifications_{col}", "dashboard_notifications", [col])


def _bajar_avisos_de_paneles() -> None:
    if "notifications" not in _tablas():
        return
    if "dashboard_notifications" not in _tablas():
        _crear_dashboard_notifications()
    org_col = "organization_id" if "organization_id" in _columnas("notifications") else "NULL"
    filas = _filas(f"SELECT id, {org_col} AS organization_id, user_id, resource, resource_id, is_read, read_at, "
                   "created_at FROM notifications WHERE resource LIKE :r", r=RECURSO_PANEL + ".%")
    ya = {r["id"] for r in _filas("SELECT id FROM dashboard_notifications")}
    for f in filas:
        if f["id"] not in ya:
            _bind().execute(sa.text(
                "INSERT INTO dashboard_notifications (id, organization_id, dashboard_key, event_type, "
                "recipient_user_id, payload_json, is_read, read_at, created_at) VALUES "
                "(:id, :o, :k, :e, :u, '{}', :r, :ra, :c)"),
                {"id": f["id"], "o": f.get("organization_id"), "k": (f.get("resource_id") or "")[:120],
                 "e": (f["resource"].split(".", 1)[1] if "." in f["resource"] else "otro")[:50],
                 "u": f["user_id"], "r": bool(f.get("is_read")), "ra": f.get("read_at"),
                 "c": f.get("created_at") or _ahora()})
        if not _filas("SELECT id FROM dashboard_notifications WHERE id = :i", i=f["id"]):
            raise MigracionNoCuadra(f"232 (bajar): el aviso de panel {f['id']} no volvió")
        _bind().execute(sa.text("DELETE FROM notifications WHERE id = :i"), {"i": f["id"]})
    largo = _filas("SELECT MAX(LENGTH(resource_id)) AS n FROM notifications")[0]["n"] or 0
    if largo <= 36:
        _cambiar_largo_de_resource_id(36)
    else:
        logger.warning("232 (bajar): hay resource_id de %s caracteres; notifications.resource_id se queda en 120",
                       largo)


# ── Alembic ──────────────────────────────────────────────────────────────────

def upgrade() -> None:
    _subir_festivos_de_empresa()
    _subir_secretos_de_slack()
    _subir_avisos_de_paneles()


def downgrade() -> None:
    _bajar_avisos_de_paneles()
    _bajar_secretos_de_slack()
    _bajar_festivos_de_empresa()
