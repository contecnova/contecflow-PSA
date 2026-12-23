"""Revalidar la pertenencia de las conexiones abiertas (29-11-2026, docs/seguridad/multitenant.md §6.3).

Un WebSocket se autentica una vez, al abrirse. Sin revalidar, quien se queda
sin acceso (desactivado, sacado de la empresa, empresa desactivada) seguía
recibiendo notificaciones, actualizaciones de documentos y del cuaderno, KPIs de
BI o mensajes del chat del portal hasta que colgase. El chat de colaboración ya
lo revalidaba cada 30 s; ahora lo hacen todas con la misma regla:

- `usuario_sigue_dentro(user_id, org)`: la persona existe, está activa y sigue
  perteneciendo a la empresa ACTIVA del canal, y esa empresa está activa;
- `cliente_sigue_dentro(client_id, org)`: lo mismo para un usuario del portal;
- `vigilar(websocket, comprobar)`: cada `SEGUNDOS_ENTRE_REVALIDACIONES` llama a
  `comprobar` y, si falla, cierra el socket con 4403;
- `correr_vigilado(websocket, bucle, comprobar)`: corre el bucle de la conexión
  junto al vigilante y, en cuanto uno acaba, cancela el otro.

Cada comprobación abre su propia sesión corta (contexto de sistema declarado):
la sesión de la conexión es de larga vida y su mapa de identidades conserva la
ficha leída al abrir, así que releer en ella no vería un cambio hecho después.
El superadmin (30-11-2026, §7.5): sigue dentro mientras su elección de la empresa
del canal siga abierta y sin caducar; sin empresa elegida no se mantiene.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Optional
from app.db.contexto_de_tenant import declarar_sistema
from app.models.client_portal import ClientUser
from app.models.user import User
from app.services.acceso_de_superadmin import acceso_vigente_en
from app.services.entrada_service import pertenece, pertenece_a_activa

logger = logging.getLogger(__name__)

#: Cada cuánto se revalida una conexión, aunque esté inactiva (igual que colaboración).
SEGUNDOS_ENTRE_REVALIDACIONES = 30
#: Código de cierre: acceso retirado (el cliente no reintenta en bucle).
CIERRE_SIN_ACCESO = 4403


def comprobar_usuario(db, user_id: Optional[str], org: Optional[str]) -> bool:
    if not user_id:
        return False
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return False
    if getattr(user, "is_superadmin", False):
        # 30-11-2026 (multitenant.md §7.5): el superadmin sigue dentro mientras siga abierta y
        # sin caducar su elección de la empresa del canal (y esta, activa). Sin empresa, fuera:
        # ya no hay conexiones de superadmin sin filtro.
        return bool(org) and acceso_vigente_en(db, user.id, org) and pertenece_a_activa(db, org)
    org = org or user.organization_id
    if not org:
        return False
    return pertenece(db, user, org) and pertenece_a_activa(db, org)


def comprobar_cliente(db, client_id: Optional[str], org: Optional[str]) -> bool:
    if not client_id:
        return False
    cliente = db.get(ClientUser, client_id)
    if cliente is None or not getattr(cliente, "is_active", False):
        return False
    org_del_cliente = getattr(cliente, "organization_id", None)
    if org and org_del_cliente != org:
        return False
    return bool(org_del_cliente) and pertenece_a_activa(db, org_del_cliente)


def _en_sesion_corta(funcion, *args) -> bool:
    # import tardío: los tests sustituyen `SessionLocal`
    from app.db.session import SessionLocal
    with SessionLocal() as db:
        declarar_sistema(db, "ws: revalidar la pertenencia de una conexión abierta")
        try:
            return bool(funcion(db, *args))
        except Exception:
            # Sin poder comprobarlo no se corta: un fallo de la base no echa a todos.
            logger.warning("revalidación de conexión: fallo al comprobar; se mantiene", exc_info=True)
            return True


def usuario_sigue_dentro(user_id: Optional[str], org: Optional[str]) -> bool:
    return _en_sesion_corta(comprobar_usuario, user_id, org)


def cliente_sigue_dentro(client_id: Optional[str], org: Optional[str]) -> bool:
    return _en_sesion_corta(comprobar_cliente, client_id, org)


async def vigilar(websocket, comprobar: Callable[[], Awaitable[bool]],
                  segundos: float = SEGUNDOS_ENTRE_REVALIDACIONES) -> None:
    """Vuelve (tras cerrar el socket) en cuanto `comprobar()` dice que ya no hay acceso."""
    while True:
        await asyncio.sleep(segundos)
        if await comprobar():
            continue
        logger.info("ws: acceso retirado; se cierra la conexión")
        try:
            await websocket.close(code=CIERRE_SIN_ACCESO, reason="Acceso retirado")
        except Exception:  # motivo: cierre/cancelacion de WebSocket; sin consecuencia
            logger.debug("ws: cierre best-effort ignorado", exc_info=True)
        return


async def correr_vigilado(websocket, bucle: Awaitable, comprobar: Callable[[], Awaitable[bool]],
                          segundos: float = SEGUNDOS_ENTRE_REVALIDACIONES) -> None:
    """Corre `bucle` con el vigilante al lado; el primero que acaba cancela al otro."""
    tareas = [asyncio.ensure_future(bucle), asyncio.ensure_future(vigilar(websocket, comprobar, segundos))]
    try:
        hechas, pendientes = await asyncio.wait(tareas, return_when=asyncio.FIRST_COMPLETED)
    except asyncio.CancelledError:
        for t in tareas:
            t.cancel()
        raise
    for t in pendientes:
        t.cancel()
    for t in pendientes:
        try:
            await t
        except (asyncio.CancelledError, Exception):  # motivo: cierre/cancelacion de WebSocket; sin consecuencia
            logger.debug("ws: cancelación best-effort ignorada", exc_info=True)
    for t in hechas:
        exc = t.exception()
        if exc is not None and not _es_desconexion(exc):
            raise exc


def _es_desconexion(exc: BaseException) -> bool:
    """El cliente se fue (`WebSocketDisconnect` de Starlette) o el socket ya estaba cerrado (`RuntimeError`).

    Por el nombre de la clase y no importando Starlette: un servicio no depende de la capa HTTP
    (tests/test_auditoria_2026_11_arquitectura_c2.py, regla 36); el socket lo trae la ruta.
    """
    if isinstance(exc, RuntimeError):
        return True
    return any(c.__name__ == "WebSocketDisconnect" for c in type(exc).__mro__)
