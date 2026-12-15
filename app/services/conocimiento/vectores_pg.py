"""Vectores y texto completo del índice en PostgreSQL (D3: pgvector), cuando los hay.

Mismo patrón que tenía la KB (`kb_vectores.py`, migración 116; retirado en F4, migración 226: la KB vive aquí):

- `conocimiento_fragmentos.tsv`: tsvector GENERADO (`to_tsvector('simple', título + texto)`) con
  índice GIN. Lo crea la migración 224 en PostgreSQL; en SQLite no existe y la búsqueda de texto
  va por palabras en Python (degradación medida, no rota).
- `conocimiento_fragmentos.embedding_vec`: columna `vector` de pgvector. Solo existe si la
  extensión está disponible (imagen `pgvector/pgvector:pg16` del compose, D3). Sin ella los
  vectores siguen guardados en JSON (`embedding`) y la similitud se calcula en Python sobre los
  candidatos YA filtrados por permisos (con tope `CONOCIMIENTO_CANDIDATOS_MAX`).

Ninguna de las dos está en el modelo ORM a propósito (una base sin ellas rompería cada consulta);
`scripts/paridad_postgres.py` las declara fuera del modelo. Índice HNSW parcial por dimensión
(`WHERE vector_dims(embedding_vec) = d`): conviven vectores de dos modelos sin romper el índice.
Lo crea el dueño del esquema (`asegurar_indices`, desde la migración y `python -m app.db.rls`);
con el rol de aplicación se intenta en un savepoint y, si no puede, se busca sin índice.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from sqlalchemy import inspect, text
from sqlalchemy.types import UserDefinedType

logger = logging.getLogger(__name__)

TABLA = "conocimiento_fragmentos"
COLUMNA_VECTOR = "embedding_vec"
COLUMNA_TEXTO = "tsv"
INDICE_TEXTO = "ix_conocimiento_fragmentos_tsv"

_columnas: dict[str, set] = {}
_indices: set[tuple[str, int]] = set()


class Vector(UserDefinedType):
    """Tipo `vector(n)` de pgvector para los CAST de la consulta (sin depender de la librería)."""
    cache_ok = True

    def __init__(self, dimension: int):
        self.dimension = int(dimension)

    def get_col_spec(self, **kw):
        return f"vector({self.dimension})"


def _clave(db) -> str:
    return str(db.get_bind().url)


def _columnas_de(db) -> set:
    clave = _clave(db)
    if clave not in _columnas:
        bind = db.get_bind()
        try:
            _columnas[clave] = ({c["name"] for c in inspect(bind).get_columns(TABLA)}
                                if bind.dialect.name == "postgresql" else set())
        except Exception:  # noqa: BLE001  tabla aún sin crear
            logger.debug("_columnas_de: excepcion ignorada", exc_info=True)
            return set()
    return _columnas[clave]


def olvidar() -> None:
    """Vuelve a medir (tras `preparar` a mano o en pruebas)."""
    _columnas.clear()
    _indices.clear()


def hay_pgvector(db) -> bool:
    return COLUMNA_VECTOR in _columnas_de(db)


def hay_texto_completo(db) -> bool:
    return COLUMNA_TEXTO in _columnas_de(db)


COLUMNA_TEXTO_IDIOMA = "tsv_idioma"
INDICE_TEXTO_IDIOMA = "ix_conocimiento_fragmentos_tsv_idioma"


def hay_texto_por_idioma(db) -> bool:
    """F5 (migración 228): `tsv_idioma`, el tsvector con la configuración del idioma del fragmento."""
    return COLUMNA_TEXTO_IDIOMA in _columnas_de(db)


def guardar_texto_por_idioma(db, filas: list[tuple[str, str]]) -> int:
    """`[(id, configuración)]` → rellena `tsv_idioma` (solo PostgreSQL con la columna). Devuelve cuántas.

    La configuración va como parámetro y se convierte a `regconfig` en la base (nunca se concatena);
    una que no exista hace fallar solo ese lote en un savepoint (queda `simple`, que sigue sirviendo)."""
    if not filas or not hay_texto_por_idioma(db):
        return 0
    db.flush()
    try:
        with db.begin_nested():
            db.execute(text(
                f"UPDATE {TABLA} SET {COLUMNA_TEXTO_IDIOMA} = to_tsvector(CAST(:cfg AS regconfig), "
                f"coalesce(titulo, '') || ' ' || coalesce(texto, '')) WHERE id = :id"),
                [{"cfg": cfg, "id": i} for i, cfg in filas])
        return len(filas)
    except Exception:  # noqa: BLE001  configuración inexistente en esta base: se queda con `simple`
        logger.warning("conocimiento: no se pudo rellenar tsv_idioma (¿configuración de texto inexistente?)",
                       exc_info=True)
        return 0


# ── Esquema (migración 224 y a mano tras cambiar de imagen) ──────────────────

def preparar_texto(conexion) -> bool:
    """Columna tsvector generada e índice GIN (solo PostgreSQL). Idempotente."""
    if conexion.dialect.name != "postgresql":
        return False
    conexion.execute(text(
        f"ALTER TABLE {TABLA} ADD COLUMN IF NOT EXISTS {COLUMNA_TEXTO} tsvector GENERATED ALWAYS AS "
        f"(to_tsvector('simple', coalesce(titulo, '') || ' ' || coalesce(texto, ''))) STORED"))
    conexion.execute(text(f"CREATE INDEX IF NOT EXISTS {INDICE_TEXTO} ON {TABLA} USING gin ({COLUMNA_TEXTO})"))
    return True


def preparar(conexion) -> bool:
    """Extensión `vector` y columna, si el PostgreSQL la tiene; rellena desde el JSON. Idempotente.

    Devuelve si quedó preparada. Sirve a mano tras pasar a la imagen con pgvector:
    `python -c "from app.services.conocimiento.vectores_pg import main; main()"`.
    """
    if conexion.dialect.name != "postgresql":
        return False
    hay = conexion.execute(text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")).first()
    if not hay:
        logger.info("pgvector no está disponible: el índice de conocimiento busca por texto completo "
                    "y calcula la similitud en Python")
        return False
    conexion.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    conexion.execute(text(f"ALTER TABLE {TABLA} ADD COLUMN IF NOT EXISTS {COLUMNA_VECTOR} vector"))
    # 15-12-2026: solo lo que tiene forma de vector («[…]»); un valor que no lo es (datos inventados, restos)
    # tumbaba el arranque entero (migrate) por una sola fila. Esa fila se queda sin vector y se reindexa.
    conexion.execute(text(f"UPDATE {TABLA} SET {COLUMNA_VECTOR} = CAST(embedding AS vector) "
                          f"WHERE embedding IS NOT NULL AND {COLUMNA_VECTOR} IS NULL "
                          f"AND left(ltrim(embedding::text), 1) = '['"))
    asegurar_indices(conexion)
    return True


def asegurar_indices(conexion) -> list[int]:
    """Como dueño del esquema: un HNSW parcial por cada dimensión presente. Devuelve las dimensiones."""
    if conexion.dialect.name != "postgresql":
        return []
    hay_columna = conexion.execute(text(
        "SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() "
        "AND table_name = :t AND column_name = :c"), {"t": TABLA, "c": COLUMNA_VECTOR}).first()
    if not hay_columna:
        return []
    dimensiones = sorted(int(d) for (d,) in conexion.execute(text(
        f"SELECT DISTINCT vector_dims({COLUMNA_VECTOR}) FROM {TABLA} WHERE {COLUMNA_VECTOR} IS NOT NULL")) if d)
    for d in dimensiones:
        conexion.execute(text(_sql_indice(d)))
    return dimensiones


def _sql_indice(d: int) -> str:
    d = int(d)
    return (f"CREATE INDEX IF NOT EXISTS ix_conocimiento_embedding_vec_{d} ON {TABLA} "
            f"USING hnsw (({COLUMNA_VECTOR}::vector({d})) vector_cosine_ops) "
            f"WHERE vector_dims({COLUMNA_VECTOR}) = {d}")


def _asegurar_indice(db, dimension: int) -> None:
    clave = (_clave(db), int(dimension))
    if clave in _indices:
        return
    try:
        with db.begin_nested():
            db.execute(text(_sql_indice(dimension)))
    except Exception:  # noqa: BLE001  rol sin privilegios: lo crea el dueño (app.db.rls)
        logger.warning("conocimiento: no se pudo crear el índice HNSW (¿rol sin privilegios?); "
                       "lo crea `python -m app.db.rls`", exc_info=True)
    _indices.add(clave)


def guardar(db, filas: list[tuple[str, Optional[list]]]) -> None:
    """Copia los vectores a pgvector (o nada si no hay columna)."""
    if not filas or not hay_pgvector(db):
        return
    db.flush()
    db.execute(text(f"UPDATE {TABLA} SET {COLUMNA_VECTOR} = CAST(:v AS vector) WHERE id = :id"),
               [{"v": json.dumps(v) if v else None, "id": i} for i, v in filas])
    dimensiones = {len(v) for _, v in filas if v}
    for d in dimensiones:
        _asegurar_indice(db, d)


def main() -> int:
    """Activa pgvector en una base ya migrada (tras cambiar a la imagen con la extensión)."""
    from sqlalchemy import create_engine

    from app.core.config import settings
    url = getattr(settings, "DATABASE_MIGRATIONS_URL", None) or settings.DATABASE_URL
    with create_engine(url).begin() as conexion:
        listo = preparar_texto(conexion) and preparar(conexion)
    print("conocimiento: pgvector " + ("activado" if listo else "no disponible (texto completo)"))
    return 0
