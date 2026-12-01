"""Flujos: núcleo común de los motores, D-01 + D-18 (30-11-2026, docs/propuestas/FLUJOS_EN_BPM.md P3).

**D-18 · una tabla para los votos de los dos comités de cambios.** El CAB de las peticiones de
cambio de proyecto (`cab_votes`) y el CAB de los cambios ITIL (`sd_change_approvals`) guardaban la
misma fila (quién vota qué cambio, decisión, nota, cuándo) en dos tablas con nombres distintos. Se
copian a `votos_de_comite` con los MISMOS ids, cada una con su comité y SU clave ajena (los dominios
no se fusionan: proyecto → `change_request_id`, ITIL → `sd_change_id`; borrar el cambio sigue
borrando sus votos), y con el vocabulario común de decisión:

| origen | campo | destino |
|---|---|---|
| `cab_votes.vote` approve / reject / abstain | | `decision` approved / rejected / abstained |
| `cab_votes.comment`, `voted_at` | | `nota`, `decidido_en` (y `creado_en`) |
| `sd_change_approvals.decision` pending / approved / rejected | | igual |
| `sd_change_approvals.note`, `decided_at`, `created_at`, `approver_user_id` | | `nota`, `decidido_en`, `creado_en`, `votante_id` |

Se **comprueba fila a fila** (id, empresa, comité, cambio, votante, decisión, nota, fechas) y solo
entonces se borran las tablas de origen; si algo no cuadra, para (`MigracionNoCuadra`) sin borrar
nada (patrón de 225/229). Empresa: si una fila de origen no la tiene, se toma de su cambio; si
tampoco, para. Un voto con una decisión desconocida también para (no se inventa).

El votante pasa a `ON DELETE RESTRICT` en los dos comités (en `sd_change_approvals` era CASCADE:
dar de baja definitiva a un usuario borraba sus votos del CAB, que son registro GRC).

Lo demás del paso 2 (lenguaje de condiciones, reloj, recuento de quórum, acciones y registro de
ejecución de los flujos de automatización) no necesita esquema: `workflow_executions` y
`workflow_queue.execution_id` ya tenían las columnas que el motor no rellenaba.

Deshacer real: recrea `cab_votes` y `sd_change_approvals` como estaban (columnas, claves e
índices), devuelve cada voto a la suya con su id y su vocabulario, comprueba y borra
`votos_de_comite`. Un voto de proyecto «pending» (no lo hay: el CAB de proyecto no invita) o un
comité desconocido paran la vuelta atrás sin borrar nada.

Nada de los servicios de la aplicación (migración autónoma). Compatible con SQLite y PostgreSQL. Idempotente.
Destructiva (alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md B.2).

Revision ID: 238_flujos_motor_comun
Revises: 237_analitica_personas_con_bajas
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "238_flujos_motor_comun"
down_revision = "237_analitica_personas_con_bajas"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.238")

_TZ = sa.DateTime(timezone=True)
DESTINO = "votos_de_comite"

#: cab_votes.vote → decisión común (y la vuelta).
_DE_PROYECTO = {"approve": "approved", "reject": "rejected", "abstain": "abstained"}
_A_PROYECTO = {v: k for k, v in _DE_PROYECTO.items()}
_DECISIONES_ITIL = ("pending", "approved", "rejected")


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Inspección ───────────────────────────────────────────────────────────────

def _bind():
    return op.get_bind()


def _tablas() -> set:
    return set(sa.inspect(_bind()).get_table_names())


def _columnas(tabla: str) -> set:
    return {c["name"] for c in sa.inspect(_bind()).get_columns(tabla)} if tabla in _tablas() else set()


def _indices(tabla: str) -> set:
    return {i["name"] for i in sa.inspect(_bind()).get_indexes(tabla)} if tabla in _tablas() else set()


def _filas(sql: str, **params) -> list:
    return [dict(r) for r in _bind().execute(sa.text(sql), params).mappings()]


def _instante(v):
    """Comparable en los dos motores: en UTC y sin zona (SQLite devuelve texto)."""
    if v is None:
        return None
    if isinstance(v, str):
        try:
            v = datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            return v
    if v.tzinfo is not None:
        v = v.astimezone(timezone.utc).replace(tzinfo=None)
    return v.isoformat()


def _insertar(tabla: str, valores: dict) -> None:
    cols = _columnas(tabla)
    datos = {k: v for k, v in valores.items() if k in cols}
    nombres = ", ".join(datos)
    marcas = ", ".join(f":{k}" for k in datos)
    _bind().execute(sa.text(f"INSERT INTO {tabla} ({nombres}) VALUES ({marcas})"), datos)  # noqa: S608


# ── Esquema ──────────────────────────────────────────────────────────────────

def _crear_destino() -> None:
    if DESTINO not in _tablas():
        op.create_table(
            DESTINO,
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("comite", sa.String(20), nullable=False),
            sa.Column("change_request_id", sa.String(36), sa.ForeignKey("change_requests.id", ondelete="CASCADE"),
                      nullable=True),
            sa.Column("sd_change_id", sa.String(36), sa.ForeignKey("sd_change_requests.id", ondelete="CASCADE"),
                      nullable=True),
            sa.Column("votante_id", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("decision", sa.String(20), nullable=False),
            sa.Column("nota", sa.Text(), nullable=True),
            sa.Column("decidido_en", _TZ, nullable=True),
            sa.Column("creado_en", _TZ, server_default=sa.func.now()),
            sa.CheckConstraint(
                "(comite = 'proyecto' AND change_request_id IS NOT NULL AND sd_change_id IS NULL) OR "
                "(comite = 'itil' AND sd_change_id IS NOT NULL AND change_request_id IS NULL)",
                name="ck_votos_de_comite_un_cambio"),
        )
    existentes = _indices(DESTINO)
    for col in ("organization_id", "comite", "change_request_id", "sd_change_id", "votante_id"):
        nombre = f"ix_{DESTINO}_{col}"
        if nombre not in existentes:
            op.create_index(nombre, DESTINO, [col])
    if "ix_votos_de_comite_votante_cambio" not in existentes:
        op.create_index("ix_votos_de_comite_votante_cambio", DESTINO,
                        ["votante_id", "change_request_id", "sd_change_id"])


def _crear_origenes() -> None:
    tablas = _tablas()
    if "cab_votes" not in tablas:
        op.create_table(
            "cab_votes",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("change_request_id", sa.String(36), sa.ForeignKey("change_requests.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("voter_id", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("vote", sa.String(10), nullable=False),
            sa.Column("comment", sa.Text(), nullable=True),
            sa.Column("voted_at", _TZ, server_default=sa.func.now()),
        )
        for col in ("organization_id", "change_request_id", "voter_id"):
            op.create_index(f"ix_cab_votes_{col}", "cab_votes", [col])
    if "sd_change_approvals" not in tablas:
        op.create_table(
            "sd_change_approvals",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("change_id", sa.String(36), sa.ForeignKey("sd_change_requests.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("approver_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("decision", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("decided_at", _TZ, nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        for col in ("organization_id", "change_id", "approver_user_id"):
            op.create_index(f"ix_sd_change_approvals_{col}", "sd_change_approvals", [col])


# ── Lectura de los orígenes en la forma común ────────────────────────────────

def _empresa(fila: dict, tabla_cambio: str, cambio_id) -> str:
    org = fila.get("organization_id")
    if org:
        return org
    filas = _filas(f"SELECT organization_id FROM {tabla_cambio} WHERE id = :i", i=cambio_id)  # noqa: S608
    if filas and filas[0]["organization_id"]:
        return filas[0]["organization_id"]
    raise MigracionNoCuadra(f"voto {fila['id']} sin empresa (ni la de su cambio {cambio_id})")


def _de_cab_votes() -> list[dict]:
    if "cab_votes" not in _tablas():
        return []
    salida = []
    for f in _filas("SELECT * FROM cab_votes"):
        voto = (f.get("vote") or "").strip().lower()
        if voto not in _DE_PROYECTO:
            raise MigracionNoCuadra(f"cab_votes {f['id']}: voto desconocido {f.get('vote')!r}")
        salida.append({
            "id": f["id"], "organization_id": _empresa(f, "change_requests", f["change_request_id"]),
            "comite": "proyecto", "change_request_id": f["change_request_id"], "sd_change_id": None,
            "votante_id": f["voter_id"], "decision": _DE_PROYECTO[voto], "nota": f.get("comment"),
            "decidido_en": f.get("voted_at"), "creado_en": f.get("voted_at"),
        })
    return salida


def _de_sd_change_approvals() -> list[dict]:
    if "sd_change_approvals" not in _tablas():
        return []
    salida = []
    for f in _filas("SELECT * FROM sd_change_approvals"):
        decision = (f.get("decision") or "pending").strip().lower()
        if decision not in _DECISIONES_ITIL:
            raise MigracionNoCuadra(f"sd_change_approvals {f['id']}: decisión desconocida {f.get('decision')!r}")
        salida.append({
            "id": f["id"], "organization_id": _empresa(f, "sd_change_requests", f["change_id"]),
            "comite": "itil", "change_request_id": None, "sd_change_id": f["change_id"],
            "votante_id": f["approver_user_id"], "decision": decision, "nota": f.get("note"),
            "decidido_en": f.get("decided_at"), "creado_en": f.get("created_at"),
        })
    return salida


_COMPARAR = ("organization_id", "comite", "change_request_id", "sd_change_id", "votante_id", "decision", "nota",
             "decidido_en", "creado_en")


def _clave(fila: dict, campos=_COMPARAR) -> tuple:
    return tuple(_instante(fila.get(c)) if c in ("decidido_en", "creado_en") else fila.get(c) for c in campos)


# ── Subida ───────────────────────────────────────────────────────────────────

def upgrade() -> None:
    _crear_destino()
    esperadas = _de_cab_votes() + _de_sd_change_approvals()
    ids = [e["id"] for e in esperadas]
    if len(ids) != len(set(ids)):
        raise MigracionNoCuadra("hay ids repetidos entre cab_votes y sd_change_approvals")
    ya = {f["id"]: f for f in _filas(f"SELECT * FROM {DESTINO}")}  # noqa: S608
    for e in esperadas:
        if e["id"] not in ya:
            _insertar(DESTINO, e)
    # Fila a fila: lo copiado es igual al origen.
    copiadas = {f["id"]: f for f in _filas(f"SELECT * FROM {DESTINO}")}  # noqa: S608
    for e in esperadas:
        f = copiadas.get(e["id"])
        if f is None or _clave(f) != _clave(e):
            raise MigracionNoCuadra(f"el voto {e['id']} no cuadra tras copiarlo a {DESTINO}")
    logger.info("238: %s votos copiados a %s; se borran cab_votes y sd_change_approvals", len(esperadas), DESTINO)
    for tabla in ("cab_votes", "sd_change_approvals"):
        if tabla in _tablas():
            op.drop_table(tabla)


# ── Vuelta atrás ─────────────────────────────────────────────────────────────

def downgrade() -> None:
    if DESTINO not in _tablas():
        _crear_origenes()
        return
    filas = _filas(f"SELECT * FROM {DESTINO}")  # noqa: S608
    for f in filas:
        if f["comite"] == "proyecto" and f["decision"] not in _A_PROYECTO:
            raise MigracionNoCuadra(f"voto de proyecto {f['id']} con decisión {f['decision']!r}: no cabe en cab_votes")
        if f["comite"] == "itil" and f["decision"] not in _DECISIONES_ITIL:
            raise MigracionNoCuadra(f"voto ITIL {f['id']} con decisión {f['decision']!r}")
        if f["comite"] not in ("proyecto", "itil"):
            raise MigracionNoCuadra(f"voto {f['id']} de un comité desconocido {f['comite']!r}")
    _crear_origenes()
    en_cab = {r["id"] for r in _filas("SELECT id FROM cab_votes")}
    en_sd = {r["id"] for r in _filas("SELECT id FROM sd_change_approvals")}
    for f in filas:
        if f["comite"] == "proyecto" and f["id"] not in en_cab:
            _insertar("cab_votes", {"id": f["id"], "organization_id": f["organization_id"],
                                    "change_request_id": f["change_request_id"], "voter_id": f["votante_id"],
                                    "vote": _A_PROYECTO[f["decision"]], "comment": f["nota"],
                                    "voted_at": f["decidido_en"] or f["creado_en"]})
        elif f["comite"] == "itil" and f["id"] not in en_sd:
            _insertar("sd_change_approvals", {"id": f["id"], "organization_id": f["organization_id"],
                                              "change_id": f["sd_change_id"], "approver_user_id": f["votante_id"],
                                              "decision": f["decision"], "note": f["nota"],
                                              "decided_at": f["decidido_en"], "created_at": f["creado_en"]})
    # Fila a fila: lo devuelto es igual a lo que había en el destino.
    devueltas = {e["id"]: e for e in _de_cab_votes() + _de_sd_change_approvals()}
    for f in filas:
        e = devueltas.get(f["id"])
        campos = ("organization_id", "comite", "change_request_id", "sd_change_id", "votante_id", "decision", "nota")
        if e is None or _clave(e, campos) != _clave(f, campos):
            raise MigracionNoCuadra(f"el voto {f['id']} no cuadra al devolverlo")
    op.drop_table(DESTINO)
