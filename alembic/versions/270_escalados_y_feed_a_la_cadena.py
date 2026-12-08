"""Los últimos historiales fuera de la cadena común: escalados del SD y feed de actividad (07-12-2026, PENDIENTE 30).

Medido (docs/propuestas/DUPLICADOS.md D-15, «historiales de producto», revisado):

| Origen | Qué era de verdad | Ahora |
|---|---|---|
| `sd_escalation_logs` | El MISMO disparo que el evento `escalated` del ticket en la cadena (desde la 256, con `rule_id`), escrito dos veces; el motor lo usaba para no repetir | **Retirada**. El motor, la lista de Ajustes del SD y la métrica de BI leen el evento de la cadena (`escalation_service._disparos`; `metadata.disparado_en` = hora de la pasada) |
| `activity_events` | Feed sin ningún escritor (`emit_activity` sin llamantes) ni pantalla (las dos rutas del feed y el evento `activity` del SSE, siempre vacíos) | **Retirada** con su código y sus rutas |
| `project_changelog_entries` | Notas de versión: contenido editable | **Se queda** (no es un registro); cada alta, generación, cambio y baja deja su entrada con antes/después en la cadena (`project.changelog`, `raci_service`) |

Cada fila de `sd_escalation_logs` que NO tenga ya su evento en la cadena (mismo ticket, misma regla, ±10 min) entra
como evento `sd_ticket.event`/`escalated` con `data` = {`rule`, `rule_id`, `action`} y `disparado_en`; las de
`activity_events` como `activity.event` (acción = verbo, recurso = ficha). Como la 256: bloque marcado
(`importado_de`, `id_original`, `bloque`), id uuid5, encadenado DETRÁS de la cabeza de cada empresa sin reescribir
la cadena (`app.db.cadena_auditoria.encadenar_existentes`), comprobación de la cabeza y fila a fila; si algo no
cuadra, `MigracionNoCuadra` y no borra nada. Solo entonces borra las dos tablas.

RGPD (minimización): no se copian nombres de personas (`actor_name`; `target_name` cuando el objetivo es una
persona): el actor va por `user_id` (si existe; si no, `metadata.actor_id`) y el deshacer repone el nombre desde
`users`. Retención: `activity_events` deja de ser tipo de retención y de bloqueo legal (las políticas y bloqueos
con esa clave quedan inertes; la etiqueta se conserva); `sd_escalation_logs` no lo era. Lo importado es evidencia
como el resto de `audit_logs`.

Deshacer real: recrea las dos tablas (columnas, claves e índices de los modelos) y copia de vuelta los disparos de
reglas de la cadena (los que tienen regla y ticket vivos) y lo importado del feed. Las filas de `audit_logs` se
quedan (solo añadir). Medido en la ida y vuelta: lo importado vuelve exacto; un disparo que ya tenía su evento en la
cadena vuelve con el id y la hora de ese evento (segundos de diferencia; el id no se enseña nunca), y el nombre del
actor del feed se repone desde `users` (el de una persona ya borrada no vuelve, a propósito).

Compatible con SQLite y PostgreSQL. Idempotente. Destructiva (alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md).

Revision ID: 270_escalados_y_feed_a_la_cadena
Revises: 269_datos_de_efirma_en_el_registro
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone

import sqlalchemy as sa
from alembic import op

revision = "270_escalados_y_feed_a_la_cadena"
down_revision = "269_datos_de_efirma_en_el_registro"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.270")

BLOQUE = revision
_TZ = sa.DateTime(timezone=True)
_ESPACIO = uuid.UUID("27012a1e-5ca1-4d0f-8eed-270a5ca1ad05")
ESCALADOS = "sd_escalation_logs"
FEED = "activity_events"
R_EVENTO = "sd_ticket.event"
ACCION = "escalated"
R_FEED = "activity.event"
MARCA = "disparado_en"
MARGEN = timedelta(minutes=10)


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Ayudas (como la 256) ──────────────────────────────────────────────────────

def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _id_nuevo(tabla: str, id_original) -> str:
    return str(uuid.uuid5(_ESPACIO, f"{tabla}:{id_original}"))


def _json(valor):
    return json.dumps(valor, default=str) if valor is not None else None


def _cargar(texto):
    if texto in (None, ""):
        return None
    if isinstance(texto, (dict, list)):
        return texto
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return texto


def _instante(valor):
    if valor is None:
        return None
    if isinstance(valor, str):
        valor = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def _filas(bind, sql: str, **p) -> list:
    return [dict(r) for r in bind.execute(sa.text(sql), p).mappings().all()]


def _existentes(bind, tabla: str, ids) -> set:
    ids = [i for i in set(ids) if i]
    salida = set()
    for i in range(0, len(ids), 500):
        q = sa.text(f"SELECT id FROM {tabla} WHERE id IN :ids").bindparams(  # noqa: S608 - tabla fija
            sa.bindparam("ids", expanding=True))
        salida |= {r[0] for r in bind.execute(q, {"ids": ids[i:i + 500]})}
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
    filas = bind.execute(sa.text(
        "SELECT a.organization_id, a.seq, a.entry_hash FROM audit_logs a JOIN ("
        " SELECT organization_id AS o, MAX(seq) AS s FROM audit_logs WHERE seq IS NOT NULL GROUP BY organization_id"
        ") m ON (a.organization_id = m.o OR (a.organization_id IS NULL AND m.o IS NULL)) AND a.seq = m.s"
    )).all()
    return {o: (int(s), h) for o, s, h in filas}


def _comprobar_cadenas(bind, antes: dict) -> None:
    for org, (seq, huella) in antes.items():
        donde = "(organization_id = :o OR (organization_id IS NULL AND :o IS NULL)) AND seq = :s"
        fila = bind.execute(sa.text(f"SELECT entry_hash FROM audit_logs WHERE {donde}"),  # noqa: S608
                            {"o": org, "s": seq}).first()
        if fila is None or fila[0] != huella:
            raise MigracionNoCuadra(f"270: la cabeza {seq} de la cadena {org!r} cambió")
        siguiente = bind.execute(sa.text(f"SELECT prev_hash FROM audit_logs WHERE {donde}"),  # noqa: S608
                                 {"o": org, "s": seq + 1}).first()
        if siguiente is not None and siguiente[0] != huella:
            raise MigracionNoCuadra(f"270: el bloque importado no cuelga de la cabeza de {org!r}")


def _entrada(tabla, f, *, org, usuario, usuarios, accion, recurso, rid, nombre, meta, creado) -> dict:
    meta = {**meta, "importado_de": tabla, "id_original": f["id"], "bloque": BLOQUE}
    if usuario and usuario not in usuarios:
        meta["actor_id"] = usuario
    return {"id": _id_nuevo(tabla, f["id"]), "organization_id": org,
            "user_id": usuario if usuario in usuarios else None, "user_name": None, "ip_address": None,
            "user_agent": None, "action": (accion or "")[:50], "resource": recurso,
            "resource_id": (str(rid)[:36] if rid else None), "resource_name": (nombre or None) and str(nombre)[:255],
            "old_values": None, "new_values": None, "metadata": _json(meta),
            "created_at": _instante(creado) or datetime.now(timezone.utc)}


# ── Origen → audit_logs ───────────────────────────────────────────────────────

def _ya_en_la_cadena(bind, f) -> bool:
    """El disparo ya tiene su evento `escalated` con la misma regla (escrito a la vez desde la 256)."""
    cuando = _instante(f.get("triggered_at"))
    for e in _filas(bind, "SELECT metadata, created_at FROM audit_logs WHERE resource = :r AND action = :a "
                          "AND resource_id = :t AND metadata LIKE :m",
                    r=R_EVENTO, a=ACCION, t=f["ticket_id"], m=f'%"rule_id": "{f["rule_id"]}"%'):
        datos = (_cargar(e["metadata"]) or {}).get("data") or {}
        if datos.get("rule_id") != f["rule_id"]:
            continue
        hecho = _instante(e["created_at"])
        if cuando is None or hecho is None or abs(hecho - cuando) <= MARGEN:
            return True
    return False


def _escalados(bind, tablas) -> list[dict]:
    filas = _filas(bind, f"SELECT * FROM {ESCALADOS}")  # noqa: S608 - tabla fija
    if not filas:
        return []
    reglas = {r["id"]: r["name"] for r in _filas(bind, "SELECT id, name FROM sd_escalation_rules")} \
        if "sd_escalation_rules" in tablas else {}
    numeros = {r["id"]: r["number"] for r in _filas(bind, "SELECT id, number FROM sd_tickets")} \
        if "sd_tickets" in tablas else {}
    salida = []
    for f in filas:
        if _ya_en_la_cadena(bind, f):
            continue
        cuando = _instante(f.get("triggered_at"))
        salida.append(_entrada(
            ESCALADOS, f, org=f["organization_id"], usuario=None, usuarios=set(), accion=ACCION, recurso=R_EVENTO,
            rid=f["ticket_id"], nombre=numeros.get(f["ticket_id"]),
            meta={"data": {"rule": reglas.get(f["rule_id"]), "rule_id": f["rule_id"], "action": f.get("action_taken")},
                  MARCA: cuando.isoformat() if cuando else None},
            creado=cuando))
    return salida


def _feed(bind, tablas) -> list[dict]:
    filas = _filas(bind, f"SELECT * FROM {FEED}")  # noqa: S608 - tabla fija
    if not filas:
        return []
    usuarios = _existentes(bind, "users", [f.get("actor_id") for f in filas]) if "users" in tablas else set()
    salida = []
    for f in filas:
        persona = (f.get("target_type") or "") == "user"
        salida.append(_entrada(
            FEED, f, org=f["organization_id"], usuario=f.get("actor_id"), usuarios=usuarios, accion=f.get("verb"),
            recurso=R_FEED, rid=f.get("entity_id"), nombre=f.get("entity_code"),
            meta={"entity_type": f.get("entity_type"), "entity_id": f.get("entity_id"), "detail": f.get("detail"),
                  "target_type": f.get("target_type"), "target_id": f.get("target_id"),
                  # RGPD: el nombre de una persona no entra en la cadena (no se podría suprimir).
                  "target_name": None if persona else f.get("target_name")},
            creado=f.get("created_at")))
    return salida


def _comprobar(bind, esperadas: list[dict], encadenadas: bool) -> None:
    ids = [e["id"] for e in esperadas]
    reales = {}
    for i in range(0, len(ids), 500):
        q = sa.text("SELECT * FROM audit_logs WHERE id IN :ids").bindparams(sa.bindparam("ids", expanding=True))
        reales.update({r["id"]: dict(r) for r in bind.execute(q, {"ids": ids[i:i + 500]}).mappings()})
    fallos = []
    for e in esperadas:
        r = reales.get(e["id"])
        if r is None:
            fallos.append((e["id"], "falta"))
            continue
        if encadenadas and (r.get("seq") is None or not r.get("entry_hash")):
            fallos.append((e["id"], "sin encadenar"))
        for c in ("organization_id", "user_id", "action", "resource", "resource_id", "resource_name"):
            if (str(r[c]) if r[c] is not None else None) != (str(e[c]) if e[c] is not None else None):
                fallos.append((e["id"], c))
        if _cargar(r["metadata"]) != _cargar(e["metadata"]):
            fallos.append((e["id"], "metadata"))
        a, b = _instante(r["created_at"]), _instante(e["created_at"])
        if a is None or b is None or abs((a - b).total_seconds()) > 1e-3:
            fallos.append((e["id"], "created_at"))
    if fallos:
        raise MigracionNoCuadra(f"270: {len(fallos)} puntos no cuadran (no se borra nada): {fallos[:20]}")


def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if "audit_logs" not in tablas or not ({ESCALADOS, FEED} & tablas):
        return
    hay_cadena = "seq" in {c["name"] for c in sa.inspect(bind).get_columns("audit_logs")}
    antes = _cabezas(bind) if hay_cadena else {}
    esperadas = (_escalados(bind, tablas) if ESCALADOS in tablas else []) + \
        (_feed(bind, tablas) if FEED in tablas else [])
    ya = _existentes(bind, "audit_logs", [e["id"] for e in esperadas])
    nuevas = [e for e in esperadas if e["id"] not in ya]
    for i in range(0, len(nuevas), 1000):
        op.bulk_insert(_audit_logs(), nuevas[i:i + 1000])
    if hay_cadena and nuevas:
        from app.db.cadena_auditoria import encadenar_existentes
        encadenar_existentes(bind)
        _comprobar_cadenas(bind, antes)
    _comprobar(bind, esperadas, encadenadas=hay_cadena)
    for tabla in (ESCALADOS, FEED):
        if tabla in tablas:
            op.drop_table(tabla)
    logger.info("270: %d entradas a la cadena (%d ya estaban); %s y %s retiradas", len(nuevas), len(ya),
                ESCALADOS, FEED)


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _crear_escalados() -> None:
    op.create_table(
        ESCALADOS,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("rule_id", sa.String(36), sa.ForeignKey("sd_escalation_rules.id", ondelete="RESTRICT"),
                  nullable=False),
        sa.Column("ticket_id", sa.String(36), sa.ForeignKey("sd_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action_taken", sa.String(255)),
        sa.Column("triggered_at", _TZ, server_default=sa.func.now()))
    for c in ("organization_id", "rule_id", "ticket_id"):
        op.create_index(f"ix_{ESCALADOS}_{c}", ESCALADOS, [c])


def _crear_feed() -> None:
    op.create_table(
        FEED,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.String(36), nullable=False),
        sa.Column("entity_code", sa.String(50)),
        sa.Column("actor_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("actor_name", sa.String(255)),
        sa.Column("verb", sa.String(80), nullable=False),
        sa.Column("detail", sa.Text()),
        sa.Column("target_type", sa.String(50)), sa.Column("target_id", sa.String(36)),
        sa.Column("target_name", sa.String(255)),
        sa.Column("created_at", _TZ, server_default=sa.func.now()))
    for c in ("organization_id", "entity_type", "entity_id", "actor_id", "created_at"):
        op.create_index(f"ix_{FEED}_{c}", FEED, [c])


def _nombres(bind) -> dict:
    return {u["id"]: (u["full_name"] or u["email"]) for u in _filas(bind, "SELECT id, full_name, email FROM users")}


def _bajar_escalados(bind) -> int:
    reglas = {r["id"] for r in _filas(bind, "SELECT id FROM sd_escalation_rules")}
    tickets = {r["id"] for r in _filas(bind, "SELECT id FROM sd_tickets")}
    filas = []
    for e in _filas(bind, "SELECT * FROM audit_logs WHERE resource = :r AND action = :a AND metadata LIKE :m",
                    r=R_EVENTO, a=ACCION, m='%"rule_id": "%'):
        meta = _cargar(e["metadata"]) or {}
        datos = meta.get("data") or {}
        if datos.get("rule_id") not in reglas or e["resource_id"] not in tickets or not e["organization_id"]:
            continue
        filas.append({"id": meta.get("id_original") or e["id"], "organization_id": e["organization_id"],
                      "rule_id": datos["rule_id"], "ticket_id": e["resource_id"],
                      "action_taken": (datos.get("action") or None) and str(datos["action"])[:255],
                      "triggered_at": _instante(meta.get(MARCA)) or _instante(e["created_at"])})
    ya = _existentes(bind, ESCALADOS, [f["id"] for f in filas])
    nuevas = [f for f in filas if f["id"] not in ya]
    t = sa.table(ESCALADOS, *[sa.column(c) for c in ("id", "organization_id", "rule_id", "ticket_id",
                                                     "action_taken", "triggered_at")])
    for i in range(0, len(nuevas), 1000):
        op.bulk_insert(t, nuevas[i:i + 1000])
    return len(nuevas)


def _bajar_feed(bind) -> int:
    nombres = _nombres(bind)
    filas = []
    for e in _filas(bind, "SELECT * FROM audit_logs WHERE resource = :r", r=R_FEED):
        meta = _cargar(e["metadata"]) or {}
        if meta.get("bloque") != BLOQUE or not e["organization_id"]:
            continue
        actor = e["user_id"] or meta.get("actor_id")
        objetivo = meta.get("target_name")
        if (meta.get("target_type") or "") == "user":
            objetivo = nombres.get(meta.get("target_id"))
        filas.append({"id": meta.get("id_original") or e["id"], "organization_id": e["organization_id"],
                      "entity_type": meta.get("entity_type") or "", "entity_id": meta.get("entity_id") or "",
                      "entity_code": e["resource_name"], "actor_id": actor if actor in nombres else None,
                      "actor_name": nombres.get(actor), "verb": e["action"], "detail": meta.get("detail"),
                      "target_type": meta.get("target_type"), "target_id": meta.get("target_id"),
                      "target_name": objetivo, "created_at": _instante(e["created_at"])})
    ya = _existentes(bind, FEED, [f["id"] for f in filas])
    nuevas = [f for f in filas if f["id"] not in ya]
    if nuevas:
        t = sa.table(FEED, *[sa.column(c) for c in nuevas[0]])
        for i in range(0, len(nuevas), 1000):
            op.bulk_insert(t, nuevas[i:i + 1000])
    return len(nuevas)


def downgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if "audit_logs" not in tablas:
        return
    if ESCALADOS not in tablas:
        _crear_escalados()
    if FEED not in tablas:
        _crear_feed()
    n, m = _bajar_escalados(bind), _bajar_feed(bind)
    logger.info("270 (deshacer): %d disparos a %s, %d eventos a %s", n, ESCALADOS, m, FEED)
