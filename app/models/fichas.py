"""Fichas a las que se puede enlazar un documento (PENDIENTE 40, 09-12-2026).

Antes el gestor documental tenía su propia lista fija de 10 entidades (`documentos/enlaces.ENTIDADES`) y la
pantalla solo elegía proyecto y cliente; el resto se enlazaba escribiendo un identificador. Ahora cada modelo
DECLARA que es una ficha enlazable con `__ficha__ = Ficha(...)` y el registro se descubre recorriendo los modelos
(`app/services/documentos/fichas.py`): añadir una ficha es una línea en su modelo, al lado de sus columnas. Es una
superficie de seguridad, así que se declara (como `abac_recursos`); el vigilante
`tests/test_fichas_enlazables_2026_12.py` obliga a decidir para cada modelo con empresa, código y nombre.

- `clave`: el valor de `documentos_enlaces.entidad` (no cambiar: hay enlaces guardados con ella).
- `capacidad`: la que hace falta para buscar fichas de esta clase en el selector y enlazarlas (de alcance de
  empresa: quien la tiene ve la lista de toda la empresa).
- `ruta`: la pantalla que abre la ficha (`{id}` se sustituye); sin ella, el enlace se muestra sin abrir.
- `codigo` / `nombre`: columnas que forman la etiqueta «código · nombre»; si faltan se detectan.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Ficha:
    clave: str
    capacidad: str
    ruta: Optional[str] = None
    codigo: Optional[str] = None
    nombre: Optional[str] = None
