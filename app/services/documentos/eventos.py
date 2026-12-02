"""Puntos de enganche del gestor documental para el índice de conocimiento (F2).

Contrato (docs/DOCUMENTOS.md §8): quien quiera enterarse de los cambios de un documento se
suscribe con `suscribir(funcion)`; la función recibe un `Evento` **después de confirmar** la
transacción (nunca ve un cambio que luego se deshace) y en la misma hebra. Un fallo del
suscriptor se registra y no rompe nada: el índice se pone al día con la tarea de reintento de F2,
que mira `documents.estado_indice = 'pendiente'`.

Tipos de evento:

| tipo | cuándo |
|---|---|
| `version_alta` | se sube una versión (estado inicial incluido) |
| `version_estado` | una versión cambia de estado (vigente, obsoleta, borrador, en aprobación) |
| `version_baja` | se borra una versión (purga del documento) |
| `documento_papelera` / `documento_restaurado` / `documento_purgado` | papelera |
| `documento_movido` | cambia de carpeta (cambia su ruta de permisos) |
| `permisos` | cambian las concesiones de un documento o de una carpeta (`carpeta_id`) |
| `clasificacion` | cambia la clasificación de un documento o de una carpeta |

Nada de esto llama a la IA ni encola trabajo: eso es de F2.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Optional

from sqlalchemy import event

logger = logging.getLogger(__name__)

TIPOS = ("version_alta", "version_estado", "version_baja", "documento_papelera", "documento_restaurado",
         "documento_purgado", "documento_movido", "permisos", "clasificacion")

_CLAVE = "documentos_eventos"


@dataclass(frozen=True)
class Evento:
    tipo: str
    organization_id: Optional[str]
    documento_id: Optional[str] = None
    version_id: Optional[str] = None
    carpeta_id: Optional[str] = None
    datos: dict = field(default_factory=dict)


_SUSCRIPTORES: list[Callable[[Evento], None]] = []


def suscribir(funcion: Callable[[Evento], None]) -> Callable[[Evento], None]:
    """Registra `funcion` (idempotente). Se puede usar como decorador."""
    if funcion not in _SUSCRIPTORES:
        _SUSCRIPTORES.append(funcion)
    return funcion


def anular(funcion: Callable[[Evento], None]) -> None:
    if funcion in _SUSCRIPTORES:
        _SUSCRIPTORES.remove(funcion)


def emitir(db, tipo: str, org, *, documento_id=None, version_id=None, carpeta_id=None, **datos) -> None:
    """Deja el evento pendiente en la sesión; sale al confirmar y se olvida si se deshace."""
    if tipo not in TIPOS:
        from app.core.codigos_de_error import ErrorConCodigo
        raise ErrorConCodigo("valor_no_valido", detail=f"evento desconocido: {tipo}", valor=tipo)  # contrato interno
    pendientes = db.info.setdefault(_CLAVE, [])
    pendientes.append(Evento(tipo, org, documento_id, version_id, carpeta_id, dict(datos)))
    if not db.info.get(_CLAVE + "_oyente"):
        db.info[_CLAVE + "_oyente"] = True
        event.listen(db, "after_commit", _despachar)
        event.listen(db, "after_rollback", _olvidar)


def _olvidar(sesion) -> None:
    sesion.info.pop(_CLAVE, None)


def _despachar(sesion) -> None:
    pendientes = sesion.info.pop(_CLAVE, None) or []
    for ev in pendientes:
        for funcion in list(_SUSCRIPTORES):
            try:
                funcion(ev)
            except Exception:
                logger.warning("documentos: el suscriptor %r falló con %s", funcion, ev.tipo, exc_info=True)


def marcar_para_indexar(doc) -> None:
    """El documento tiene algo nuevo que indexar (F2 lo recoge aunque nadie esté suscrito)."""
    doc.estado_indice = "pendiente"
