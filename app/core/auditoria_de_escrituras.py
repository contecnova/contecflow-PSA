"""Auditoría común de las escrituras (30-11-2026, inventario GRC/BPM).

Medido en el inventario (docs/INVENTARIO_GRC_BPM.md §3): 55
ficheros de rutas con escrituras no dejaban ni una entrada en el registro de
auditoría (contratos, pipeline, OKR, riesgos, roles personalizados, proveedores
de IA, webhooks, campos personalizados…), y en otros muchos solo algunas
acciones. Añadir `audit_log` a mano en cada una se olvida en la siguiente que
se escriba. Aquí se cierra de forma común:

- Una dependencia de todo el router de la API (`app/main.py::_ROUTER_GUARDS`)
  vigila la sesión de la petición. Tras la ruta (si no lanzó error), si la
  petición **confirmó cambios** en la base y **ningún servicio escribió su
  propia entrada** en `audit_logs`, deja una entrada `API_WRITE` en la cadena
  de la empresa: quién, módulo GRC, plantilla de la ruta, método, parámetros de
  la ruta, IP. Es la misma cadena encadenada y firmada de siempre
  (`app/db/cadena_auditoria.py`).
- «Confirmó cambios» lo dicen los eventos de la sesión (`after_flush` con filas
  nuevas, cambiadas o borradas, y `after_commit`): una consulta por POST, una
  vista previa que no confirma o una ruta que falla no se auditan como cambio.
- «Ya auditada»: cualquier `AuditLog` añadido en esa sesión. Los módulos con
  auditoría propia completa (con su detalle de valores) no duplican.
- Fuera, con su motivo (`SIN_AUDITORIA_COMUN`): lo que tiene principal distinto
  de `User` o su propio registro de cumplimiento, y las marcas personales sin
  valor de evidencia (leídos, presencia, reacciones, disposición del panel).

Nunca rompe la petición: si no puede escribir, lo deja en el log y deshace solo
su entrada. Vigilado por `tests/test_vigilantes_grc_bpm_2026_11_30.py`.
"""
from __future__ import annotations

import logging
import re

from fastapi import Depends
from sqlalchemy import event
from sqlalchemy.orm import Session
from starlette.requests import HTTPConnection

from app.core.antivirus import FicheroBloqueado
from app.db.session import get_db
from app.core.antivirus import auditar_bloqueo
from app.core.grc_catalog import module_for_path
from app.models.enterprise import AuditLog

logger = logging.getLogger(__name__)

ACCION = "API_WRITE"
METODOS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

_VIGILANDO = "_auditoria_comun_vigilando"
_PENDIENTE = "_auditoria_comun_pendiente"
_CONFIRMADO = "_auditoria_comun_confirmado"
_AUDITADO = "_auditoria_comun_auditado"

#: Plantillas de ruta (regex sobre la ruta completa) que no reciben la entrada común, con su motivo.
SIN_AUDITORIA_COMUN: dict[str, str] = {
    r"^/api/v1/auth(/|$)": "acceso a la plataforma: eventos de seguridad propios (security_events, sesiones) y "
                           "la auditoría del login",
    r"^/api/v1/portal(/|$)": "principal del portal (ClientUser): sus servicios auditan con su propio registro",
    r"^/api/v1/supplier-portal(/|$)": "principal del portal del proveedor: auditado en app/services/proveedores/portal.py",
    r"^/api/v1/scim(/|$)": "token de máquina SCIM: el alta y la baja de personas se auditan en user_service",
    r"^/api/v1/collaboration(/|$)": "chat interno: registro de cumplimiento en la auditoría común "
                                    "encadenada (resource `collaboration`, D-15), custodia y eDiscovery",
    r"^/api/v1/client-errors(/|$)": "error de render del navegador: solo log",
    r"^/api/v1/translation(/|$)": "traducción al vuelo: solo caché técnica",
    r"^/api/v1/dashboard-widgets(/|$)|^/api/v1/dashboard/widgets": "disposición personal del panel",
    r"^/api/v1/onboarding/dismiss$": "preferencia de interfaz (ocultar la guía)",
    r"^/api/v1/users/me/(preferences|notification-preferences)$": "preferencias personales de la interfaz y de avisos",
    r"/(read|read-all|mark-all-read)$": "marcas de leído",
    r"/reactions$": "reacciones a mensajes y comentarios: marca personal sin efecto en los datos",
    r"^/api/v1/imputations/timer/(start|pause|resume|cancel)$": "cronómetro; la imputación que crea al pararlo sí se audita",
    r"^/api/v1/ws(/|$)": "WebSocket: canal de avisos en vivo, no escribe datos de negocio",
}
_EXCLUIDAS = [re.compile(p) for p in SIN_AUDITORIA_COMUN]


def excluida(ruta: str) -> bool:
    return any(p.search(ruta or "") for p in _EXCLUIDAS)


# ── Eventos de la sesión ─────────────────────────────────────────────────────

