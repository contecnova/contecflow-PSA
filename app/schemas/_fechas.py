"""Fechas opcionales de los cuerpos de petición (16-12-2026, PENDIENTE 82).

Un campo de fecha vacío de un formulario llega como `""`. En un dato opcional eso es «sin fecha», no un error: antes
no se podía crear un contrato, un entregable, una épica, un riesgo ni una formación sin rellenarla («Fecha no válida»).
En una edición, vacía la borra. Un texto que no es una fecha sigue siendo un error.
"""
from datetime import date, datetime
from typing import Annotated, Any, Optional

from pydantic import BeforeValidator


def _vacia_es_ninguna(valor: Any) -> Any:
    return None if isinstance(valor, str) and not valor.strip() else valor


FechaOpcional = Annotated[Optional[date], BeforeValidator(_vacia_es_ninguna)]
MomentoOpcional = Annotated[Optional[datetime], BeforeValidator(_vacia_es_ninguna)]
