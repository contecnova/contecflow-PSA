"""Fuentes del índice común (D8): un adaptador por fuente, todos con la misma forma.

- `documento` (gestor documental, F1/F2).
- F4 (30-11-2026): `kb` (artículos del Service Desk, la ÚNICA base: la de IA se fusionó en ella),
  `wiki` (páginas de los espacios visibles), `leccion` (`lecciones.predicado_visibles`) y `cuaderno`
  (solo las páginas de los cuadernos cuyo dueño activó «incluir en el índice», y solo para quien ya
  las puede leer: dueño y compartidos). Chats y adjuntos no entran (D8).
- F5 (30-11-2026): `portal_documento` (lo publicado al portal de clientes, solo para el portal) y
  `alcance["cliente_portal"]`: el usuario del portal, con el que la wiki y los documentos del portal
  acotan a lo que ESE cliente ya ve (la KB, con `solo_publico`). Vídeo y audio del gestor entran por
  su transcripción (`medios.py`), con segundos.

Cada adaptador expone:

- `FUENTE`: el nombre (columna `conocimiento_fragmentos.fuente`).
- `cargar(db, org, fuente_id)` → `Origen`, `EN_PAPELERA` (no se toca el índice) o `None` (ya no
  existe: se retira del índice).
- `filtro(db, user, F, mapa, alcance)` → `(Modelo, unión, predicado)`: el predicado SQL de lo que
  `user` puede LEER, el MISMO que la pantalla. La búsqueda lo aplica ANTES de ordenar por similitud.
  `user=None` es un lector sin sesión de personal (portal de clientes o un trabajo de sistema): solo
  la KB responde (lo publicado y, con `alcance["solo_publico"]`, lo público); el resto, nada.
  `alcance` (dict, opcional): `solo_publico`, `solo_publicado` (los acota la KB), `cliente_portal` (F5).
- `clasificaciones(db, user, ids, mapa)` → `{fuente_id: clasificación efectiva}` (D6).
- `al_indexar(db, org, fuente_id, estado)`: deja el estado en la fuente (p. ej. `documents.estado_indice`).
- `pendientes(db, org, limite)` → ids sin indexar (primera vez o marcados «pendiente»).
- `enlace(fuente_id, pagina)` → ruta de la pantalla para abrir la cita.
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


def adaptadores() -> dict:
    from app.services.conocimiento.fuentes import cuaderno, documento, kb, leccion, portal_documento, wiki
    return {m.FUENTE: m for m in (documento, kb, wiki, leccion, cuaderno, portal_documento)}


def de(fuente: str):
    try:
        return adaptadores()[fuente]
    except KeyError:
        from app.core.codigos_de_error import error
        raise error(422, "conocimiento_fuente_no_valida", fuente=fuente, validas=", ".join(adaptadores()))
