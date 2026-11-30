"""¿Tiene la base pgvector para el indice de documentos? Lo usan setup.sh y setup.bat (D3, 30-11-2026).

El compose usa la imagen `pgvector/pgvector:pg16`; una base de antes (o un PostgreSQL gestionado sin
la extensión) funciona igual, pero la búsqueda queda en texto completo. Esto solo lo dice: la
activación la hace `python -m app.db.rls` (rol de aplicación) en cada instalación y despliegue.

Imprime una línea `OK …`, `SKIP …` o `WARN …` y sale siempre con 0 (quien llama avisa y sigue).

    python scripts/estado_pgvector.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))


def main() -> int:
    try:
        from sqlalchemy import create_engine, text

        from app.core.config import settings
        url = settings.DATABASE_MIGRATIONS_URL or settings.DATABASE_URL
        if not str(url).startswith("postgresql"):
            print("SKIP sin PostgreSQL (SQLite): el indice de documentos busca por palabras")
            return 0
        with create_engine(url).connect() as c:
            disponible = c.execute(text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")).first()
            activa = c.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")).first()
        if activa:
            print("OK pgvector activo: busqueda hibrida (texto completo + vectores) en el indice de documentos")
        elif disponible:
            print("WARN pgvector disponible pero sin activar: se activa con `python -m app.db.rls`")
        else:
            print("WARN PostgreSQL sin pgvector: el indice de documentos busca por texto completo "
                  "(usa la imagen pgvector/pgvector:pg16, docs/DESPLIEGUE.md)")
    except Exception as exc:  # noqa: BLE001  informativo: nunca para la instalación
        print(f"SKIP no se pudo comprobar pgvector ({type(exc).__name__})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
