"""Duplicados con migración, bloque 3 (30-11-2026, docs/propuestas/DUPLICADOS.md D-02, D-03, D-04, D-20).

Una fuente por dato. Se copia con los MISMOS ids, se **comprueba fila a fila** y solo entonces se
borra el origen; si algo no cuadra, para (`MigracionNoCuadra`) sin borrar nada (patrón de 225).

- **D-02 comentarios.** `task_comments` → `threaded_comments` (`entity_type = "task"`, raíz, autor
  en `created_by`) y `wiki_comments` → `threaded_comments` (`"wiki_page"`, con sus respuestas).
  Los hilos de ticket (`threaded_comments`, `"ticket"`) → `sd_ticket_comments` como **notas
  internas** (`is_public` falso; las borradas, retiradas con `retracted_at`); el hilo, la
  resolución y la baja van en `system_params` (`{"origen": "threaded_comments", …}`, sin
  plantilla: nadie lo pinta) para poder deshacer. Columna nueva `threaded_comments.origen`.
  Se borran `task_comments` y `wiki_comments` y las filas de ticket movidas (las de un ticket que
  ya no existe se quedan donde estaban: no caben en `sd_ticket_comments`).
- **D-03 campos personalizados.** `project_custom_fields` → `custom_fields` (`entity = "task"`,
  `project_id`) y `project_custom_field_values` → `custom_field_values` (`entity_id` = la tarea).
  Columnas nuevas `custom_fields.project_id` (FK `projects`, CASCADE; índice) y `show_in_list`.
  Se borran las dos tablas de origen.
- **D-04 calendarios SLA.** `sla_schedules` → `sla_calendars` (`work_days` JSON → CSV, horas
  `time` → «HH:MM»; sin hora, 09:00-17:00, que es lo que calculaba) y `sla_holidays` →
  `sla_calendar_holidays` (`date` → «YYYY-MM-DD»). Columnas nuevas `sla_calendars.is_default`,
  `sla_calendars.origen` y `sla_calendar_holidays.country`. Se borran las dos tablas de origen.
- **D-20 vistas guardadas.** `sw_saved_views` → `saved_filters` (`entity_type = "cmdb_software"`,
  disposición en `config`) y `collaboration_saved_searches` → `saved_filters` (`"colaboracion"`,
  texto en `nql_query`; `parsed`, fijada y uso en `config`). Se borran las dos tablas de origen.

Empresa: si una fila de origen no tiene `organization_id`, se toma de su ficha (tarea, página,
proyecto, ticket); si tampoco, la migración para. Nada de los servicios de la aplicación (migración autónoma):
las tablas y columnas se leen con `inspect` y solo se copian las que existen (una base creada
subiendo una a una desde cero no tiene por qué tener todas las de los modelos).

Deshacer real: recrea las 8 tablas, devuelve las filas copiadas (las de `origen` conocido, los
campos con proyecto, los ámbitos propios de `saved_filters`, las notas internas marcadas) con
los mismos ids, comprueba, las quita del destino y borra las columnas nuevas. Lo creado después
de la subida en el sistema único se queda donde está (p. ej. un comentario nuevo de tarea sigue
en `threaded_comments`, visible en el hilo), salvo las respuestas a comentarios devueltos, que
viajan con ellos; un campo de proyecto dado de baja después se queda como campo inactivo.

Compatible con SQLite y PostgreSQL. Idempotente. Destructiva (alembic/NAMING_CONVENTION.md).

Revision ID: 229_duplicados_con_migracion
Revises: 228_documentos_f5
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "229_duplicados_con_migracion"
down_revision = "228_documentos_f5"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.229")

_TZ = sa.DateTime(timezone=True)
MARCA_TICKET = "threaded_comments"


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Inspección ───────────────────────────────────────────────────────────────

def _bind():
    return op.get_bind()


def _tablas() -> set:
    return set(sa.inspect(_bind()).get_table_names())


def _columnas(tabla: str) -> list:
    return [c["name"] for c in sa.inspect(_bind()).get_columns(tabla)] if tabla in _tablas() else []


def _indices(tabla: str) -> set:
    return {i["name"] for i in sa.inspect(_bind()).get_indexes(tabla)} if tabla in _tablas() else set()


def _es_pg() -> bool:
    return _bind().dialect.name == "postgresql"


def _filas(sql: str, **params) -> list:
    return [dict(r) for r in _bind().execute(sa.text(sql), params).mappings()]


# ── Normalización (para comparar fila a fila en los dos motores) ──────────────

_JSON = {"config", "parsed", "system_params", "filters", "columns"}


_HORAS = {"work_start", "work_end"}


def _instante(d) -> str:
    """Un instante comparable: en UTC y sin zona (SQLite guarda texto; PostgreSQL, con zona de sesión)."""
    if d.tzinfo is not None:
        d = d.astimezone(timezone.utc).replace(tzinfo=None)
    return d.isoformat()


def _norm(clave, v):
    if v is None:
        return None
    if isinstance(v, bool):
        return str(int(v))
    if isinstance(v, datetime):
        return _instante(v)
    if isinstance(v, (dict, list)):
        return json.dumps(_norm_json(v), sort_keys=True, ensure_ascii=False, default=str)
    if clave in _HORAS:
        return _hhmm(v, None)
    if isinstance(v, str) and clave in _JSON:
        try:
            return json.dumps(_norm_json(json.loads(v)), sort_keys=True, ensure_ascii=False, default=str)
        except ValueError:
            return v
    if isinstance(v, str) and clave.endswith("_at"):
        try:
            return _instante(datetime.fromisoformat(v.replace("Z", "+00:00")))
        except ValueError:
            return v
    return str(v)


def _norm_json(v):
    """Dentro del JSON, las fechas `*_at` también se comparan como instante."""
    if isinstance(v, dict):
        return {k: (_norm(k, x) if k.endswith("_at") else _norm_json(x)) for k, x in v.items()}
    if isinstance(v, list):
        return [_norm_json(x) for x in v]
    return v


def _a_texto(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, default=str)
    return v


def _json(v, defecto):
    if v is None or v == "":
        return defecto
    if isinstance(v, (dict, list)):
        return v
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return defecto


def _bool(v, defecto=False):
    if v is None:
        return defecto
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "t", "yes")
    return bool(v)


def _hhmm(v, defecto):
    if v is None or v == "":
        return defecto
    texto = v.strftime("%H:%M") if hasattr(v, "strftime") else str(v)
    partes = texto.split(":")
    try:
        return f"{int(partes[0]):02d}:{int(partes[1]) if len(partes) > 1 else 0:02d}"
    except ValueError:
        return defecto


def _fecha(v):
    if v is None:
        return None
    return v.isoformat()[:10] if hasattr(v, "isoformat") else str(v)[:10]


def _iso(v):
    if v is None:
        return None
    return v.isoformat() if hasattr(v, "isoformat") else str(v)


# ── Copia genérica: insertar lo que falte (mismo id) y comprobar ─────────────

def _insertar(destino: str, valores: dict) -> None:
    cols = set(_columnas(destino))
    datos = {k: _a_texto(v) for k, v in valores.items() if k in cols}
    # Nombres entrecomillados: hay columnas que son palabras clave (`date`, `columns`, `query`).
    prep = _bind().dialect.identifier_preparer
    nombres = ", ".join(prep.quote(k) for k in datos)
    marcas = ", ".join(f":{k}" for k in datos)
    _bind().execute(sa.text(f"INSERT INTO {destino} ({nombres}) VALUES ({marcas})"), datos)  # noqa: S608


def _en_orden_de_padres(filas: list, campo_padre: str = "parent_id") -> list:
    """Padres antes que hijos (clave ajena a sí misma)."""
    ids = {f["id"] for f in filas}
    hechos, orden, pendientes = set(), [], list(filas)
    while pendientes:
        resto = []
        for f in pendientes:
            padre = f.get(campo_padre)
            if not padre or padre not in ids or padre in hechos:
                orden.append(f)
                hechos.add(f["id"])
            else:
                resto.append(f)
        if len(resto) == len(pendientes):   # ciclo: el resto, tal cual
            orden.extend(resto)
            break
        pendientes = resto
    return orden


def _copiar(origen_filas: list, destino: str, transformar) -> dict:
    """Inserta en `destino` la transformación de cada fila que aún no esté (mismo id).
    Devuelve {id: valores esperados} para comprobar."""
    hechos = {r["id"] for r in _filas(f"SELECT id FROM {destino}")}  # noqa: S608
    esperado = {}
    for fila in origen_filas:
        valores = transformar(fila)
        esperado[valores["id"]] = valores
        if valores["id"] not in hechos:
            _insertar(destino, valores)
    return esperado


def _comprobar(destino: str, esperado: dict, etiqueta: str) -> int:
    """Cada fila esperada está en el destino con los mismos valores (las columnas que existen)."""
    if not esperado:
        return 0
    cols = set(_columnas(destino))
    reales = {r["id"]: r for r in _filas(f"SELECT * FROM {destino}")}  # noqa: S608
    faltan, distintas = [], []
    for i, valores in esperado.items():
        real = reales.get(i)
        if real is None:
            faltan.append(i)
            continue
        for k, v in valores.items():
            if k in cols and _norm(k, v) != _norm(k, real.get(k)):
                distintas.append(f"{i}.{k}")
                break
    if faltan or distintas:
        raise MigracionNoCuadra(f"229: la copia {etiqueta} no cuadra; no se ha borrado nada. "
                                f"Faltan {len(faltan)} {faltan[:5]}, distintas {len(distintas)} {distintas[:5]}")
    return len(esperado)


def _empresa(fila: dict, tabla_padre: str, columna_padre: str):
    """La empresa de la fila; si no la tiene, la de su ficha. Sin ninguna, para."""
    if fila.get("organization_id"):
        return fila["organization_id"]
    padre = fila.get(columna_padre)
    if padre and tabla_padre in _tablas():
        r = _bind().execute(sa.text(f"SELECT organization_id FROM {tabla_padre} WHERE id = :i"),  # noqa: S608
                            {"i": padre}).first()
        if r and r[0]:
            return r[0]
    raise MigracionNoCuadra(f"229: la fila {fila.get('id')} no tiene empresa ni la tiene su ficha "
                            f"({tabla_padre} {padre}); no se ha borrado nada")


def _borrar_ids(tabla: str, ids) -> None:
    ids = list(ids)
    for i in range(0, len(ids), 500):
        trozo = ids[i:i + 500]
        marcas = ", ".join(f":i{n}" for n in range(len(trozo)))
        _bind().execute(sa.text(f"DELETE FROM {tabla} WHERE id IN ({marcas})"),  # noqa: S608
                        {f"i{n}": v for n, v in enumerate(trozo)})


# ── Esquema: columnas nuevas ─────────────────────────────────────────────────

def _anadir_columnas() -> None:
    if "threaded_comments" in _tablas() and "origen" not in _columnas("threaded_comments"):
        with op.batch_alter_table("threaded_comments") as t:
            t.add_column(sa.Column("origen", sa.String(30), nullable=True))
    if "custom_fields" in _tablas():
        cols = _columnas("custom_fields")
        if "project_id" not in cols or "show_in_list" not in cols:
            with op.batch_alter_table("custom_fields") as t:
                if "project_id" not in cols:
                    t.add_column(sa.Column("project_id", sa.String(36), nullable=True))
                    if _es_pg():
                        t.create_foreign_key("fk_custom_fields_project_id_projects", "projects", ["project_id"],
                                             ["id"], ondelete="CASCADE")
                if "show_in_list" not in cols:
                    t.add_column(sa.Column("show_in_list", sa.Boolean(), nullable=False, server_default=sa.true()))
        if "ix_custom_fields_project_id" not in _indices("custom_fields"):
            op.create_index("ix_custom_fields_project_id", "custom_fields", ["project_id"])
    if "sla_calendars" in _tablas():
        cols = _columnas("sla_calendars")
        if "is_default" not in cols or "origen" not in cols:
            with op.batch_alter_table("sla_calendars") as t:
                if "is_default" not in cols:
                    t.add_column(sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()))
                if "origen" not in cols:
                    t.add_column(sa.Column("origen", sa.String(20), nullable=True))
    if "sla_calendar_holidays" in _tablas() and "country" not in _columnas("sla_calendar_holidays"):
        with op.batch_alter_table("sla_calendar_holidays") as t:
            t.add_column(sa.Column("country", sa.String(10), nullable=True))


def _quitar_columnas() -> None:
    if "origen" in _columnas("threaded_comments"):
        with op.batch_alter_table("threaded_comments") as t:
            t.drop_column("origen")
    if "custom_fields" in _tablas():
        if "ix_custom_fields_project_id" in _indices("custom_fields"):
            op.drop_index("ix_custom_fields_project_id", table_name="custom_fields")
        cols = _columnas("custom_fields")
        if "project_id" in cols or "show_in_list" in cols:
            fks = [f for f in sa.inspect(_bind()).get_foreign_keys("custom_fields")
                   if f.get("constrained_columns") == ["project_id"] and f.get("name")]
            with op.batch_alter_table("custom_fields") as t:
                if _es_pg():
                    for f in fks:
                        t.drop_constraint(f["name"], type_="foreignkey")
                if "project_id" in cols:
                    t.drop_column("project_id")
                if "show_in_list" in cols:
                    t.drop_column("show_in_list")
    cols = _columnas("sla_calendars")
    if "is_default" in cols or "origen" in cols:
        with op.batch_alter_table("sla_calendars") as t:
            if "is_default" in cols:
                t.drop_column("is_default")
            if "origen" in cols:
                t.drop_column("origen")
    if "country" in _columnas("sla_calendar_holidays"):
        with op.batch_alter_table("sla_calendar_holidays") as t:
            t.drop_column("country")


# ── Las 8 tablas de origen (como estaban en 228), para deshacer ──────────────

def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _usuario(nombre, ondelete="SET NULL", nullable=True):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey("users.id", ondelete=ondelete), nullable=nullable)


def _definiciones() -> dict:
    """{tabla: (columnas, índices simples)} en orden de creación (padres antes)."""
    return {
        "task_comments": ([
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("task_id", sa.String(36), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
            _usuario("author_id"), sa.Column("content", sa.Text(), nullable=False),
            sa.Column("created_at", _TZ, server_default=sa.func.now()), sa.Column("updated_at", _TZ, nullable=True),
        ], ["organization_id", "is_active", "task_id", "author_id"]),
        "wiki_comments": ([
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("page_id", sa.String(36), sa.ForeignKey("wiki_pages.id", ondelete="CASCADE"), nullable=False),
            sa.Column("parent_id", sa.String(36), sa.ForeignKey("wiki_comments.id", ondelete="CASCADE"),
                      nullable=True),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("is_resolved", sa.Boolean(), nullable=True, server_default=sa.false()),
            _usuario("created_by"), sa.Column("created_at", _TZ, server_default=sa.func.now()),
        ], ["organization_id", "page_id", "parent_id", "created_by"]),
        "project_custom_fields": ([
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(100), nullable=False), sa.Column("field_key", sa.String(50), nullable=False),
            sa.Column("field_type", sa.String(20), nullable=False), sa.Column("options", sa.Text(), nullable=True),
            sa.Column("is_required", sa.Boolean(), nullable=True), sa.Column("show_in_list", sa.Boolean(), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        ], ["organization_id", "project_id"]),
        "project_custom_field_values": ([
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("field_id", sa.String(36), sa.ForeignKey("project_custom_fields.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("task_id", sa.String(36), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
            sa.Column("value", sa.Text(), nullable=True), sa.Column("updated_at", _TZ, server_default=sa.func.now()),
        ], ["organization_id", "field_id", "task_id"]),
        "sla_schedules": ([
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("name", sa.String(255), nullable=False), sa.Column("timezone", sa.String(50), nullable=True),
            sa.Column("is_default", sa.Boolean(), nullable=True), sa.Column("work_days", sa.Text(), nullable=True),
            sa.Column("work_start", sa.Time(), nullable=True), sa.Column("work_end", sa.Time(), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        ], ["organization_id"]),
        "sla_holidays": ([
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("schedule_id", sa.String(36), sa.ForeignKey("sla_schedules.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("date", sa.Date(), nullable=False), sa.Column("name", sa.String(100), nullable=True),
            sa.Column("country", sa.String(10), nullable=True),
        ], ["organization_id", "schedule_id"]),
        "sw_saved_views": ([
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            _usuario("owner_user_id", ondelete="CASCADE"),
            sa.Column("name", sa.String(120), nullable=False), sa.Column("surface", sa.String(15), nullable=True),
            sa.Column("group_by", sa.String(10), nullable=True), sa.Column("filters", sa.Text(), nullable=True),
            sa.Column("columns", sa.Text(), nullable=True),
            sa.Column("shared", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
            sa.Column("updated_at", _TZ, server_default=sa.func.now()),
        ], ["organization_id", "owner_user_id"]),
        "collaboration_saved_searches": ([
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            _usuario("user_id", ondelete="CASCADE", nullable=False),
            sa.Column("name", sa.String(120), nullable=False), sa.Column("query", sa.String(500), nullable=False),
            sa.Column("parsed", sa.JSON(), nullable=False), sa.Column("is_pinned", sa.Boolean(), nullable=False,
                                                                       server_default=sa.false()),
            sa.Column("use_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("last_used_at", _TZ, nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
        ], ["organization_id", "user_id"]),
    }


LEGADAS = tuple(_definiciones())


def _recrear_legadas() -> None:
    for tabla, (columnas, simples) in _definiciones().items():
        if tabla not in _tablas():
            op.create_table(tabla, *columnas)
        hay = _indices(tabla)
        for col in simples:
            nombre = f"ix_{tabla}_{col}"
            if nombre not in hay:
                op.create_index(nombre, tabla, [col])


# ── Transformaciones (subida) ─────────────────────────────────────────────────

def _de_task_comment(f):
    return {"id": f["id"], "organization_id": _empresa(f, "tasks", "task_id"), "entity_type": "task",
            "entity_id": f["task_id"], "parent_id": None, "content": f["content"],
            "is_active": _bool(f.get("is_active"), True), "is_resolved": False, "created_by": f.get("author_id"),
            "created_at": f.get("created_at"), "updated_at": f.get("updated_at"), "origen": "task_comments"}


def _de_wiki_comment(f):
    return {"id": f["id"], "organization_id": _empresa(f, "wiki_pages", "page_id"), "entity_type": "wiki_page",
            "entity_id": f["page_id"], "parent_id": f.get("parent_id"), "content": f["content"],
            "is_active": True, "is_resolved": _bool(f.get("is_resolved")), "created_by": f.get("created_by"),
            "created_at": f.get("created_at"), "updated_at": f.get("created_at"), "origen": "wiki_comments"}


def _de_hilo_de_ticket(f):
    activo = _bool(f.get("is_active"), True)
    return {"id": f["id"], "organization_id": _empresa(f, "sd_tickets", "entity_id"), "ticket_id": f["entity_id"],
            "body": f["content"], "is_public": False, "is_solution": False, "author_user_id": f.get("created_by"),
            "created_at": f.get("created_at"), "updated_at": f.get("updated_at"),
            "retracted_at": None if activo else (f.get("updated_at") or f.get("created_at")),
            "system_template": None,
            "system_params": {"origen": MARCA_TICKET, "parent_id": f.get("parent_id"),
                              "is_resolved": _bool(f.get("is_resolved")), "is_active": activo}}


def _de_campo_de_proyecto(f):
    return {"id": f["id"], "organization_id": _empresa(f, "projects", "project_id"), "entity": "task",
            "project_id": f["project_id"], "name": f["name"], "field_key": f["field_key"],
            "field_type": f["field_type"], "options": f.get("options"), "is_required": _bool(f.get("is_required")),
            "show_in_list": _bool(f.get("show_in_list"), True), "sort_order": f.get("sort_order"),
            "is_active": True, "created_at": f.get("created_at")}


def _de_valor_de_campo(f):
    return {"id": f["id"], "organization_id": _empresa(f, "tasks", "task_id"), "field_id": f["field_id"],
            "entity_id": f["task_id"], "value": f.get("value"), "updated_at": f.get("updated_at")}


def _dias_csv(v):
    dias = _json(v, None)
    if not isinstance(dias, list) or not dias:
        return "1,2,3,4,5"
    return ",".join(str(int(d)) for d in dias if str(d).isdigit() and 1 <= int(d) <= 7) or "1,2,3,4,5"


def _de_horario(f):
    return {"id": f["id"], "organization_id": f.get("organization_id"), "name": f["name"],
            "timezone": f.get("timezone"), "work_start": _hhmm(f.get("work_start"), "09:00"),
            "work_end": _hhmm(f.get("work_end"), "17:00"), "work_days": _dias_csv(f.get("work_days")),
            "is_active": True, "applies_to_all": False, "is_default": _bool(f.get("is_default")),
            "created_at": f.get("created_at"), "origen": "sla_schedules"}


def _de_festivo(f):
    return {"id": f["id"], "organization_id": _empresa(f, "sla_schedules", "schedule_id"),
            "calendar_id": f["schedule_id"], "holiday_date": _fecha(f["date"]), "name": f.get("name"),
            "country": f.get("country"), "is_active": True, "sla_policy_id": None}


def _de_vista_sw(f):
    return {"id": f["id"], "organization_id": _empresa(f, "users", "owner_user_id"), "name": f["name"],
            "entity_type": "cmdb_software", "nql_query": "", "is_active": True, "is_shared": _bool(f.get("shared")),
            "created_by": f.get("owner_user_id"), "created_at": f.get("created_at"), "updated_at": f.get("updated_at"),
            "view_type": None, "project_id": None,
            "config": {"surface": f.get("surface"), "group_by": f.get("group_by"),
                       "filters": _json(f.get("filters"), {}) or {}, "columns": _json(f.get("columns"), []) or []}}


def _de_busqueda(f):
    return {"id": f["id"], "organization_id": _empresa(f, "users", "user_id"), "name": f["name"],
            "entity_type": "colaboracion", "nql_query": f["query"], "is_active": True, "is_shared": False,
            "created_by": f.get("user_id"), "created_at": f.get("created_at"), "view_type": None, "project_id": None,
            "config": {"parsed": _json(f.get("parsed"), {}) or {}, "is_pinned": _bool(f.get("is_pinned")),
                       "use_count": int(f.get("use_count") or 0), "last_used_at": _iso(f.get("last_used_at"))}}


def _subir_datos():
    """Copia y comprueba (para sin borrar si no cuadra). Devuelve (informe, filas y tablas a borrar)."""
    informe, borrar_tablas, borrar_filas = {}, [], []
    t = _tablas()

    def paso(origen, destino, transformar, sql=None, ordenar=False, etiqueta=None):
        if origen not in t or destino not in t:
            return
        filas = _filas(sql or f"SELECT * FROM {origen}")  # noqa: S608
        if ordenar:
            filas = _en_orden_de_padres(filas)
        esperado = _copiar(filas, destino, transformar)
        informe[etiqueta or origen] = _comprobar(destino, esperado, f"{origen} → {destino}")

    # D-02
    paso("task_comments", "threaded_comments", _de_task_comment)
    paso("wiki_comments", "threaded_comments", _de_wiki_comment, ordenar=True)
    borrar_tablas += ["task_comments", "wiki_comments"]
    if {"threaded_comments", "sd_ticket_comments", "sd_tickets"} <= t:
        filas = _filas("SELECT tc.* FROM threaded_comments tc JOIN sd_tickets tk ON tk.id = tc.entity_id "
                       "WHERE tc.entity_type = 'ticket'")
        esperado = _copiar(filas, "sd_ticket_comments", _de_hilo_de_ticket)
        informe["threaded_comments(ticket)"] = _comprobar("sd_ticket_comments", esperado,
                                                          "threaded_comments(ticket) → sd_ticket_comments")
        borrar_filas.append(("threaded_comments", list(esperado)))
        huerfanos = _bind().execute(sa.text(
            "SELECT COUNT(*) FROM threaded_comments WHERE entity_type = 'ticket' "
            "AND entity_id NOT IN (SELECT id FROM sd_tickets)")).scalar() or 0
        if huerfanos:
            logger.warning("229: %s comentarios en hilo de tickets que ya no existen se quedan en threaded_comments",
                           huerfanos)
    # D-03
    paso("project_custom_fields", "custom_fields", _de_campo_de_proyecto)
    paso("project_custom_field_values", "custom_field_values", _de_valor_de_campo)
    borrar_tablas += ["project_custom_field_values", "project_custom_fields"]
    # D-04
    paso("sla_schedules", "sla_calendars", _de_horario)
    paso("sla_holidays", "sla_calendar_holidays", _de_festivo)
    borrar_tablas += ["sla_holidays", "sla_schedules"]
    # D-20
    paso("sw_saved_views", "saved_filters", _de_vista_sw)
    paso("collaboration_saved_searches", "saved_filters", _de_busqueda)
    borrar_tablas += ["sw_saved_views", "collaboration_saved_searches"]

    informe["borradas"] = [x for x in borrar_tablas if x in t]
    return informe, borrar_filas, borrar_tablas


# ── Transformaciones (bajada) ─────────────────────────────────────────────────

def _a_task_comment(f):
    return {"id": f["id"], "organization_id": f["organization_id"], "is_active": _bool(f.get("is_active"), True),
            "task_id": f["entity_id"], "author_id": f.get("created_by"), "content": f["content"],
            "created_at": f.get("created_at"), "updated_at": f.get("updated_at")}


def _a_wiki_comment(f):
    return {"id": f["id"], "organization_id": f["organization_id"], "page_id": f["entity_id"],
            "parent_id": f.get("parent_id"), "content": f["content"], "is_resolved": _bool(f.get("is_resolved")),
            "created_by": f.get("created_by"), "created_at": f.get("created_at")}


def _a_hilo_de_ticket(f):
    meta = _json(f.get("system_params"), {}) or {}
    return {"id": f["id"], "organization_id": f["organization_id"], "entity_type": "ticket",
            "entity_id": f["ticket_id"], "parent_id": meta.get("parent_id"), "content": f["body"],
            "is_active": _bool(meta.get("is_active"), True), "is_resolved": _bool(meta.get("is_resolved")),
            "created_by": f.get("author_user_id"), "created_at": f.get("created_at"),
            "updated_at": f.get("updated_at")}


def _a_campo_de_proyecto(f):
    return {"id": f["id"], "organization_id": f["organization_id"], "project_id": f["project_id"], "name": f["name"],
            "field_key": f["field_key"], "field_type": f["field_type"], "options": f.get("options"),
            "is_required": _bool(f.get("is_required")), "show_in_list": _bool(f.get("show_in_list"), True),
            "sort_order": f.get("sort_order"), "created_at": f.get("created_at")}


def _a_valor_de_campo(f):
    return {"id": f["id"], "organization_id": f["organization_id"], "field_id": f["field_id"],
            "task_id": f["entity_id"], "value": f.get("value"), "updated_at": f.get("updated_at")}


def _a_horario(f):
    dias = [int(x) for x in str(f.get("work_days") or "1,2,3,4,5").split(",") if x.strip().isdigit()]
    return {"id": f["id"], "organization_id": f["organization_id"], "name": f["name"], "timezone": f.get("timezone"),
            "is_default": _bool(f.get("is_default")), "work_days": json.dumps(dias or [1, 2, 3, 4, 5]),
            "work_start": _hhmm(f.get("work_start"), "09:00"), "work_end": _hhmm(f.get("work_end"), "17:00"),
            "created_at": f.get("created_at")}


def _a_festivo(f):
    return {"id": f["id"], "organization_id": f["organization_id"], "schedule_id": f["calendar_id"],
            "date": _fecha(f["holiday_date"]), "name": f.get("name"), "country": f.get("country")}


def _a_vista_sw(f):
    cfg = _json(f.get("config"), {}) or {}
    return {"id": f["id"], "organization_id": f["organization_id"], "owner_user_id": f.get("created_by"),
            "name": f["name"], "surface": cfg.get("surface"), "group_by": cfg.get("group_by"),
            "filters": json.dumps(cfg.get("filters") or {}), "columns": json.dumps(cfg.get("columns") or []),
            "shared": _bool(f.get("is_shared")), "created_at": f.get("created_at"), "updated_at": f.get("updated_at")}


def _a_busqueda(f):
    cfg = _json(f.get("config"), {}) or {}
    return {"id": f["id"], "organization_id": f["organization_id"], "user_id": f.get("created_by"),
            "name": f["name"], "query": f.get("nql_query") or "", "parsed": cfg.get("parsed") or {},
            "is_pinned": _bool(cfg.get("is_pinned")), "use_count": int(cfg.get("use_count") or 0),
            "last_used_at": cfg.get("last_used_at"), "created_at": f.get("created_at")}


def _con_respuestas(filas_todas: list, semilla: set) -> list:
    """Las filas de `semilla` y las respuestas que cuelgan de ellas (viajan juntas al deshacer)."""
    por_padre = {}
    for f in filas_todas:
        por_padre.setdefault(f.get("parent_id"), []).append(f)
    ids, pila = set(semilla), list(semilla)
    while pila:
        for hijo in por_padre.get(pila.pop(), []):
            if hijo["id"] not in ids:
                ids.add(hijo["id"])
                pila.append(hijo["id"])
    return [f for f in filas_todas if f["id"] in ids]


def _bajar_datos() -> dict:
    informe, quitar = {}, []

    def paso(filas, destino, transformar, etiqueta, origen_tabla, ordenar=False):
        if destino not in _tablas():
            return
        if ordenar:
            filas = _en_orden_de_padres(filas)
        esperado = _copiar(filas, destino, transformar)
        informe[etiqueta] = _comprobar(destino, esperado, etiqueta)
        quitar.append((origen_tabla, [f["id"] for f in filas]))

    t = _tablas()
    if "threaded_comments" in t and "origen" in _columnas("threaded_comments"):
        for entidad, origen, destino, transformar in (
                ("task", "task_comments", "task_comments", _a_task_comment),
                ("wiki_page", "wiki_comments", "wiki_comments", _a_wiki_comment)):
            todas = _filas("SELECT * FROM threaded_comments WHERE entity_type = :e", e=entidad)
            semilla = {f["id"] for f in todas if f.get("origen") == origen}
            # Solo si su ficha sigue existiendo (las tablas antiguas tienen clave ajena).
            padre = "tasks" if entidad == "task" else "wiki_pages"
            vivas = {r["id"] for r in _filas(f"SELECT id FROM {padre}")}  # noqa: S608
            filas = [f for f in _con_respuestas(todas, semilla) if f["entity_id"] in vivas]
            paso(filas, destino, transformar, f"threaded_comments({entidad}) → {destino}", "threaded_comments",
                 ordenar=entidad == "wiki_page")
    if {"sd_ticket_comments", "threaded_comments"} <= t:
        filas = [f for f in _filas("SELECT * FROM sd_ticket_comments WHERE system_template IS NULL "
                                   "AND system_params IS NOT NULL")
                 if (_json(f.get("system_params"), {}) or {}).get("origen") == MARCA_TICKET]
        filas_hilo = [dict(f, parent_id=(_json(f.get("system_params"), {}) or {}).get("parent_id")) for f in filas]
        if filas_hilo:
            orden = {f["id"]: n for n, f in enumerate(_en_orden_de_padres(filas_hilo))}
            filas.sort(key=lambda f: orden.get(f["id"], 0))
        paso(filas, "threaded_comments", _a_hilo_de_ticket, "sd_ticket_comments → threaded_comments(ticket)",
             "sd_ticket_comments")
    if "custom_fields" in t and "project_id" in _columnas("custom_fields"):
        campos = _filas("SELECT * FROM custom_fields WHERE project_id IS NOT NULL AND entity = 'task' "
                        "AND (is_active IS NULL OR is_active = :v)", v=True)
        paso(campos, "project_custom_fields", _a_campo_de_proyecto, "custom_fields → project_custom_fields",
             "custom_fields")
        ids = {c["id"] for c in campos}
        valores = [v for v in _filas("SELECT * FROM custom_field_values") if v["field_id"] in ids]
        vivas = {r["id"] for r in _filas("SELECT id FROM tasks")} if "tasks" in t else set()
        valores = [v for v in valores if v["entity_id"] in vivas]
        paso(valores, "project_custom_field_values", _a_valor_de_campo,
             "custom_field_values → project_custom_field_values", "custom_field_values")
    if "sla_calendars" in t and "origen" in _columnas("sla_calendars"):
        cals = _filas("SELECT * FROM sla_calendars WHERE origen = 'sla_schedules'")
        paso(cals, "sla_schedules", _a_horario, "sla_calendars → sla_schedules", "sla_calendars")
        ids = {c["id"] for c in cals}
        fest = [h for h in _filas("SELECT * FROM sla_calendar_holidays") if h["calendar_id"] in ids]
        activos = [h for h in fest if _bool(h.get("is_active"), True)]
        paso(activos, "sla_holidays", _a_festivo, "sla_calendar_holidays → sla_holidays", "sla_calendar_holidays")
        # Un calendario que ya usa una política SLA se queda también en `sla_calendars` (borrarlo
        # dejaría la política sin calendario: `ON DELETE SET NULL`), con sus festivos.
        en_uso = set()
        if "sd_sla_policies" in t and "calendar_id" in _columnas("sd_sla_policies"):
            en_uso = {r["calendar_id"] for r in _filas("SELECT calendar_id FROM sd_sla_policies "
                                                       "WHERE calendar_id IS NOT NULL")} & ids
        quitar[:] = [(tb, [i for i in lista if not (tb == "sla_calendars" and i in en_uso)])
                     if tb == "sla_calendars" else (tb, lista) for tb, lista in quitar]
        quitar[:] = [(tb, lista) for tb, lista in quitar if tb != "sla_calendar_holidays"]
        # Los dados de baja después (baja lógica) se van con su calendario.
        quitar.append(("sla_calendar_holidays", [h["id"] for h in fest if h["calendar_id"] not in en_uso]))
        if en_uso:
            logger.warning("229: %s calendarios SLA copiados de vuelta siguen en sla_calendars porque los usa "
                           "una política", len(en_uso))
    if "saved_filters" in t:
        paso(_filas("SELECT * FROM saved_filters WHERE entity_type = 'cmdb_software'"), "sw_saved_views", _a_vista_sw,
             "saved_filters(cmdb_software) → sw_saved_views", "saved_filters")
        paso(_filas("SELECT * FROM saved_filters WHERE entity_type = 'colaboracion'"), "collaboration_saved_searches",
             _a_busqueda, "saved_filters(colaboracion) → collaboration_saved_searches", "saved_filters")

    # Todo cuadra: se quitan del destino (hijos antes: valores y festivos antes que campos y
    # calendarios; en `threaded_comments`, un solo DELETE por lote, y la clave a sí misma es CASCADE).
    prioridad = {"custom_field_values": 0, "sla_calendar_holidays": 0}
    for tabla, ids in sorted(quitar, key=lambda x: prioridad.get(x[0], 1)):
        if tabla in _tablas() and ids:
            _borrar_ids(tabla, ids)
    return informe


# ── upgrade / downgrade ───────────────────────────────────────────────────────

def upgrade() -> None:
    _anadir_columnas()
    informe, borrar_filas, borrar_tablas = _subir_datos()
    # Todo cuadra: solo ahora se borra el origen (destructiva: ver alembic/NAMING_CONVENTION.md).
    for tabla, ids in borrar_filas:
        # Las filas de ticket movidas, todas a la vez: una respuesta movida nunca cuelga de una
        # fila que se quede (mismo ticket, mismo destino).
        _borrar_ids(tabla, ids)            # DELETE FROM threaded_comments WHERE id IN (...)
    for tabla in borrar_tablas:
        if tabla in _tablas():
            op.drop_table(tabla)
    logger.info("229: duplicados unificados: %s", informe)


def downgrade() -> None:
    _recrear_legadas()
    informe = _bajar_datos()
    _quitar_columnas()
    logger.info("229: deshecho; las 8 tablas vuelven: %s", informe)
