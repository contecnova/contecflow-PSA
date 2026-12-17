"""Integraciones y webhooks de colaboración: alta, baja y entrega entrante.

Auditoría 2026-08 (hallazgo 22). Estas operaciones vivían en
`endpoints/collaboration/bots.py` con **11 puntos de acceso directo a base**.

Y un valor que estaba en duro y la regla de «no hardcodear nada» no permite
dejar: el tope de peticiones de un webhook entrante —120 por minuto— estaba
escrito en el endpoint. Es el caudal que un sistema externo puede empujar dentro
de un canal, así que quien despliega tiene que poder ajustarlo sin tocar código:
ahora es `COLLAB_WEBHOOK_INCOMING_PER_MIN`.

D-17 (01-12-2026, migración 251): los webhooks del chat son filas del registro común de webhooks
entrantes (`WebhookEntrante` con `destino = "canal_chat"`, mismos ids) y cada llamada, una recepción
común con auditoría en `audit_logs` y reintento si la publicación falla
(`app.services.webhooks_entrantes`). La huella del token sale de `webhooks_entrantes.firma.huella`.
"""
from __future__ import annotations

import secrets

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.collaboration import (
    CollaborationBotApp,
    CollaborationChannel,
    CollaborationIntegration,
)
from app.models.webhooks_entrantes import DESTINO_CANAL_CHAT, WebhookEntrante
from app.services.collaboration import audit_log
from app.services.collaboration._permissions import _org
from app.services.traffic_control_service import consume_quota
from app.core.codigos_de_error import error

#: Ventana del tope del webhook entrante, en segundos.
VENTANA_DE_CUOTA_SEGUNDOS = 60

#: Longitud en bytes del secreto de un webhook. 32 bytes en base64url dan 43
#: caracteres: es el secreto con el que un sistema externo se autentica para
#: escribir en un canal, así que no puede ser corto.
BYTES_DE_SECRETO = 32

#: El bot con el que se firman los mensajes que entran por webhook. Si la
#: organización no lo tiene sembrado, el mensaje entra sin bot en vez de fallar.
HANDLE_DEL_BOT_PUENTE = "bridge"

#: Lo que se publica cuando el sistema externo no manda texto. Mejor un mensaje
#: visible y vacío que un mensaje en blanco que parezca un fallo de la interfaz.
TEXTO_SI_VIENE_VACIO = "(sin contenido)"


# ── Bots ────────────────────────────────────────────────────────────────────

def list_bots(db: Session, user) -> list[CollaborationBotApp]:
    return (
        db.query(CollaborationBotApp)
        .filter(CollaborationBotApp.organization_id == _org(user))
        .all()
    )


# ── Integraciones ───────────────────────────────────────────────────────────

def list_integrations(db: Session, user) -> list[CollaborationIntegration]:
    return (
        db.query(CollaborationIntegration)
        .filter(CollaborationIntegration.organization_id == _org(user))
        .all()
    )


def create_integration(db: Session, user, *, kind: str, name: str, config: dict | None) -> CollaborationIntegration:
    from app.services.collaboration.workspaces import get_or_create_workspace

    ws = get_or_create_workspace(db, user)
    fila = CollaborationIntegration(
        organization_id=_org(user), workspace_id=ws.id,
        kind=kind, name=name, config=config or {}, created_by=user.id,
    )
    db.add(fila)
    db.commit()
    return fila


def _integracion_propia(db: Session, user, integration_id: str) -> CollaborationIntegration:
    fila = (
        db.query(CollaborationIntegration)
        .filter(
            CollaborationIntegration.id == integration_id,
            CollaborationIntegration.organization_id == _org(user),
        )
        .first()
    )
    if not fila:
        raise error(404, "no_encontrado", detail="Integración no encontrada", que="integracion")
    return fila


def _cambiar(db: Session, user, fila, cambios: dict, entidad: str) -> None:
    """Aplica los cambios y deja antes y después en la auditoría."""
    antes = {k: getattr(fila, k) for k in cambios}
    if cambios == antes:
        return
    for k, v in cambios.items():
        setattr(fila, k, v)
    audit_log.write(db, organization_id=fila.organization_id, actor_user_id=user.id, actor_client_id=None,
                    action=f"{entidad}.updated", entity_type=entidad, entity_id=fila.id,
                    payload={"antes": antes, "despues": cambios})
    db.commit()


def update_integration(db: Session, user, integration_id: str, cambios: dict) -> CollaborationIntegration:
    fila = _integracion_propia(db, user, integration_id)
    _cambiar(db, user, fila, {k: v for k, v in cambios.items() if v is not None}, "collaboration_integration")
    return fila


def delete_integration(db: Session, user, integration_id: str) -> None:
    db.delete(_integracion_propia(db, user, integration_id))
    db.commit()


# ── Webhooks ────────────────────────────────────────────────────────────────

