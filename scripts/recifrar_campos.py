"""Pasa los campos cifrados al llavero propio `FIELD_ENCRYPTION_KEYS` (PENDIENTE 140, 22-12-2026).

Antes de FIELD_ENCRYPTION_KEYS los campos se cifraban con una clave derivada de SECRET_KEY: quien tuviera SECRET_KEY
(firma de sesiones, en cada proceso y en más sitios) tenía también los secretos guardados. Con el llavero, lo nuevo se
cifra con él (`v3:`); lo anterior se sigue leyendo, y este script lo recifra con la rotación de siempre
(`key_management._rotate_integration_secrets`: las columnas cifradas registradas, de todas las empresas; lo que no se
puede descifrar se deja intacto y se avisa).

Uso (con DATABASE_URL de la base a tratar; nunca en la del .env sin saberlo):
    python scripts/recifrar_campos.py               # cuenta lo que falta, sin tocar nada
    python scripts/recifrar_campos.py --aplicar     # recifra y confirma

Después de aplicarlo y comprobar que la cuenta queda a 0, SECRET_KEY ya no descifra nada de lo guardado.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def contar(db) -> dict:
    from app.core.encryption import necesita_recifrar
    from app.services.key_management import _secretos_a_recifrar, _todas_las_empresas
    cuenta: dict = {}
    for spec in _secretos_a_recifrar():
        consulta = db.query(spec.modelo)
        if spec.filtro is not None:
            consulta = spec.filtro(consulta)
        for fila in _todas_las_empresas(db, consulta):
            for campo in spec.campos:
                # Valor tal cual está en la base (sin descifrar): el atributo del modelo es el criptograma.
                if necesita_recifrar(getattr(fila, campo, None)):
                    clave = f"{spec.modelo.__name__}.{campo}"
                    cuenta[clave] = cuenta.get(clave, 0) + 1
    return cuenta


def _columnas_texto_cifrado() -> list:
    """(tabla, columna) de las columnas `TextoCifrado`: el ORM las lee ya descifradas, se tratan en crudo."""
    import app.models  # noqa: F401  registra los modelos
    from app.db.base import Base
    from app.db.texto_cifrado import TextoCifrado
    return [(t.name, c.name) for t in Base.metadata.sorted_tables for c in t.columns if isinstance(c.type, TextoCifrado)]


def contar_texto_cifrado(db) -> dict:
    from sqlalchemy import text
    from app.core.encryption import necesita_recifrar
    cuenta = {}
    for tabla, columna in _columnas_texto_cifrado():
        sql = f'SELECT "{columna}" FROM "{tabla}" WHERE "{columna}" IS NOT NULL'  # noqa: S608  nombres de los modelos
        n = sum(1 for (v,) in db.execute(text(sql)) if necesita_recifrar(v))
        if n:
            cuenta[f"{tabla}.{columna}"] = n
    return cuenta


def recifrar_texto_cifrado(db) -> int:
    from sqlalchemy import text
    from app.core.encryption import decrypt_value, encrypt_value, necesita_recifrar
    cambiados = 0
    for tabla, columna in _columnas_texto_cifrado():
        sql = f'SELECT id, "{columna}" FROM "{tabla}" WHERE "{columna}" IS NOT NULL'  # noqa: S608  nombres de los modelos
        filas = db.execute(text(sql)).all()
        for ident, valor in filas:
            if not necesita_recifrar(valor):
                continue
            plano = decrypt_value(valor)
            if not plano:      # ilegible: nunca se toca (un criptograma de un criptograma sería irrecuperable)
                print(f"aviso: {tabla}.{columna} de una fila no se puede descifrar; se deja intacto")
                continue
            actualizar = f'UPDATE "{tabla}" SET "{columna}" = :v WHERE id = :i'  # noqa: S608  nombres de los modelos
            db.execute(text(actualizar), {"v": encrypt_value(plano), "i": ident})
            cambiados += 1
    return cambiados


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--aplicar", action="store_true", help="recifrar y confirmar (sin esto solo cuenta)")
    args = parser.parse_args(argv)
    from app.core.encryption import claves_de_campo
    if not claves_de_campo():
        print("FIELD_ENCRYPTION_KEYS vacío: no hay llavero al que pasar. Defínelo (setup lo genera) y repite.")
        return 2
    from app.db.contexto_de_tenant import declarar_sistema
    from app.db.session import SessionLocal
    db = SessionLocal()
    declarar_sistema(db, "recifrado de campos al llavero propio (PENDIENTE 140)")
    try:
        antes = {**contar(db), **contar_texto_cifrado(db)}
        print(f"por recifrar: {sum(antes.values())} {antes or ''}".strip())
        if not args.aplicar or not antes:
            return 0
        from app.services.key_management import _rotate_integration_secrets
        cambiados = _rotate_integration_secrets(db) + recifrar_texto_cifrado(db)
        db.commit()
        despues = {**contar(db), **contar_texto_cifrado(db)}
        print(f"recifrados: {cambiados}; quedan: {sum(despues.values())} {despues or ''}".strip())
        return 0 if not despues else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
