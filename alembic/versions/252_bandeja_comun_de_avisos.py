"""Una sola bandeja de avisos y alertas (01-12-2026, DUPLICADOS.md D-28 resto).

`notifications` pasa a ser la bandeja común (`app/models/avisos.py`, herencia de una sola tabla con
`canal` como discriminador). Se le añaden las columnas comunes y se copian, con los **mismos ids**:

| Origen | `canal` | Correspondencia |
|---|---|---|
| (filas que ya estaban) | `general` | sin cambios |
| `collaboration_notifications` | `chat` | user_id, client_user_id, kind → subtipo, conversation_id, message_id, title, body, payload, is_read, delivered_email, delivered_push, created_at, read_at |
| `alerts` | `alerta` | is_active, alert_type → subtipo, severity → severidad, user_id, project_id, task_id, title, description → body, title_key/params → titulo_clave/params, description_key/params → cuerpo_clave/params, value → valor, threshold → umbral, dedup_key → clave_dedup, is_read, is_resolved → resuelta, resolved_at/by → resuelta_en/por, email_sent → delivered_email, slack_sent → delivered_slack, created_at |
| `resource_alerts` | `alerta_recurso` | user_id, alert_type → subtipo, context → detalle, severity → severidad, triggered_at → created_at, acknowledged_at/by → reconocida_en/por |
| `imputation_alerts` | `alerta_imputacion` | user_id, alert_date → fecha, alert_type → subtipo, created_at, dismissed_at → reconocida_en |
| `sw_risk_alert_log` | `aviso_riesgo_sw` | kind → subtipo, alert_key → clave_dedup, recipients → contador, summary → body, sent_at → enviado_en (y created_at), clave_unica = kind:alert_key |
| `alm_renewal_alerts` | `aviso_renovacion_alm` | entity_type → resource, entity_id → resource_id, kind → subtipo, reference_date → fecha_referencia, alert_date → fecha, days_before → dias, is_sent → enviada, sent_at → enviado_en, recipient_id → user_id, created_at, clave_unica = entidad:id:tipo:fecha (si hay fecha) |
| `sd_monitoring_alerts` | `alerta_monitorizacion` | source → subtipo, dedupe_key → clave_dedup, status → estado, severity → severidad, title, description → body, ci_id, ticket_id, occurrences → contador, first_seen_at → created_at, last_seen_at → ultima_vez, resolved_at → resuelta_en |

Esquema de `notifications`: `user_id` y `type` admiten nulo (alertas sin persona, avisos del portal y
del chat sin tipo de campana), `title` pasa a `VARCHAR(500)` y admite nulo, `body` pasa a `TEXT`.
Columnas nuevas (todas con nulo o con valor por defecto), sus índices, el índice
`ix_notifications_bandeja` y la restricción `uq_notifications_clave_unica` (empresa, canal,
clave_unica), que sustituye a `uq_sw_risk_alert_log` y `uq_alm_renewal_alert_once`.

Comprobación fila a fila de cada tabla (todas las columnas de la correspondencia). Si algo no cuadra,
para (`MigracionNoCuadra`) y **no borra nada**. Las filas que no caben (sin empresa: la columna es
obligatoria en la bandeja) se quedan en su tabla de origen, que entonces no se borra (aviso en el
registro); el resto de tablas, comprobadas, se borran. En PostgreSQL se borran también los tipos
`ENUM` que solo usaban esas tablas (`notificationkind`, `alerttype`, `alertseverity`,
`resourcealerttype`).

GRC: RGPD (la copia genérica recorre `notifications` por `user_id`/`client_user_id`; la baja de un
usuario del portal borra sus avisos de la bandeja); retención y bloqueo legal por tipo sin cambio de
alcance (`notifications` = la campana, `sw_risk_alert_log` = sus filas); ninguna de las otras tablas
tenía retención.

Deshacer real: recrea las siete tablas (con sus índices, restricciones y tipos), devuelve cada fila
de su canal con su id, la comprueba, la borra de la bandeja y deja `notifications` como estaba
(las columnas nuevas fuera; título y cuerpo recortados a 255 y 1000 si algo escrito después no cabe,
con aviso en el registro). Lo escrito después de subir que no cabe en la tabla antigua (un tipo fuera de su
ENUM, una alerta de recurso o de imputación sin persona) no se puede devolver: se cuenta en el registro.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md tabla B.2).

Revision ID: 252_bandeja_comun_de_avisos
Revises: 251_webhooks_entrantes_comunes
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "252_bandeja_comun_de_avisos"
down_revision = "251_webhooks_entrantes_comunes"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.252")

_TZ = sa.DateTime(timezone=True)

#: Tipos ENUM de PostgreSQL que solo usaban las tablas de origen (valores para recrearlos al deshacer).
ENUMS = {
    "notificationkind": ("message", "mention", "reply", "reaction", "call", "join", "leave", "bot", "moderation",
                         "system"),
    "alerttype": ("overload", "burnout_risk", "budget_exceeded", "budget_critical", "deadline_risk", "task_blocked",
                  "hours_deviation", "no_imputation", "automation", "budget_forecast_overrun"),
    "alertseverity": ("info", "warning", "critical"),
    "resourcealerttype": ("overload_warning", "skill_gap", "no_utilization"),
}

#: Columnas nuevas de `notifications`: (nombre, tipo, opciones).
NUEVAS = (
    ("canal", lambda: sa.String(30), {"nullable": False, "server_default": "general"}),
    ("client_user_id", lambda: sa.String(36), {}),
    ("subtipo", lambda: sa.String(50), {}),
    ("severidad", lambda: sa.String(30), {}),
    ("estado", lambda: sa.String(20), {}),
    ("titulo_clave", lambda: sa.String(120), {}),
    ("titulo_params", sa.JSON, {}),
    ("cuerpo_clave", lambda: sa.String(120), {}),
    ("cuerpo_params", sa.JSON, {}),
    ("payload", sa.JSON, {}),
    ("detalle", sa.Text, {}),
    ("conversation_id", lambda: sa.String(36), {}),
    ("message_id", lambda: sa.String(36), {}),
    ("project_id", lambda: sa.String(36), {}),
    ("task_id", lambda: sa.String(36), {}),
    ("ticket_id", lambda: sa.String(36), {}),
    ("ci_id", lambda: sa.String(36), {}),
    ("valor", sa.Float, {}),
    ("umbral", sa.Float, {}),
    ("contador", sa.Integer, {}),
    ("dias", sa.Integer, {}),
    ("fecha", sa.Date, {}),
    ("fecha_referencia", sa.Date, {}),
    ("clave_dedup", lambda: sa.String(255), {}),
    ("clave_unica", lambda: sa.String(255), {}),
    ("resuelta", sa.Boolean, {"server_default": "0"}),
    ("resuelta_en", lambda: _TZ, {}),
    ("resuelta_por", lambda: sa.String(36), {}),
    ("reconocida_en", lambda: _TZ, {}),
    ("reconocida_por", lambda: sa.String(36), {}),
    ("delivered_email", sa.Boolean, {"server_default": "0"}),
    ("delivered_push", sa.Boolean, {"server_default": "0"}),
    ("delivered_slack", sa.Boolean, {"server_default": "0"}),
    ("enviada", sa.Boolean, {"server_default": "0"}),
    ("enviado_en", lambda: _TZ, {}),
    ("ultima_vez", lambda: _TZ, {}),
)
#: Claves ajenas de las columnas nuevas: columna → (tabla, ondelete).
CLAVES_AJENAS = {
    "client_user_id": ("client_users", "CASCADE"),
    "conversation_id": ("collaboration_conversations", "CASCADE"),
    "message_id": ("collaboration_messages", "CASCADE"),
    "project_id": ("projects", "CASCADE"),
    "task_id": ("tasks", "CASCADE"),
    "ticket_id": ("sd_tickets", "SET NULL"),
    "ci_id": ("sd_configuration_items", "SET NULL"),
    "resuelta_por": ("users", "SET NULL"),
    "reconocida_por": ("users", "SET NULL"),
}
#: Índices `ix_notifications_<columna>` de las columnas nuevas (los `index=True` del modelo).
INDICES = ("canal", "client_user_id", "subtipo", "estado", "conversation_id", "message_id", "project_id", "task_id",
           "ticket_id", "ci_id", "fecha", "clave_dedup", "resuelta_por", "reconocida_por")

ORIGENES = ("collaboration_notifications", "alerts", "resource_alerts", "imputation_alerts", "sw_risk_alert_log",
            "alm_renewal_alerts", "sd_monitoring_alerts")
CANAL_DE = {"collaboration_notifications": "chat", "alerts": "alerta", "resource_alerts": "alerta_recurso",
            "imputation_alerts": "alerta_imputacion", "sw_risk_alert_log": "aviso_riesgo_sw",
            "alm_renewal_alerts": "aviso_renovacion_alm", "sd_monitoring_alerts": "alerta_monitorizacion"}


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Ayudas ────────────────────────────────────────────────────────────────────

def _es_pg(bind) -> bool:
    return bind.dialect.name == "postgresql"


def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _filas(bind, tabla, where: str = ""):
    return [dict(r) for r in bind.execute(sa.text(f"SELECT * FROM {tabla} {where}")).mappings().all()]  # noqa: S608 - tabla fija


def _existentes(bind, tabla: str, ids) -> dict:
    ids = [i for i in set(ids) if i]
    salida = {}
    for i in range(0, len(ids), 500):
        q = sa.text(f"SELECT * FROM {tabla} WHERE id IN :ids").bindparams(sa.bindparam("ids", expanding=True))  # noqa: S608 - tabla fija
        for r in bind.execute(q, {"ids": ids[i:i + 500]}).mappings().all():
            salida[r["id"]] = dict(r)
    return salida


def _borrar_ids(bind, tabla: str, ids) -> None:
    ids = list(ids)
    for i in range(0, len(ids), 500):
        bind.execute(sa.text(f"DELETE FROM {tabla} WHERE id IN :ids").bindparams(  # noqa: S608 - tabla fija
            sa.bindparam("ids", expanding=True)), {"ids": ids[i:i + 500]})


def _instante(valor):
    if valor is None:
        return None
    if isinstance(valor, str):
        valor = datetime.fromisoformat(valor)
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def _fecha(valor):
    if valor is None or isinstance(valor, date) and not isinstance(valor, datetime):
        return valor
    if isinstance(valor, datetime):
        return valor.date()
    return date.fromisoformat(str(valor)[:10])


def _json(valor):
    if valor is None or isinstance(valor, (dict, list)):
        return valor
    try:
        return json.loads(valor)
    except (TypeError, ValueError):
        return valor


def _bool(v):
    return None if v is None else bool(v)


def _igual(a, b) -> bool:
    """Igualdad tolerante a los tipos que devuelve cada base (fechas en texto en SQLite, 0/1...)."""
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-9
    if isinstance(a, (dict, list)) or isinstance(b, (dict, list)):
        return _json(a) == _json(b)
    if isinstance(a, datetime) or isinstance(b, datetime):
        try:
            return abs((_instante(a) - _instante(b)).total_seconds()) < 1e-3
        except (TypeError, ValueError):
            return False
    if isinstance(a, date) or isinstance(b, date):
        return _fecha(a) == _fecha(b)
    return str(a) == str(b)


def _enum(bind, nombre: str):
    """Columna ENUM de un tipo de PostgreSQL que puede existir ya (al deshacer); en SQLite, ENUM normal."""
    if _es_pg(bind):
        from sqlalchemy.dialects import postgresql
        tipo = postgresql.ENUM(*ENUMS[nombre], name=nombre)
        tipo.create(bind, checkfirst=True)
        return postgresql.ENUM(*ENUMS[nombre], name=nombre, create_type=False)
    return sa.Enum(*ENUMS[nombre], name=nombre)


def _tipo_de_aviso(bind):
    """El tipo existente de `notifications.type` (ENUM de PostgreSQL ya creado; texto en SQLite)."""
    if _es_pg(bind):
        from sqlalchemy.dialects import postgresql
        return postgresql.ENUM(name="notificationtype", create_type=False)
    return sa.String(50)


# ── Esquema de la bandeja ─────────────────────────────────────────────────────

def _ampliar_bandeja(bind) -> None:
    hay = _columnas(bind, "notifications")
    with op.batch_alter_table("notifications") as t:
        for nombre, tipo, opciones in NUEVAS:
            if nombre in hay:
                continue
            fk = CLAVES_AJENAS.get(nombre)
            args = [sa.ForeignKey(f"{fk[0]}.id", ondelete=fk[1], name=f"fk_notifications_{nombre}")] if fk else []
            t.add_column(sa.Column(nombre, tipo(), *args, nullable=opciones.get("nullable", True),
                                   server_default=opciones.get("server_default")))
        t.alter_column("user_id", existing_type=sa.String(36), nullable=True)
        t.alter_column("type", existing_type=_tipo_de_aviso(bind), nullable=True)
        t.alter_column("title", existing_type=sa.String(255), type_=sa.String(500), nullable=True)
        t.alter_column("body", existing_type=sa.String(1000), type_=sa.Text())
    indices = {i["name"] for i in sa.inspect(bind).get_indexes("notifications")}
    for c in INDICES:
        if f"ix_notifications_{c}" not in indices:
            op.create_index(f"ix_notifications_{c}", "notifications", [c])
    if "ix_notifications_bandeja" not in indices:
        op.create_index("ix_notifications_bandeja", "notifications", ["canal", "user_id", "is_read"])
    unicos = {u["name"] for u in sa.inspect(bind).get_unique_constraints("notifications")}
    if "uq_notifications_clave_unica" not in unicos:
        with op.batch_alter_table("notifications") as t:
            t.create_unique_constraint("uq_notifications_clave_unica", ["organization_id", "canal", "clave_unica"])


# ── Origen → fila de la bandeja ───────────────────────────────────────────────

def _base(f, canal: str, **kw) -> dict:
    fila = {"id": f["id"], "organization_id": f.get("organization_id"), "canal": canal, "is_active": True}
    fila.update(kw)
    return fila


def _de_chat(f):
    return _base(f, "chat", user_id=f.get("user_id"), client_user_id=f.get("client_user_id"), subtipo=f.get("kind"),
                 conversation_id=f.get("conversation_id"), message_id=f.get("message_id"), title=f.get("title"),
                 body=f.get("body"), payload=_json(f.get("payload")), is_read=_bool(f.get("is_read")),
                 delivered_email=_bool(f.get("delivered_email")), delivered_push=_bool(f.get("delivered_push")),
                 created_at=f.get("created_at"), read_at=f.get("read_at"))


def _de_alerta(f):
    fila = _base(f, "alerta", subtipo=f.get("alert_type"), severidad=f.get("severity"), user_id=f.get("user_id"),
                 project_id=f.get("project_id"), task_id=f.get("task_id"), title=f.get("title"),
                 body=f.get("description"), titulo_clave=f.get("title_key"), titulo_params=_json(f.get("title_params")),
                 cuerpo_clave=f.get("description_key"), cuerpo_params=_json(f.get("description_params")),
                 valor=f.get("value"), umbral=f.get("threshold"), clave_dedup=f.get("dedup_key"),
                 is_read=_bool(f.get("is_read")), resuelta=_bool(f.get("is_resolved")),
                 resuelta_en=f.get("resolved_at"), resuelta_por=f.get("resolved_by"),
                 delivered_email=_bool(f.get("email_sent")), delivered_slack=_bool(f.get("slack_sent")),
                 created_at=f.get("created_at"))
    if "is_active" in f:
        fila["is_active"] = bool(f["is_active"]) if f["is_active"] is not None else True
    return fila


def _de_recurso(f):
    return _base(f, "alerta_recurso", user_id=f.get("user_id"), subtipo=f.get("alert_type"), detalle=f.get("context"),
                 severidad=f.get("severity"), created_at=f.get("triggered_at"),
                 reconocida_en=f.get("acknowledged_at"), reconocida_por=f.get("acknowledged_by"))


def _de_imputacion(f):
    return _base(f, "alerta_imputacion", user_id=f.get("user_id"), fecha=_fecha(f.get("alert_date")),
                 subtipo=f.get("alert_type"), created_at=f.get("created_at"), reconocida_en=f.get("dismissed_at"))


def _de_riesgo(f):
    return _base(f, "aviso_riesgo_sw", subtipo=f.get("kind"), clave_dedup=f.get("alert_key"),
                 contador=f.get("recipients"), body=f.get("summary"), enviado_en=f.get("sent_at"),
                 created_at=f.get("sent_at"), enviada=True,
                 clave_unica=f"{f.get('kind')}:{f.get('alert_key')}"[:255])


def _de_renovacion(f):
    ref = _fecha(f.get("reference_date"))
    return _base(f, "aviso_renovacion_alm", resource=f.get("entity_type"), resource_id=f.get("entity_id"),
                 subtipo=f.get("kind"), fecha_referencia=ref, fecha=_fecha(f.get("alert_date")),
                 dias=f.get("days_before"), enviada=_bool(f.get("is_sent")), enviado_en=f.get("sent_at"),
                 user_id=f.get("recipient_id"), created_at=f.get("created_at"),
                 clave_unica=(f"{f.get('entity_type')}:{f.get('entity_id')}:{f.get('kind')}:{ref.isoformat()}"[:255]
                              if ref is not None else None))


def _de_monitorizacion(f):
    return _base(f, "alerta_monitorizacion", subtipo=f.get("source"), clave_dedup=f.get("dedupe_key"),
                 estado=f.get("status"), severidad=f.get("severity"), title=f.get("title"),
                 body=f.get("description"), ci_id=f.get("ci_id"), ticket_id=f.get("ticket_id"),
                 contador=f.get("occurrences"), created_at=f.get("first_seen_at"),
                 ultima_vez=f.get("last_seen_at"), resuelta_en=f.get("resolved_at"))


A_BANDEJA = {"collaboration_notifications": _de_chat, "alerts": _de_alerta, "resource_alerts": _de_recurso,
             "imputation_alerts": _de_imputacion, "sw_risk_alert_log": _de_riesgo,
             "alm_renewal_alerts": _de_renovacion, "sd_monitoring_alerts": _de_monitorizacion}
#: Columnas JSON de la bandeja (en PostgreSQL no admiten un texto sin tipo).
_JSON = ("payload", "titulo_params", "cuerpo_params")


def _insertar(bind, tabla, filas, json_cols=()) -> int:
    if not filas:
        return 0
    ya = _existentes(bind, tabla, [f["id"] for f in filas])
    nuevas = [f for f in filas if f["id"] not in ya]
    # Agrupadas por forma: `created_at` vacío lo pone la base.
    grupos: dict[tuple, list] = {}
    for f in nuevas:
        limpia = {k: v for k, v in f.items() if not (k == "created_at" and v is None)}
        grupos.setdefault(tuple(sorted(limpia)), []).append(limpia)
    for columnas, lote in grupos.items():
        # `none_as_null`: un None es NULL de SQL, no el JSON `null` (la comprobación lo exige igual).
        t = sa.table(tabla, *[sa.column(c, sa.JSON(none_as_null=True)) if c in json_cols else sa.column(c)
                              for c in columnas])
        for i in range(0, len(lote), 1000):
            op.bulk_insert(t, lote[i:i + 1000])
    return len(nuevas)


# ── Subir ─────────────────────────────────────────────────────────────────────

def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    _ampliar_bandeja(bind)
    usuarios = {r[0] for r in bind.execute(sa.text("SELECT id FROM users"))}
    for origen in ORIGENES:
        if origen not in tablas:
            continue
        filas = _filas(bind, origen)
        copiables, sin_sitio = [], []
        for f in filas:
            fila = A_BANDEJA[origen](f)
            if not fila.get("organization_id"):
                sin_sitio.append(f["id"])
                continue
            if origen == "alm_renewal_alerts" and fila.get("user_id") and fila["user_id"] not in usuarios:
                fila["user_id"] = None        # la clave ajena era SET NULL
            copiables.append(fila)
        # Mismo id ya en la bandeja con otro canal: no se mezcla nada.
        ya = _existentes(bind, "notifications", [f["id"] for f in copiables])
        for f in copiables:
            if f["id"] in ya and ya[f["id"]]["canal"] != f["canal"]:
                raise MigracionNoCuadra(f"252: el id {f['id']} de {origen} ya está en la bandeja con otro canal")
        n = _insertar(bind, "notifications", copiables, _JSON)
        # Comprobación fila a fila.
        dest = _existentes(bind, "notifications", [f["id"] for f in copiables])
        for f in copiables:
            d = dest.get(f["id"])
            if d is None:
                raise MigracionNoCuadra(f"252: falta en la bandeja la fila {f['id']} de {origen}")
            for c, v in f.items():
                if c == "created_at" and v is None:
                    continue
                if not _igual(d[c], v):
                    raise MigracionNoCuadra(f"252: la fila {f['id']} de {origen} no cuadra en {c}: {d[c]!r} != {v!r}")
        logger.info("252: %s -> notifications (%s): %d filas copiadas, %d comprobadas",
                    origen, CANAL_DE[origen], n, len(copiables))
        if sin_sitio:
            _borrar_ids(bind, origen, [f["id"] for f in copiables])
            logger.warning("252: %d filas de %s sin empresa no caben en la bandeja: se quedan en su tabla, que no "
                           "se borra", len(sin_sitio), origen)
        else:
            op.drop_table(origen)
    if _es_pg(bind):
        for nombre in ENUMS:
            bind.execute(sa.text(
                f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_attribute a JOIN pg_type t ON a.atttypid = t.oid "  # noqa: S608 - nombre fijo
                f"WHERE t.typname = '{nombre}' AND a.attnum > 0 AND NOT a.attisdropped) THEN "
                f"DROP TYPE IF EXISTS {nombre}; END IF; END $$"))


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _org_fk():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _crear_origenes(bind) -> None:
    tablas = _tablas(bind)
    if "collaboration_notifications" not in tablas:
        op.create_table(
            "collaboration_notifications",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE")),
            sa.Column("client_user_id", sa.String(36), sa.ForeignKey("client_users.id", ondelete="CASCADE")),
            sa.Column("kind", _enum(bind, "notificationkind"), nullable=False),
            sa.Column("conversation_id", sa.String(36),
                      sa.ForeignKey("collaboration_conversations.id", ondelete="CASCADE")),
            sa.Column("message_id", sa.String(36), sa.ForeignKey("collaboration_messages.id", ondelete="CASCADE")),
            sa.Column("title", sa.String(200), nullable=False), sa.Column("body", sa.Text()),
            sa.Column("payload", sa.JSON(), nullable=False), sa.Column("is_read", sa.Boolean(), nullable=False),
            sa.Column("delivered_email", sa.Boolean(), nullable=False),
            sa.Column("delivered_push", sa.Boolean(), nullable=False),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
            sa.Column("read_at", _TZ),
        )
        for c in ("client_user_id", "conversation_id", "created_at", "is_read", "organization_id", "user_id",
                  "message_id"):
            op.create_index(f"ix_collaboration_notifications_{c}", "collaboration_notifications", [c])
    if "alerts" not in tablas:
        op.create_table(
            "alerts",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
            sa.Column("alert_type", _enum(bind, "alerttype"), nullable=False),
            sa.Column("severity", _enum(bind, "alertseverity"), nullable=False),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE")),
            sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE")),
            sa.Column("task_id", sa.String(36), sa.ForeignKey("tasks.id", ondelete="CASCADE")),
            sa.Column("title", sa.String(255), nullable=False), sa.Column("description", sa.Text()),
            sa.Column("title_key", sa.String(120)), sa.Column("title_params", sa.JSON()),
            sa.Column("description_key", sa.String(120)), sa.Column("description_params", sa.JSON()),
            sa.Column("value", sa.Float()), sa.Column("threshold", sa.Float()), sa.Column("dedup_key", sa.String(200)),
            sa.Column("is_read", sa.Boolean()), sa.Column("is_resolved", sa.Boolean()),
            sa.Column("resolved_at", _TZ),
            sa.Column("resolved_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("email_sent", sa.Boolean()), sa.Column("slack_sent", sa.Boolean()),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        for c in ("organization_id", "is_active", "alert_type", "user_id", "project_id", "task_id", "dedup_key",
                  "resolved_by"):
            op.create_index(f"ix_alerts_{c}", "alerts", [c])
    if "resource_alerts" not in tablas:
        op.create_table(
            "resource_alerts",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("alert_type", _enum(bind, "resourcealerttype"), nullable=False),
            sa.Column("context", sa.Text()), sa.Column("severity", sa.String(20)),
            sa.Column("triggered_at", _TZ, server_default=sa.func.now()), sa.Column("acknowledged_at", _TZ),
            sa.Column("acknowledged_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
        )
        for c in ("organization_id", "user_id", "alert_type", "triggered_at", "acknowledged_by"):
            op.create_index(f"ix_resource_alerts_{c}", "resource_alerts", [c])
    if "imputation_alerts" not in tablas:
        op.create_table(
            "imputation_alerts",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("alert_date", sa.Date(), nullable=False), sa.Column("alert_type", sa.String(50)),
            sa.Column("created_at", _TZ, server_default=sa.func.now()), sa.Column("dismissed_at", _TZ),
        )
        for c in ("organization_id", "user_id", "alert_date"):
            op.create_index(f"ix_imputation_alerts_{c}", "imputation_alerts", [c])
    if "sw_risk_alert_log" not in tablas:
        op.create_table(
            "sw_risk_alert_log",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("kind", sa.String(20), nullable=False), sa.Column("alert_key", sa.String(200), nullable=False),
            sa.Column("recipients", sa.Integer(), nullable=False, server_default="0"), sa.Column("summary", sa.Text()),
            sa.Column("sent_at", _TZ, server_default=sa.func.now()),
            sa.UniqueConstraint("organization_id", "kind", "alert_key", name="uq_sw_risk_alert_log"),
        )
        for c in ("organization_id", "sent_at"):
            op.create_index(f"ix_sw_risk_alert_log_{c}", "sw_risk_alert_log", [c])
    if "alm_renewal_alerts" not in tablas:
        op.create_table(
            "alm_renewal_alerts",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("entity_type", sa.String(20), nullable=False), sa.Column("entity_id", sa.String(36), nullable=False),
            sa.Column("kind", sa.String(20), nullable=False, server_default="notice"),
            sa.Column("reference_date", sa.Date()), sa.Column("alert_date", sa.Date(), nullable=False),
            sa.Column("days_before", sa.Integer(), nullable=False), sa.Column("is_sent", sa.Boolean()),
            sa.Column("sent_at", _TZ),
            sa.Column("recipient_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
            sa.UniqueConstraint("organization_id", "entity_type", "entity_id", "kind", "reference_date",
                                name="uq_alm_renewal_alert_once"),
        )
        for c in ("organization_id", "recipient_id"):
            op.create_index(f"ix_alm_renewal_alerts_{c}", "alm_renewal_alerts", [c])
    if "sd_monitoring_alerts" not in tablas:
        op.create_table(
            "sd_monitoring_alerts",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("source", sa.String(50), nullable=False), sa.Column("dedupe_key", sa.String(255), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="firing"),
            sa.Column("severity", sa.String(30)), sa.Column("title", sa.String(500), nullable=False),
            sa.Column("description", sa.Text()),
            sa.Column("ci_id", sa.String(36), sa.ForeignKey("sd_configuration_items.id", ondelete="SET NULL")),
            sa.Column("ticket_id", sa.String(36), sa.ForeignKey("sd_tickets.id", ondelete="SET NULL")),
            sa.Column("occurrences", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("first_seen_at", _TZ, server_default=sa.func.now()),
            sa.Column("last_seen_at", _TZ, server_default=sa.func.now()), sa.Column("resolved_at", _TZ),
        )
        for c in ("organization_id", "dedupe_key", "status", "ticket_id", "ci_id"):
            op.create_index(f"ix_sd_monitoring_alerts_{c}", "sd_monitoring_alerts", [c])


def _a_origen(canal: str, f: dict) -> tuple[str, dict]:
    if canal == "chat":
        return "collaboration_notifications", {
            "id": f["id"], "organization_id": f["organization_id"], "user_id": f["user_id"],
            "client_user_id": f["client_user_id"], "kind": f["subtipo"] or "message",
            "conversation_id": f["conversation_id"], "message_id": f["message_id"], "title": (f["title"] or "")[:200],
            "body": f["body"], "payload": _json(f["payload"]) or {}, "is_read": bool(f["is_read"]),
            "delivered_email": bool(f["delivered_email"]), "delivered_push": bool(f["delivered_push"]),
            "created_at": f["created_at"], "read_at": f["read_at"]}
    if canal == "alerta":
        return "alerts", {
            "id": f["id"], "organization_id": f["organization_id"], "is_active": bool(f["is_active"]),
            "alert_type": f["subtipo"], "severity": f["severidad"] or "info", "user_id": f["user_id"],
            "project_id": f["project_id"], "task_id": f["task_id"], "title": (f["title"] or "")[:255],
            "description": f["body"], "title_key": f["titulo_clave"], "title_params": _json(f["titulo_params"]),
            "description_key": f["cuerpo_clave"], "description_params": _json(f["cuerpo_params"]),
            "value": f["valor"], "threshold": f["umbral"], "dedup_key": (f["clave_dedup"] or None) and f["clave_dedup"][:200],
            "is_read": _bool(f["is_read"]), "is_resolved": _bool(f["resuelta"]), "resolved_at": f["resuelta_en"],
            "resolved_by": f["resuelta_por"], "email_sent": _bool(f["delivered_email"]),
            "slack_sent": _bool(f["delivered_slack"]), "created_at": f["created_at"]}
    if canal == "alerta_recurso":
        return "resource_alerts", {
            "id": f["id"], "organization_id": f["organization_id"], "user_id": f["user_id"],
            "alert_type": f["subtipo"], "context": f["detalle"], "severity": f["severidad"],
            "triggered_at": f["created_at"], "acknowledged_at": f["reconocida_en"],
            "acknowledged_by": f["reconocida_por"]}
    if canal == "alerta_imputacion":
        return "imputation_alerts", {
            "id": f["id"], "organization_id": f["organization_id"], "user_id": f["user_id"],
            "alert_date": _fecha(f["fecha"]), "alert_type": f["subtipo"], "created_at": f["created_at"],
            "dismissed_at": f["reconocida_en"]}
    if canal == "aviso_riesgo_sw":
        return "sw_risk_alert_log", {
            "id": f["id"], "organization_id": f["organization_id"], "kind": (f["subtipo"] or "")[:20],
            "alert_key": (f["clave_dedup"] or "")[:200], "recipients": int(f["contador"] or 0),
            "summary": f["body"], "sent_at": f["enviado_en"]}
    if canal == "aviso_renovacion_alm":
        return "alm_renewal_alerts", {
            "id": f["id"], "organization_id": f["organization_id"], "entity_type": (f["resource"] or "")[:20],
            "entity_id": (f["resource_id"] or "")[:36], "kind": (f["subtipo"] or "notice")[:20],
            "reference_date": _fecha(f["fecha_referencia"]), "alert_date": _fecha(f["fecha"]),
            "days_before": int(f["dias"] or 0), "is_sent": _bool(f["enviada"]), "sent_at": f["enviado_en"],
            "recipient_id": f["user_id"], "created_at": f["created_at"]}
    return "sd_monitoring_alerts", {
        "id": f["id"], "organization_id": f["organization_id"], "source": f["subtipo"] or "",
        "dedupe_key": f["clave_dedup"] or "", "status": f["estado"] or "firing", "severity": f["severidad"],
        "title": (f["title"] or "")[:500], "description": f["body"], "ci_id": f["ci_id"], "ticket_id": f["ticket_id"],
        "occurrences": int(f["contador"] or 1), "first_seen_at": f["created_at"], "last_seen_at": f["ultima_vez"],
        "resolved_at": f["resuelta_en"]}


_JSON_ORIGEN = {"collaboration_notifications": ("payload",), "alerts": ("title_params", "description_params")}


def _cabe(tabla: str, d: dict) -> bool:
    """¿Cabe la fila en la tabla antigua? (ENUM con sus valores y columnas obligatorias)."""
    if tabla == "alerts":
        return d["alert_type"] in ENUMS["alerttype"] and d["severity"] in ENUMS["alertseverity"]
    if tabla == "resource_alerts":
        return d["alert_type"] in ENUMS["resourcealerttype"] and bool(d["user_id"])
    if tabla == "imputation_alerts":
        return bool(d["user_id"]) and d["alert_date"] is not None
    if tabla == "collaboration_notifications":
        return d["kind"] in ENUMS["notificationkind"]
    if tabla == "alm_renewal_alerts":
        return bool(d["entity_type"]) and bool(d["entity_id"]) and d["alert_date"] is not None
    return True


def downgrade() -> None:
    bind = op.get_bind()
    if "canal" not in _columnas(bind, "notifications"):
        return
    _crear_origenes(bind)
    sin_sitio = 0
    for canal_origen in ORIGENES:
        canal = CANAL_DE[canal_origen]
        filas = _filas(bind, "notifications", f"WHERE canal = '{canal}'")
        datos = [_a_origen(canal, f)[1] for f in filas]
        caben = [d for d in datos if _cabe(canal_origen, d)]
        sin_sitio += len(datos) - len(caben)
        _insertar(bind, canal_origen, caben, _JSON_ORIGEN.get(canal_origen, ()))
        presentes = _existentes(bind, canal_origen, [d["id"] for d in caben])
        if len(presentes) < len(caben):
            raise MigracionNoCuadra(f"252 (deshacer): {canal_origen} tiene {len(presentes)} de {len(caben)} filas")
        logger.info("252 (deshacer): %s <- notifications (%s): %d filas", canal_origen, canal, len(caben))
    if sin_sitio:
        logger.warning("252 (deshacer): %d avisos o alertas escritos después de la migración no caben en las tablas "
                       "antiguas (tipo fuera de su ENUM o sin la persona obligatoria) y se pierden", sin_sitio)
    # Fuera de la bandeja todo lo que no es de la campana (lo devuelto ya está en su tabla).
    bind.execute(sa.text("DELETE FROM notifications WHERE canal <> 'general'"))
    # Lo que quede es la campana: vuelve a su forma (título y cuerpo recortados si no caben).
    largos = bind.execute(sa.text("SELECT COUNT(*) FROM notifications WHERE LENGTH(title) > 255 "
                                  "OR LENGTH(body) > 1000 OR user_id IS NULL OR type IS NULL OR title IS NULL")).scalar()
    if largos:
        logger.warning("252 (deshacer): %d avisos de la campana con título o cuerpo largos, o sin persona, tipo o "
                       "título: se recortan o se borran los que no caben", largos)
        bind.execute(sa.text("DELETE FROM notifications WHERE user_id IS NULL OR type IS NULL"))
        bind.execute(sa.text("UPDATE notifications SET title = '' WHERE title IS NULL"))
        bind.execute(sa.text("UPDATE notifications SET title = SUBSTR(title, 1, 255) WHERE LENGTH(title) > 255"))
        bind.execute(sa.text("UPDATE notifications SET body = SUBSTR(body, 1, 1000) WHERE LENGTH(body) > 1000"))
    with op.batch_alter_table("notifications") as t:
        t.drop_constraint("uq_notifications_clave_unica", type_="unique")
    indices = {i["name"] for i in sa.inspect(bind).get_indexes("notifications")}
    for c in INDICES:
        if f"ix_notifications_{c}" in indices:
            op.drop_index(f"ix_notifications_{c}", table_name="notifications")
    if "ix_notifications_bandeja" in indices:
        op.drop_index("ix_notifications_bandeja", table_name="notifications")
    hay = _columnas(bind, "notifications")
    with op.batch_alter_table("notifications") as t:
        for nombre, _tipo, _op in reversed(NUEVAS):
            if nombre in hay:
                if nombre in CLAVES_AJENAS and _es_pg(bind):
                    t.drop_constraint(f"fk_notifications_{nombre}", type_="foreignkey")
                t.drop_column(nombre)
        t.alter_column("user_id", existing_type=sa.String(36), nullable=False)
        t.alter_column("type", existing_type=_tipo_de_aviso(bind), nullable=False)
        t.alter_column("title", existing_type=sa.String(500), type_=sa.String(255), nullable=False)
        t.alter_column("body", existing_type=sa.Text(), type_=sa.String(1000))
