"""Crear, desde una migración antigua, una tabla a partir de su modelo de HOY sin romper la cadena.

PENDIENTE 62 (10-12-2026, medido con `./setup.sh test-postgres`): algunas migraciones antiguas (089, 189) crean
tablas con `Base.metadata.tables[...]`, es decir, con el modelo actual. Cuando el modelo gana después una columna
con clave ajena a una tabla que llega en una migración POSTERIOR (p. ej. `supplier_risk_assessments.auditoria_id`
→ `aud_auditorias`, de la 225/236), en una base nueva de PostgreSQL la creación falla
(«relation "aud_auditorias" does not exist») y la instalación no llega a migrar.

`crear_tablas` crea cada tabla sin las columnas cuya clave ajena apunta a una tabla que aún no existe (ni se crea
en la misma tanda). Esas columnas las añade la migración que trajo su tabla de destino (la 236 añade `auditoria_id`
si falta); `tests/test_alembic_schema_parity.py` comprueba que al final el esquema coincide con el modelo.
"""
from __future__ import annotations

from typing import Iterable

import sqlalchemy as sa


def _copia_sin_columnas_pendientes(tabla: sa.Table, disponibles: set[str], meta: sa.MetaData) -> sa.Table:
    def lista(col: sa.Column) -> bool:
        return all(_destino(fk) in disponibles for fk in col.foreign_keys)

    columnas = [c for c in tabla.columns if lista(c)]
    nombres = {c.name for c in columnas}
    copia = sa.Table(tabla.name, meta, *[c._copy() for c in columnas])
    for restr in tabla.constraints:
        if isinstance(restr, sa.UniqueConstraint) and not isinstance(restr, sa.PrimaryKeyConstraint):
            cols = [c.name for c in restr.columns]
            if cols and set(cols) <= nombres:
                copia.append_constraint(sa.UniqueConstraint(*cols, name=restr.name))
        elif isinstance(restr, sa.CheckConstraint) and restr.name:
            copia.append_constraint(sa.CheckConstraint(restr.sqltext, name=restr.name))
    # Las claves ajenas, explícitas: `Column._copy()` no siempre las arrastra (medido: 76 perdidas en PostgreSQL).
    tiene = {tuple(fk.parent.name for fk in r.elements) for r in copia.foreign_key_constraints}
    for restr in tabla.foreign_key_constraints:
        cols = tuple(restr.column_keys)
        if set(cols) <= nombres and cols not in tiene and all(_destino(fk) in disponibles for fk in restr.elements):
            copia.append_constraint(sa.ForeignKeyConstraint(
                list(cols), [fk.target_fullname for fk in restr.elements], name=restr.name,
                ondelete=restr.ondelete, onupdate=restr.onupdate, use_alter=restr.use_alter))
    ya = {i.name for i in copia.indexes}  # los de `index=True` ya vienen con la columna copiada
    for indice in tabla.indexes:
        cols = [c.name for c in indice.columns]
        if cols and set(cols) <= nombres and indice.name not in ya:
            sa.Index(indice.name, *[copia.c[n] for n in cols], unique=indice.unique)
    return copia


def _destino(fk: sa.ForeignKey) -> str:
    return fk.target_fullname.rsplit(".", 1)[0]


def crear_tablas(con, tablas: Iterable[sa.Table]) -> None:
    """Crea (si no existen) `tablas`, aplazando las columnas cuya clave ajena aún no tiene destino."""
    tablas = list(tablas)
    existentes = set(sa.inspect(con).get_table_names())
    disponibles = existentes | {t.name for t in tablas}
    meta = sa.MetaData()
    copias = [_copia_sin_columnas_pendientes(t, disponibles, meta) for t in tablas if t.name not in existentes]
    # Las tablas de destino de las claves ajenas, solo para que se pueda escribir el REFERENCES (no se crean).
    origen = tablas[0].metadata if tablas else None
    for copia in copias:
        for fk in [fk for c in copia.columns for fk in c.foreign_keys]:
            destino = _destino(fk)
            if destino not in meta.tables and origen is not None and destino in origen.tables:
                origen.tables[destino].to_metadata(meta)
    if copias:
        meta.create_all(bind=con, tables=copias, checkfirst=True)