def _tras_flush(session, flush_context) -> None:
    if not session.info.get(_VIGILANDO):
        return
    for obj in (*session.new, *session.dirty, *session.deleted):
        if isinstance(obj, AuditLog):
            session.info[_AUDITADO] = True
        elif obj in session.dirty and not session.is_modified(obj, include_collections=False):
            # 01-12-2026 (prueba general): `dirty` incluye toda fila a la que se asignó algo, aunque
            # sea el mismo valor (PATCH de `require_mfa` a False que ya era False). Sin cambio neto
            # no hay escritura que auditar; antes salía una entrada `API_WRITE` de un no-cambio.
            continue
        else:
            session.info[_PENDIENTE] = True


def _tras_confirmar(session) -> None:
    if session.info.pop(_PENDIENTE, None):
        session.info[_CONFIRMADO] = True


def _tras_deshacer(session, previous_transaction=None) -> None:
    if session.in_transaction():
        return                         # se deshizo un punto de guardado; la transacción sigue
    session.info.pop(_PENDIENTE, None)


def registrar_eventos() -> None:
    if not event.contains(Session, "after_flush", _tras_flush):
        event.listen(Session, "after_flush", _tras_flush)
        event.listen(Session, "after_commit", _tras_confirmar)
        event.listen(Session, "after_soft_rollback", _tras_deshacer)


registrar_eventos()


# ── Dependencia del router ───────────────────────────────────────────────────

def _limpiar(db: Session) -> None:
    for clave in (_VIGILANDO, _PENDIENTE, _CONFIRMADO, _AUDITADO):
        db.info.pop(clave, None)


def _plantilla(request: HTTPConnection) -> str:
    ruta = request.scope.get("route")
    return getattr(ruta, "path", None) or request.url.path


def _escribir(request: HTTPConnection, db: Session) -> None:
    if not db.info.get(_CONFIRMADO) or db.info.get(_AUDITADO):
        return
    plantilla = _plantilla(request)
    if excluida(plantilla) or excluida(request.url.path):
        return
    usuario = db.info.get("current_user")
    if usuario is None:
        return                         # sin persona (webhook firmado, público): audita su servicio
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    parametros = {k: str(v)[:120] for k, v in (request.path_params or {}).items()}
    recurso_id = next(iter(parametros.values()), None)
    cliente = request.client
    org = db.info.get("organization_id") or getattr(usuario, "organization_id", None)
    audit_log(db, usuario, ACCION, module_for_path(request.url.path) or "api", recurso_id,
              f"{request.scope.get('method', '')} {plantilla}"[:255],
              metadata={"metodo": request.scope.get("method"), "ruta": plantilla[:500], "parametros": parametros},
              ip_address=cliente.host if cliente else None,
              user_agent=(request.headers.get("user-agent") or "")[:500] or None,
              organization_id=org, action_literal=True)
    db.commit()


def _auditar_bloqueo_del_antivirus(request: HTTPConnection, db: Session, exc: FicheroBloqueado) -> None:
    """PENDIENTE 121: una subida que el antivirus no deja pasar queda en la cadena (`UPLOAD_BLOCKED`).

    Se deshace lo que la ruta tuviera a medias (no se guarda nada de esa subida) y se confirma solo la
    entrada de auditoría. Nunca cambia la respuesta: si no se puede escribir, queda en el log.
    """
    try:
        db.rollback()
        cliente = request.client
        if auditar_bloqueo(db, exc, ruta=_plantilla(request), ip=cliente.host if cliente else None,
                           agente=(request.headers.get("user-agent") or "")[:500] or None):
            db.commit()
    except Exception:
        logger.warning("antivirus: no se pudo auditar el bloqueo en %s", request.url.path, exc_info=True)
        try:
            db.rollback()
        except Exception:  # motivo: la sesión ya se da por perdida; el fallo de auditar va arriba en warning
            logger.debug("antivirus: rollback fallido", exc_info=True)


def auditar_escrituras(request: HTTPConnection, db: Session = Depends(get_db)):
    """Dependencia de `_ROUTER_GUARDS`: entrada común si la petición cambió datos sin auditarlos."""
    if request.scope.get("type") != "http" or request.scope.get("method") not in METODOS:
        yield
        return
    _limpiar(db)
    db.info[_VIGILANDO] = True
    try:
        try:
            yield
        except FicheroBloqueado as exc:
            _auditar_bloqueo_del_antivirus(request, db, exc)
            raise
        try:
            _escribir(request, db)
        except Exception:  # la auditoría común no tumba una petición que ya hizo su trabajo
            logger.warning("auditoría común: no se pudo registrar %s %s", request.scope.get("method"),
                           request.url.path, exc_info=True)
            try:
                db.rollback()
            except Exception:  # motivo: la sesión ya se da por perdida; el fallo de auditar va arriba en warning
                logger.debug("auditoría común: rollback fallido", exc_info=True)
    finally:
        _limpiar(db)
