"""Cambio del correo propio verificado por enlace (PENDIENTE 55 [A2], 09-12-2026).

Antes: cambiar el correo propio sin verificarlo permitía quedarse con la identidad de otra persona en el SSO
(que casa por correo) y en los avisos; como medida provisional solo lo cambiaba un administrador, y él sí lo
cambiaba sin verificar. Ahora cualquiera (administrador incluido) lo cambia desde su perfil así:

1. ``solicitar``: el correo no cambia todavía. Sale un enlace firmado al correo **nuevo** (prueba que es suyo) y
   un aviso al **antiguo** (si no lo pidió, sabe que alguien está en su cuenta). Queda en la cadena de auditoría.
2. ``confirmar``: con la sesión iniciada de la **misma** persona y el enlace vigente. El token lleva la huella del
   correo actual: confirmado una vez (o si el correo cambió por otra vía) deja de valer. Se cierran las demás
   sesiones, como al cambiar la contraseña.

El correo de otra persona lo sigue cambiando un administrador desde Ajustes › Usuarios (auditado). Validez del
enlace: la misma que la del restablecimiento de contraseña (``PASSWORD_RESET_TTL_SECONDS``).
"""
from __future__ import annotations

import hashlib
import logging
import uuid
from typing import Optional

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.core.config import settings
from app.models.user import User
from app.services.auth_service.tokens_y_cookies import (
    create_ephemeral_token,
    read_ephemeral_token,
    revocar_sesiones_del_usuario,
)
from app.services.textos_de_salida import nombre_de_marca, texto
from html import escape

logger = logging.getLogger(__name__)

TIPO_DE_TOKEN = "cambio_de_correo"  # noqa: S105 (tipo de token, no un secreto)


def _huella(correo: Optional[str]) -> str:
    return hashlib.sha256((correo or "").strip().lower().encode()).hexdigest()[:32]


def _normalizar(correo: str) -> str:
    return (correo or "").strip().lower()


def _exigir_libre(db: Session, user: User, nuevo: str) -> None:
    otro = db.query(User.id).filter(func.lower(User.email) == nuevo, User.id != user.id).first()
    if otro:
        raise error(400, "email_ya_registrado", detail="Email ya registrado")


def _ttl() -> int:
    from app.services.auth_service.estado_efimero import PASSWORD_RESET_TTL_SECONDS
    return PASSWORD_RESET_TTL_SECONDS


def _enviar(db: Session, user: User, para: str, clave: str, **params) -> bool:
    """Correo en el idioma de la persona, con el SMTP de su empresa (respaldo: el de la plataforma). No lanza."""
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    # import tardío: los tests sustituyen `enviar_correo`
    from app.services.notification_service import ServidorSmtp, enviar_correo
    org = getattr(user, "organization_id", None)
    try:
        idioma = idioma_de_salida(db, user_id=user.id, org_id=org, preferido=getattr(user, "language", None))
        marca = nombre_de_marca(db, org)
        resultado = enviar_correo(para, texto(f"{clave}.asunto", idioma, marca=marca),
                                  texto(f"{clave}.cuerpo", idioma, marca=marca, **params),
                                  servidor=ServidorSmtp.de_organizacion(db, org))
    except Exception:
        # Sin el correo en el log (dato personal).
        logger.warning("Correo de cambio de correo no enviado (org=%s)", org, exc_info=True)
        return False
    return bool(resultado.enviado)


def solicitar(db: Session, user: User, nuevo: str) -> dict:
    """Pide el cambio: enlace al correo nuevo y aviso al antiguo. No cambia el correo ni confirma la sesión."""

    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    nuevo = _normalizar(nuevo)
    if not nuevo or nuevo == _normalizar(user.email):
        return {"pendiente": None, "enviado": False}
    _exigir_libre(db, user, nuevo)
    token = create_ephemeral_token(TIPO_DE_TOKEN, user.id, f"{nuevo}|{_huella(user.email)}",
                                   ttl_seconds=_ttl(), token_jti=uuid.uuid4().hex)
    enlace = f"{settings.FRONTEND_URL.rstrip('/')}/?confirmar_correo={token}"
    minutos = _ttl() // 60
    enviado = _enviar(db, user, nuevo, "cambio_correo.confirmar", url=escape(enlace), minutos=minutos)
    if user.email:
        _enviar(db, user, user.email, "cambio_correo.aviso_antiguo", nuevo=escape(nuevo))
    audit_log(db, user, "UPDATE", "user", user.id, user.username,
              metadata={"accion": "cambio_de_correo_solicitado", "enlace_enviado": enviado})
    return {"pendiente": nuevo, "enviado": enviado}


def confirmar(db: Session, user: User, token: str, salvo_jti: Optional[str] = None) -> User:
    """Aplica el cambio si el token es de esta persona, sigue vigente y su correo no ha cambiado desde entonces."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    datos = read_ephemeral_token(token or "", TIPO_DE_TOKEN)
    nuevo, _, huella = str(datos.get("challenge") or "").partition("|")
    if datos.get("sub") != user.id or not nuevo or huella != _huella(user.email):
        raise error(401, "token_no_valido", detail="Enlace de confirmación no válido o ya usado")
    _exigir_libre(db, user, nuevo)
    antes = user.email
    user.email = nuevo
    try:
        db.flush()
    except IntegrityError as exc:      # el correo es único en toda la plataforma y `_exigir_libre` solo ve la empresa
        db.rollback()
        raise error(400, "email_ya_registrado", detail="Email ya registrado") from exc
    audit_log(db, user, "UPDATE", "user", user.id, user.username,
              old_values={"email": antes}, new_values={"email": nuevo},
              metadata={"accion": "campos_sensibles", "verificado": True})
    revocar_sesiones_del_usuario(db, user.id, "cambio_de_correo", salvo_jti=salvo_jti)
    db.commit()
    db.refresh(user)
    return user
