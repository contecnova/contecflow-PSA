"""Indexado incremental por los eventos del gestor documental (contrato de F1: `documentos/eventos.py`).

F1 emite el evento **después de confirmar** su transacción; aquí no hay sesión abierta, así que
solo se encola trabajo (`segundo_plano.encolar`, con ids y la empresa del evento):

| evento | qué hace el índice |
|---|---|
| `version_alta`, `version_estado`, `version_baja`, `documento_restaurado` | indexar el documento (la versión vigente o la última; si no queda ninguna, retirarlo) |
| `documento_purgado` | retirarlo del índice (lo bloqueado se retira sin borrar) |
| `documento_papelera` | nada: la búsqueda ya excluye la papelera (restaurar es inmediato) |
| `documento_movido`, `clasificacion`, `permisos` | refrescar la copia de la clasificación (los permisos se evalúan al buscar, con el predicado de F1) |

Con cola (Redis) va al worker; sin ella se hace en línea, en una sesión propia del trabajo de fondo.
`CONOCIMIENTO_INDEXAR_AL_SUBIR = false` deja el indexado a la tarea periódica `conocimiento-reintentar`
(que recoge `documents.estado_indice = 'pendiente'`, el que pone F1 al subir); retirar del índice
lo purgado se hace siempre. En pruebas no se
indexa en línea salvo que el test lo pida (`INDEXAR_EN_PRUEBAS`): los tests llaman a `atender`.
"""
from __future__ import annotations

import logging
from typing import Optional
from app.core.entorno import en_pruebas
from app.services.conocimiento import ajustes, medios
from app.services.conocimiento.fuentes import documento
from app.services.documentos import eventos
from app.services.documentos.eventos import Evento

logger = logging.getLogger(__name__)

#: Los tests lo encienden para comprobar el enganche de punta a punta.
INDEXAR_EN_PRUEBAS = False

_INDEXAR = {"version_alta", "version_estado", "version_baja", "documento_restaurado"}
_RETIRAR = {"documento_purgado"}
_CLASIFICACION = {"documento_movido", "clasificacion", "permisos"}


def accion_de(evento) -> Optional[str]:
    """`indexar`, `retirar`, `clasificacion` o None (qué hace el índice con este evento)."""
    if evento.tipo in _INDEXAR and evento.documento_id:
        return "indexar"
    if evento.tipo in _RETIRAR and evento.documento_id:
        return "retirar"
    if evento.tipo in _CLASIFICACION and (evento.documento_id or evento.carpeta_id):
        return "clasificacion"
    return None


def atender(db, evento) -> Optional[dict]:
    """Lo que hace el índice con un evento, en una sesión con la empresa del evento. No confirma."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.conocimiento import indice
    org = evento.organization_id
    accion = accion_de(evento)
    if not org or accion is None:
        return None
    if accion == "indexar":
        return indice.indexar(db, org, documento.FUENTE, evento.documento_id)
    if accion == "retirar":
        # F5: sus transcripciones de vídeo o audio (voz: dato personal) se van con él, salvo bloqueo legal.
        medios.al_purgar(db, org, evento.documento_id)
        return indice.retirar(db, org, documento.FUENTE, evento.documento_id)
    ids = [evento.documento_id] if evento.documento_id else documento.de_la_carpeta(db, org, evento.carpeta_id)
    return {"clasificacion": indice.refrescar_clasificacion(db, org, documento.FUENTE, ids)}


def atender_en_fondo(db, tipo: str, documento_id: Optional[str] = None, carpeta_id: Optional[str] = None) -> dict:
    """Encolable (`FUNCIONES_ENCOLABLES`): reconstruye el evento y lo atiende en la empresa del contexto."""
    org = (getattr(db, "info", None) or {}).get("organization_id")
    evento = Evento(tipo, org, documento_id=documento_id, carpeta_id=carpeta_id)
    if accion_de(evento) == "indexar" and not ajustes.booleano(db, "CONOCIMIENTO_INDEXAR_AL_SUBIR", org):
        # Se queda `pendiente` (lo puso F1): lo recoge `conocimiento-reintentar`. Retirar, siempre.
        return {"estado": "diferido"}
    try:
        r = atender(db, evento) or {}
        db.commit()
        return r
    except Exception:
        db.rollback()
        raise


def al_evento(evento) -> None:
    """Suscriptor de `documentos.eventos` (F1). Nunca lanza (F1 también lo protege)."""
    if accion_de(evento) is None or not evento.organization_id:
        return
    if en_pruebas() and not INDEXAR_EN_PRUEBAS:
        return
    # import tardío: los tests sustituyen `encolar`
    from app.core.segundo_plano import encolar
    try:
        encolar(atender_en_fondo, evento.tipo, documento_id=evento.documento_id, carpeta_id=evento.carpeta_id,
                _organizacion=evento.organization_id)
    except Exception:  # lo recoge la tarea periódica (`estado_indice = pendiente`
        logger.warning("conocimiento: no se pudo atender %s de %s", evento.tipo, evento.documento_id, exc_info=True)


# ── F4 (30-11-2026): fuentes de texto (KB, wiki, lecciones, cuaderno) ──────
#
# Sus servicios llaman a `fuente_cambiada(db, fuente, id)` al crear, cambiar, mover a la papelera,
# restaurar o borrar. Se apunta en la sesión y se encola SOLO tras confirmar (`after_commit`): un
# cambio deshecho no llega al índice. Si la cola falla o el evento se pierde, la tarea periódica lo
# recoge igual (`fuentes/_texto.pendientes_por_fecha`: lo cambiado después de indexarse).

_CLAVE = "conocimiento_fuentes_cambiadas"


def _tras_confirmar(session) -> None:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.conocimiento import indice
    cambios = session.info.pop(_CLAVE, None) or set()
    if not cambios:
        return
    if en_pruebas() and not INDEXAR_EN_PRUEBAS:
        return
    # import tardío: los tests sustituyen `encolar`
    from app.core.segundo_plano import encolar
    for org, fuente, fuente_id in sorted(cambios):
        try:
            encolar(indice.indexar_en_fondo, fuente, fuente_id, _organizacion=org)
        except Exception:  # lo recoge `conocimiento-reintentar`
            logger.warning("conocimiento: no se pudo encolar %s %s", fuente, fuente_id, exc_info=True)


def _tras_deshacer(session, previous_transaction=None) -> None:
    if session.in_transaction():
        return                         # se deshizo un punto de guardado; la transacción sigue
    session.info.pop(_CLAVE, None)


def fuente_cambiada(db, fuente: str, fuente_id: Optional[str], org: Optional[str] = None) -> None:
    """Apunta `fuente/fuente_id` para (re)indexar cuando se confirme la transacción. Nunca lanza."""
    try:
        org = org or (getattr(db, "info", None) or {}).get("organization_id")
        if not fuente_id or not org:
            return
        from sqlalchemy import event
        db.info.setdefault(_CLAVE, set()).add((org, fuente, str(fuente_id)))
        if not event.contains(db, "after_commit", _tras_confirmar):
            event.listen(db, "after_commit", _tras_confirmar)
            event.listen(db, "after_soft_rollback", _tras_deshacer)
    except Exception:  # motivo: reindexar es diferido y el barrido periódico recoge lo que falte
        logger.debug("conocimiento: fuente_cambiada %s %s", fuente, fuente_id, exc_info=True)


def registrar() -> None:
    """Se suscribe a los eventos de F1 (idempotente). Lo llaman la API y el worker al cargar."""
    eventos.suscribir(al_evento)
