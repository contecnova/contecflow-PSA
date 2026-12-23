"""Lector único de .xlsx para las importaciones (PENDIENTE 98).

Lo usan la importación desde Excel (`motor.py`) y la de tablas de referencia de las políticas
(`politicas/servicio.py::_filas_de_xlsx`, PENDIENTE 94 D), para que un fichero dañado dé lo mismo en las
dos: 422 `fichero_ilegible`, traducido, y nunca un 500 (`BadZipFile` de openpyxl).
"""
from __future__ import annotations

import io
import zipfile
from itertools import islice
from typing import Any

from app.core.codigos_de_error import error

#: Lo que lanza openpyxl con un fichero que no es un Excel o está roto (zip, partes que faltan, XML).
_ILEGIBLE = (zipfile.BadZipFile, KeyError, ValueError, OSError, EOFError, TypeError, IndexError)


def _vacia(fila) -> bool:
    return all(c is None or (isinstance(c, str) and not c.strip()) for c in fila)


def leer_xlsx(contenido: bytes, tope: int, max_columnas: int, *, saltar_vacias: bool = False) -> list[list[Any]]:
    """Las primeras `tope` filas de la primera hoja, con el valor de cada celda (sin fórmulas: su resultado).

    `saltar_vacias`: las filas sin nada no cuentan para el tope (Excel guarda a veces miles de filas vacías
    con formato: no son «demasiadas filas»).
    """
    return [fila for _, fila in leer_xlsx_numerado(contenido, tope, max_columnas, saltar_vacias=saltar_vacias)]


def leer_xlsx_numerado(contenido: bytes, tope: int, max_columnas: int, *,
                       saltar_vacias: bool = False) -> list[tuple[int, list[Any]]]:
    """Como `leer_xlsx`, con el número de fila de Excel de cada una (el que se enseña en los errores, aunque
    se hayan saltado filas vacías)."""
    # import tardío: openpyxl no se carga al arrancar
    from openpyxl import load_workbook
    # import tardío: openpyxl.utils.exceptions no se carga al arrancar
    from openpyxl.utils.exceptions import InvalidFileException
    try:
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
        try:
            hoja = libro.worksheets[0].iter_rows(values_only=True)
            filas = ((n, list(f[:max_columnas])) for n, f in enumerate(hoja, start=1))
            if saltar_vacias:
                filas = (f for f in filas if not _vacia(f[1]))
            return list(islice(filas, tope))
        finally:
            libro.close()
    except (InvalidFileException, *_ILEGIBLE) as e:
        raise error(422, "fichero_ilegible") from e
