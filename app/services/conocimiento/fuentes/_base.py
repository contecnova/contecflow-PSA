"""Lo común a los adaptadores de fuentes del índice (D8): el `Origen` y la marca `EN_PAPELERA`.

Vivían en `fuentes/__init__.py`, que carga los adaptadores, y los adaptadores los importaban de allí:
el paquete los cargaba dentro de una función para no cerrar el ciclo (auditoría 2026-11 de arquitectura,
#43; 01-12-2026). Aquí no dependen de ningún adaptador y todos los importan arriba.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from app.services.conocimiento.extraer import Extraccion

#: Marca de `cargar`: la fuente existe pero está en la papelera (el índice no se toca).
EN_PAPELERA = object()


@dataclass
class Origen:
    fuente: str
    fuente_id: str
    titulo: str
    clasificacion: str
    extraer: Callable[[], Extraccion]           # se llama solo si hace falta reindexar
    version_id: Optional[str] = None
    version_num: Optional[int] = None
    huella: Optional[str] = None                # del fichero o del texto: si no cambia, no se reindexa
    idioma: Optional[str] = None
