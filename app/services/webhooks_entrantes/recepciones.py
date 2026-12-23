"""Recepción, reintentos y auditoría de los webhooks entrantes (D-17, 01-12-2026).

Toda llamada entrante con empresa conocida (la de un webhook del registro o la de un proveedor) se
anota aquí, en `webhooks_entrantes_recepciones`, y deja su entrada en la cadena común de auditoría
(`audit_logs`, resource `webhook.entrante`):

- `anotar(...)`: la llamada (aceptada o rechazada), con cabeceras sin credenciales y el cuerpo
  recortado. Si el emisor manda un id de entrega (`id_externo`) y ya se recibió, es un **reenvío**:
  no se procesa otra vez (`duplicada = True`).
- `procesar(...)`: ejecuta el procesador del proveedor sobre la recepción; si falla, la deja para
  reintentar (`status = "error"`, espera que se dobla: `WEBHOOK_ENTRANTE_REINTENTO_BASE_SEGUNDOS`) y,
  agotados `WEBHOOK_ENTRANTE_REINTENTOS_MAX`, como `agotada`.
- `reintentar_pendientes(db)`: lo que corre el beat (`app.worker.webhooks_entrantes_reintentar`),
  fila a fila en la empresa de cada fila.

Los procesadores se registran con `@procesador("proveedor")`; los de los webhooks del registro
(`disparador` y `chat`) están en `app.services.webhooks_entrantes.procesadores`. Los proveedores
externos (GitHub, Stripe…) procesan en su ruta y, si fallan, responden error y **el emisor
reintenta** (todos lo hacen); el reenvío se reconoce por `id_externo` y no se duplica.

RGPD y retención (GRC): el cuerpo puede llevar datos personales del emisor. Retención configurable
y bloqueo legal con el tipo `webhooks_entrantes_recepciones` (`app.db.bloqueo_legal.TIPOS`); la
entrada de auditoría no copia el cuerpo.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.webhooks_entrantes import WebhookEntrante, WebhookEntranteRecepcion
from app.services.webhooks_entrantes.registro import _PROCESADORES
from app.db.contexto_de_tenant import fijar_contexto
from app.services.service_desk.ticket_events import como_organizacion
from sqlalchemy import and_, or_

logger = logging.getLogger(__name__)

#: Recurso de la auditoría común para todo lo que entra por webhook.
RECURSO_DE_AUDITORIA = "webhook.entrante"

#: Topes de lo que se guarda de cada llamada (el resto se recorta).
MAX_CUERPO = 2000
MAX_CABECERAS = 1000

#: Partes del nombre de una cabecera que delatan una credencial: su valor no se guarda.
_SENSIBLES = ("authorization", "cookie", "signature", "token", "secret", "api-key", "apikey", "password",
              "x-auth", "x-hub-signature", "stripe-signature", "x-gitlab-token", "x-slack-signature")

#: Estados de una recepción.
OK, PENDIENTE, ERROR, RECHAZADA, AGOTADA = "ok", "pendiente", "error", "rechazada", "agotada"

def cabecera_sensible(nombre: str) -> bool:
    n = (nombre or "").lower()
    return any(x in n for x in _SENSIBLES)


def cabeceras_sin_secretos(cabeceras) -> Optional[str]:
    """Las cabeceras en JSON con el valor de las credenciales tapado."""
    if cabeceras is None:
        return None
    pares = cabeceras.items() if hasattr(cabeceras, "items") else cabeceras
    return json.dumps({k: ("[oculto]" if cabecera_sensible(k) else v) for k, v in pares})[:MAX_CABECERAS]


def _texto(cuerpo) -> Optional[str]:
    if cuerpo is None:
        return None
    if isinstance(cuerpo, bytes):
        cuerpo = cuerpo.decode("utf-8", errors="replace")
    elif not isinstance(cuerpo, str):
        cuerpo = json.dumps(cuerpo, default=str)
    return cuerpo[:MAX_CUERPO]


def _accion(status: str) -> str:
    return {OK: "WEBHOOK_RECEIVED", PENDIENTE: "WEBHOOK_RECEIVED", RECHAZADA: "WEBHOOK_REJECTED",
            ERROR: "WEBHOOK_FAILED", AGOTADA: "WEBHOOK_GAVE_UP"}.get(status, "WEBHOOK_RECEIVED")


def _auditar(db: Session, rec: WebhookEntranteRecepcion, *, ip: Optional[str] = None) -> None:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, None, _accion(rec.status), RECURSO_DE_AUDITORIA, rec.webhook_id or rec.id, rec.proveedor,
              metadata={"recepcion_id": rec.id, "proveedor": rec.proveedor, "evento": rec.evento,
                        "status": rec.status, "id_externo": rec.id_externo, "intentos": rec.intentos,
                        "error": rec.error},
              ip_address=ip, organization_id=rec.organization_id, user_name="webhook")


def _previa(db: Session, org: str, proveedor: str, id_externo: Optional[str]):
    """La recepción ya anotada con ese id del emisor (o `None`)."""
    return (db.query(WebhookEntranteRecepcion)
            .filter(WebhookEntranteRecepcion.organization_id == org,
                    WebhookEntranteRecepcion.proveedor == proveedor,
                    WebhookEntranteRecepcion.id_externo == id_externo)
            .first())


def _reenvio(db: Session, previa: WebhookEntranteRecepcion,
             confirmar: bool) -> tuple[WebhookEntranteRecepcion, bool]:
    """Un id ya visto: duplicado si salió bien; si falló, se procesa otra vez (un intento más)."""
    if previa.status != ERROR:
        return previa, True
    previa.intentos = (previa.intentos or 1) + 1
    previa.status, previa.siguiente_intento_at = PENDIENTE, None
    if confirmar:
        db.commit()
    return previa, False


def _contar_en_webhook(webhook: Optional[WebhookEntrante], status: str) -> None:
    """Contadores del webhook: disparos (bien o pendiente) y fallos (rechazada o error)."""
    if webhook is None:
        return
    if status in (OK, PENDIENTE):
        webhook.fire_count = (webhook.fire_count or 0) + 1
        webhook.last_fired_at = datetime.now(timezone.utc)
    elif status in (RECHAZADA, ERROR):
        webhook.failure_count = (webhook.failure_count or 0) + 1


def _recorte(valor, largo: int) -> Optional[str]:
    return (valor or None) and str(valor)[:largo]


def anotar(db: Session, *, proveedor: str, organization_id: Optional[str], webhook: Optional[WebhookEntrante] = None,
           evento: Optional[str] = None, id_externo: Optional[str] = None, cuerpo=None, cabeceras=None,
           status: str = OK, error: Optional[str] = None, ip: Optional[str] = None,
           confirmar: bool = True) -> tuple[Optional[WebhookEntranteRecepcion], bool]:
    """Anota una llamada recibida. Devuelve `(recepción, duplicada)`.

    Sin empresa conocida (firma mala de un emisor que no se puede atribuir) no hay fila: solo el
    log del servidor. Nunca rompe la ruta que llama: un fallo al anotar se registra y sigue.
    """
    org = organization_id or (webhook.organization_id if webhook is not None else None)
    if not org:
        logger.info("webhook entrante %s sin empresa (%s): no se anota", proveedor, status)
        return None, False
    id_externo = (str(id_externo)[:200] if id_externo else None)
    previa = _previa(db, org, proveedor, id_externo) if id_externo else None
    if previa is not None:
        return _reenvio(db, previa, confirmar)
    rec = WebhookEntranteRecepcion(
        organization_id=org, webhook_id=webhook.id if webhook is not None else None, proveedor=proveedor,
        evento=_recorte(evento, 120), id_externo=id_externo, payload=_texto(cuerpo),
        headers=cabeceras_sin_secretos(cabeceras), status=status, error=_recorte(error, 500),
        intentos=1, procesado_at=datetime.now(timezone.utc) if status == OK else None,
    )
    try:
        db.add(rec)
        _contar_en_webhook(webhook, status)
        db.flush()
        _auditar(db, rec, ip=ip)
        if confirmar:
            db.commit()
    except IntegrityError:
        # Dos entregas iguales a la vez: la otra ganó. Es un reenvío.
        db.rollback()
        return _previa(db, org, proveedor, id_externo), True
    except Exception:  # anotar nunca rompe la recepción
        db.rollback()
        logger.warning("webhook entrante %s: no se pudo anotar la recepción", proveedor, exc_info=True)
        return None, False
    return rec, False


def rechazar(db: Session, *, proveedor: str, organization_id: Optional[str], motivo: str,
             webhook: Optional[WebhookEntrante] = None, cabeceras=None, ip: Optional[str] = None) -> None:
    """Anota una llamada rechazada (firma o token no válidos) cuando se sabe de qué empresa es."""
    anotar(db, proveedor=proveedor, organization_id=organization_id, webhook=webhook, cabeceras=cabeceras,
           status=RECHAZADA, error=motivo, ip=ip)


def _espera(intentos: int) -> timedelta:
    base = max(1, int(settings.WEBHOOK_ENTRANTE_REINTENTO_BASE_SEGUNDOS))
    return timedelta(seconds=base * (2 ** max(0, intentos - 1)))


def marcar_procesada(db: Session, rec: WebhookEntranteRecepcion, *, confirmar: bool = True) -> None:
    rec.status = OK
    rec.error = None
    rec.siguiente_intento_at = None
    rec.procesado_at = datetime.now(timezone.utc)
    if confirmar:
        db.commit()


def marcar_fallo(db: Session, rec: WebhookEntranteRecepcion, error: str, *, confirmar: bool = True) -> None:
    """Deja la recepción para reintentar (o agotada) y lo audita."""
    rec.error = (error or "")[:500]
    if rec.intentos >= max(1, int(settings.WEBHOOK_ENTRANTE_REINTENTOS_MAX)):
        rec.status = AGOTADA
        rec.siguiente_intento_at = None
    else:
        rec.status = ERROR
        rec.siguiente_intento_at = datetime.now(timezone.utc) + _espera(rec.intentos)
    if rec.webhook_id:
        w = db.get(WebhookEntrante, rec.webhook_id)
        if w is not None:
            w.failure_count = (w.failure_count or 0) + 1
    _auditar(db, rec)
    if confirmar:
        db.commit()


def procesar_de_proveedor(db: Session, *, proveedor: str, organization_id: Optional[str], funcion: Callable[[], object],
                          evento: Optional[str] = None, id_externo: Optional[str] = None, cuerpo=None,
                          cabeceras=None, ip: Optional[str] = None):
    """Anota la llamada de un proveedor externo, la procesa con `funcion()` y deja el resultado.

    - Reenvío de algo ya procesado (mismo `id_externo`): no se procesa otra vez; devuelve `None`.
    - Si `funcion` falla: la recepción queda `error` (sin reintento propio: el emisor reintenta y su
      reenvío, con el mismo id, se vuelve a procesar) y la excepción sigue su camino.
    - Si va bien: `ok`, y devuelve lo que devolvió `funcion`.
    """
    rec, duplicada = anotar(db, proveedor=proveedor, organization_id=organization_id, evento=evento,
                            id_externo=id_externo, cuerpo=cuerpo, cabeceras=cabeceras, status=PENDIENTE, ip=ip)
    if duplicada:
        return None
    rid = rec.id if rec is not None else None
    try:
        resultado = funcion()
    except Exception as e:
        try:
            db.rollback()
            rec = db.get(WebhookEntranteRecepcion, rid) if rid else None
            if rec is not None:
                rec.status, rec.siguiente_intento_at = ERROR, None
                rec.error = f"{type(e).__name__}: {e}"[:500]
                _auditar(db, rec, ip=ip)
                db.commit()
        except Exception:  # anotar el fallo nunca tapa el fallo
            logger.warning("webhook entrante %s: no se pudo anotar el fallo", proveedor, exc_info=True)
        raise
    if rid:
        rec = db.get(WebhookEntranteRecepcion, rid)
        if rec is not None:
            marcar_procesada(db, rec)
    return resultado


def procesar(db: Session, rec: WebhookEntranteRecepcion) -> bool:
    """Ejecuta el procesador de la recepción. `True` si fue bien; si falla, queda para reintentar."""
    funcion = _cargar_procesadores().get(rec.proveedor)
    if funcion is None:
        # Proveedor externo: procesa su ruta y reintenta el emisor; aquí no hay nada que hacer.
        marcar_procesada(db, rec)
        return True
    try:
        funcion(db, rec)
        marcar_procesada(db, rec)
        return True
    except Exception as e:  # el fallo queda anotado y se reintenta
        db.rollback()
        rec = db.get(WebhookEntranteRecepcion, rec.id)
        if rec is None:
            return False
        logger.warning("webhook entrante %s: falló el proceso de %s", rec.proveedor, rec.id, exc_info=True)
        marcar_fallo(db, rec, f"{type(e).__name__}: {e}")
        return False


def procesar_en_segundo_plano(recepcion_id: str) -> None:
    """Tarea de fondo de la ruta: procesa la recepción en su propia sesión y en su empresa."""
    # import tardío: los tests sustituyen `SessionLocal`
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        rec = db.get(WebhookEntranteRecepcion, recepcion_id)
        if rec is None:
            return
        fijar_contexto(db, rec.organization_id, "webhook entrante: proceso de la recepción")
        procesar(db, rec)
    finally:
        db.close()


def reintentar_pendientes(db: Session, limite: int = 200) -> dict:
    """Reintenta las recepciones con fallo cuya espera venció, cada una en su empresa."""
    ahora = datetime.now(timezone.utc)
    # Las que fallaron y ya toca, y las que se quedaron «pendiente» (el proceso de fondo murió antes
    # de terminar) pasada la espera base.
    ids = [i for (i,) in (db.query(WebhookEntranteRecepcion.id)
                          .filter(or_(and_(WebhookEntranteRecepcion.status == ERROR,
                                           WebhookEntranteRecepcion.siguiente_intento_at <= ahora),
                                      and_(WebhookEntranteRecepcion.status == PENDIENTE,
                                           WebhookEntranteRecepcion.received_at <= ahora - _espera(1))))
                          .order_by(WebhookEntranteRecepcion.received_at)
                          .limit(limite).all())]
    hechas = fallidas = 0
    for rid in ids:
        rec = db.get(WebhookEntranteRecepcion, rid)
        if rec is None or rec.status not in (ERROR, PENDIENTE):
            continue
        with como_organizacion(db, rec.organization_id):
            if rec.status == ERROR:
                rec.intentos = (rec.intentos or 1) + 1
            db.commit()   # el intento cuenta aunque el proceso falle y se deshaga
            if procesar(db, rec):
                hechas += 1
            else:
                fallidas += 1
    return {"reintentadas": len(ids), "procesadas": hechas, "fallidas": fallidas}


def _cargar_procesadores() -> dict:
    # Carga perezosa de los procesadores (se registran al importarse); el registro está en `registro.py`,
    # así que ya no hay ciclo: `procesadores` no importa este módulo.
    from app.services.webhooks_entrantes import procesadores  # noqa: F401
    return _PROCESADORES


#: Cuánto de cada cuerpo recibido se enseña en el historial.
TOPE_DE_CUERPO_A_LA_VISTA = 20_000


def historial(db: Session, webhook_id: str, limite: int = 50) -> list[dict]:
    """Las últimas llamadas de un webhook del registro (la forma que ya enseñaba CAB)."""
    filas = (db.query(WebhookEntranteRecepcion)
             .filter(WebhookEntranteRecepcion.webhook_id == webhook_id)
             .order_by(WebhookEntranteRecepcion.received_at.desc()).limit(limite).all())
    return [{
        "id": f.id, "status": f.status, "error": f.error, "intentos": f.intentos,
        "received_at": str(f.received_at)[:16],
        "payload_preview": (f.payload or "")[:200],
        "payload": (f.payload or "")[:TOPE_DE_CUERPO_A_LA_VISTA],
    } for f in filas]
