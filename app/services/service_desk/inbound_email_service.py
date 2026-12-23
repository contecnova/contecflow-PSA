"""Webhook de correo entrante (pasarelas tipo Mailgun, Postmark o SendGrid).

La logica de correo a ticket vive en `inbound_mail.py` y es la misma que usa
la lectura del buzon. Aqui solo se decide de que organizacion es el correo —por
la direccion de soporte que lo recibio (`SD_INBOUND_ADDRESS`)— y se comprueba
el secreto de la pasarela, el de esa organizacion o el del `.env`.
"""
from typing import Optional

from sqlalchemy.orm import Session

from app.services.service_desk import inbound_mail
from app.core.codigos_de_error import error
from app.services.webhooks_entrantes import procesar_de_proveedor
from app.services.webhooks_entrantes.firma import verificar_token


def _secreto(db: Session, org_id: Optional[str]) -> str:
    # import tardío: los tests sustituyen `get_credential`
    from app.services.integration_credentials_service import get_credential
    return get_credential(db, "webhooks", "inbound_email_secret", org_id=org_id) or ""


def _validate_inbound_secret(configured_secret: str, provided_secret: Optional[str]) -> None:
    if not configured_secret:
        raise error(403, "webhook_secreto_no_configurado", detail="Email inbound deshabilitado: configura el secreto de la pasarela", servicio="Email")
    if not verificar_token(configured_secret, provided_secret):
        raise error(403, "firma_no_valida", detail="Firma inválida")


def process_inbound_email(db: Session, payload: dict, provided_secret: Optional[str]) -> inbound_mail.Resultado:
    """Comprueba el secreto y convierte el correo en ticket o comentario.

    D-17: confirma, porque la llamada se anota y se marca procesada en el sitio común de webhooks
    entrantes (`procesar_de_proveedor`); si falla, se deshace y queda anotada como error."""
    correo = inbound_mail.desde_webhook(payload)
    org_id = inbound_mail.organizacion_por_direccion(db, correo.para)
    _validate_inbound_secret(_secreto(db, org_id), provided_secret)
    # D-17: anotada en el sitio común de webhooks entrantes (recepción + auditoría). Sin el cuerpo:
    # el correo es contenido de terceros y ya queda en el ticket (minimización).
    # Sin `id_externo`: los reenvíos del mismo correo los reconoce ya `inbound_mail` (Message-Id).
    return procesar_de_proveedor(db, proveedor="correo_entrante", organization_id=org_id,
                                 funcion=lambda: inbound_mail.procesar(db, org_id, correo))
