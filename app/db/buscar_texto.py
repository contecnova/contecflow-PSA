"""Búsqueda «contiene» con LIKE sin comodines del usuario (PENDIENTE 55 [A2]).

Antes cada servicio escribía ``columna.ilike(f"%{texto}%")``: no es inyección SQL (el texto va como
parámetro), pero ``%`` y ``_`` del texto buscado eran comodines, así que buscar «_» devolvía todo y un
patrón como ``%_%_%_%…`` obliga a la base de datos a un trabajo de retroceso desproporcionado. Aquí se
escapan ``\\``, ``%`` y ``_`` y se dice a la base de datos cuál es el carácter de escape. Vigilante:
``tests/test_buscar_texto_p55.py`` (que no vuelva a aparecer ``ilike(f"%{``).
"""
from __future__ import annotations

ESCAPE = "\\"


def escapar_like(texto: str) -> str:
    """El texto con ``\\``, ``%`` y ``_`` escapados para un LIKE con ``escape='\\'``."""
    return (texto or "").replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def contiene(columna, texto: str):
    """``columna`` contiene ``texto`` sin distinguir mayúsculas; ``%`` y ``_`` cuentan como texto."""
    return columna.ilike(f"%{escapar_like(texto)}%", escape=ESCAPE)


def termina_en(columna, sufijo: str):
    """``columna`` termina en ``sufijo`` literal (p. ej. el dominio de correo de la demo, 14-12-2026)."""
    return columna.like(f"%{escapar_like(sufijo)}", escape=ESCAPE)


def empieza_por(columna, prefijo: str, *, sin_mayusculas: bool = False):
    """``columna`` empieza por ``prefijo`` literal (``%`` y ``_`` del prefijo no son comodines).

    Medido el 09-12-2026: rutas de carpetas (papelera, ámbitos de auditoría), prefijos de numeración y
    el filtro ``userName sw`` de SCIM usaban ``like(f"{prefijo}%")``: la carpeta «/a_b» arrastraba también
    «/aXb…» y un ``_`` en SCIM casaba con cualquier carácter.
    """
    patron = f"{escapar_like(prefijo)}%"
    return (columna.ilike if sin_mayusculas else columna.like)(patron, escape=ESCAPE)
