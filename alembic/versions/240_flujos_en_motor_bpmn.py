"""Flujos: M4 y M5 sobre el motor BPMN común y retirada del motor viejo (30-11-2026, FLUJOS_EN_BPM P4 y P6).

**P4 · ejecutar en el motor BPMN.** Las ejecuciones nuevas de los flujos de automatización (M4) y del
diseñador del Service Desk (M5) son instancias BPMN del proceso del flujo. Esquema:

| tabla | cambio |
|---|---|
| `bpmn_instances` | + `origen_tipo`, `origen_id` (flujo o blueprint), `objetivo_tipo`, `objetivo_id` (ticket…), `importado_de` (copias de la P6); índices `ix_bpmn_instances_origen` (empresa, tipo, id) e `ix_bpmn_instances_objetivo` |
| `workflow_queue` | + `bpmn_instance_id` (la cola queda como entrada de los disparos; la ejecución es la instancia) |

**P6 · retirada del motor viejo.** Tabla nueva `flujos_motor_viejo` (una fila por motor, M4 y M5, sin
empresa: el motor es uno para la instalación) con su estado: `convivencia` (lo que está en curso
termina en el motor viejo; lo nuevo arranca en BPMN) o `retirado`. La retirada NO la hace esta
migración (no puede esperar a que se vacíe lo que está en curso): la hace el reloj común cada hora
(`flujos_comunes/retirada.py`) en cuanto no queda nada en curso, copiando el historial a
`bpmn_instances` con los mismos ids y **comprobando fila a fila**; las tablas viejas
(`workflow_executions`, `sd_workflow_runs`, `sd_workflow_run_steps`) quedan como histórico de solo
lectura. Se siembran las dos filas en `convivencia`.

**Códigos `CR-` de cambio: una sola secuencia por empresa** (docs/NUMERACION.md). El portal numeraba
con la entidad `portal_change_request` y el resto con `change_request`: dos contadores sobre la misma
columna (`change_requests.code`) que podían repetir código. Por cada empresa con secuencia del portal,
la de `change_request` queda en el mayor de los dos valores (se crea con el formato de siempre,
`CR-001`, si no existía), se comprueba fila a fila y se borra la del portal.

Deshacer real: borra las copias de la P6 (`importado_de` no nulo, con sus pasos) —las tablas viejas
nunca se tocaron, así que el motor viejo vuelve a tener todo—, quita las columnas, los índices y la
tabla, y devuelve a cada empresa su secuencia del portal con el valor de la común (no repite: el
generador salta los códigos usados).

Nada de los servicios de la aplicación (migración autónoma). Compatible con SQLite y PostgreSQL. Idempotente.
Destructiva al deshacer (borra las copias de la P6 y la secuencia común se queda con el valor del
portal): alembic/NAMING_CONVENTION.md y docs/DESPLIEGUE.md B.2.

Revision ID: 240_flujos_en_motor_bpmn
Revises: 239_auditorias_f6
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "240_flujos_en_motor_bpmn"
down_revision = "239_auditorias_f6"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.240")

_TZ = sa.DateTime(timezone=True)

COLUMNAS_INSTANCIA = (
    ("origen_tipo", sa.String(30)),
    ("origen_id", sa.String(64)),
    ("objetivo_tipo", sa.String(40)),
    ("objetivo_id", sa.String(64)),
    ("importado_de", sa.String(40)),
)
INDICES_INSTANCIA = {
    "ix_bpmn_instances_origen": ["organization_id", "origen_tipo", "origen_id"],
    "ix_bpmn_instances_objetivo": ["objetivo_tipo", "objetivo_id"],
}
TABLA_ESTADO = "flujos_motor_viejo"
MOTORES = ("M4", "M5")
ENTIDAD_COMUN, ENTIDAD_PORTAL = "change_request", "portal_change_request"


class MigracionNoCuadra(RuntimeError):
    """La comprobación fila a fila no cuadra: no se borra nada."""


def _bind():
    return op.get_bind()


def _tablas() -> set:
    return set(sa.inspect(_bind()).get_table_names())


def _columnas(tabla: str) -> set:
    return {c["name"] for c in sa.inspect(_bind()).get_columns(tabla)} if tabla in _tablas() else set()


def _indices(tabla: str) -> set:
    return {i["name"] for i in sa.inspect(_bind()).get_indexes(tabla)} if tabla in _tablas() else set()


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


# ── Subida ───────────────────────────────────────────────────────────────────

def _columnas_nuevas() -> None:
    if "bpmn_instances" in _tablas():
        faltan = [(n, t) for n, t in COLUMNAS_INSTANCIA if n not in _columnas("bpmn_instances")]
        if faltan:
            with op.batch_alter_table("bpmn_instances") as b:
                for nombre, tipo in faltan:
                    b.add_column(sa.Column(nombre, tipo, nullable=True))
        hay = _indices("bpmn_instances")
        for nombre, cols in INDICES_INSTANCIA.items():
            if nombre not in hay:
                op.create_index(nombre, "bpmn_instances", cols)
    if "workflow_queue" in _tablas() and "bpmn_instance_id" not in _columnas("workflow_queue"):
        with op.batch_alter_table("workflow_queue") as b:
            b.add_column(sa.Column("bpmn_instance_id", sa.String(36), nullable=True))


def _tabla_de_estado() -> None:
    if TABLA_ESTADO not in _tablas():
        op.create_table(
            TABLA_ESTADO,
            sa.Column("motor", sa.String(4), primary_key=True),
            sa.Column("estado", sa.String(12), nullable=False, server_default="convivencia"),
            sa.Column("retirado_at", _TZ, nullable=True),
            sa.Column("copiadas", sa.Integer, nullable=False, server_default="0"),
            sa.Column("comprobadas", sa.Integer, nullable=False, server_default="0"),
            sa.Column("detalle", sa.Text, nullable=True),
            sa.Column("updated_at", _TZ, nullable=True),
        )
    t = sa.table(TABLA_ESTADO, sa.column("motor", sa.String), sa.column("estado", sa.String),
                 sa.column("copiadas", sa.Integer), sa.column("comprobadas", sa.Integer),
                 sa.column("updated_at", _TZ))
    hay = {m for (m,) in _bind().execute(sa.select(t.c.motor))}
    for motor in MOTORES:
        if motor not in hay:
            _bind().execute(t.insert().values(motor=motor, estado="convivencia", copiadas=0, comprobadas=0,
                                              updated_at=_ahora()))


def _secuencias():
    return sa.table(
        "numbering_sequences",
        sa.column("id", sa.String), sa.column("organization_id", sa.String), sa.column("entity", sa.String),
        sa.column("prefix", sa.String), sa.column("suffix", sa.String), sa.column("separator", sa.String),
        sa.column("include_year", sa.Boolean), sa.column("padding", sa.Integer),
        sa.column("current_value", sa.Integer), sa.column("reset_yearly", sa.Boolean),
        sa.column("last_reset_year", sa.Integer), sa.column("example", sa.String),
        sa.column("updated_at", _TZ),
    )


def _unificar_secuencias_de_cambio() -> None:
    if "numbering_sequences" not in _tablas():
        return
    s = _secuencias()
    con = _bind()
    portal = con.execute(sa.select(s.c.id, s.c.organization_id, s.c.current_value)
                         .where(s.c.entity == ENTIDAD_PORTAL)).fetchall()
    esperado: dict = {}
    for pid, org, valor in portal:
        valor = int(valor or 0)
        comun = con.execute(sa.select(s.c.id, s.c.current_value).where(
            s.c.entity == ENTIDAD_COMUN,
            s.c.organization_id.is_(None) if org is None else s.c.organization_id == org)).first()
        if comun is None:
            con.execute(s.insert().values(
                id=str(uuid.uuid4()), organization_id=org, entity=ENTIDAD_COMUN, prefix="CR", suffix="",
                separator="-", include_year=False, padding=3, current_value=valor, reset_yearly=False,
                last_reset_year=None, example=f"CR-{valor:03d}" if valor else None, updated_at=_ahora()))
            esperado[org] = valor
        else:
            nuevo = max(int(comun[1] or 0), valor)
            con.execute(s.update().where(s.c.id == comun[0]).values(current_value=nuevo, updated_at=_ahora()))
            esperado[org] = nuevo
    # Comprobación fila a fila antes de borrar la del portal.
    for org, valor in esperado.items():
        fila = con.execute(sa.select(s.c.current_value).where(
            s.c.entity == ENTIDAD_COMUN,
            s.c.organization_id.is_(None) if org is None else s.c.organization_id == org)).first()
        if fila is None or int(fila[0] or 0) != valor:
            raise MigracionNoCuadra(f"secuencia de cambios de la empresa {org}: se esperaba {valor}, hay {fila}")
    if portal:
        con.execute(s.delete().where(s.c.entity == ENTIDAD_PORTAL))
        logger.info("240: %d secuencias del portal unidas a la común de cambios", len(portal))


def upgrade() -> None:
    _columnas_nuevas()
    _tabla_de_estado()
    _unificar_secuencias_de_cambio()


# ── Bajada ───────────────────────────────────────────────────────────────────

def _borrar_copias() -> int:
    if "bpmn_instances" not in _tablas() or "importado_de" not in _columnas("bpmn_instances"):
        return 0
    con = _bind()
    i = sa.table("bpmn_instances", sa.column("id", sa.String), sa.column("importado_de", sa.String))
    p = sa.table("bpmn_instance_steps", sa.column("instance_id", sa.String))
    ids = [r for (r,) in con.execute(sa.select(i.c.id).where(i.c.importado_de.isnot(None)))]
    for k in range(0, len(ids), 500):
        parte = ids[k:k + 500]
        con.execute(p.delete().where(p.c.instance_id.in_(parte)))
        con.execute(i.delete().where(i.c.id.in_(parte)))
    queda = con.execute(sa.select(sa.func.count()).select_from(i).where(i.c.importado_de.isnot(None))).scalar()
    if queda:
        raise MigracionNoCuadra(f"quedan {queda} copias de la retirada sin borrar")
    return len(ids)


def _devolver_secuencias_del_portal() -> None:
    if "numbering_sequences" not in _tablas():
        return
    s = _secuencias()
    con = _bind()
    for org, valor in con.execute(sa.select(s.c.organization_id, s.c.current_value)
                                  .where(s.c.entity == ENTIDAD_COMUN)).fetchall():
        hay = con.execute(sa.select(s.c.id).where(
            s.c.entity == ENTIDAD_PORTAL,
            s.c.organization_id.is_(None) if org is None else s.c.organization_id == org)).first()
        if hay is None:
            con.execute(s.insert().values(
                id=str(uuid.uuid4()), organization_id=org, entity=ENTIDAD_PORTAL, prefix="CR-", suffix="",
                separator="", include_year=False, padding=3, current_value=int(valor or 0), reset_yearly=False,
                last_reset_year=None, example=None, updated_at=_ahora()))


def downgrade() -> None:
    n = _borrar_copias()
    logger.info("240 (bajada): %d copias de la retirada del motor viejo borradas", n)
    if TABLA_ESTADO in _tablas():
        op.drop_table(TABLA_ESTADO)
    if "workflow_queue" in _tablas() and "bpmn_instance_id" in _columnas("workflow_queue"):
        with op.batch_alter_table("workflow_queue") as b:
            b.drop_column("bpmn_instance_id")
    if "bpmn_instances" in _tablas():
        hay = _indices("bpmn_instances")
        for nombre in INDICES_INSTANCIA:
            if nombre in hay:
                op.drop_index(nombre, table_name="bpmn_instances")
        sobran = [n for n, _t in COLUMNAS_INSTANCIA if n in _columnas("bpmn_instances")]
        if sobran:
            with op.batch_alter_table("bpmn_instances") as b:
                for nombre in sobran:
                    b.drop_column(nombre)
    _devolver_secuencias_del_portal()
