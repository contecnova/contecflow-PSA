"""Vista previa en tabla de hojas de cálculo (15-12-2026, docs/DOCUMENTOS.md §27.9).

Las primeras filas de cada hoja de un `.xlsx`/`.xlsm` (openpyxl, solo lectura y valores calculados) o de un `.csv`,
para la ficha del documento. Límites en `DOCUMENTOS_VISTA_TABLA_FILAS` y `DOCUMENTOS_VISTA_TABLA_COLUMNAS`. El `.xls`
antiguo no se lee (devuelve None: «sin vista previa»).
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, time
from typing import Optional

EXT_LIBRO = ("xlsx", "xlsm")
MAX_HOJAS = 20


def _celda(v) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M") if (v.hour or v.minute) else v.date().isoformat()
    if isinstance(v, (date, time)):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _recortar(filas: list, max_cols: int) -> list:
    filas = [[_celda(c) for c in f[:max_cols]] for f in filas]
    while filas and not any(c not in (None, "") for c in filas[-1]):
        filas.pop()
    ancho = max((max((i + 1 for i, c in enumerate(f) if c not in (None, "")), default=0) for f in filas), default=0)
    return [f[:ancho] + [None] * (ancho - len(f[:ancho])) for f in filas]


def _libro(raw: bytes, max_filas: int, max_cols: int) -> list[dict]:
    # import tardío: openpyxl no se carga al arrancar
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        hojas = []
        for ws in wb.worksheets[:MAX_HOJAS]:
            filas = []
            mas = False
            for i, fila in enumerate(ws.iter_rows(values_only=True)):
                if i >= max_filas:
                    mas = True
                    break
                filas.append(list(fila))
            hojas.append({"nombre": ws.title, "filas": _recortar(filas, max_cols), "recortada": mas})
        return hojas
    finally:
        wb.close()


def _csv(raw: bytes, max_filas: int, max_cols: int) -> list[dict]:
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            texto = raw.decode(cod)
            break
        except UnicodeDecodeError:
            continue
    muestra = texto[:4096]
    try:
        dialecto = csv.Sniffer().sniff(muestra, delimiters=";,\t|")
    except csv.Error:
        dialecto = csv.excel
    filas, mas = [], False
    for i, fila in enumerate(csv.reader(io.StringIO(texto), dialecto)):
        if i >= max_filas:
            mas = True
            break
        filas.append(fila)
    return [{"nombre": "", "filas": _recortar(filas, max_cols), "recortada": mas}]


def leer(raw: bytes, nombre: str, max_filas: int, max_cols: int) -> Optional[list[dict]]:
    """Hojas con sus primeras filas, o None si el formato no se previsualiza."""
    ext = (nombre or "").rsplit(".", 1)[-1].lower()
    if ext in EXT_LIBRO:
        return _libro(raw, max_filas, max_cols)
    if ext == "csv":
        return _csv(raw, max_filas, max_cols)
    return None
