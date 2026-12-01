"""Comprueba que la base de datos tiene el esquema de los modelos (18-11-2026).

Lo ejecutan setup.bat y setup.sh después de `alembic upgrade head`.

Por qué: `alembic_version` puede decir «head» sin que las revisiones se hayan
ejecutado (un `alembic stamp` a mano o sobre otra base, una copia de la base
de otra máquina…). Entonces `upgrade head` no hace nada y la aplicación
arranca y falla con 500 («no such column») al primer uso. Pasó con la 183:
la base marcaba 183 y no tenía `clients.phone` ni `client_contacts.portal_user_id`.

Compara tablas y columnas de `Base.metadata` con las de la base. Si falta
algo, lo lista, dice qué hacer y sale con código 1 para que el setup se pare.
No repara nada por su cuenta: añadir columnas a mano se saltaría los datos
que preparan las migraciones (rellenos, correlaciones), que es lo que ocultaba
el antiguo `app.db.migrate`.

Uso: python scripts/comprobar_esquema.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def faltantes() -> tuple[list[str], dict[str, list[str]]]:
    import sqlalchemy as sa

    import app.models  # noqa: F401  registra todos los modelos
    from app.db.base import Base
    from app.db.session import engine

    insp = sa.inspect(engine)
    en_bd = set(insp.get_table_names())
    tablas, columnas = [], {}
    for nombre, tabla in sorted(Base.metadata.tables.items()):
        if nombre not in en_bd:
            tablas.append(nombre)
            continue
        hay = {c["name"] for c in insp.get_columns(nombre)}
        sin = [c.name for c in tabla.columns if c.name not in hay]
        if sin:
            columnas[nombre] = sin
    return tablas, columnas


def empresa_nulable() -> list[str]:
    """Tablas donde el modelo exige `organization_id` (migración 208) y la base lo admite vacío.

    24-11-2026: una base marcada en la 208 sin haberla ejecutado aceptaría filas
    sin empresa que el modelo ya no contempla (y nadie vería).
    """
    import sqlalchemy as sa

    import app.models  # noqa: F401
    from app.db.base import Base
    from app.db.session import engine

    insp = sa.inspect(engine)
    en_bd = set(insp.get_table_names())
    salida = []
    for nombre, tabla in sorted(Base.metadata.tables.items()):
        if nombre not in en_bd or "organization_id" not in tabla.c or tabla.c.organization_id.nullable:
            continue
        col = {c["name"]: c for c in insp.get_columns(nombre)}.get("organization_id")
        if col is not None and col.get("nullable"):
            salida.append(nombre)
    return salida


def sin_migracion(tablas: list[str], columnas: dict[str, list[str]]) -> list[str]:
    """Lo que falta y ninguna migración menciona: el modelo cambió y falta escribir su migración.

    30-11-2026: el mensaje decía siempre «la versión se marcó sin ejecutar las migraciones», también
    cuando la base estaba bien y lo que pasaba era que el código (a medio hacer) añadía una tabla o
    columna sin migración. Entonces el consejo de hacer `stamp` era dañino.
    """
    import glob
    textos = []
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for f in glob.glob(os.path.join(raiz, "alembic", "versions", "*.py")):
        try:
            with open(f, encoding="utf-8") as h:
                textos.append(h.read())
        except OSError:
            continue
    todo = "\n".join(textos)
    falta = [t for t in tablas if f'"{t}"' not in todo and f"'{t}'" not in todo]
    for t, cs in columnas.items():
        falta += [f"{t}.{c}" for c in cs if f'"{c}"' not in todo and f"'{c}'" not in todo]
    return falta


def main() -> int:
    tablas, columnas = faltantes()
    sin_empresa = empresa_nulable() if not tablas and not columnas else []
    if not tablas and not columnas and not sin_empresa:
        print("[OK] Esquema completo: la base tiene todas las tablas y columnas de los modelos")
        return 0
    if sin_empresa:
        print(f"[ERROR] {len(sin_empresa)} tablas admiten organization_id vacio y el modelo lo exige "
              f"(p. ej. {', '.join(sin_empresa[:5])}): la migracion 208_empresa_obligatoria_y_portal no se aplico.")
    print("[ERROR] La base NO tiene el esquema de los modelos aunque Alembic diga que esta al dia.")
    for t in tablas:
        print(f"[ERROR]   falta la tabla {t}")
    for t, cs in columnas.items():
        print(f"[ERROR]   faltan columnas en {t}: {', '.join(cs)}")
    nuevas = sin_migracion(tablas, columnas)
    if nuevas:
        print(f"[ERROR] Ninguna migracion crea: {', '.join(nuevas)}.")
        print("[ERROR] El codigo tiene cambios de modelo sin su migracion (trabajo a medio hacer).")
        print("[ERROR] La base esta bien: NO hagas stamp. Falta escribir la migracion; cuando exista,")
        print("[ERROR] vuelve a ejecutar el setup.")
        return 1
    print("[ERROR] La version de Alembic se marco sin ejecutar las migraciones.")
    print("[ERROR] Haz copia de la base, vuelve a la ultima revision que si se aplico")
    print("[ERROR] (python -m alembic stamp <revision>) y ejecuta python -m alembic upgrade head.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
