"""Enganche: un cambio confirmado en una definición de flujo pone al día su proceso del BPM (migración 227).

Por qué eventos de SQLAlchemy y no llamadas en cada servicio (docs/BPM.md §12.3): medido el
30-11-2026, las definiciones se crean en 115 sitios de 16 ficheros (servicios, plantillas,
bibliotecas, siembras, herramientas del asistente y MCP), sin contar cambios y borrados. Una llamada
en cada uno se olvida en el siguiente que se añada; el evento ve todas las escrituras del ORM vengan
de donde vengan.

- `after_flush`: apunta en la sesión (empresa, tipo, clave del origen) de cada fila nueva, cambiada
  o borrada de los modelos que declara cada adaptador (`app/services/bpm/flujos/adaptadores.py`).
  No consulta la base: la clave sale de los atributos de la fila (la regla de una política apunta a
  su versión y el adaptador la resuelve después).
- `after_commit`: solo entonces (un cambio deshecho no llega al BPM) encola la sincronización de
  cada origen apuntado (`segundo_plano.encolar` con la empresa; sin Redis o si la cola falla, en
  línea en una sesión propia). La sincronización es idempotente (huella): repetirla no crea versiones.
- `after_soft_rollback`: si se deshace la transacción entera, se olvida lo apuntado.

Lo que este enganche no ve (un `UPDATE` masivo por `query().update()`, SQL a mano, una restauración
de copia) lo recoge la reconciliación: al arrancar (`app/main.py::_sincronizar_catalogo_bpm`) y la
tarea diaria `app.worker.bpm_flujos_reconciliar`.

En la suite de pruebas está apagado (`SINCRONIZAR_EN_PRUEBAS`): las pruebas llaman al servicio a
mano o lo encienden explícitamente.
"""
from __future__ import annotations

import logging
import sys

from sqlalchemy import event
from sqlalchemy.orm import Session
from app.core.entorno import en_pruebas

logger = logging.getLogger(__name__)

_CLAVE = "flujos_en_bpm_pendientes"

#: Las pruebas lo encienden para probar el enganche de punta a punta.
SINCRONIZAR_EN_PRUEBAS = False
#: 23-12-2026 (PENDIENTE 160): procesos por lotes (la siembra) que dejan los flujos a la reconciliación. En la siembra
#: `encolar` corre en línea (`ejecutar_sin_cola`) en OTRA conexión mientras la transacción de la siembra sigue abierta
#: con el cerrojo de la cadena de auditoría de la empresa: se esperaba a sí misma hasta el límite de la sentencia
#: (15 min con los tiempos de tareas). La siembra completa los flujos ella misma (`completar_flujos_en_bpm`).
_DIFERIR = False


def diferir_a_la_reconciliacion() -> None:
    """Este proceso no sincroniza los flujos al confirmar: lo hace la reconciliación (o la propia siembra)."""
    global _DIFERIR
    _DIFERIR = True

_VIGILADOS: dict | None = None


def _vigilados() -> dict:
    """{clase: [(tipo, función que da la clave), …]} a partir de los adaptadores (perezoso: modelos cargados)."""
    global _VIGILADOS
    if _VIGILADOS is None:
        # import tardío: ciclo con app.services.bpm.flujos.adaptadores
        from app.services.bpm.flujos.adaptadores import ADAPTADORES
        mapa: dict = {}
        for tipo, adaptador in ADAPTADORES.items():
            for clase, clave in adaptador.modelos().items():
                mapa.setdefault(clase, []).append((tipo, clave))
        _VIGILADOS = mapa
    return _VIGILADOS


def _apuntar(session, flush_context) -> None:
    try:
        vigilados = _vigilados()
        pendientes = None
        cambiados = [o for o in session.dirty if session.is_modified(o, include_collections=False)]
        for obj in (*session.new, *cambiados, *session.deleted):
            reglas = vigilados.get(type(obj))
            if not reglas:
                continue
            org = getattr(obj, "organization_id", None) or (session.info or {}).get("organization_id")
            if not org:
                continue
            for tipo, clave_de in reglas:
                clave = clave_de(obj)
                if clave:
                    if pendientes is None:
                        pendientes = session.info.setdefault(_CLAVE, set())
                    pendientes.add((str(org), tipo, str(clave)))
    except Exception:  # el enganche nunca rompe una escritura; lo recoge la reconciliación
        logger.warning("flujos en BPM: no se pudo apuntar el cambio", exc_info=True)


def _tras_confirmar(session) -> None:
    pendientes = session.info.pop(_CLAVE, None)
    if not pendientes:
        return
    if (en_pruebas() and not SINCRONIZAR_EN_PRUEBAS) or _DIFERIR:
        return
    # import tardío: los tests sustituyen `encolar`
    from app.core.segundo_plano import encolar
    # import tardío: ciclo con app.services.bpm.flujos.registro
    from app.services.bpm.flujos.registro import sincronizar_en_fondo
    for org, tipo, clave in sorted(pendientes):
        try:
            encolar(sincronizar_en_fondo, tipo, clave, _organizacion=org)
        except Exception:  # lo recoge la reconciliación diaria
            logger.warning("flujos en BPM: no se pudo sincronizar %s %s de %s", tipo, clave, org, exc_info=True)


def _tras_deshacer(session, previous_transaction=None) -> None:
    if session.in_transaction():
        return                         # se deshizo un punto de guardado; la transacción sigue
    session.info.pop(_CLAVE, None)


def precargar(desde: str = "app.models") -> bool:
    """Carga los adaptadores fuera de cualquier evento de sesión (22-12-2026). Devuelve si quedaron cargados.

    Sus módulos registran escuchadores globales de sesión (`after_flush`, `do_orm_execute`…). Si se cargan dentro
    de un evento (antes, en el primer `_apuntar`), SQLAlchemy está recorriendo esa misma lista y el proceso falla
    con «deque mutated during iteration» (scripts y workers recién arrancados; la API ya lo tenía todo importado).
    Se llama al final de `app/models/__init__.py`, `app/main.py` y `app/worker.py`. Si hay otro módulo `app.*`
    importándose a medias (p. ej. `app.core.deps` importa los modelos), no se hace: crearía un ciclo; entonces lo
    hace después `app/main.py` o `app/worker.py`.
    """
    if _VIGILADOS is not None:
        return True
    a_medias = [n for n, m in list(sys.modules.items())
                if n.startswith("app.") and n != desde
                and getattr(getattr(m, "__spec__", None), "_initializing", False)]
    if a_medias:
        return False
    _vigilados()
    return True


def registrar() -> None:
    if not event.contains(Session, "after_flush", _apuntar):
        event.listen(Session, "after_flush", _apuntar)
        event.listen(Session, "after_commit", _tras_confirmar)
        event.listen(Session, "after_soft_rollback", _tras_deshacer)
