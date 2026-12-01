"""Etiquetas en un solo modelo (01-12-2026, DUPLICADOS.md D-26).

Había tres tablas de etiquetas con tres semánticas. Pasan a `etiquetas` + `etiquetas_enlaces`, con la
semántica como atributo (`ambito`, `contexto`):

| Origen | Destino |
|---|---|
| `notebook_tags` (propias de cada persona en su cuaderno) | `etiquetas` con el **mismo id**: `ambito = privada`, `contexto = cuaderno`, `owner_id`, `clave` = key, `nombre` = label, `color`, `icono` = icon, `created_at` |
| `wiki_tags` (catálogo de un espacio de la wiki) | `etiquetas` con el **mismo id**: `ambito = espacio`, `contexto = wiki`, `space_id`, `nombre` = name, `color`, `is_active`, `created_by`, `created_at` |
| `wiki_page_tags` (página ↔ etiqueta) | `etiquetas_enlaces` con el **mismo id**: `objeto_tipo = wiki_page`, `wiki_page_id` = page_id, `etiqueta_id` = tag_id |
| `document_tags` (texto libre por documento) | una `etiquetas` por empresa y nombre (`ambito = libre`, `contexto = documentos`; id uuid5 de empresa y nombre) y un `etiquetas_enlaces` por fila con el **mismo id**: `objeto_tipo = documento`, `documento_id` |

Comprobación fila a fila (cada fila de origen está en el destino con los mismos valores). Si algo no
cuadra, para (`MigracionNoCuadra`) y **no borra nada**. Solo entonces borra las cuatro tablas de origen.

RGPD y retención (GRC): las privadas siguen siendo datos de su dueña (copia y supresión RGPD del
cuaderno, `app/services/cuaderno/rgpd.py`; baja, `app/db/cuaderno_baja.py`); la clave ajena a `users`
sigue en cascada. Ninguna de las cuatro tablas tenía retención ni bloqueo legal propios.

Deshacer real: recrea las cuatro tablas con sus índices, copia de vuelta todo (lo migrado y lo escrito
después, con sus ids), comprueba y borra `etiquetas` y `etiquetas_enlaces`.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md tabla B.2).

Revision ID: 244_etiquetas_comunes
Revises: 243_bitacoras_restantes_en_cadena
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "244_etiquetas_comunes"
down_revision = "243_bitacoras_restantes_en_cadena"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.244")

_TZ = sa.DateTime(timezone=True)
_ESPACIO = uuid.UUID("5e1d0c2a-7f44-4b0e-9d26-244e71a9c0d1")
ORIGENES = ("wiki_page_tags", "wiki_tags", "notebook_tags", "document_tags")


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _filas(bind, tabla):
    return [dict(r) for r in bind.execute(sa.text(f"SELECT * FROM {tabla}")).mappings().all()]  # noqa: S608 - tabla fija


def _existentes(bind, tabla: str, ids) -> dict:
    ids = [i for i in set(ids) if i]
    salida = {}
    for i in range(0, len(ids), 500):
        q = sa.text(f"SELECT * FROM {tabla} WHERE id IN :ids").bindparams(sa.bindparam("ids", expanding=True))  # noqa: S608 - tabla fija
        for r in bind.execute(q, {"ids": ids[i:i + 500]}).mappings().all():
            salida[r["id"]] = dict(r)
    return salida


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


def _bool(v) -> bool:
    return bool(v) if v is not None else True


def _org_fk():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _id_libre(org, nombre) -> str:
    return str(uuid.uuid5(_ESPACIO, f"document_tags:{org}:{nombre}"))


# ── Esquema nuevo ─────────────────────────────────────────────────────────────

def _crear_destino(bind) -> None:
    tablas = _tablas(bind)
    if "etiquetas" not in tablas:
        op.create_table(
            "etiquetas",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("ambito", sa.String(20), nullable=False),
            sa.Column("contexto", sa.String(30), nullable=False),
            sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
            sa.Column("space_id", sa.String(36), sa.ForeignKey("wiki_spaces.id", ondelete="CASCADE"), nullable=True),
            sa.Column("clave", sa.String(40), nullable=True),
            sa.Column("nombre", sa.String(100), nullable=False),
            sa.Column("color", sa.String(20), nullable=True),
            sa.Column("icono", sa.String(30), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        for c in ("organization_id", "owner_id", "space_id", "nombre", "created_by"):
            op.create_index(f"ix_etiquetas_{c}", "etiquetas", [c])
        op.create_index("ix_etiquetas_contexto", "etiquetas", ["organization_id", "contexto", "ambito"])
    if "etiquetas_enlaces" not in tablas:
        op.create_table(
            "etiquetas_enlaces",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("etiqueta_id", sa.String(36), sa.ForeignKey("etiquetas.id", ondelete="CASCADE"), nullable=False),
            sa.Column("objeto_tipo", sa.String(30), nullable=False),
            sa.Column("wiki_page_id", sa.String(36), sa.ForeignKey("wiki_pages.id", ondelete="CASCADE"), nullable=True),
            sa.Column("documento_id", sa.String(36), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=True),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        for c in ("organization_id", "etiqueta_id", "wiki_page_id", "documento_id"):
            op.create_index(f"ix_etiquetas_enlaces_{c}", "etiquetas_enlaces", [c])
        op.create_index("ix_etiquetas_enlaces_objeto", "etiquetas_enlaces",
                        ["objeto_tipo", "wiki_page_id", "documento_id"])


def _insertar(bind, tabla, filas) -> int:
    if not filas:
        return 0
    ya = _existentes(bind, tabla, [f["id"] for f in filas])
    nuevas = [f for f in filas if f["id"] not in ya]
    if nuevas:
        columnas = list(nuevas[0].keys())
        for i in range(0, len(nuevas), 1000):
            op.bulk_insert(sa.table(tabla, *[sa.column(c) for c in columnas]), nuevas[i:i + 1000])
    return len(nuevas)


# ── Subir ─────────────────────────────────────────────────────────────────────

def upgrade() -> None:
    bind = op.get_bind()
    _crear_destino(bind)
    tablas = _tablas(bind)
    origenes = {t: _filas(bind, t) if t in tablas else [] for t in ORIGENES}

    etiquetas, enlaces = [], []
    for f in origenes["notebook_tags"]:
        etiquetas.append({"id": f["id"], "organization_id": f["organization_id"], "ambito": "privada",
                          "contexto": "cuaderno", "owner_id": f["owner_id"], "space_id": None, "clave": f["key"],
                          "nombre": f["label"], "color": f.get("color"), "icono": f.get("icon"), "is_active": True,
                          "created_by": None, "created_at": f.get("created_at")})
    for f in origenes["wiki_tags"]:
        etiquetas.append({"id": f["id"], "organization_id": f["organization_id"], "ambito": "espacio",
                          "contexto": "wiki", "owner_id": None, "space_id": f["space_id"], "clave": None,
                          "nombre": f["name"], "color": f.get("color"), "icono": None,
                          "is_active": _bool(f.get("is_active")), "created_by": f.get("created_by"),
                          "created_at": f.get("created_at")})
    libres: dict[tuple, dict] = {}
    for f in origenes["document_tags"]:
        clave = (f["organization_id"], f["tag_name"])
        if clave not in libres:
            libres[clave] = {"id": _id_libre(*clave), "organization_id": f["organization_id"], "ambito": "libre",
                             "contexto": "documentos", "owner_id": None, "space_id": None, "clave": None,
                             "nombre": f["tag_name"], "color": None, "icono": None, "is_active": True,
                             "created_by": None, "created_at": None}
    etiquetas.extend(libres.values())
    # Mismo id en dos orígenes (uuid4: no debería pasar): no se mezcla nada.
    vistos = {}
    for e in etiquetas:
        if e["id"] in vistos and vistos[e["id"]] != e["ambito"]:
            raise MigracionNoCuadra(f"244: el id {e['id']} está en dos tablas de etiquetas")
        vistos[e["id"]] = e["ambito"]
    for f in origenes["wiki_page_tags"]:
        enlaces.append({"id": f["id"], "organization_id": f["organization_id"], "etiqueta_id": f["tag_id"],
                        "objeto_tipo": "wiki_page", "wiki_page_id": f["page_id"], "documento_id": None,
                        "created_by": None})
    for f in origenes["document_tags"]:
        enlaces.append({"id": f["id"], "organization_id": f["organization_id"],
                        "etiqueta_id": _id_libre(f["organization_id"], f["tag_name"]), "objeto_tipo": "documento",
                        "wiki_page_id": None, "documento_id": f["document_id"], "created_by": None})

    # `created_at` vacío: que lo ponga la base (las libres y lo que no lo tenía).
    con_fecha = [e for e in etiquetas if e["created_at"] is not None]
    sin_fecha = [{k: v for k, v in e.items() if k != "created_at"} for e in etiquetas if e["created_at"] is None]
    n = _insertar(bind, "etiquetas", con_fecha) + _insertar(bind, "etiquetas", sin_fecha)
    m = _insertar(bind, "etiquetas_enlaces", enlaces)
    logger.info("244: %d etiquetas y %d enlaces copiados", n, m)

    # Comprobación fila a fila.
    dest = _existentes(bind, "etiquetas", [e["id"] for e in etiquetas])
    for e in etiquetas:
        d = dest.get(e["id"])
        if d is None:
            raise MigracionNoCuadra(f"244: falta la etiqueta {e['id']}")
        for c in ("organization_id", "ambito", "contexto", "owner_id", "space_id", "clave", "nombre", "color",
                  "icono", "created_by"):
            if d[c] != e[c]:
                raise MigracionNoCuadra(f"244: la etiqueta {e['id']} no cuadra en {c}: {d[c]!r} != {e[c]!r}")
        if bool(d["is_active"]) != bool(e["is_active"]):
            raise MigracionNoCuadra(f"244: la etiqueta {e['id']} no cuadra en is_active")
        if e["created_at"] is not None and not _mismo_instante(d["created_at"], e["created_at"]):
            raise MigracionNoCuadra(f"244: la etiqueta {e['id']} no cuadra en created_at")
    dest = _existentes(bind, "etiquetas_enlaces", [e["id"] for e in enlaces])
    for e in enlaces:
        d = dest.get(e["id"])
        if d is None:
            raise MigracionNoCuadra(f"244: falta el enlace {e['id']}")
        for c in ("organization_id", "etiqueta_id", "objeto_tipo", "wiki_page_id", "documento_id"):
            if d[c] != e[c]:
                raise MigracionNoCuadra(f"244: el enlace {e['id']} no cuadra en {c}: {d[c]!r} != {e[c]!r}")

    for t in ORIGENES:
        if t in tablas:
            op.drop_table(t)
    logger.info("244: borradas %s", ", ".join(t for t in ORIGENES if t in tablas))


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _crear_origenes(bind) -> None:
    tablas = _tablas(bind)
    if "wiki_tags" not in tablas:
        op.create_table(
            "wiki_tags",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("space_id", sa.String(36), sa.ForeignKey("wiki_spaces.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(80), nullable=False),
            sa.Column("color", sa.String(20)),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        for c in ("organization_id", "space_id", "created_by"):
            op.create_index(f"ix_wiki_tags_{c}", "wiki_tags", [c])
    if "wiki_page_tags" not in tablas:
        op.create_table(
            "wiki_page_tags",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("page_id", sa.String(36), sa.ForeignKey("wiki_pages.id", ondelete="CASCADE"), nullable=False),
            sa.Column("tag_id", sa.String(36), sa.ForeignKey("wiki_tags.id", ondelete="CASCADE"), nullable=False),
        )
        for c in ("organization_id", "page_id", "tag_id"):
            op.create_index(f"ix_wiki_page_tags_{c}", "wiki_page_tags", [c])
    if "notebook_tags" not in tablas:
        op.create_table(
            "notebook_tags",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("key", sa.String(40), nullable=False),
            sa.Column("label", sa.String(80), nullable=False),
            sa.Column("color", sa.String(20), nullable=True),
            sa.Column("icon", sa.String(30), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        for c in ("organization_id", "owner_id"):
            op.create_index(f"ix_notebook_tags_{c}", "notebook_tags", [c])
    if "document_tags" not in tablas:
        op.create_table(
            "document_tags",
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            sa.Column("document_id", sa.String(36), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
            sa.Column("tag_name", sa.String(100), nullable=False),
        )
        for c in ("organization_id", "document_id", "tag_name"):
            op.create_index(f"ix_document_tags_{c}", "document_tags", [c])


def downgrade() -> None:
    bind = op.get_bind()
    if "etiquetas" not in _tablas(bind):
        return
    _crear_origenes(bind)
    etiquetas = {e["id"]: e for e in _filas(bind, "etiquetas")}
    enlaces = _filas(bind, "etiquetas_enlaces") if "etiquetas_enlaces" in _tablas(bind) else []
    datos = {t: [] for t in ORIGENES}
    sin_sitio = 0
    for e in etiquetas.values():
        if e["ambito"] == "privada" and e["contexto"] == "cuaderno" and e["owner_id"]:
            datos["notebook_tags"].append({"id": e["id"], "organization_id": e["organization_id"],
                                           "owner_id": e["owner_id"], "key": (e["clave"] or e["id"])[:40],
                                           "label": (e["nombre"] or "")[:80], "color": e["color"],
                                           "icon": e["icono"], "created_at": e["created_at"]})
        elif e["ambito"] == "espacio" and e["space_id"]:
            datos["wiki_tags"].append({"id": e["id"], "organization_id": e["organization_id"],
                                       "space_id": e["space_id"], "name": (e["nombre"] or "")[:80],
                                       "color": e["color"], "is_active": bool(e["is_active"]),
                                       "created_by": e["created_by"], "created_at": e["created_at"]})
    espacio = {d["id"] for d in datos["wiki_tags"]}
    for en in enlaces:
        e = etiquetas.get(en["etiqueta_id"])
        if en["objeto_tipo"] == "wiki_page" and en["wiki_page_id"] and en["etiqueta_id"] in espacio:
            datos["wiki_page_tags"].append({"id": en["id"], "organization_id": en["organization_id"],
                                            "page_id": en["wiki_page_id"], "tag_id": en["etiqueta_id"]})
        elif en["objeto_tipo"] == "documento" and en["documento_id"] and e is not None:
            datos["document_tags"].append({"id": en["id"], "organization_id": en["organization_id"],
                                           "document_id": en["documento_id"], "tag_name": e["nombre"]})
        else:
            sin_sitio += 1
    for t in ("wiki_tags", "wiki_page_tags", "notebook_tags", "document_tags"):
        _insertar(bind, t, datos[t])
        presentes = _existentes(bind, t, [d["id"] for d in datos[t]])
        if len(presentes) < len(datos[t]):
            raise MigracionNoCuadra(f"244 (deshacer): {t} tiene {len(presentes)} de {len(datos[t])} filas")
        logger.info("244 (deshacer): %s <- %d filas", t, len(datos[t]))
    if sin_sitio:
        logger.warning("244 (deshacer): %d enlaces no caben en las tablas antiguas", sin_sitio)
    op.drop_table("etiquetas_enlaces")
    op.drop_table("etiquetas")
