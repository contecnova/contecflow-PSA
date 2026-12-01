"""Historiales de producto a la auditoría común encadenada (01-12-2026, DUPLICADOS.md D-15, historiales).

Las fichas tenían cada una su tabla de historial, fuera de la cadena de `audit_logs` (sin huella, sin
triggers de solo añadir, borradas en cascada con la ficha). Medido tabla a tabla (DUPLICADOS.md D-15,
«historiales de producto»); pasan a la cadena siete:

| Origen | Destino en `audit_logs` |
|---|---|
| `sd_ticket_history` (cambios del ticket) | resource `sd_ticket.history`, resource_id = ticket, action = campo, old/new_values = {campo: valor}, metadata: campo, new_value_key, new_value_params |
| `sd_sla_events` (línea del SLA) | resource `sd_ticket.sla`, resource_id = ticket, action = tipo, resource_name = plazo, metadata: sla_type, note, note_key, note_params |
| `cmdb_changelog` (historial del CI) | resource `cmdb.ci.history`, resource_id = CI, action = created/updated/deleted, old/new_values = {campo: valor}, metadata: campo, summary |
| `alm_asset_history` (campos del activo) | resource `alm.asset.history`, resource_id = activo, action = campo, old/new_values, metadata: campo, note |
| `alm_eventos` (pasos de licencias y activos) | resource `alm.event`, action = paso, resource_name = license/asset, resource_id = licencia/activo/contrato, metadata: los ids, el titular, el motivo y los datos |
| `task_movement_logs` (movimientos de tareas) | resource `task.movement`, resource_id = tarea, action `moved`, old/new_values = {status}, metadata: campo, project_id, reason |
| `skill_history` (niveles de competencia) | resource `skill.level`, resource_id = persona, resource_name = competencia, action `level_changed`, old/new_values = {level}, metadata: campo, user_id, skill_id, notes |

Como la 230 y la 243: cada fila copiada lleva en `metadata` `importado_de`, `id_original` y `bloque` (= esta
revisión) y su id es uuid5 de tabla e id (idempotente; las pantallas siguen enseñando el id original). **La
cadena no se reescribe**: lo importado entra sin `seq` y se encadena DETRÁS de la cabeza de cada empresa
(`app.db.cadena_auditoria.encadenar_existentes`), comprobando antes y después que la cabeza previa sigue
igual y que el bloque cuelga de ella. Comprobación fila a fila (empresa, usuario, acción, recurso, valores
antes y después, metadata, fecha). Si algo no cuadra, para (`MigracionNoCuadra`) y **no borra nada**. Solo
entonces borra las siete tablas.

Usuarios: `user_id` solo si la persona existe (la clave ajena es SET NULL); si no, el id va a
`metadata.actor_id`. `user_name` vacío en lo importado (el actor va por `user_id`). Minimización (RGPD): el
`holder_name` de un paso de ALM cuyo titular es una PERSONA no se copia (la supresión lo borraba en la tabla
antigua y en la cadena no se podría): queda su id, la pantalla pinta el nombre desde `users` y el deshacer lo
repone desde ahí (el nombre de ese momento de una persona renombrada no se conserva, a propósito). El de un
proyecto, departamento, cliente o equipo sí se copia.

Sin duplicar desde aquí: el estado, la prioridad, el agente y la cola del ticket ya dejaban su evento
`sd_ticket.event` en la cadena (243); esa entrada lleva ahora `metadata.campo` y es la línea del historial
(no se escribe otra). Igual con los avisos e incumplimientos de SLA, OLA y UC (`metadata.linea_sla`).

RGPD y retención (GRC): `audit_logs` es evidencia (fuera de la retención; triggers de solo añadir; solo se
borra en la purga de una baja de empresa). Ninguna de las siete tablas era un tipo de `RETENCIONES` ni de
bloqueo legal (medido): no hay políticas que retirar. La copia del art. 15/20 dejaba ver estas filas por la
columna de persona; desde aquí van en la exportación firmada de la auditoría (como la 243). El historial ya
no se borra en cascada con el ticket, el CI, el activo, la tarea o la persona (queda el id).

Deshacer real: recrea las siete tablas (columnas, claves e índices de los modelos) y copia de vuelta TODO lo
que hay en `audit_logs` con esos `resource` (lo importado con su id original; lo escrito después, con el id
de la entrada), también los eventos de ticket marcados como línea del historial o del SLA, y lo comprueba.
Las filas de `audit_logs` se quedan: son de solo añadir. Lo que no cabe (sin empresa, o con el ticket, el CI,
el activo, la tarea, la persona o la competencia ya borrados) se cuenta en el log.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md tabla B.2).

Revision ID: 256_historiales_de_producto_en_cadena
Revises: 255_terceros_maestro_unico
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "256_historiales_de_producto_en_cadena"
down_revision = "255_terceros_maestro_unico"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.256")

BLOQUE = revision
_TZ = sa.DateTime(timezone=True)
_ESPACIO = uuid.UUID("5d2c7e10-9a4b-4f3e-8c61-256a15b0c0de")

R_TICKET = "sd_ticket.history"
R_SLA = "sd_ticket.sla"
R_CI = "cmdb.ci.history"
R_ACTIVO = "alm.asset.history"
R_EVENTO_ALM = "alm.event"
R_TAREA = "task.movement"
R_NIVEL = "skill.level"
R_EVENTO_TICKET = "sd_ticket.event"
MARCA_CAMPO = "campo"
MARCA_SLA = "linea_sla"
#: Tipo de evento de ticket → tipo de la línea del SLA (como `historial_del_ticket`).
_TIPO_DE_LINEA = {"sla_warning": "breach_warn", "sla_breached": "breached", "ola_breached": "breached",
                  "uc_breached": "breached"}
_NIVELES = ("basic", "intermediate", "advanced", "expert")
_TIPOS_SLA = ("paused", "resumed", "breach_warn", "breached", "met")


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Ayudas (las mismas que la 243) ────────────────────────────────────────────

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
    filas = bind.execute(sa.text(
        "SELECT a.organization_id, a.seq, a.entry_hash FROM audit_logs a JOIN ("
        " SELECT organization_id AS o, MAX(seq) AS s FROM audit_logs WHERE seq IS NOT NULL GROUP BY organization_id"
        ") m ON (a.organization_id = m.o OR (a.organization_id IS NULL AND m.o IS NULL)) AND a.seq = m.s"
    )).all()
    return {o: (int(s), h) for o, s, h in filas}


def _recortar(valor, n):
    return valor[:n] if isinstance(valor, str) and valor else (valor or None)


def _valor(v):
    """El valor de un enum leído en crudo (texto) o ya convertido."""
    return getattr(v, "value", v)


def _entrada(tabla, f, *, org, usuario, usuarios, accion, recurso, rid=None, nombre=None, antes=None,
             despues=None, con_valores=False, clave=None, meta=None, creado=None) -> dict:
    meta = dict(meta or {})
    meta.update({"importado_de": tabla, "id_original": f["id"], "bloque": BLOQUE})
    if usuario and usuario not in usuarios:
        meta["actor_id"] = usuario
    rid = str(rid) if rid is not None else None
    if rid and len(rid) > 36:
        meta.setdefault("resource_id_completo", rid)
    k = clave if clave is not None else "valor"
    return {
        "id": _id_nuevo(tabla, f["id"]), "organization_id": org,
        "user_id": usuario if usuario in usuarios else None, "user_name": None,
        "ip_address": None, "user_agent": None,
        "action": (accion or "")[:50], "resource": recurso, "resource_id": rid[:36] if rid else None,
        "resource_name": _recortar(nombre, 255),
        "old_values": _json({k: antes}) if con_valores else None,
        "new_values": _json({k: despues}) if con_valores else None,
        "metadata": _json(meta), "created_at": _instante(creado) or datetime.now(timezone.utc),
    }


# ── Origen → forma de audit_logs ──────────────────────────────────────────────

def _de_ticket(f, usuarios):
    campo = f.get("field_name") or ""
    meta = {"campo": campo}
    if f.get("new_value_key"):
        meta["new_value_key"] = f["new_value_key"]
    if f.get("new_value_params") is not None:
        meta["new_value_params"] = f["new_value_params"]
    return _entrada("sd_ticket_history", f, org=f.get("organization_id"), usuario=f.get("changed_by_user_id"),
                    usuarios=usuarios, accion=campo, recurso=R_TICKET, rid=f.get("ticket_id"),
                    antes=f.get("old_value"), despues=f.get("new_value"), con_valores=True, clave=campo, meta=meta,
                    creado=f.get("changed_at"))


def _de_sla(f, usuarios):
    plazo = f.get("sla_type")
    meta = {"sla_type": plazo, "note": f.get("note")}
    if f.get("note_key"):
        meta["note_key"] = f["note_key"]
    if f.get("note_params") is not None:
        meta["note_params"] = _cargar(f["note_params"])
    return _entrada("sd_sla_events", f, org=f.get("organization_id"), usuario=f.get("created_by"),
                    usuarios=usuarios, accion=_valor(f.get("event_type")), recurso=R_SLA, rid=f.get("ticket_id"),
                    nombre=plazo, meta=meta, creado=f.get("created_at"))


def _de_ci(f, usuarios):
    campo = f.get("field")
    meta = {"summary": f.get("summary")}
    if campo is not None:
        meta["campo"] = campo
    hay = campo is not None or f.get("old_value") is not None or f.get("new_value") is not None
    return _entrada("cmdb_changelog", f, org=f.get("organization_id"), usuario=f.get("user_id"), usuarios=usuarios,
                    accion=f.get("action"), recurso=R_CI, rid=f.get("item_id"), antes=f.get("old_value"),
                    despues=f.get("new_value"), con_valores=hay, clave=campo, meta=meta, creado=f.get("created_at"))


def _de_activo(f, usuarios):
    campo = f.get("field_name") or ""
    return _entrada("alm_asset_history", f, org=f.get("organization_id"), usuario=f.get("changed_by"),
                    usuarios=usuarios, accion=campo, recurso=R_ACTIVO, rid=f.get("asset_id"),
                    antes=f.get("old_value"), despues=f.get("new_value"), con_valores=True, clave=campo,
                    meta={"campo": campo, "note": f.get("note")}, creado=f.get("changed_at"))


def _de_evento_alm(f, usuarios):
    meta = {k: f.get(k) for k in ("resource_type", "license_id", "asset_id", "contract_id", "assignment_id",
                                  "holder_type", "holder_id", "holder_name")}
    if (f.get("holder_type") or "") == "user":
        # RGPD: el nombre de una persona no entra en la cadena (no se podría suprimir); se pinta desde su
        # ficha (`users`, que la supresión seudonimiza) y el deshacer lo repone desde ahí.
        meta["holder_name"] = None
    meta["reason"] = f.get("reason")
    meta["data"] = _cargar(f.get("data"))
    return _entrada("alm_eventos", f, org=f.get("organization_id"), usuario=f.get("actor_id"), usuarios=usuarios,
                    accion=f.get("event"), recurso=R_EVENTO_ALM,
                    rid=f.get("license_id") or f.get("asset_id") or f.get("contract_id"),
                    nombre=f.get("resource_type"), meta=meta, creado=f.get("created_at"))


def _de_tarea(f, usuarios):
    return _entrada("task_movement_logs", f, org=f.get("organization_id"), usuario=f.get("moved_by_id"),
                    usuarios=usuarios, accion="moved", recurso=R_TAREA, rid=f.get("task_id"),
                    antes=f.get("from_status"), despues=f.get("to_status"), con_valores=True, clave="status",
                    meta={"campo": "status", "project_id": f.get("project_id"), "reason": f.get("reason")},
                    creado=f.get("moved_at"))


def _de_nivel(f, usuarios):
    antes, despues = _valor(f.get("old_level")), _valor(f.get("new_level"))
    return _entrada("skill_history", f, org=f.get("organization_id"), usuario=f.get("recorded_by"),
                    usuarios=usuarios, accion="level_changed", recurso=R_NIVEL, rid=f.get("user_id"),
                    nombre=f.get("skill_id"), antes=antes, despues=despues, con_valores=True, clave="level",
                    meta={"campo": "level", "user_id": f.get("user_id"), "skill_id": f.get("skill_id"),
                          "notes": f.get("notes")},
                    creado=f.get("recorded_at"))


#: (tabla, conversión, columna del usuario)
ORIGENES = (
    ("sd_ticket_history", _de_ticket, "changed_by_user_id"),
    ("sd_sla_events", _de_sla, "created_by"),
    ("cmdb_changelog", _de_ci, "user_id"),
    ("alm_asset_history", _de_activo, "changed_by"),
    ("alm_eventos", _de_evento_alm, "actor_id"),
    ("task_movement_logs", _de_tarea, "moved_by_id"),
    ("skill_history", _de_nivel, "recorded_by"),
)


# ── Subir ─────────────────────────────────────────────────────────────────────

def _comprobar(bind, tabla: str, esperadas: list[dict], encadenadas: bool = True) -> None:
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
        for c in ("organization_id", "user_id", "action", "resource", "resource_id", "resource_name", "ip_address",
                  "user_agent"):
            if (str(r[c]) if r[c] is not None else None) != (str(e[c]) if e[c] is not None else None):
                fallos.append((e["id"], c))
        for c in ("metadata", "old_values", "new_values"):
            if _cargar(r[c]) != _cargar(e[c]):
                fallos.append((e["id"], c))
        if not _mismo_instante(r["created_at"], e["created_at"]):
            fallos.append((e["id"], "created_at"))
    if fallos:
        raise MigracionNoCuadra(f"256: {tabla} no cuadra en {len(fallos)} puntos (no se borra nada): {fallos[:20]}")


def _comprobar_cadenas(bind, antes: dict) -> None:
    for org, (seq, huella) in antes.items():
        fila = bind.execute(sa.text(
            "SELECT entry_hash FROM audit_logs WHERE (organization_id = :o OR (organization_id IS NULL AND :o IS NULL)) "
            "AND seq = :s"), {"o": org, "s": seq}).first()
        if fila is None or fila[0] != huella:
            raise MigracionNoCuadra(f"256: la cabeza {seq} de la cadena {org!r} cambio")
        siguiente = bind.execute(sa.text(
            "SELECT prev_hash FROM audit_logs WHERE (organization_id = :o OR (organization_id IS NULL AND :o IS NULL)) "
            "AND seq = :s"), {"o": org, "s": seq + 1}).first()
        if siguiente is not None and siguiente[0] != huella:
            raise MigracionNoCuadra(f"256: el bloque importado no cuelga de la cabeza de {org!r}")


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
        usuarios = (_existentes(bind, "users", [f.get(col_usuario) for f in filas])
                    if col_usuario and "users" in tablas else set())
        esperadas = [convertir(f, usuarios) for f in filas]
        ya = _existentes(bind, "audit_logs", [e["id"] for e in esperadas])
        nuevas = [e for e in esperadas if e["id"] not in ya]
        for i in range(0, len(nuevas), 1000):
            op.bulk_insert(_audit_logs(), nuevas[i:i + 1000])
        pendientes[tabla] = esperadas
        logger.info("256: %s -> audit_logs: %d filas (%d ya estaban)", tabla, len(nuevas), len(ya))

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
            logger.info("256: %s retirada (sus filas estan en audit_logs, bloque %s)", tabla, BLOQUE)


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _org_fk():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _usuario_fk(nombre: str, ondelete: str = "SET NULL", nullable: bool = True):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey("users.id", ondelete=ondelete), nullable=nullable)


def _enum(bind, nombre: str, valores: tuple):
    """El tipo enumerado de la tabla antigua; en PostgreSQL, el tipo que ya existe (o se crea una vez)."""
    if bind.dialect.name == "postgresql":
        from sqlalchemy.dialects import postgresql
        postgresql.ENUM(*valores, name=nombre).create(bind, checkfirst=True)
        return postgresql.ENUM(*valores, name=nombre, create_type=False)
    return sa.Enum(*valores, name=nombre)


def _indices(tabla: str, columnas) -> None:
    for c in columnas:
        op.create_index(f"ix_{tabla}_{c}", tabla, [c])


def _crear_origenes(bind) -> dict:
    """Recrea las tablas que falten. Devuelve los tipos de las columnas enumeradas y JSON (para copiar)."""
    tablas = _tablas(bind)
    tipos = {
        "sd_sla_events": {"event_type": _enum(bind, "slaeventtype", _TIPOS_SLA), "note_params": sa.JSON()},
        "skill_history": {"old_level": _enum(bind, "skilllevel", _NIVELES),
                          "new_level": _enum(bind, "skilllevel", _NIVELES)},
    }
    if "sd_ticket_history" not in tablas:
        op.create_table(
            "sd_ticket_history",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("ticket_id", sa.String(36), sa.ForeignKey("sd_tickets.id", ondelete="CASCADE"), nullable=False),
            sa.Column("field_name", sa.String(100), nullable=False),
            sa.Column("old_value", sa.String(500)), sa.Column("new_value", sa.String(500)),
            sa.Column("new_value_key", sa.String(120)), sa.Column("new_value_params", sa.Text()),
            _usuario_fk("changed_by_user_id"),
            sa.Column("changed_at", _TZ, server_default=sa.func.now()),
        )
        _indices("sd_ticket_history", ("organization_id", "ticket_id", "changed_by_user_id"))
    if "sd_sla_events" not in tablas:
        op.create_table(
            "sd_sla_events",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("ticket_id", sa.String(36), sa.ForeignKey("sd_tickets.id", ondelete="CASCADE"), nullable=False),
            sa.Column("event_type", tipos["sd_sla_events"]["event_type"], nullable=False),
            sa.Column("sla_type", sa.String(20)), sa.Column("note", sa.String(255)),
            sa.Column("note_key", sa.String(120)), sa.Column("note_params", sa.JSON()),
            sa.Column("created_at", _TZ, server_default=sa.func.now()), _usuario_fk("created_by"),
        )
        _indices("sd_sla_events", ("organization_id", "ticket_id", "created_by"))
    if "cmdb_changelog" not in tablas:
        op.create_table(
            "cmdb_changelog",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("item_id", sa.String(36), sa.ForeignKey("sd_configuration_items.id", ondelete="CASCADE"),
                      nullable=False),
            _usuario_fk("user_id"),
            sa.Column("action", sa.String(30), nullable=False), sa.Column("field", sa.String(100)),
            sa.Column("old_value", sa.Text()), sa.Column("new_value", sa.Text()), sa.Column("summary", sa.String(500)),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        _indices("cmdb_changelog", ("organization_id", "item_id", "user_id"))
    if "alm_asset_history" not in tablas:
        op.create_table(
            "alm_asset_history",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("asset_id", sa.String(36), sa.ForeignKey("alm_assets.id", ondelete="CASCADE"), nullable=False),
            sa.Column("field_name", sa.String(100), nullable=False),
            sa.Column("old_value", sa.String(500)), sa.Column("new_value", sa.String(500)),
            _usuario_fk("changed_by"), sa.Column("note", sa.String(255)),
            sa.Column("changed_at", _TZ, server_default=sa.func.now()),
        )
        _indices("alm_asset_history", ("organization_id", "asset_id", "changed_by"))
    if "alm_eventos" not in tablas:
        op.create_table(
            "alm_eventos",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("resource_type", sa.String(10), nullable=False),
            sa.Column("license_id", sa.String(36), sa.ForeignKey("alm_licenses.id", ondelete="SET NULL")),
            sa.Column("asset_id", sa.String(36), sa.ForeignKey("alm_assets.id", ondelete="SET NULL")),
            sa.Column("contract_id", sa.String(36), sa.ForeignKey("alm_contracts.id", ondelete="SET NULL")),
            sa.Column("assignment_id", sa.String(36), sa.ForeignKey("alm_license_assignments.id", ondelete="SET NULL")),
            sa.Column("event", sa.String(30), nullable=False),
            sa.Column("holder_type", sa.String(12)), sa.Column("holder_id", sa.String(36)),
            sa.Column("holder_name", sa.String(200)), _usuario_fk("actor_id"),
            sa.Column("reason", sa.Text()), sa.Column("data", sa.Text()),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        _indices("alm_eventos", ("organization_id", "license_id", "asset_id", "contract_id", "assignment_id",
                                 "actor_id", "created_at"))
        op.create_index("ix_alm_eventos_titular", "alm_eventos", ["holder_type", "holder_id"])
    if "task_movement_logs" not in tablas:
        op.create_table(
            "task_movement_logs",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("task_id", sa.String(36), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
            sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            _usuario_fk("moved_by_id"),
            sa.Column("from_status", sa.String(50)), sa.Column("to_status", sa.String(50), nullable=False),
            sa.Column("reason", sa.Text()),
            sa.Column("moved_at", _TZ, server_default=sa.func.now(), nullable=False),
        )
        _indices("task_movement_logs", ("organization_id", "task_id", "project_id", "moved_by_id", "moved_at"))
    if "skill_history" not in tablas:
        op.create_table(
            "skill_history",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            _usuario_fk("user_id", "CASCADE", nullable=False),
            sa.Column("skill_id", sa.String(36), sa.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False),
            sa.Column("old_level", tipos["skill_history"]["old_level"]),
            sa.Column("new_level", tipos["skill_history"]["new_level"], nullable=False),
            sa.Column("notes", sa.String(255)), _usuario_fk("recorded_by"),
            sa.Column("recorded_at", _TZ, server_default=sa.func.now()),
        )
        _indices("skill_history", ("organization_id", "user_id", "skill_id", "recorded_by"))
    return tipos


def _meta(f) -> dict:
    m = _cargar(f["metadata"]) or {}
    return m if isinstance(m, dict) else {}


def _id_de(f, meta):
    return meta.get("id_original") if meta.get("bloque") == BLOQUE else f["id"]


def _usuario(f, meta):
    return f["user_id"] or meta.get("actor_id")


def _lado(f, lado: str, clave):
    valores = _cargar(f["old_values" if lado == "old" else "new_values"])
    if not isinstance(valores, dict):
        return None
    return valores.get(clave if clave is not None else "valor")


def _texto(valor, n=500):
    if valor is None:
        return None
    return str(valor)[:n]


def downgrade() -> None:
    bind = op.get_bind()
    if "audit_logs" not in _tablas(bind):
        return
    tipos = _crear_origenes(bind)
    tablas = _tablas(bind)

    def leer(sql):
        return [dict(r) for r in bind.execute(sa.text(sql)).mappings().all()]

    def ids_de(tabla):
        return {r[0] for r in bind.execute(sa.text(f"SELECT id FROM {tabla}"))} if tabla in tablas else set()  # noqa: S608

    usuarios = ids_de("users")

    def persona(uid):
        return uid if uid in usuarios else None

    datos: dict[str, list[dict]] = {t: [] for t, _c, _u in ORIGENES}
    sin_sitio = 0

    tickets = ids_de("sd_tickets")
    for f in leer(f"SELECT * FROM audit_logs WHERE resource IN ('{R_TICKET}', '{R_EVENTO_TICKET}') "
                  "ORDER BY created_at, id"):
        m = _meta(f)
        if f["resource"] == R_EVENTO_TICKET:
            campo = m.get(MARCA_CAMPO)
            if not campo:
                continue  # un evento que no es línea del historial
            d = m.get("data") if isinstance(m.get("data"), dict) else {}
            antes, despues, clave, params = (_texto(d.get("old")) or "", _texto(d.get("new")) or "", None, None)
        else:
            campo = m.get("campo") or f["action"]
            antes, despues = _texto(_lado(f, "old", campo)), _texto(_lado(f, "new", campo))
            clave, params = m.get("new_value_key"), m.get("new_value_params")
        if not f["organization_id"] or f["resource_id"] not in tickets:
            sin_sitio += 1
            continue
        datos["sd_ticket_history"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "ticket_id": f["resource_id"],
            "field_name": (campo or "")[:100], "old_value": antes, "new_value": despues,
            "new_value_key": clave, "new_value_params": params if params is None or isinstance(params, str)
            else json.dumps(params, ensure_ascii=False, default=str),
            "changed_by_user_id": persona(_usuario(f, m)), "changed_at": f["created_at"]})

    for f in leer(f"SELECT * FROM audit_logs WHERE resource IN ('{R_SLA}', '{R_EVENTO_TICKET}') "
                  "ORDER BY created_at, id"):
        m = _meta(f)
        if f["resource"] == R_EVENTO_TICKET:
            plazo = m.get(MARCA_SLA)
            if not plazo:
                continue
            tipo, nota, clave, params = _TIPO_DE_LINEA.get(f["action"], f["action"]), None, None, None
        else:
            plazo = m.get("sla_type") or f["resource_name"]
            tipo, nota, clave, params = f["action"], m.get("note"), m.get("note_key"), m.get("note_params")
        if not f["organization_id"] or f["resource_id"] not in tickets or tipo not in _TIPOS_SLA:
            sin_sitio += 1
            continue
        datos["sd_sla_events"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "ticket_id": f["resource_id"],
            "event_type": tipo, "sla_type": plazo, "note": _texto(nota, 255), "note_key": clave,
            "note_params": _cargar(params), "created_at": f["created_at"], "created_by": persona(_usuario(f, m))})

    cis = ids_de("sd_configuration_items")
    for f in leer(f"SELECT * FROM audit_logs WHERE resource = '{R_CI}' ORDER BY created_at, id"):
        m = _meta(f)
        if not f["organization_id"] or f["resource_id"] not in cis:
            sin_sitio += 1
            continue
        campo = m.get("campo")
        datos["cmdb_changelog"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "item_id": f["resource_id"],
            "user_id": persona(_usuario(f, m)), "action": (f["action"] or "")[:30], "field": campo,
            "old_value": _texto(_lado(f, "old", campo), 100000) if f["old_values"] else None,
            "new_value": _texto(_lado(f, "new", campo), 100000) if f["new_values"] else None,
            "summary": _texto(m.get("summary")), "created_at": f["created_at"]})

    activos = ids_de("alm_assets")
    for f in leer(f"SELECT * FROM audit_logs WHERE resource = '{R_ACTIVO}' ORDER BY created_at, id"):
        m = _meta(f)
        if not f["organization_id"] or f["resource_id"] not in activos:
            sin_sitio += 1
            continue
        campo = m.get("campo") or f["action"]
        datos["alm_asset_history"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "asset_id": f["resource_id"],
            "field_name": (campo or "")[:100], "old_value": _texto(_lado(f, "old", campo)),
            "new_value": _texto(_lado(f, "new", campo)), "changed_by": persona(_usuario(f, m)),
            "note": _texto(m.get("note"), 255), "changed_at": f["created_at"]})

    licencias, contratos, asignaciones = ids_de("alm_licenses"), ids_de("alm_contracts"), ids_de("alm_license_assignments")
    nombres = ({r[0]: r[1] for r in bind.execute(sa.text("SELECT id, full_name FROM users"))}
               if "users" in tablas else {})
    for f in leer(f"SELECT * FROM audit_logs WHERE resource = '{R_EVENTO_ALM}' ORDER BY created_at, id"):
        m = _meta(f)
        if not f["organization_id"]:
            sin_sitio += 1
            continue
        # Claves ajenas SET NULL: un id que ya no existe queda vacío (lo que habría hecho la base).
        dato = m.get("data")
        datos["alm_eventos"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"],
            "resource_type": (m.get("resource_type") or f["resource_name"] or "")[:10],
            "license_id": m.get("license_id") if m.get("license_id") in licencias else None,
            "asset_id": m.get("asset_id") if m.get("asset_id") in activos else None,
            "contract_id": m.get("contract_id") if m.get("contract_id") in contratos else None,
            "assignment_id": m.get("assignment_id") if m.get("assignment_id") in asignaciones else None,
            "event": (f["action"] or "")[:30], "holder_type": m.get("holder_type"), "holder_id": m.get("holder_id"),
            "holder_name": _texto(m.get("holder_name") or (nombres.get(m.get("holder_id"))
                                                            if m.get("holder_type") == "user" else None), 200),
            "actor_id": persona(_usuario(f, m)),
            "reason": m.get("reason"),
            "data": json.dumps(dato, default=str) if isinstance(dato, (dict, list)) else dato,
            "created_at": f["created_at"]})

    tareas = ({r[0]: r[1] for r in bind.execute(sa.text("SELECT id, project_id FROM tasks"))}
              if "tasks" in tablas else {})
    proyectos = ids_de("projects")
    for f in leer(f"SELECT * FROM audit_logs WHERE resource = '{R_TAREA}' ORDER BY created_at, id"):
        m = _meta(f)
        proyecto = m.get("project_id") or tareas.get(f["resource_id"])
        if not f["organization_id"] or f["resource_id"] not in tareas or proyecto not in proyectos:
            sin_sitio += 1
            continue
        datos["task_movement_logs"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "task_id": f["resource_id"],
            "project_id": proyecto, "moved_by_id": persona(_usuario(f, m)),
            "from_status": _texto(_lado(f, "old", "status"), 50), "to_status": _texto(_lado(f, "new", "status"), 50) or "",
            "reason": m.get("reason"), "moved_at": f["created_at"]})

    competencias = ids_de("skills")
    for f in leer(f"SELECT * FROM audit_logs WHERE resource = '{R_NIVEL}' ORDER BY created_at, id"):
        m = _meta(f)
        sujeto = m.get("user_id") or f["resource_id"]
        competencia = m.get("skill_id") or f["resource_name"]
        nuevo = _lado(f, "new", "level")
        if (not f["organization_id"] or sujeto not in usuarios or competencia not in competencias
                or nuevo not in _NIVELES):
            sin_sitio += 1
            continue
        anterior = _lado(f, "old", "level")
        datos["skill_history"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "user_id": sujeto, "skill_id": competencia,
            "old_level": anterior if anterior in _NIVELES else None, "new_level": nuevo,
            "notes": _texto(m.get("notes"), 255), "recorded_by": persona(_usuario(f, m)),
            "recorded_at": f["created_at"]})

    for tabla, filas in datos.items():
        if not filas:
            continue
        ya = _existentes(bind, tabla, [d["id"] for d in filas])
        nuevas = [d for d in filas if d["id"] not in ya]
        especiales = tipos.get(tabla, {})
        if nuevas:
            destino = sa.table(tabla, *[sa.column(c, especiales[c]) if c in especiales else sa.column(c)
                                        for c in nuevas[0].keys()])
            for i in range(0, len(nuevas), 1000):
                op.bulk_insert(destino, nuevas[i:i + 1000])
        presentes = _existentes(bind, tabla, [d["id"] for d in filas])
        if len(presentes) < len({d["id"] for d in filas}):
            raise MigracionNoCuadra(f"256 (deshacer): {tabla} tiene {len(presentes)} de {len(filas)} filas")
        logger.info("256 (deshacer): %s <- audit_logs: %d filas", tabla, len(nuevas))
    if sin_sitio:
        logger.warning("256 (deshacer): %d entradas no caben en las tablas antiguas (sin empresa o con el ticket, "
                       "el CI, el activo, la tarea, la persona o la competencia ya borrados); siguen en audit_logs",
                       sin_sitio)