def enmascarar_secreto(secreto: str) -> str:
    """Lo único que se guarda del secreto (23-11-2026): sus 4 últimos caracteres,
    para reconocerlo. No sirve para autenticarse: la entrega va por la huella."""
    return "••••" + (secreto or "")[-4:] if secreto and len(secreto) > 8 else "••••"


def _del_chat(db: Session):
    return db.query(WebhookEntrante).filter(WebhookEntrante.destino == DESTINO_CANAL_CHAT)


def _dejar_sin_secreto_en_claro(db: Session, filas: list[WebhookEntrante]) -> None:
    """Filas anteriores al 23-11-2026: guardaban el secreto en claro. Se calcula
    su huella (si falta) y el claro se sustituye por la máscara. Sin migración:
    se hace la primera vez que se listan, y la entrega sigue igual (por huella)."""
    cambiadas = False
    for f in filas:
        if f.secret_token and not f.secret_token.startswith("••••"):
            if not f.secret_token_hash:
                f.secret_token_hash = huella_del_secreto(f.secret_token)
            f.secret_token = enmascarar_secreto(f.secret_token)
            cambiadas = True
    if cambiadas:
        db.commit()


def list_webhooks(db: Session, user) -> list[WebhookEntrante]:
    filas = (
        _del_chat(db)
        .filter(WebhookEntrante.organization_id == _org(user))
        .all()
    )
    _dejar_sin_secreto_en_claro(db, filas)
    return filas


def _exigir_canal(db: Session, user, canal_id: str | None) -> None:
    if canal_id and not db.query(CollaborationChannel.id).filter(
        CollaborationChannel.id == canal_id,
        CollaborationChannel.organization_id == _org(user),
    ).first():
        raise error(404, "no_encontrado", que="canal")


def _webhook_propio(db: Session, user, webhook_id: str) -> WebhookEntrante:
    fila = _del_chat(db).filter(WebhookEntrante.id == webhook_id, WebhookEntrante.organization_id == _org(user)).first()
    if fila is None:
        raise error(404, "no_encontrado", que="webhook")
    return fila


def update_webhook(db: Session, user, webhook_id: str, cambios: dict) -> WebhookEntrante:
    """Nombre, canal y si está activo. El secreto no cambia: si se pierde, se crea otro webhook."""
    fila = _webhook_propio(db, user, webhook_id)
    cambios = {k: v for k, v in cambios.items() if v is not None}
    _exigir_canal(db, user, cambios.get("target_channel_id"))
    _cambiar(db, user, fila, cambios, "collaboration_webhook")
    return fila


def delete_webhook(db: Session, user, webhook_id: str) -> None:
    fila = _webhook_propio(db, user, webhook_id)
    audit_log.write(db, organization_id=fila.organization_id, actor_user_id=user.id, actor_client_id=None,
                    action="collaboration_webhook.deleted", entity_type="collaboration_webhook", entity_id=fila.id,
                    payload={"antes": {"name": fila.name, "target_channel_id": fila.target_channel_id}})
    db.delete(fila)
    db.commit()


def create_webhook(
    db: Session, user, *, direction: str, name: str, url: str | None,
    target_channel_id: str | None, events: list | None,
) -> tuple[WebhookEntrante, str]:
    """Crea un webhook con su secreto ya generado. Devuelve la fila y el secreto.

    23-11-2026 (auditoría 05, decisión): el secreto se enseña UNA sola vez, en
    la respuesta del alta. En la base solo queda su huella SHA-256 (la entrega
    busca por ella) y una máscara con los 4 últimos caracteres; si se pierde,
    se crea otro webhook.

    El secreto lo genera el servidor y no se acepta del cliente: es lo que
    autentica a quien empuja mensajes a un canal, y dejar elegirlo permitiría
    uno adivinable.

    Auditoría 22-11-2026 (fantasma 3 y A23):
    - los webhooks SALIENTES del chat se guardaban y nada los entregaba nunca;
      se retiran (422 `webhook_saliente_no_disponible`): los avisos hacia una
      URL externa son los webhooks salientes de la empresa (Integraciones →
      Webhooks, `enterprise_service.webhooks`, con reintentos y cortacircuitos);
    - el canal destino tiene que ser de la empresa (antes no se comprobaba).
    """
    from app.services.collaboration.workspaces import get_or_create_workspace

    if direction != "incoming":
        raise error(422, "webhook_saliente_no_disponible")
    _exigir_canal(db, user, target_channel_id)
    ws = get_or_create_workspace(db, user)
    secreto = secrets.token_urlsafe(BYTES_DE_SECRETO)
    fila = WebhookEntrante(
        organization_id=_org(user), destino=DESTINO_CANAL_CHAT, workspace_id=ws.id,
        direction=direction, name=name, url=url,
        secret_token=enmascarar_secreto(secreto), secret_token_hash=huella_del_secreto(secreto),
        target_channel_id=target_channel_id,
        events=events or [], created_by=getattr(user, "id", None),
    )
    db.add(fila)
    db.commit()
    return fila, secreto


