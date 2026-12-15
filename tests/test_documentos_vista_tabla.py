"""Vista previa en tabla de Excel y CSV (15-12-2026, docs/DOCUMENTOS.md §27.9)."""
from __future__ import annotations

import io

from app.services.documentos import vista_tabla


def _xlsx() -> bytes:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Plan"
    ws.append(["Tarea", "Horas", None])
    for i in range(5):
        ws.append([f"T{i}", 1.0 * i, None])
    wb.create_sheet("Vacía")
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def test_libro_con_hojas_limite_de_filas_y_columnas_vacias_fuera():
    hojas = vista_tabla.leer(_xlsx(), "plan.xlsx", max_filas=3, max_cols=50)
    assert [h["nombre"] for h in hojas] == ["Plan", "Vacía"]
    assert hojas[0]["filas"] == [["Tarea", "Horas"], ["T0", "0"], ["T1", "1"]] and hojas[0]["recortada"]
    assert hojas[1]["filas"] == []


def test_csv_con_punto_y_coma_y_tildes_y_formato_no_soportado():
    hojas = vista_tabla.leer("Año;Coste\n2026;1.234,5\n".encode("cp1252"), "c.csv", max_filas=10, max_cols=10)
    assert hojas[0]["filas"] == [["Año", "Coste"], ["2026", "1.234,5"]] and not hojas[0]["recortada"]
    assert vista_tabla.leer(b"x", "viejo.xls", 10, 10) is None
