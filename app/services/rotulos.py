"""Tablas código → etiqueta que se pintan al leerlas, en el idioma de la petición (12d, 01-12-2026).

`Rotulos(prefijo, códigos)` se lee como el diccionario de antes y pinta con `rotulo`; `etiqueta_de_metrica`,
`etiqueta_de_mes` y `etiqueta_de_codigo` son los rótulos sueltos de las métricas. Las claves y sus textos
están en `textos_de_salida_etiquetas.py` (solo datos). Vivían allí, e importaban `textos_de_salida` dentro
de cada función porque `textos_de_salida` importa ese bloque: ciclo escondido (auditoría 2026-11 de
arquitectura, #43).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Iterable, Optional

from app.services.textos_de_salida import rotulo, texto


class Rotulos(Mapping):
    """Tabla código → etiqueta del catálogo que se pinta al leerla (idioma de la petición).

    Sustituye a los diccionarios `{código: "Etiqueta en castellano"}`: se lee igual
    (`tabla.get(codigo, defecto)`, `tabla[codigo]`, `codigo in tabla`, recorrerla). Con
    `idioma`, en ese idioma (`tabla.en(idioma)`), para quien escribe a otra persona.
    """

    def __init__(self, prefijo: str, codigos: Iterable[str], idioma: Optional[str] = None):
        self.prefijo = prefijo
        self.codigos = tuple(codigos)
        self.idioma = idioma

    def en(self, idioma: Optional[str]) -> "Rotulos":
        return Rotulos(self.prefijo, self.codigos, idioma)

    def __getitem__(self, codigo):
        codigo = getattr(codigo, "value", codigo)
        if codigo not in self.codigos:
            raise KeyError(codigo)
        return rotulo(self.prefijo, codigo, self.idioma)

    def __iter__(self):
        return iter(self.codigos)

    def __len__(self) -> int:
        return len(self.codigos)

    def __contains__(self, codigo) -> bool:
        return getattr(codigo, "value", codigo) in self.codigos


def etiqueta_de_metrica(clave: str, **params) -> str:
    """Rótulo suelto de una métrica (`etiqueta.metrica.<clave>`) en el idioma de la petición."""
    return texto(f"etiqueta.metrica.{clave}", **params)


def etiqueta_de_mes(d) -> str:
    """«Ene 2024» / «Jan 2024» / «2024年1月»: el mes de una fecha en el idioma de la petición.

    01-12-2026 (cierre del 12d): había tres copias con las abreviaturas castellanas fijas
    (`analytics_service.month_label`, `metrics/costs.py`, `metrics/hours.py`)."""
    if not hasattr(d, "month"):
        return str(d)
    return texto("etiqueta.mes_y_anio", mes=texto(f"etiqueta.mes_corto.{d.month}"), anio=d.year)


def etiqueta_de_codigo(prefijo: str, codigo, vacio: str = "sin_estado") -> str:
    """Rótulo de un código (`<prefijo>.<código>`); sin código, el rótulo suelto `vacio`.

    Un código que no está en el catálogo (dato que escribe la empresa) sale tal cual."""
    codigo = getattr(codigo, "value", codigo)
    if codigo in (None, ""):
        return etiqueta_de_metrica(vacio)
    return rotulo(prefijo, codigo)