def huella_del_secreto(token: str) -> str:
    """SHA-256 del secreto del webhook (migración 196, A23). La entrega busca
    por la huella; desde el 23-11-2026 el secreto en claro ya no se guarda (solo
    se enseña al crearlo). D-17: la huella común de `webhooks_entrantes.firma`."""
    from app.services.webhooks_entrantes.firma import huella
    return huella(token)


def _canal_del_webhook(db: Session, fila: WebhookEntrante) -> CollaborationChannel:
    canal = (
        db.query(CollaborationChannel)
        .filter(CollaborationChannel.id == fila.target_channel_id,
                CollaborationChannel.organization_id == fila.organization_id)   # A23
        .first()
    )
    if not canal:
        raise error(404, "no_encontrado", detail="Canal del webhook no encontrado", que="canal")
    return canal


def deliver_incoming(db: Session, token: str, payload: dict, *, cabeceras=None, ip: str | None = None) -> dict:
    """Entrega en su canal un mensaje empujado por un sistema externo.

    Todas las comprobaciones son necesarias y ninguna revela por qué falla más
    de lo debido: un token que no existe, uno que no es entrante y uno sin canal
    destino dan **el mismo 404**, para no convertir este endpoint en un oráculo
    de tokens válidos.

    D-17: la llamada aceptada se anota en el sitio común (recepción + auditoría) y se publica en
    línea; si la publicación falla, queda para reintentar (`{"ok": True, "pendiente": True}`) en vez
    de devolver un 500 que haría reenviar al emisor.
    """
    from app.services import webhooks_entrantes as _entrantes

    fila = (
        _del_chat(db)
        .filter(
            # Filas sin huella (creadas por fuera del servicio): por el secreto.
            or_(WebhookEntrante.secret_token_hash == huella_del_secreto(token),
                and_(WebhookEntrante.secret_token_hash.is_(None),
                     WebhookEntrante.secret_token == token)),
            WebhookEntrante.is_active == True,  # noqa: E712
        )
        .first()
    )
    if not fila or fila.direction != "incoming" or not fila.target_channel_id:
        raise error(404, "webhook_no_autorizado", detail="Webhook inválido")
    # Segunda auditoría 2026-11 (#10): organización desactivada → 403.
    from app.db.session import exigir_organizacion_activa
    exigir_organizacion_activa(db, fila.organization_id)
    # 24-11-2026 (migración 208): ruta anónima; desde aquí, la empresa del
    # webhook (filtro y sellado del mensaje, sus avisos y su índice).
    from app.db.session import publicar_empresa
    publicar_empresa(db, fila.organization_id)

    cuota = consume_quota(
        db, scope="collab.webhook.incoming", tenant_id=fila.organization_id,
        subject=fila.id,
        limit=settings.COLLAB_WEBHOOK_INCOMING_PER_MIN,
        window_seconds=VENTANA_DE_CUOTA_SEGUNDOS,
    )
    if not cuota["allowed"]:
        _entrantes.rechazar(db, proveedor="chat", organization_id=fila.organization_id, webhook=fila,
                            motivo="limite_webhook", cabeceras=cabeceras, ip=ip)
        raise error(429, "limite_webhook", detail=f"Webhook rate limit exceeded. Retry in {cuota['retry_after']}s", segundos=cuota['retry_after'])

    _canal_del_webhook(db, fila)
    rec, duplicada = _entrantes.anotar(db, proveedor="chat", organization_id=fila.organization_id, webhook=fila,
                                       cuerpo=payload or {}, cabeceras=cabeceras, status="pendiente", ip=ip)
    if rec is None:
        # No se pudo anotar: se publica igual (como antes), sin reintento posible.
        publicar_mensaje_del_webhook(db, fila, payload or {})
        db.commit()
        return {"ok": True}
    if duplicada:
        return {"ok": True}
    if _entrantes.procesar(db, rec):
        return {"ok": True}
    return {"ok": True, "pendiente": True}


def publicar_mensaje_del_webhook(db: Session, fila: WebhookEntrante, payload: dict) -> None:
    """Publica el mensaje en el canal destino (procesador «chat» del sitio común; también reintentos)."""
    from app.models.user import User
    from app.services.collaboration.messages import send_message

    canal = _canal_del_webhook(db, fila)
    bot = (
        db.query(CollaborationBotApp)
        .filter(
            CollaborationBotApp.organization_id == fila.organization_id,
            CollaborationBotApp.handle == HANDLE_DEL_BOT_PUENTE,
        )
        .first()
    )
    # Autor sintético: el mensaje no lo escribe una persona, y `send_message`
    # necesita un sujeto con organización para acotar por tenant.
    autor = User(id="webhook", organization_id=fila.organization_id)
    send_message(
        db, autor,
        body=(payload or {}).get("text") or TEXTO_SI_VIENE_VACIO,
        channel_id=canal.id, type="bot",
        metadata_json={"card": "webhook", "source": fila.name, "raw": payload},
        bot_id=bot.id if bot else None,
    )
