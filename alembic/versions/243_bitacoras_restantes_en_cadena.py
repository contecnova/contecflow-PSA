"""Las bitácoras que quedaban aparte, a la auditoría común encadenada (30-11-2026, DUPLICADOS.md D-15, resto).

La 230 movió tres tablas. Estas seis seguían con su propio registro (sin la cadena de `audit_logs`, sin
sus triggers de solo añadir y, en una, con OTRA cadena de hash y otra clave):

| Origen | Destino en `audit_logs` |
|---|---|
| `policy_audit_log` (decisiones ABAC) | resource `abac.decision`, action `access_allowed`/`access_denied`, resource_name = tipo de recurso, metadata: result, matched_policies, policy_id, evaluation_context, detail |
| `ai_guardrail_audit_logs` (evaluaciones de guardarraíl) | resource `ai.guardrail`, action = acción tomada, resource_name = módulo, resource_id = política, metadata: scope, request_id, pii_types_found, was_blocked, blocked_reason, original_length, warnings |
| `financial_approval_audit_logs` (línea de tiempo SOX) | resource `approval.financial`, resource_id = solicitud, action = la acción, resource_name = tipo de entidad, metadata: entity_type, entity_id, decision, step_order, note, metadata |
| `document_access_logs` (vistas y descargas) | resource `documents`, action `VIEW`/`DOWNLOAD`, resource_id = documento, metadata: registro_de_acceso |
| `collaboration_audit_events` (chat interno, cadena propia) | resource `collaboration`, action tal cual, resource_name = tipo de entidad, resource_id = entidad, metadata: entity_type, payload, actor_client_id y `cadena_original` (integrity_hash, hash_version, hmac, key_id, prev_event_id) |
| `aud_accesos_registro` (consultas de externos) | resource `auditorias` (action `EXTERNAL_READ`) u `certificaciones` (action `AUDITOR_READ`) según `origen`, resource_id = acceso, metadata: entidad, recurso, detalle, origen, registro_de_acceso |

Y `sd_ticket_events` (bandeja de salida de avisos del ticket) **se queda como bandeja**, pero lo auditable
de cada evento pasa a la cadena (resource `sd_ticket.event`, action = tipo, resource_id = ticket, metadata:
data, evento_id, actor_client_id): aquí se copian TODOS los eventos que ya había y desde ahora los escribe
`ticket_events.registrar` a la vez. La bandeja purga lo entregado (`SD_EVENT_KEEP_DAYS`).

Como la 230: cada fila copiada lleva en `metadata` `importado_de`, `id_original` y `bloque` (= esta
revisión) y su id es uuid5 de tabla e id (idempotente). **La cadena no se reescribe**: lo importado entra
sin `seq` y se encadena DETRÁS de la cabeza de cada empresa (`app.db.cadena_auditoria.encadenar_existentes`),
comprobando antes y después que la cabeza previa sigue igual y que el bloque cuelga de ella. Comprobación
fila a fila (empresa, usuario, acción, recurso, valores, metadata, fecha). Si algo no cuadra, para
(`MigracionNoCuadra`) y **no borra nada**. Solo entonces borra las seis tablas (`sd_ticket_events` no).

Usuarios: `user_id` solo si la persona existe (la clave ajena es SET NULL); si no, el id va a
`metadata.actor_id`. `user_name` vacío en lo importado (el actor va por `user_id`). IP recortada a 45.

RGPD y retención (GRC): `audit_logs` es evidencia (fuera de la retención; triggers de solo añadir; solo
se borra en la purga de una baja de empresa). Los tipos de retención `document_access_logs`,
`collaboration_audit_events`, `auditoria_accesos_registro` y `cert_accesos_registro` dejan de existir;
las políticas y bloqueos guardados con esas claves NO se tocan (quedan inertes y la vuelta atrás los
recupera). La supresión de un auditor externo ya no puede vaciar la IP de cada consulta (la misma IP ya
estaba en `audit_logs` desde antes). Ver docs/propuestas/DUPLICADOS.md D-15.

Deshacer real: recrea las seis tablas y copia de vuelta TODO lo que hay en `audit_logs` con esos
`resource` (lo importado con su id original; lo escrito después, con el id de la entrada) y lo
comprueba; repone en `sd_ticket_events` los eventos copiados o escritos que la bandeja ya hubiera
purgado (como entregados). Las filas de `audit_logs` se quedan: son de solo añadir. Lo que no cabe en
la tabla antigua (sin empresa, documento o acceso ya borrado) se cuenta en el log.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md tabla B.2).

Revision ID: 243_bitacoras_restantes_en_cadena
Revises: 242_formularios_comunes_datos
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "243_bitacoras_restantes_en_cadena"
down_revision = "242_formularios_comunes_datos"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.243")

BLOQUE = revision
_TZ = sa.DateTime(timezone=True)
_ESPACIO = uuid.UUID("0b8a54d2-3f6e-4c1a-9e7d-243d15b17ac1")
MARCA_DE_ACCESO = "registro_de_acceso"


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Ayudas (las mismas que la 230) ────────────────────────────────────────────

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


def _entrada(tabla, f, *, org, usuario, usuarios, ip=None, ua=None, accion, recurso, rid=None, nombre=None,
             meta=None, creado=None) -> dict:
    meta = dict(meta or {})
    meta.update({"importado_de": tabla, "id_original": f["id"], "bloque": BLOQUE})
    if usuario and usuario not in usuarios:
        meta["actor_id"] = usuario
    rid = str(rid) if rid is not None else None
    if rid and len(rid) > 36:
        meta.setdefault("resource_id_completo", rid)
    return {
        "id": _id_nuevo(tabla, f["id"]), "organization_id": org,
        "user_id": usuario if usuario in usuarios else None, "user_name": None,
        "ip_address": _recortar(ip, 45), "user_agent": _recortar(ua, 500),
        "action": (accion or "")[:50], "resource": recurso, "resource_id": rid[:36] if rid else None,
        "resource_name": _recortar(nombre, 255), "old_values": None, "new_values": None,
        "metadata": _json(meta), "created_at": _instante(creado) or datetime.now(timezone.utc),
    }


# ── Origen → forma de audit_logs ──────────────────────────────────────────────

def _de_abac(f, usuarios):
    resultado = f.get("result") or ("deny" if f.get("action") == "access_denied" else "allow")
    return _entrada("policy_audit_log", f, org=f.get("organization_id"), usuario=f.get("user_id"), usuarios=usuarios,
                    accion=f.get("action") or ("access_denied" if resultado == "deny" else "access_allowed"),
                    recurso="abac.decision", rid=f.get("resource_id"), nombre=f.get("resource_type"),
                    meta={"result": resultado, "matched_policies": _cargar(f.get("matched_policies")) or [],
                          "policy_id": f.get("policy_id"), "evaluation_context": _cargar(f.get("evaluation_context")),
                          "detail": f.get("detail"), **({"resource_id": f["resource_id"]}
                                                         if f.get("resource_id") and len(str(f["resource_id"])) > 36
                                                         else {})},
                    creado=f.get("created_at"))


def _de_guardarrail(f, usuarios):
    return _entrada("ai_guardrail_audit_logs", f, org=f.get("organization_id"), usuario=f.get("user_id"),
                    usuarios=usuarios, accion=f.get("action_taken") or "none", recurso="ai.guardrail",
                    rid=f.get("policy_id"), nombre=f.get("module"),
                    meta={"scope": f.get("scope"), "request_id": f.get("request_id"),
                          "pii_types_found": _cargar(f.get("pii_types_found")) or [],
                          "was_blocked": bool(f.get("was_blocked")), "blocked_reason": f.get("blocked_reason"),
                          "original_length": int(f.get("original_length") or 0),
                          "warnings": _cargar(f.get("warnings")) or []},
                    creado=f.get("evaluated_at"))


def _de_financiera(f, usuarios):
    return _entrada("financial_approval_audit_logs", f, org=f.get("organization_id"), usuario=f.get("actor_user_id"),
                    usuarios=usuarios, accion=f.get("action"), recurso="approval.financial",
                    rid=f.get("request_id"), nombre=f.get("entity_type"),
                    meta={"entity_type": f.get("entity_type"), "entity_id": f.get("entity_id"),
                          "decision": f.get("decision"), "step_order": f.get("step_order"), "note": f.get("note"),
                          "metadata": f.get("metadata")},
                    creado=f.get("created_at"))


def _de_documento(f, usuarios):
    return _entrada("document_access_logs", f, org=f.get("organization_id"), usuario=f.get("user_id"),
                    usuarios=usuarios, ip=f.get("ip_address"),
                    accion="DOWNLOAD" if (f.get("action") or "") == "download" else "VIEW",
                    recurso="documents", rid=f.get("document_id"), meta={MARCA_DE_ACCESO: True},
                    creado=f.get("accessed_at"))


def _de_colaboracion(f, usuarios):
    meta = {"entity_type": f.get("entity_type"), "payload": _cargar(f.get("payload")) or {},
            "cadena_original": {"integrity_hash": f.get("integrity_hash"), "hash_version": f.get("hash_version"),
                                "hmac": f.get("hmac"), "key_id": f.get("key_id"),
                                "prev_event_id": f.get("prev_event_id")}}
    if f.get("actor_client_id"):
        meta["actor_client_id"] = f["actor_client_id"]
    if f.get("entity_id") and len(str(f["entity_id"])) > 36:
        meta["entity_id"] = f["entity_id"]
    return _entrada("collaboration_audit_events", f, org=f.get("organization_id"), usuario=f.get("actor_user_id"),
                    usuarios=usuarios, ip=f.get("ip_address"), ua=f.get("user_agent"), accion=f.get("action"),
                    recurso="collaboration", rid=f.get("entity_id"), nombre=f.get("entity_type"), meta=meta,
                    creado=f.get("created_at"))


def _de_acceso_externo(f, usuarios):
    cert = (f.get("origen") or "") == "certificacion"
    return _entrada("aud_accesos_registro", f, org=f.get("organization_id"), usuario=None, usuarios=usuarios,
                    ip=f.get("ip"), accion="AUDITOR_READ" if cert else "EXTERNAL_READ",
                    recurso="certificaciones" if cert else "auditorias", rid=f.get("acceso_id"),
                    nombre=f"acceso:{f.get('recurso') or ''}",
                    meta={"entidad": "acceso", "recurso": f.get("recurso"), "detalle": f.get("detalle"),
                          "origen": f.get("origen"), "acceso_id": f.get("acceso_id"), MARCA_DE_ACCESO: True},
                    creado=f.get("en"))


def _de_evento_de_ticket(f, usuarios):
    meta = {"data": _cargar(f.get("data")) or {}, "evento_id": f["id"]}
    if f.get("actor_client_id"):
        meta["actor_client_id"] = f["actor_client_id"]
    return _entrada("sd_ticket_events", f, org=f.get("organization_id"), usuario=f.get("actor_user_id"),
                    usuarios=usuarios, accion=f.get("kind"), recurso="sd_ticket.event", rid=f.get("ticket_id"),
                    meta=meta, creado=f.get("created_at"))


#: (tabla, conversión, columna del usuario, ¿se borra?)
ORIGENES = (
    ("policy_audit_log", _de_abac, "user_id", True),
    ("ai_guardrail_audit_logs", _de_guardarrail, "user_id", True),
    ("financial_approval_audit_logs", _de_financiera, "actor_user_id", True),
    ("document_access_logs", _de_documento, "user_id", True),
    ("collaboration_audit_events", _de_colaboracion, "actor_user_id", True),
    ("aud_accesos_registro", _de_acceso_externo, None, True),
    ("sd_ticket_events", _de_evento_de_ticket, "actor_user_id", False),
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
        if _cargar(r["metadata"]) != _cargar(e["metadata"]):
            fallos.append((e["id"], "metadata"))
        if not _mismo_instante(r["created_at"], e["created_at"]):
            fallos.append((e["id"], "created_at"))
    if fallos:
        raise MigracionNoCuadra(f"243: {tabla} no cuadra en {len(fallos)} puntos (no se borra nada): {fallos[:20]}")


def _comprobar_cadenas(bind, antes: dict) -> None:
    for org, (seq, huella) in antes.items():
        fila = bind.execute(sa.text(
            "SELECT entry_hash FROM audit_logs WHERE (organization_id = :o OR (organization_id IS NULL AND :o IS NULL)) "
            "AND seq = :s"), {"o": org, "s": seq}).first()
        if fila is None or fila[0] != huella:
            raise MigracionNoCuadra(f"243: la cabeza {seq} de la cadena {org!r} cambio")
        siguiente = bind.execute(sa.text(
            "SELECT prev_hash FROM audit_logs WHERE (organization_id = :o OR (organization_id IS NULL AND :o IS NULL)) "
            "AND seq = :s"), {"o": org, "s": seq + 1}).first()
        if siguiente is not None and siguiente[0] != huella:
            raise MigracionNoCuadra(f"243: el bloque importado no cuelga de la cabeza de {org!r}")


def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if "audit_logs" not in tablas:
        return
    hay_cadena = "seq" in _columnas(bind, "audit_logs")
    antes = _cabezas(bind) if hay_cadena else {}
    pendientes: dict[str, list[dict]] = {}

    for tabla, convertir, col_usuario, _borrar in ORIGENES:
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
        logger.info("243: %s -> audit_logs: %d filas (%d ya estaban)", tabla, len(nuevas), len(ya))

    if hay_cadena and any(pendientes.values()):
        # Encadena SOLO las filas sin `seq` (las importadas) detrás de la cabeza de su empresa.
        from app.db.cadena_auditoria import encadenar_existentes
        encadenar_existentes(bind)
        _comprobar_cadenas(bind, antes)
    for tabla, esperadas in pendientes.items():
        _comprobar(bind, tabla, esperadas, encadenadas=hay_cadena)

    for tabla, _c, _u, borrar in ORIGENES:
        if borrar and tabla in pendientes:
            op.drop_table(tabla)
            logger.info("243: %s retirada (sus filas estan en audit_logs, bloque %s)", tabla, BLOQUE)


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _org_fk():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _crear_origenes(bind) -> None:
    tablas = _tablas(bind)
    if "policy_audit_log" not in tablas:
        op.create_table(
            "policy_audit_log",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("policy_id", sa.String(36), sa.ForeignKey("abac_policies.id", ondelete="SET NULL")),
            sa.Column("action", sa.String(64), nullable=False), sa.Column("resource_type", sa.String(128)),
            sa.Column("resource_id", sa.String(128)), sa.Column("result", sa.String(10)),
            sa.Column("matched_policies", sa.JSON()), sa.Column("evaluation_context", sa.JSON()),
            sa.Column("detail", sa.Text()), sa.Column("created_at", _TZ),
        )
        for c in ("organization_id", "user_id", "policy_id", "created_at"):
            op.create_index(f"ix_policy_audit_log_{c}", "policy_audit_log", [c])
        op.create_index("idx_audit_org_user", "policy_audit_log", ["organization_id", "user_id"])
        op.create_index("idx_audit_action", "policy_audit_log", ["action"])
    if "ai_guardrail_audit_logs" not in tablas:
        op.create_table(
            "ai_guardrail_audit_logs",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("module", sa.String(64), nullable=False), sa.Column("scope", sa.String(16), nullable=False),
            sa.Column("policy_id", sa.String(36), sa.ForeignKey("ai_guardrail_policies.id", ondelete="SET NULL")),
            sa.Column("request_id", sa.String(64)), sa.Column("action_taken", sa.String(16), nullable=False),
            sa.Column("pii_types_found", sa.JSON()), sa.Column("was_blocked", sa.Boolean()),
            sa.Column("blocked_reason", sa.String(256)), sa.Column("original_length", sa.Integer()),
            sa.Column("warnings", sa.JSON()), sa.Column("evaluated_at", _TZ),
        )
        for c in ("organization_id", "user_id", "module", "policy_id", "request_id", "was_blocked", "evaluated_at"):
            op.create_index(f"ix_ai_guardrail_audit_logs_{c}", "ai_guardrail_audit_logs", [c])
        op.create_index("idx_guardrail_audit_org_ts", "ai_guardrail_audit_logs", ["organization_id", "evaluated_at"])
        op.create_index("idx_guardrail_audit_blocked", "ai_guardrail_audit_logs", ["organization_id", "was_blocked"])
        op.create_index("idx_guardrail_audit_user", "ai_guardrail_audit_logs", ["user_id", "evaluated_at"])
    if "financial_approval_audit_logs" not in tablas:
        op.create_table(
            "financial_approval_audit_logs",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("request_id", sa.String(36), sa.ForeignKey("approval_requests.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("entity_type", sa.String(50), nullable=False), sa.Column("entity_id", sa.String(36), nullable=False),
            sa.Column("action", sa.String(30), nullable=False), sa.Column("decision", sa.String(20)),
            sa.Column("actor_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("step_order", sa.Integer()), sa.Column("note", sa.Text()), sa.Column("metadata", sa.Text()),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        for c in ("organization_id", "request_id", "entity_type", "entity_id", "actor_user_id", "created_at"):
            op.create_index(f"ix_financial_approval_audit_logs_{c}", "financial_approval_audit_logs", [c])
    if "document_access_logs" not in tablas:
        op.create_table(
            "document_access_logs",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("document_id", sa.String(36), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("action", sa.String(20), nullable=False),
            sa.Column("accessed_at", _TZ, server_default=sa.func.now()), sa.Column("ip_address", sa.String(64)),
        )
        for c in ("organization_id", "document_id", "user_id"):
            op.create_index(f"ix_document_access_logs_{c}", "document_access_logs", [c])
    if "collaboration_audit_events" not in tablas:
        op.create_table(
            "collaboration_audit_events",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("actor_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("actor_client_id", sa.String(36), sa.ForeignKey("client_users.id", ondelete="SET NULL")),
            sa.Column("action", sa.String(80), nullable=False), sa.Column("entity_type", sa.String(60), nullable=False),
            sa.Column("entity_id", sa.String(36)), sa.Column("payload", sa.JSON(), nullable=False),
            sa.Column("ip_address", sa.String(60)), sa.Column("user_agent", sa.String(500)),
            sa.Column("integrity_hash", sa.String(64)),
            sa.Column("hash_version", sa.String(10), nullable=False, server_default="v1"),
            sa.Column("hmac", sa.String(64)), sa.Column("key_id", sa.String(64)), sa.Column("prev_event_id", sa.String(36)),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
        )
        for c in ("organization_id", "actor_user_id", "actor_client_id", "action", "entity_type", "entity_id",
                  "created_at"):
            op.create_index(f"ix_collaboration_audit_events_{c}", "collaboration_audit_events", [c])
    if "aud_accesos_registro" not in tablas:
        op.create_table(
            "aud_accesos_registro",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("origen", sa.String(20), nullable=False, server_default="auditorias"),
            sa.Column("acceso_id", sa.String(36), sa.ForeignKey("aud_accesos.id", ondelete="CASCADE"), nullable=False),
            sa.Column("recurso", sa.String(60), nullable=False), sa.Column("detalle", sa.String(300)),
            sa.Column("ip", sa.String(64)), sa.Column("en", _TZ, server_default=sa.func.now()),
        )
        for c in ("organization_id", "origen", "acceso_id", "en"):
            op.create_index(f"ix_aud_accesos_registro_{c}", "aud_accesos_registro", [c])


#: Columnas JSON de las tablas antiguas (en PostgreSQL no admiten un texto sin tipo).
_COLUMNAS_JSON = {
    "policy_audit_log": ("matched_policies", "evaluation_context"),
    "ai_guardrail_audit_logs": ("pii_types_found", "warnings"),
    "collaboration_audit_events": ("payload",),
}


def _meta(f) -> dict:
    m = _cargar(f["metadata"]) or {}
    return m if isinstance(m, dict) else {}


def _id_de(f, meta):
    return meta.get("id_original") if meta.get("bloque") == BLOQUE else f["id"]


def _usuario(f, meta):
    return f["user_id"] or meta.get("actor_id")


def downgrade() -> None:
    bind = op.get_bind()
    if "audit_logs" not in _tablas(bind):
        return
    _crear_origenes(bind)
    tablas = _tablas(bind)

    def leer(sql):
        return [dict(r) for r in bind.execute(sa.text(sql)).mappings().all()]

    usuarios_todos = None

    def existe_usuario(uid):
        nonlocal usuarios_todos
        if uid is None:
            return None
        if usuarios_todos is None:
            usuarios_todos = {r[0] for r in bind.execute(sa.text("SELECT id FROM users"))}
        return uid if uid in usuarios_todos else None

    datos: dict[str, list[dict]] = {t: [] for t, _c, _u, _b in ORIGENES}
    sin_sitio = 0

    for f in leer("SELECT * FROM audit_logs WHERE resource = 'abac.decision' ORDER BY created_at, id"):
        m = _meta(f)
        if not f["organization_id"]:
            sin_sitio += 1
            continue
        datos["policy_audit_log"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "user_id": existe_usuario(_usuario(f, m)),
            "policy_id": m.get("policy_id"), "action": f["action"], "resource_type": f["resource_name"],
            "resource_id": m.get("resource_id") or f["resource_id"], "result": m.get("result"),
            "matched_policies": m.get("matched_policies"), "evaluation_context": m.get("evaluation_context"),
            "detail": m.get("detail"), "created_at": f["created_at"]})
    for f in leer("SELECT * FROM audit_logs WHERE resource = 'ai.guardrail' ORDER BY created_at, id"):
        m = _meta(f)
        if not f["organization_id"]:
            sin_sitio += 1
            continue
        datos["ai_guardrail_audit_logs"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "user_id": existe_usuario(_usuario(f, m)),
            "module": f["resource_name"] or "", "scope": m.get("scope") or "", "policy_id": f["resource_id"],
            "request_id": m.get("request_id"), "action_taken": f["action"],
            "pii_types_found": m.get("pii_types_found") or [], "was_blocked": bool(m.get("was_blocked")),
            "blocked_reason": m.get("blocked_reason"), "original_length": int(m.get("original_length") or 0),
            "warnings": m.get("warnings") or [], "evaluated_at": f["created_at"]})
    solicitudes = ({r[0] for r in bind.execute(sa.text("SELECT id FROM approval_requests"))}
                   if "approval_requests" in tablas else set())
    for f in leer("SELECT * FROM audit_logs WHERE resource = 'approval.financial' ORDER BY created_at, id"):
        m = _meta(f)
        if not f["organization_id"] or f["resource_id"] not in solicitudes:
            sin_sitio += 1
            continue
        datos["financial_approval_audit_logs"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "request_id": f["resource_id"],
            "entity_type": m.get("entity_type") or f["resource_name"] or "", "entity_id": m.get("entity_id") or "",
            "action": f["action"], "decision": m.get("decision"), "actor_user_id": existe_usuario(_usuario(f, m)),
            "step_order": m.get("step_order"), "note": m.get("note"), "metadata": m.get("metadata"),
            "created_at": f["created_at"]})
    documentos = ({r[0] for r in bind.execute(sa.text("SELECT id FROM documents"))}
                  if "documents" in tablas else set())
    for f in leer("SELECT * FROM audit_logs WHERE resource IN ('documents', 'absence_document', 'supplier_reports') "
                  "AND action IN ('VIEW', 'DOWNLOAD') ORDER BY created_at, id"):
        m = _meta(f)
        if not m.get(MARCA_DE_ACCESO):
            continue
        doc = m.get("document_id") or f["resource_id"]
        usuario = existe_usuario(_usuario(f, m))
        if not f["organization_id"] or doc not in documentos or usuario is None:
            sin_sitio += 1
            continue
        datos["document_access_logs"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"], "document_id": doc, "user_id": usuario,
            "action": "download" if f["action"] == "DOWNLOAD" else "view", "accessed_at": f["created_at"],
            "ip_address": f["ip_address"]})
    for f in leer("SELECT * FROM audit_logs WHERE resource = 'collaboration' ORDER BY created_at, id"):
        m = _meta(f)
        if not f["organization_id"]:
            sin_sitio += 1
            continue
        cadena = m.get("cadena_original") or {}
        datos["collaboration_audit_events"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"],
            "actor_user_id": existe_usuario(_usuario(f, m)), "actor_client_id": m.get("actor_client_id"),
            "action": f["action"], "entity_type": m.get("entity_type") or f["resource_name"] or "",
            "entity_id": m.get("entity_id") or f["resource_id"], "payload": m.get("payload") or {},
            "ip_address": f["ip_address"], "user_agent": f["user_agent"],
            "integrity_hash": cadena.get("integrity_hash"), "hash_version": cadena.get("hash_version") or "v1",
            "hmac": cadena.get("hmac"), "key_id": cadena.get("key_id"), "prev_event_id": cadena.get("prev_event_id"),
            "created_at": f["created_at"]})
    clientes = ({r[0] for r in bind.execute(sa.text("SELECT id FROM client_users"))}
                if "client_users" in tablas else set())
    for d in datos["collaboration_audit_events"]:
        if d["actor_client_id"] not in clientes:
            d["actor_client_id"] = None
    accesos = ({r[0]: r[1] for r in bind.execute(sa.text("SELECT id, origen FROM aud_accesos"))}
               if "aud_accesos" in tablas else {})
    for f in leer("SELECT * FROM audit_logs WHERE ((resource = 'auditorias' AND action = 'EXTERNAL_READ') OR "
                  "(resource = 'certificaciones' AND action = 'AUDITOR_READ')) ORDER BY created_at, id"):
        m = _meta(f)
        if not m.get(MARCA_DE_ACCESO):
            continue
        if not f["organization_id"] or f["resource_id"] not in accesos:
            sin_sitio += 1
            continue
        datos["aud_accesos_registro"].append({
            "id": _id_de(f, m), "organization_id": f["organization_id"],
            "origen": m.get("origen") or accesos[f["resource_id"]], "acceso_id": f["resource_id"],
            "recurso": (m.get("recurso") or "")[:60], "detalle": m.get("detalle"),
            "ip": f["ip_address"] or m.get("ip"), "en": f["created_at"]})
    # Bandeja de avisos: repone (como entregados) los eventos que ya no estén.
    if "sd_ticket_events" in tablas:
        tickets = ({r[0] for r in bind.execute(sa.text("SELECT id FROM sd_tickets"))}
                   if "sd_tickets" in tablas else set())
        for f in leer("SELECT * FROM audit_logs WHERE resource = 'sd_ticket.event' ORDER BY created_at, id"):
            m = _meta(f)
            if not f["organization_id"] or f["resource_id"] not in tickets:
                sin_sitio += 1
                continue
            datos["sd_ticket_events"].append({
                "id": m.get("evento_id") or _id_de(f, m), "organization_id": f["organization_id"],
                "ticket_id": f["resource_id"], "kind": f["action"], "data": _json(m.get("data") or {}),
                "actor_user_id": existe_usuario(_usuario(f, m)),
                "actor_client_id": m.get("actor_client_id") if m.get("actor_client_id") in clientes else None,
                "created_at": f["created_at"], "processed_at": f["created_at"], "attempts": 1})

    for tabla, filas in datos.items():
        if not filas:
            continue
        ya = _existentes(bind, tabla, [d["id"] for d in filas])
        nuevas = [d for d in filas if d["id"] not in ya]
        for i in range(0, len(nuevas), 1000):
            op.bulk_insert(sa.table(tabla, *[sa.column(c, sa.JSON) if c in _COLUMNAS_JSON.get(tabla, ()) else sa.column(c)
                                             for c in nuevas[0].keys()]), nuevas[i:i + 1000])
        presentes = _existentes(bind, tabla, [d["id"] for d in filas])
        if len(presentes) < len({d["id"] for d in filas}):
            raise MigracionNoCuadra(f"243 (deshacer): {tabla} tiene {len(presentes)} de {len(filas)} filas")
        logger.info("243 (deshacer): %s <- audit_logs: %d filas", tabla, len(nuevas))
    if sin_sitio:
        logger.warning("243 (deshacer): %d entradas no caben en las tablas antiguas (sin empresa o con el documento, "
                       "la solicitud, el acceso o el ticket ya borrados); siguen en audit_logs", sin_sitio)
