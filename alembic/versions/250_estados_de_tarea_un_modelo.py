"""Estados de tarea en un solo modelo (01-12-2026, DUPLICADOS.md D-29, resto).

Había dos tablas de estados de tarea: `custom_task_statuses` (catálogo de la empresa, Ajustes) y
`workflow_states` (flujo opcional de un proyecto, con transiciones). Pasan a ser una sola,
`workflow_states`, y la semántica va como atributo:

| Origen | Destino en `workflow_states` |
|---|---|
| `custom_task_statuses` | fila con el **mismo id**, `project_id` NULL (catálogo), `organization_id` (NULL = de fábrica), `name` = label, `value`, `color`, `is_active`, `is_default`, `sort_order`, `created_at`; `is_initial`/`is_final` falso |
| `workflow_states` del flujo de un proyecto | se quedan; nuevo `catalogo_id` = el estado del catálogo de su empresa con el mismo `value` (o el de fábrica) |

Esquema: `workflow_states.project_id` y `organization_id` admiten NULL; columnas nuevas `is_default`
y `catalogo_id` (clave ajena a sí misma, SET NULL); índice único parcial
`uq_workflow_states_catalogo_valor` (empresa + valor, activo y de catálogo), el que tenía el catálogo
(`uq_task_status_value_active`).

Comprobación fila a fila (cada fila del catálogo está en el destino con los mismos valores). Si algo
no cuadra, para (`MigracionNoCuadra`) y **no borra nada**. Solo entonces borra `custom_task_statuses`.

RGPD y retención (GRC): son catálogos de configuración, sin datos personales, sin retención ni
bloqueo legal propios. Las políticas ABAC con el tipo de recurso `custom_task_status` siguen igual.

Deshacer real: recrea `custom_task_statuses` con sus índices, copia de vuelta TODAS las filas de
catálogo (las migradas y las creadas después, con sus ids), comprueba, las borra de
`workflow_states`, quita `catalogo_id`, `is_default` y el índice y repone NOT NULL en `project_id`
y `organization_id`.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md tabla B.2).

Revision ID: 250_estados_de_tarea_un_modelo
Revises: 244_etiquetas_comunes
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "250_estados_de_tarea_un_modelo"
down_revision = "244_etiquetas_comunes"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.250")

ORIGEN = "custom_task_statuses"
DESTINO = "workflow_states"
INDICE = "uq_workflow_states_catalogo_valor"
_TZ = sa.DateTime(timezone=True)


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _indices(bind, tabla) -> set:
    return {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}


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


def _bool(v, defecto=False) -> bool:
    return defecto if v is None else bool(v)


def _crear_indice(bind) -> None:
    if INDICE in _indices(bind, DESTINO):
        return
    cierto = "true" if bind.dialect.name == "postgresql" else "1"
    op.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS {INDICE} ON {DESTINO} (organization_id, value) "
               f"WHERE is_active = {cierto} AND project_id IS NULL")


# ── Subir ─────────────────────────────────────────────────────────────────────

def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if DESTINO not in tablas:
        return
    cols = _columnas(bind, DESTINO)
    with op.batch_alter_table(DESTINO) as batch:
        batch.alter_column("project_id", existing_type=sa.String(36), nullable=True)
        batch.alter_column("organization_id", existing_type=sa.String(36), nullable=True)
        if "is_default" not in cols:
            batch.add_column(sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()))
        if "catalogo_id" not in cols:
            batch.add_column(sa.Column("catalogo_id", sa.String(36), nullable=True))
            batch.create_foreign_key("fk_workflow_states_catalogo_id", DESTINO, ["catalogo_id"], ["id"],
                                     ondelete="SET NULL")
            batch.create_index("ix_workflow_states_catalogo_id", ["catalogo_id"])

    if ORIGEN not in tablas:
        _crear_indice(bind)
        return

    origen = _filas(bind, f"SELECT * FROM {ORIGEN}")
    ya = {r["id"]: r for r in _filas(bind, f"SELECT id, project_id FROM {DESTINO}")}
    choques = [f["id"] for f in origen if f["id"] in ya and ya[f["id"]]["project_id"] is not None]
    if choques:
        raise MigracionNoCuadra(f"250: ids del catálogo ya usados por estados de proyecto (no se borra nada): {choques[:20]}")
    nuevas = [{
        "id": f["id"], "organization_id": f.get("organization_id"), "project_id": None, "catalogo_id": None,
        "name": f["label"], "texto_clave": None, "texto_params": None, "value": f["value"],
        "color": f.get("color"), "icon": None, "is_default": _bool(f.get("is_default")),
        "is_initial": False, "is_final": False, "is_active": _bool(f.get("is_active"), True),
        "sort_order": f.get("sort_order"), "created_at": f.get("created_at"),
    } for f in origen if f["id"] not in ya]
    if nuevas:
        tabla = sa.table(DESTINO, *[sa.column(c, sa.JSON) if c == "texto_params" else
                                    sa.column(c, _TZ) if c == "created_at" else sa.column(c)
                                    for c in nuevas[0].keys()])
        for i in range(0, len(nuevas), 1000):
            op.bulk_insert(tabla, nuevas[i:i + 1000])
    logger.info("250: %s -> %s: %d filas (%d ya estaban)", ORIGEN, DESTINO, len(nuevas), len(origen) - len(nuevas))

    # Comprobación fila a fila.
    reales = {r["id"]: r for r in _filas(bind, f"SELECT * FROM {DESTINO} WHERE project_id IS NULL")}
    fallos = []
    for f in origen:
        r = reales.get(f["id"])
        if r is None:
            fallos.append((f["id"], "falta"))
            continue
        for a, b in (("organization_id", "organization_id"), ("label", "name"), ("value", "value"),
                     ("color", "color"), ("sort_order", "sort_order")):
            if f.get(a) != r.get(b):
                fallos.append((f["id"], b))
        if _bool(f.get("is_active"), True) != _bool(r.get("is_active"), True):
            fallos.append((f["id"], "is_active"))
        if _bool(f.get("is_default")) != _bool(r.get("is_default")):
            fallos.append((f["id"], "is_default"))
        if not _mismo_instante(f.get("created_at"), r.get("created_at")):
            fallos.append((f["id"], "created_at"))
    if fallos:
        raise MigracionNoCuadra(f"250: {ORIGEN} no cuadra en {len(fallos)} puntos (no se borra nada): {fallos[:20]}")

    # Relación flujo -> catálogo: el estado activo del catálogo de su empresa con el mismo valor, o el de fábrica.
    catalogo = _filas(bind, f"SELECT id, organization_id, value FROM {DESTINO} "
                            f"WHERE project_id IS NULL AND is_active = :v", v=True)
    por_clave = {(c["organization_id"], c["value"]): c["id"] for c in catalogo}
    for e in _filas(bind, f"SELECT id, organization_id, value FROM {DESTINO} "
                          f"WHERE project_id IS NOT NULL AND catalogo_id IS NULL"):
        cid = por_clave.get((e["organization_id"], e["value"])) or por_clave.get((None, e["value"]))
        if cid:
            bind.execute(sa.text(f"UPDATE {DESTINO} SET catalogo_id = :c WHERE id = :i"), {"c": cid, "i": e["id"]})

    _crear_indice(bind)
    op.drop_table(ORIGEN)
    logger.info("250: %s retirada (sus %d filas son el catálogo de %s)", ORIGEN, len(origen), DESTINO)


# ── Bajar ─────────────────────────────────────────────────────────────────────

def downgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if DESTINO not in tablas:
        return
    if ORIGEN not in tablas:
        op.create_table(
            ORIGEN,
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=True),
            sa.Column("value", sa.String(50), nullable=False),
            sa.Column("label", sa.String(100), nullable=False),
            sa.Column("color", sa.String(20)),
            sa.Column("is_active", sa.Boolean()),
            sa.Column("is_default", sa.Boolean()),
            sa.Column("sort_order", sa.Integer()),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        op.create_index("ix_custom_task_statuses_organization_id", ORIGEN, ["organization_id"])
    cols = _columnas(bind, DESTINO)
    catalogo = _filas(bind, f"SELECT * FROM {DESTINO} WHERE project_id IS NULL")
    ya = {r["id"] for r in _filas(bind, f"SELECT id FROM {ORIGEN}")}
    filas = [{
        "id": c["id"], "organization_id": c["organization_id"], "value": c["value"], "label": c["name"],
        "color": c.get("color"), "is_active": _bool(c.get("is_active"), True),
        "is_default": _bool(c.get("is_default")) if "is_default" in cols else False,
        "sort_order": c.get("sort_order"), "created_at": c.get("created_at"),
    } for c in catalogo if c["id"] not in ya]
    if filas:
        tabla = sa.table(ORIGEN, *[sa.column(c, _TZ) if c == "created_at" else sa.column(c) for c in filas[0].keys()])
        op.bulk_insert(tabla, filas)
    vueltas = {r["id"]: r for r in _filas(bind, f"SELECT * FROM {ORIGEN}")}
    fallos = [c["id"] for c in catalogo
              if c["id"] not in vueltas or vueltas[c["id"]]["value"] != c["value"]
              or vueltas[c["id"]]["label"] != c["name"]]
    if fallos:
        raise MigracionNoCuadra(f"250 (deshacer): el catálogo no cuadra en {len(fallos)} filas: {fallos[:20]}")
    cierto = "true" if bind.dialect.name == "postgresql" else "1"
    op.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS uq_task_status_value_active ON {ORIGEN} "
               f"(organization_id, value) WHERE is_active = {cierto}")

    # Los estados de flujo que apunten al catálogo pierden el enlace (la columna desaparece) y
    # las filas de catálogo salen de la tabla del flujo.
    if "catalogo_id" in cols:
        bind.execute(sa.text(f"UPDATE {DESTINO} SET catalogo_id = NULL"))
    if catalogo:
        # Las transiciones no apuntan nunca a estados de catálogo (no tienen proyecto); por si acaso:
        if "workflow_transitions" in tablas:
            bind.execute(sa.text("DELETE FROM workflow_transitions WHERE from_state_id IN "
                                 f"(SELECT id FROM {DESTINO} WHERE project_id IS NULL) OR to_state_id IN "
                                 f"(SELECT id FROM {DESTINO} WHERE project_id IS NULL)"))
        bind.execute(sa.text(f"DELETE FROM {DESTINO} WHERE project_id IS NULL"))
    if INDICE in _indices(bind, DESTINO):
        op.drop_index(INDICE, table_name=DESTINO)
    sin_empresa = bind.execute(sa.text(f"SELECT COUNT(*) FROM {DESTINO} WHERE organization_id IS NULL")).scalar()
    with op.batch_alter_table(DESTINO) as batch:
        if "catalogo_id" in cols:
            batch.drop_index("ix_workflow_states_catalogo_id")
            batch.drop_constraint("fk_workflow_states_catalogo_id", type_="foreignkey")
            batch.drop_column("catalogo_id")
        if "is_default" in cols:
            batch.drop_column("is_default")
        batch.alter_column("project_id", existing_type=sa.String(36), nullable=False)
        if not sin_empresa:
            batch.alter_column("organization_id", existing_type=sa.String(36), nullable=False)
    logger.info("250 (deshacer): %d estados de catálogo devueltos a %s", len(catalogo), ORIGEN)
