"""Webhooks entrantes en un solo sitio (01-12-2026, DUPLICADOS.md D-17).

Había dos registros de webhooks entrantes y un registro de llamadas propio:

| Origen | Destino |
|---|---|
| `webhook_triggers` (disparadores de flujos, CAB) | `webhooks_entrantes` con el **mismo id**, `destino = flujo`, mismas columnas (`slug`, `secret` cifrado, `workflow_id`, `rule_id`, `field_mapping`, `fire_count`, `last_fired_at`, `slug_rotated_at`, `slug_expires_at`, `is_active`, `created_by`, `created_at`); `failure_count` 0 |
| `collaboration_webhooks` (webhooks de canales del chat) | `webhooks_entrantes` con el **mismo id**, `destino = canal_chat`: `workspace_id`, `direction`, `name`, `url`, `secret_token`, `secret_token_hash`, `target_channel_id`, `events`, `is_active`, `last_fired_at` = last_called_at, `failure_count`, `created_at`; `fire_count` 0 |
| `webhook_trigger_logs` (llamadas a los disparadores) | `webhooks_entrantes_recepciones` con el **mismo id**: `webhook_id` = trigger_id, `proveedor = disparador`, `payload`, `headers`, `status`, `error`, `received_at`; `intentos` 1; `procesado_at` = received_at si `ok` |

Desde aquí, TODA llamada entrante con empresa conocida (también GitHub, GitLab, Stripe, Jira,
DocuSign, Adobe Sign, Slack, WhatsApp, Teams, alertas y correo entrante) se anota en
`webhooks_entrantes_recepciones` y en la cadena común `audit_logs` (servicio `webhooks_entrantes`).

Comprobación fila a fila (cada fila de origen está en el destino con los mismos valores). Si algo no
cuadra (o un id de las dos tablas de registro coincide), para (`MigracionNoCuadra`) y **no borra
nada**. Solo entonces borra las tres tablas de origen.

RGPD y retención (GRC): `webhook_trigger_logs` no tenía retención; las recepciones tienen el tipo
`webhooks_entrantes_recepciones` (retención configurable y bloqueo legal). Los secretos siguen
cifrados (disparadores) o solo en huella (chat); la rotación de clave recorre `webhooks_entrantes.secret`.

Deshacer real: recrea las tres tablas con sus índices, copia de vuelta todo lo del registro (por
`destino`) y las recepciones de los disparadores (las migradas y las nuevas, con sus ids), comprueba
y borra las dos tablas nuevas. Las recepciones de proveedores (GitHub, Stripe…) no tienen tabla en el
esquema anterior: se cuentan en el log y su rastro sigue en `audit_logs` (resource `webhook.entrante`).

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md tabla B.2).

Revision ID: 251_webhooks_entrantes_comunes
Revises: 250_estados_de_tarea_un_modelo
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "251_webhooks_entrantes_comunes"
down_revision = "250_estados_de_tarea_un_modelo"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.251")

_TZ = sa.DateTime(timezone=True)
REGISTRO = "webhooks_entrantes"
RECEPCIONES = "webhooks_entrantes_recepciones"


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _filas(bind, sql, **params):
    return [dict(r) for r in bind.execute(sa.text(sql), params).mappings().all()]


def _instante(valor):
    if valor is None:
        return None
    if isinstance(valor, str):
        valor = datetime.fromisoformat(valor)
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def _mismo_instante(a, b) -> bool:
    a, b = _instante(a), _instante(b)
    if a is None or b is None:
        return a is b
    return abs((a - b).total_seconds()) < 1e-3


def _json(valor):
    if valor is None or isinstance(valor, (list, dict)):
        return valor
    try:
        return json.loads(valor)
    except (TypeError, ValueError):
        return valor


def _crear_destino(bind) -> None:
    tablas = _tablas(bind)
    if REGISTRO not in tablas:
        op.create_table(
            REGISTRO,
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("destino", sa.String(20), nullable=False),
            sa.Column("name", sa.String(255), nullable=False),
            sa.Column("slug", sa.String(100), nullable=True),
            sa.Column("slug_rotated_at", _TZ), sa.Column("slug_expires_at", _TZ),
            sa.Column("secret", sa.String(255)),
            sa.Column("workflow_id", sa.String(36), sa.ForeignKey("automation_workflows.id", ondelete="SET NULL")),
            sa.Column("rule_id", sa.String(36), sa.ForeignKey("automation_rules.id", ondelete="SET NULL")),
            sa.Column("field_mapping", sa.Text()),
            sa.Column("workspace_id", sa.String(36), sa.ForeignKey("collaboration_workspaces.id", ondelete="CASCADE")),
            sa.Column("target_channel_id", sa.String(36),
                      sa.ForeignKey("collaboration_channels.id", ondelete="SET NULL")),
            sa.Column("direction", sa.String(20)),
            sa.Column("url", sa.String(800)),
            sa.Column("secret_token", sa.String(160)),
            sa.Column("secret_token_hash", sa.String(64)),
            sa.Column("events", sa.JSON()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("last_fired_at", _TZ),
            sa.Column("fire_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        op.create_index("ix_webhooks_entrantes_slug", REGISTRO, ["slug"], unique=True)
        for c in ("organization_id", "destino", "workflow_id", "rule_id", "workspace_id", "target_channel_id",
                  "secret_token_hash", "created_by"):
            op.create_index(f"ix_webhooks_entrantes_{c}", REGISTRO, [c])
    if RECEPCIONES not in tablas:
        op.create_table(
            RECEPCIONES,
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("webhook_id", sa.String(36), sa.ForeignKey(f"{REGISTRO}.id", ondelete="CASCADE")),
            sa.Column("proveedor", sa.String(40), nullable=False),
            sa.Column("evento", sa.String(120)),
            sa.Column("id_externo", sa.String(200)),
            sa.Column("payload", sa.Text()),
            sa.Column("headers", sa.Text()),
            sa.Column("status", sa.String(20), nullable=False, server_default="ok"),
            sa.Column("error", sa.String(500)),
            sa.Column("intentos", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("siguiente_intento_at", _TZ),
            sa.Column("received_at", _TZ, server_default=sa.func.now()),
            sa.Column("procesado_at", _TZ),
        )
        for c in ("organization_id", "webhook_id", "proveedor", "received_at"):
            op.create_index(f"ix_{RECEPCIONES}_{c}", RECEPCIONES, [c])
        op.create_index("ix_webhooks_entrantes_recepciones_pendientes", RECEPCIONES, ["status", "siguiente_intento_at"])
        op.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS uq_webhooks_entrantes_recepciones_externo ON {RECEPCIONES} "
                   "(organization_id, proveedor, id_externo) WHERE id_externo IS NOT NULL")


def _insertar(tabla, filas, json_cols=(), tz_cols=()):
    if not filas:
        return
    t = sa.table(tabla, *[sa.column(c, sa.JSON) if c in json_cols else sa.column(c, _TZ) if c in tz_cols
                          else sa.column(c) for c in filas[0].keys()])
    for i in range(0, len(filas), 1000):
        op.bulk_insert(t, filas[i:i + 1000])


# ── Subir ─────────────────────────────────────────────────────────────────────

def _de_disparador(f) -> dict:
    return {
        "id": f["id"], "organization_id": f["organization_id"], "destino": "flujo", "name": f["name"],
        "slug": f.get("slug"), "slug_rotated_at": f.get("slug_rotated_at"), "slug_expires_at": f.get("slug_expires_at"),
        "secret": f.get("secret"), "workflow_id": f.get("workflow_id"), "rule_id": f.get("rule_id"),
        "field_mapping": f.get("field_mapping"), "workspace_id": None, "target_channel_id": None,
        "direction": None, "url": None, "secret_token": None, "secret_token_hash": None, "events": None,
        "is_active": True if f.get("is_active") is None else bool(f["is_active"]),
        "last_fired_at": f.get("last_fired_at"), "fire_count": int(f.get("fire_count") or 0), "failure_count": 0,
        "created_by": f.get("created_by"), "created_at": f.get("created_at"),
    }


def _de_chat(f) -> dict:
    return {
        "id": f["id"], "organization_id": f["organization_id"], "destino": "canal_chat", "name": f["name"],
        "slug": None, "slug_rotated_at": None, "slug_expires_at": None, "secret": None, "workflow_id": None,
        "rule_id": None, "field_mapping": None, "workspace_id": f.get("workspace_id"),
        "target_channel_id": f.get("target_channel_id"), "direction": f.get("direction"), "url": f.get("url"),
        "secret_token": f.get("secret_token"), "secret_token_hash": f.get("secret_token_hash"),
        "events": _json(f.get("events")) or [],
        "is_active": True if f.get("is_active") is None else bool(f["is_active"]),
        "last_fired_at": f.get("last_called_at"), "fire_count": 0, "failure_count": int(f.get("failure_count") or 0),
        "created_by": None, "created_at": f.get("created_at"),
    }


def _de_llamada(f) -> dict:
    estado = f.get("status") or "ok"
    return {
        "id": f["id"], "organization_id": f["organization_id"], "webhook_id": f["trigger_id"],
        "proveedor": "disparador", "evento": None, "id_externo": None, "payload": f.get("payload"),
        "headers": f.get("headers"), "status": estado, "error": f.get("error"), "intentos": 1,
        "siguiente_intento_at": None, "received_at": f.get("received_at"),
        "procesado_at": f.get("received_at") if estado == "ok" else None,
    }


_COMPROBAR_REGISTRO = ("organization_id", "destino", "name", "slug", "secret", "workflow_id", "rule_id",
                       "field_mapping", "workspace_id", "target_channel_id", "direction", "url", "secret_token",
                       "secret_token_hash", "fire_count", "failure_count", "created_by")
_COMPROBAR_LLAMADA = ("organization_id", "webhook_id", "proveedor", "payload", "headers", "status", "error")


def _comprobar(bind, tabla, esperadas, campos, instantes, json_cols=()) -> None:
    reales = {}
    ids = [e["id"] for e in esperadas]
    for i in range(0, len(ids), 500):
        q = sa.text(f"SELECT * FROM {tabla} WHERE id IN :ids").bindparams(sa.bindparam("ids", expanding=True))
        for r in bind.execute(q, {"ids": ids[i:i + 500]}).mappings():
            reales[r["id"]] = dict(r)
    fallos = []
    for e in esperadas:
        r = reales.get(e["id"])
        if r is None:
            fallos.append((e["id"], "falta"))
            continue
        for c in campos:
            if (r[c] if r[c] is None else str(r[c])) != (e[c] if e[c] is None else str(e[c])):
                fallos.append((e["id"], c))
        for c in json_cols:
            if _json(r[c]) != _json(e[c]):
                fallos.append((e["id"], c))
        if bool(r.get("is_active", True)) != bool(e.get("is_active", True)):
            fallos.append((e["id"], "is_active"))
        for c in instantes:
            if not _mismo_instante(r[c], e[c]):
                fallos.append((e["id"], c))
    if fallos:
        raise MigracionNoCuadra(f"251: {tabla} no cuadra en {len(fallos)} puntos (no se borra nada): {fallos[:20]}")


def upgrade() -> None:
    bind = op.get_bind()
    _crear_destino(bind)
    tablas = _tablas(bind)
    disparadores = _filas(bind, "SELECT * FROM webhook_triggers") if "webhook_triggers" in tablas else []
    del_chat = _filas(bind, "SELECT * FROM collaboration_webhooks") if "collaboration_webhooks" in tablas else []
    llamadas = _filas(bind, "SELECT * FROM webhook_trigger_logs") if "webhook_trigger_logs" in tablas else []

    comunes = {f["id"] for f in disparadores} & {f["id"] for f in del_chat}
    if comunes:
        raise MigracionNoCuadra(f"251: ids repetidos entre disparadores y webhooks del chat (no se borra nada): "
                                f"{sorted(comunes)[:20]}")
    ya = {r["id"] for r in _filas(bind, f"SELECT id FROM {REGISTRO}")}
    registro = [_de_disparador(f) for f in disparadores] + [_de_chat(f) for f in del_chat]
    _insertar(REGISTRO, [e for e in registro if e["id"] not in ya], json_cols=("events",),
              tz_cols=("slug_rotated_at", "slug_expires_at", "last_fired_at", "created_at"))
    ya = {r["id"] for r in _filas(bind, f"SELECT id FROM {RECEPCIONES}")}
    recepciones = [_de_llamada(f) for f in llamadas]
    _insertar(RECEPCIONES, [e for e in recepciones if e["id"] not in ya],
              tz_cols=("siguiente_intento_at", "received_at", "procesado_at"))
    logger.info("251: %d disparadores, %d webhooks del chat y %d llamadas al registro común",
                len(disparadores), len(del_chat), len(llamadas))

    _comprobar(bind, REGISTRO, registro, _COMPROBAR_REGISTRO,
               ("slug_rotated_at", "slug_expires_at", "last_fired_at", "created_at"), json_cols=("events",))
    _comprobar(bind, RECEPCIONES, recepciones, _COMPROBAR_LLAMADA, ("received_at",))

    for tabla in ("webhook_trigger_logs", "webhook_triggers", "collaboration_webhooks"):
        if tabla in tablas:
            op.drop_table(tabla)
            logger.info("251: %s retirada (sus filas están en el registro común)", tabla)


# ── Bajar ─────────────────────────────────────────────────────────────────────

def downgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if REGISTRO not in tablas:
        return
    if "webhook_triggers" not in tablas:
        op.create_table(
            "webhook_triggers",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("name", sa.String(255), nullable=False),
            sa.Column("slug", sa.String(100), nullable=False),
            sa.Column("slug_rotated_at", _TZ), sa.Column("slug_expires_at", _TZ),
            sa.Column("secret", sa.String(255)),
            sa.Column("workflow_id", sa.String(36), sa.ForeignKey("automation_workflows.id", ondelete="SET NULL")),
            sa.Column("rule_id", sa.String(36), sa.ForeignKey("automation_rules.id", ondelete="SET NULL")),
            sa.Column("is_active", sa.Boolean()),
            sa.Column("last_fired_at", _TZ),
            sa.Column("fire_count", sa.Integer()),
            sa.Column("field_mapping", sa.Text()),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        op.create_index("ix_webhook_triggers_slug", "webhook_triggers", ["slug"], unique=True)
        for c in ("organization_id", "workflow_id", "rule_id", "created_by"):
            op.create_index(f"ix_webhook_triggers_{c}", "webhook_triggers", [c])
    if "webhook_trigger_logs" not in tablas:
        op.create_table(
            "webhook_trigger_logs",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("trigger_id", sa.String(36), sa.ForeignKey("webhook_triggers.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("payload", sa.Text()), sa.Column("headers", sa.Text()),
            sa.Column("status", sa.String(20)), sa.Column("error", sa.String(500)),
            sa.Column("received_at", _TZ, server_default=sa.func.now()),
        )
        for c in ("organization_id", "trigger_id"):
            op.create_index(f"ix_webhook_trigger_logs_{c}", "webhook_trigger_logs", [c])
    if "collaboration_webhooks" not in tablas:
        op.create_table(
            "collaboration_webhooks",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("workspace_id", sa.String(36), sa.ForeignKey("collaboration_workspaces.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("direction", sa.String(20), nullable=False),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("url", sa.String(800)),
            sa.Column("secret_token", sa.String(160), nullable=False),
            sa.Column("secret_token_hash", sa.String(64)),
            sa.Column("target_channel_id", sa.String(36),
                      sa.ForeignKey("collaboration_channels.id", ondelete="SET NULL")),
            sa.Column("events", sa.JSON(), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("last_called_at", _TZ),
            sa.Column("failure_count", sa.Integer(), nullable=False),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
        )
        for c in ("organization_id", "workspace_id", "target_channel_id"):
            op.create_index(f"ix_collaboration_webhooks_{c}", "collaboration_webhooks", [c])

    registro = _filas(bind, f"SELECT * FROM {REGISTRO}")
    disparadores = [{
        "id": f["id"], "organization_id": f["organization_id"], "name": f["name"], "slug": f["slug"] or f["id"],
        "slug_rotated_at": f["slug_rotated_at"], "slug_expires_at": f["slug_expires_at"], "secret": f["secret"],
        "workflow_id": f["workflow_id"], "rule_id": f["rule_id"], "is_active": bool(f["is_active"]),
        "last_fired_at": f["last_fired_at"], "fire_count": f["fire_count"], "field_mapping": f["field_mapping"],
        "created_by": f["created_by"], "created_at": f["created_at"],
    } for f in registro if f["destino"] == "flujo"]
    sin_espacio = [f["id"] for f in registro if f["destino"] == "canal_chat" and not f["workspace_id"]]
    del_chat = [{
        "id": f["id"], "organization_id": f["organization_id"], "workspace_id": f["workspace_id"],
        "direction": f["direction"] or "incoming", "name": (f["name"] or "")[:120], "url": f["url"],
        "secret_token": f["secret_token"] or "••••", "secret_token_hash": f["secret_token_hash"],
        "target_channel_id": f["target_channel_id"], "events": _json(f["events"]) or [],
        "is_active": bool(f["is_active"]), "last_called_at": f["last_fired_at"],
        "failure_count": f["failure_count"] or 0, "created_at": f["created_at"],
    } for f in registro if f["destino"] == "canal_chat" and f["workspace_id"]]
    if sin_espacio:
        raise MigracionNoCuadra(f"251 (deshacer): webhooks del chat sin espacio (no caben en la tabla antigua): "
                                f"{sin_espacio[:20]}")
    ids_disp = {d["id"] for d in disparadores}
    llamadas = [{
        "id": f["id"], "organization_id": f["organization_id"], "trigger_id": f["webhook_id"],
        "payload": f["payload"], "headers": f["headers"], "status": f["status"], "error": f["error"],
        "received_at": f["received_at"],
    } for f in _filas(bind, f"SELECT * FROM {RECEPCIONES} WHERE proveedor = 'disparador'")
        if f["webhook_id"] in ids_disp]
    otras = bind.execute(sa.text(f"SELECT COUNT(*) FROM {RECEPCIONES} WHERE proveedor <> 'disparador'")).scalar()

    for tabla, filas, js, tz in (
        ("webhook_triggers", disparadores, (), ("slug_rotated_at", "slug_expires_at", "last_fired_at", "created_at")),
        ("collaboration_webhooks", del_chat, ("events",), ("last_called_at", "created_at")),
        ("webhook_trigger_logs", llamadas, (), ("received_at",)),
    ):
        ya = {r["id"] for r in _filas(bind, f"SELECT id FROM {tabla}")}
        _insertar(tabla, [f for f in filas if f["id"] not in ya], json_cols=js, tz_cols=tz)
        presentes = {r["id"] for r in _filas(bind, f"SELECT id FROM {tabla}")}
        faltan = [f["id"] for f in filas if f["id"] not in presentes]
        if faltan:
            raise MigracionNoCuadra(f"251 (deshacer): {tabla} no cuadra: faltan {faltan[:20]}")
    if otras:
        logger.warning("251 (deshacer): %d recepciones de proveedores no tienen tabla en el esquema anterior; "
                       "su rastro sigue en audit_logs (resource webhook.entrante)", otras)
    op.drop_table(RECEPCIONES)
    op.drop_table(REGISTRO)
