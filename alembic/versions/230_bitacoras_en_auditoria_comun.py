"""Bitácoras de auditoría a la auditoría común encadenada (30-11-2026, docs/propuestas/DUPLICADOS.md D-15).

Tres tablas que eran auditoría de verdad (quién cambió qué) y vivían fuera de `audit_logs`, sin su
cadena de hash ni sus triggers de solo añadir, pasan a `audit_logs`:

- `settings_audit_log` (cambios de ajustes y credenciales) → `resource` = `settings.runtime` |
  `settings.integration`, `action` = `SETTING_SET` | `SETTING_CLEAR`, `resource_name` = la clave,
  `old_values`/`new_values` = `{"value": …}` o `{"value_hash": …}` (secretas), `metadata` = `scope`,
  `provider`, `key`, `is_secret`.
- `grc_audit_log` (permisos, SoD, aprobaciones críticas) → `resource` = `grc`, `action` = el tipo tal
  cual, `resource_id`, `resource_name` = tipo de recurso, `new_values` = el detalle, `metadata` =
  `action_type`, `resource_type`, `severity`.
- `portal_conversation_audits` (acciones del chat del portal; se borraba en cascada con la
  conversación) → `resource` = `portal_conversation`, `resource_id` = la conversación, `action` = el
  tipo, `metadata` = `target_type`, `target_id`, `status`, `actor_client_id`, `details`.

Cada fila copiada lleva en `metadata` la marca del bloque: `importado_de` (tabla), `id_original` y
`bloque` = esta revisión; su id es determinista (uuid5 de tabla e id), así que volver a pasar no
duplica. **La cadena existente no se reescribe**: las filas entran sin `seq` y se encadenan DETRÁS de
la cabeza de su empresa (`app.db.cadena_auditoria.encadenar_existentes`, como la 137), en orden de
creación. Antes y después se comprueba que la cabeza previa de cada cadena sigue igual y que el
bloque cuelga de ella.

Comprobación fila a fila (empresa, acción, recurso, valores, fecha, actor). Si algo no cuadra, para
(`MigracionNoCuadra`) y **no borra** el origen. Solo entonces borra las tres tablas.

RGPD y retención de lo movido: `audit_logs` no entra en la retención (es la evidencia,
`app/services/retencion.py`) ni se borra salvo en la purga de la empresa tras su cuarentena; el
bloqueo legal no aplica (nada lo borra). No se copian nombres: `user_name` queda vacío en lo
importado (el actor está por `user_id`, que se anula si se borra el usuario); del cliente del portal
solo su id (seudónimo). `actor_id` de ajustes sin usuario existente queda en `metadata`.

Deshacer real: recrea las tres tablas y copia de vuelta TODO lo que hay en `audit_logs` con esos
`resource` (lo importado con su id original y lo escrito después con el id de la entrada), y lo
comprueba. Las filas de `audit_logs` se quedan: son de solo añadir y quitarlas rompería la cadena. Lo
que no cabe en la tabla antigua (GRC sin empresa, conversación ya borrada) se cuenta en el log.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md).

Revision ID: 230_bitacoras_en_auditoria_comun
Revises: 229_duplicados_con_migracion
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "230_bitacoras_en_auditoria_comun"
down_revision = "229_duplicados_con_migracion"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.230")

BLOQUE = revision
_TZ = sa.DateTime(timezone=True)
_ESPACIO = uuid.UUID("6f1d2c1e-7b0a-4f6e-9a35-230d15b17ac0")


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Ayudas ────────────────────────────────────────────────────────────────────

def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _id_nuevo(tabla: str, id_original) -> str:
    return str(uuid.uuid5(_ESPACIO, f"{tabla}:{id_original}"))


def _json(valor):
    return json.dumps(valor, default=str) if valor is not None else None


def _cargar(texto):
    if texto in (None, ""):
        return None
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return texto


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


def _filas(bind, tabla):
    return [dict(r) for r in bind.execute(sa.text(f"SELECT * FROM {tabla}")).mappings().all()]  # noqa: S608 - tabla fija de esta migración


def _existentes(bind, tabla: str, ids) -> set:
    ids = [i for i in set(ids) if i]
    salida = set()
    for i in range(0, len(ids), 500):
        trozo = ids[i:i + 500]
        q = sa.text(f"SELECT id FROM {tabla} WHERE id IN :ids").bindparams(sa.bindparam("ids", expanding=True))  # noqa: S608 - tabla fija
        salida |= {r[0] for r in bind.execute(q, {"ids": trozo})}
    return salida


def _audit_logs():
    return sa.table(
        "audit_logs",
        sa.column("id", sa.String), sa.column("organization_id", sa.String), sa.column("user_id", sa.String),
        sa.column("user_name", sa.String), sa.column("ip_address", sa.String), sa.column("user_agent", sa.String),
        sa.column("action", sa.String), sa.column("resource", sa.String), sa.column("resource_id", sa.String),
        sa.column("resource_name", sa.String), sa.column("old_values", sa.Text), sa.column("new_values", sa.Text),
        sa.column("metadata", sa.Text), sa.column("created_at", _TZ),
    )


def _cabezas(bind) -> dict:
    """{empresa: (seq, entry_hash)} de cada cadena antes de tocar nada."""
    filas = bind.execute(sa.text(
        "SELECT a.organization_id, a.seq, a.entry_hash FROM audit_logs a JOIN ("
        " SELECT organization_id AS o, MAX(seq) AS s FROM audit_logs WHERE seq IS NOT NULL GROUP BY organization_id"
        ") m ON (a.organization_id = m.o OR (a.organization_id IS NULL AND m.o IS NULL)) AND a.seq = m.s"
    )).all()
    return {o: (int(s), h) for o, s, h in filas}


# ── Origen → forma de audit_logs ──────────────────────────────────────────────

def _de_ajustes(f: dict, usuarios: set) -> dict:
    secreta = bool(f.get("is_secret"))
    if secreta:
        antes, despues = {"value_hash": f.get("old_value_hash")}, {"value_hash": f.get("new_value_hash")}
    else:
        antes, despues = {"value": f.get("old_value")}, {"value": f.get("new_value")}
    actor = f.get("actor_id")
    meta = {"scope": f.get("scope"), "provider": f.get("provider"), "key": f.get("key"), "is_secret": secreta,
            "importado_de": "settings_audit_log", "id_original": f["id"], "bloque": BLOQUE}
    if actor and actor not in usuarios:
        meta["actor_id"] = actor
    accion = "SETTING_CLEAR" if (f.get("action") or "") == "clear" else "SETTING_SET"
    return {
        "id": _id_nuevo("settings_audit_log", f["id"]), "organization_id": f.get("organization_id"),
        "user_id": actor if actor in usuarios else None, "user_name": None,
        "ip_address": (f.get("actor_ip") or None) and f["actor_ip"][:45],
        "user_agent": (f.get("actor_ua") or None) and f["actor_ua"][:500],
        "action": accion, "resource": f"settings.{f.get('scope') or 'runtime'}", "resource_id": None,
        "resource_name": f.get("key"), "old_values": _json(antes), "new_values": _json(despues),
        "metadata": _json(meta), "created_at": _instante(f.get("created_at")),
    }


def _de_grc(f: dict, usuarios: set) -> dict:
    detalle = _cargar(f.get("detail"))
    if detalle is not None and not isinstance(detalle, dict):
        detalle = {"detail": detalle}
    usuario = f.get("user_id")
    meta = {"action_type": f.get("action_type"), "resource_type": f.get("resource_type"),
            "severity": f.get("severity") or "info",
            "importado_de": "grc_audit_log", "id_original": f["id"], "bloque": BLOQUE}
    return {
        "id": _id_nuevo("grc_audit_log", f["id"]), "organization_id": f.get("organization_id"),
        "user_id": usuario if usuario in usuarios else None, "user_name": None,
        "ip_address": (f.get("ip_address") or None) and f["ip_address"][:45], "user_agent": None,
        "action": (f.get("action_type") or "")[:50], "resource": "grc", "resource_id": f.get("resource_id"),
        "resource_name": f.get("resource_type"), "old_values": None,
        "new_values": _json(detalle) if detalle else None, "metadata": _json(meta),
        "created_at": _instante(f.get("timestamp")),
    }


def _de_portal(f: dict, usuarios: set) -> dict:
    usuario = f.get("actor_user_id")
    meta = {"target_type": f.get("target_type"), "target_id": f.get("target_id"),
            "status": f.get("status") or "success", "actor_client_id": f.get("actor_client_id"),
            "details": _cargar(f.get("details")) or {},
            "importado_de": "portal_conversation_audits", "id_original": f["id"], "bloque": BLOQUE}
    return {
        "id": _id_nuevo("portal_conversation_audits", f["id"]), "organization_id": f.get("organization_id"),
        "user_id": usuario if usuario in usuarios else None, "user_name": None,
        "ip_address": None, "user_agent": None,
        "action": (f.get("action_type") or "")[:50], "resource": "portal_conversation",
        "resource_id": f.get("conversation_id"), "resource_name": None, "old_values": None, "new_values": None,
        "metadata": _json(meta), "created_at": _instante(f.get("created_at")),
    }


ORIGENES = (
    ("settings_audit_log", _de_ajustes, "actor_id"),
    ("grc_audit_log", _de_grc, "user_id"),
    ("portal_conversation_audits", _de_portal, "actor_user_id"),
)


# ── Subir ─────────────────────────────────────────────────────────────────────

def _comprobar(bind, tabla: str, esperadas: list[dict], encadenadas: bool = True) -> None:
    """Cada fila de origen está en audit_logs, encadenada y con los mismos datos."""
    ids = [e["id"] for e in esperadas]
    reales = {}
    for i in range(0, len(ids), 500):
        q = sa.text("SELECT * FROM audit_logs WHERE id IN :ids").bindparams(sa.bindparam("ids", expanding=True))
        for r in bind.execute(q, {"ids": ids[i:i + 500]}).mappings():
            reales[r["id"]] = dict(r)
    fallos = []
    for e in esperadas:
        r = reales.get(e["id"])
        if r is None:
            fallos.append((e["id"], "falta"))
            continue
        if encadenadas and (r.get("seq") is None or not r.get("entry_hash")):
            fallos.append((e["id"], "sin encadenar"))
        for c in ("organization_id", "user_id", "action", "resource", "resource_id", "resource_name", "ip_address"):
            if (str(r[c]) if r[c] is not None else None) != (str(e[c]) if e[c] is not None else None):
                fallos.append((e["id"], c))
        for c in ("old_values", "new_values", "metadata"):
            if _cargar(r[c]) != _cargar(e[c]):
                fallos.append((e["id"], c))
        if not _mismo_instante(r["created_at"], e["created_at"]):
            fallos.append((e["id"], "created_at"))
    if fallos:
        raise MigracionNoCuadra(f"230: {tabla} no cuadra en {len(fallos)} puntos (no se borra nada): {fallos[:20]}")


def _comprobar_cadenas(bind, antes: dict) -> None:
    """La cabeza previa de cada cadena sigue igual y lo nuevo cuelga detrás."""
    for org, (seq, huella) in antes.items():
        fila = bind.execute(sa.text(
            "SELECT entry_hash FROM audit_logs WHERE (organization_id = :o OR (organization_id IS NULL AND :o IS NULL)) "
            "AND seq = :s"), {"o": org, "s": seq}).first()
        if fila is None or fila[0] != huella:
            raise MigracionNoCuadra(f"230: la cabeza {seq} de la cadena {org!r} cambio")
        siguiente = bind.execute(sa.text(
            "SELECT prev_hash FROM audit_logs WHERE (organization_id = :o OR (organization_id IS NULL AND :o IS NULL)) "
            "AND seq = :s"), {"o": org, "s": seq + 1}).first()
        if siguiente is not None and siguiente[0] != huella:
            raise MigracionNoCuadra(f"230: el bloque importado no cuelga de la cabeza de {org!r}")


def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if "audit_logs" not in tablas:
        return
    hay_cadena = "seq" in _columnas(bind, "audit_logs")
    antes = _cabezas(bind) if hay_cadena else {}
    pendientes: dict[str, list[dict]] = {}

    for tabla, convertir, col_usuario in ORIGENES:
        if tabla not in tablas:
            continue
        filas = _filas(bind, tabla)
        if not filas:
            pendientes[tabla] = []
            continue
        usuarios = _existentes(bind, "users", [f.get(col_usuario) for f in filas]) if "users" in tablas else set()
        esperadas = [convertir(f, usuarios) for f in filas]
        ya = _existentes(bind, "audit_logs", [e["id"] for e in esperadas])
        nuevas = [e for e in esperadas if e["id"] not in ya]
        if nuevas:
            op.bulk_insert(_audit_logs(), nuevas)
        pendientes[tabla] = esperadas
        logger.info("230: %s -> audit_logs: %d filas (%d ya estaban)", tabla, len(nuevas), len(ya))

    if hay_cadena and any(pendientes.values()):
        # Encadena SOLO las filas sin `seq` (las importadas) detrás de la cabeza de su empresa.
        from app.db.cadena_auditoria import encadenar_existentes
        encadenar_existentes(bind)
        _comprobar_cadenas(bind, antes)
    for tabla, esperadas in pendientes.items():
        _comprobar(bind, tabla, esperadas, encadenadas=hay_cadena)

    for tabla, _c, _u in ORIGENES:
        if tabla in pendientes:
            op.drop_table(tabla)
            logger.info("230: %s retirada (sus filas estan en audit_logs, bloque %s)", tabla, BLOQUE)


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _crear_origenes(bind) -> None:
    tablas = _tablas(bind)
    if "settings_audit_log" not in tablas:
        op.create_table(
            "settings_audit_log",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
            sa.Column("actor_id", sa.String(36)), sa.Column("actor_ip", sa.String(64)),
            sa.Column("actor_ua", sa.String(255)),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="SET NULL")),
            sa.Column("scope", sa.String(20), nullable=False), sa.Column("provider", sa.String(40)),
            sa.Column("key", sa.String(80), nullable=False), sa.Column("action", sa.String(16), nullable=False),
            sa.Column("is_secret", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("old_value", sa.Text()), sa.Column("new_value", sa.Text()),
            sa.Column("old_value_hash", sa.String(64)), sa.Column("new_value_hash", sa.String(64)),
        )
        for c in ("created_at", "actor_id", "organization_id", "scope", "provider", "key"):
            op.create_index(f"ix_settings_audit_log_{c}", "settings_audit_log", [c])
        op.create_index("ix_settings_audit_scope_key", "settings_audit_log", ["scope", "key"])
    if "grc_audit_log" not in tablas:
        op.create_table(
            "grc_audit_log",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("timestamp", _TZ, server_default=sa.func.now()),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("action_type", sa.String(80), nullable=False), sa.Column("resource_type", sa.String(80)),
            sa.Column("resource_id", sa.String(36)), sa.Column("detail", sa.Text()),
            sa.Column("ip_address", sa.String(45)), sa.Column("severity", sa.String(20)),
        )
        for c in ("organization_id", "timestamp", "user_id"):
            op.create_index(f"ix_grc_audit_log_{c}", "grc_audit_log", [c])
    if "portal_conversation_audits" not in tablas:
        op.create_table(
            "portal_conversation_audits",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("conversation_id", sa.String(36),
                      sa.ForeignKey("portal_conversations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("actor_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("actor_client_id", sa.String(36), sa.ForeignKey("client_users.id", ondelete="SET NULL")),
            sa.Column("action_type", sa.String(100), nullable=False), sa.Column("target_type", sa.String(50)),
            sa.Column("target_id", sa.String(36)),
            sa.Column("status", sa.String(20), nullable=False, server_default="success"),
            sa.Column("details", sa.Text()),
            sa.Column("created_at", _TZ, nullable=False, server_default=sa.func.now()),
        )
        for c in ("action_type", "actor_client_id", "actor_user_id", "conversation_id", "organization_id"):
            op.create_index(f"ix_portal_conversation_audits_{c}", "portal_conversation_audits", [c])


def downgrade() -> None:
    bind = op.get_bind()
    if "audit_logs" not in _tablas(bind):
        return
    _crear_origenes(bind)
    tablas = _tablas(bind)
    filas = [dict(r) for r in bind.execute(sa.text(
        "SELECT * FROM audit_logs WHERE resource IN ('settings.runtime', 'settings.integration', 'grc', "
        "'portal_conversation') ORDER BY created_at, id")).mappings().all()]
    ajustes, grc, portal, sin_sitio = [], [], [], 0
    conversaciones = _existentes(bind, "portal_conversations",
                                 [f["resource_id"] for f in filas if f["resource"] == "portal_conversation"]) \
        if "portal_conversations" in tablas else set()
    clientes = set()
    if "client_users" in tablas:
        clientes = _existentes(bind, "client_users", [
            (_cargar(f["metadata"]) or {}).get("actor_client_id") for f in filas
            if f["resource"] == "portal_conversation"])
    for f in filas:
        meta = _cargar(f["metadata"]) or {}
        meta = meta if isinstance(meta, dict) else {}
        id_ = meta.get("id_original") or f["id"]
        if f["resource"].startswith("settings."):
            antes = _cargar(f["old_values"]) or {}
            despues = _cargar(f["new_values"]) or {}
            ajustes.append({
                "id": id_, "created_at": f["created_at"], "actor_id": f["user_id"] or meta.get("actor_id"),
                "actor_ip": f["ip_address"], "actor_ua": (f["user_agent"] or None) and f["user_agent"][:255],
                "organization_id": f["organization_id"],
                "scope": meta.get("scope") or f["resource"].split(".", 1)[1], "provider": meta.get("provider"),
                "key": (meta.get("key") or f["resource_name"] or "")[:80],
                "action": "clear" if f["action"] == "SETTING_CLEAR" else "set",
                "is_secret": bool(meta.get("is_secret")),
                "old_value": antes.get("value") if isinstance(antes, dict) else None,
                "new_value": despues.get("value") if isinstance(despues, dict) else None,
                "old_value_hash": antes.get("value_hash") if isinstance(antes, dict) else None,
                "new_value_hash": despues.get("value_hash") if isinstance(despues, dict) else None,
            })
        elif f["resource"] == "grc":
            if not f["organization_id"]:
                sin_sitio += 1
                continue
            detalle = _cargar(f["new_values"])
            grc.append({
                "id": id_, "organization_id": f["organization_id"], "timestamp": f["created_at"],
                "user_id": f["user_id"], "action_type": meta.get("action_type") or f["action"],
                "resource_type": meta.get("resource_type") or f["resource_name"], "resource_id": f["resource_id"],
                "detail": _json(detalle), "ip_address": f["ip_address"], "severity": meta.get("severity") or "info",
            })
        else:
            if not f["organization_id"] or f["resource_id"] not in conversaciones:
                sin_sitio += 1
                continue
            cliente = meta.get("actor_client_id")
            portal.append({
                "id": id_, "conversation_id": f["resource_id"], "organization_id": f["organization_id"],
                "actor_user_id": f["user_id"], "actor_client_id": cliente if cliente in clientes else None,
                "action_type": f["action"], "target_type": meta.get("target_type"),
                "target_id": meta.get("target_id"), "status": meta.get("status") or "success",
                "details": _json(meta.get("details") or {}), "created_at": f["created_at"],
            })
    for tabla, datos in (("settings_audit_log", ajustes), ("grc_audit_log", grc),
                         ("portal_conversation_audits", portal)):
        ya = _existentes(bind, tabla, [d["id"] for d in datos])
        nuevas = [d for d in datos if d["id"] not in ya]
        if nuevas:
            op.bulk_insert(sa.table(tabla, *[sa.column(c) for c in nuevas[0].keys()]), nuevas)
        cuantas = bind.execute(sa.text(f"SELECT COUNT(*) FROM {tabla}")).scalar() or 0  # noqa: S608 - tabla fija
        if cuantas < len(datos):
            raise MigracionNoCuadra(f"230 (deshacer): {tabla} tiene {cuantas} filas y se esperaban {len(datos)}")
        logger.info("230 (deshacer): %s <- audit_logs: %d filas", tabla, len(nuevas))
    if sin_sitio:
        logger.warning("230 (deshacer): %d entradas no caben en las tablas antiguas (GRC sin empresa o "
                       "conversacion borrada); siguen en audit_logs", sin_sitio)
