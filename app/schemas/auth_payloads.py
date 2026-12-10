"""Pydantic schemas para endpoints de auth/MFA que antes aceptaban `payload: dict`.

Diseño deliberado de retrocompatibilidad:

  1. Todos los campos son `Optional` con default `None`. El endpoint conserva
     su check `if not X: raise HTTPException(400, "...")` original — así un
     campo ausente sigue devolviendo 400 (no 422) y los mensajes de error
     son idénticos.

  2. `extra="ignore"` (default en pydantic v2). Cualquier campo extra que
     un cliente legacy enviara se descarta silenciosamente sin lanzar 422.

El valor añadido sobre el `dict` opaco anterior:
  - Tipado en cada handler (`payload.code` en vez de `payload.get("code")`).
  - OpenAPI/Swagger ahora documenta los campos esperados.
  - Una capa más de defensa frente a payloads malformados (tipos).
"""
from __future__ import annotations
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field
from app.core.topes_de_texto import TextoCodigo, TextoDocumento, TextoLargo, TextoSecreto, TextoToken, TextoUrl, largo_de_columna


class _Base(BaseModel):
    """Base con extra='ignore' explícito (no dependemos del default)."""
    model_config = ConfigDict(extra="ignore")


# ── auth_core ─────────────────────────────────────────────────────────────────

class ChangePasswordIn(_Base):
    current_password: Optional[TextoSecreto] = Field(None, description="Contraseña actual del usuario")
    new_password: Optional[TextoSecreto] = Field(None, description="Nueva contraseña a establecer")
    mfa_challenge_token: Optional[TextoToken] = Field(None, description="Token de reto MFA si el flujo lo requiere")
    mfa_code: Optional[str] = Field(None, max_length=12, description="Código TOTP actual (alternativa al reto MFA)")


# ── auth_mfa ──────────────────────────────────────────────────────────────────

class ReautenticacionIn(_Base):
    """Prueba de identidad para cambiar el segundo factor (auditoria 2026-11 #21)."""
    password: Optional[str] = Field(default=None, max_length=256, description="Contraseña actual")
    code: Optional[str] = Field(default=None, max_length=12, description="Código TOTP actual")


class MfaCodeIn(_Base):
    """Genérico para endpoints que sólo requieren un código TOTP.

    `code` es Optional para preservar el contrato: cuando el cliente lo omite
    o lo envía vacío, el endpoint responde 400 con el mensaje original (no 422).
    """
    code: Optional[str] = Field(default=None, max_length=12, description="Código TOTP de un solo uso")


class MfaValidateIn(_Base):
    code: Optional[str] = Field(default=None, max_length=12, description="Código TOTP a validar")
    mfa_challenge_token: Optional[TextoToken] = Field(None, description="Token de reto MFA emitido en el login")
    remember_device: bool = Field(default=False, description="Recordar este dispositivo (si la empresa lo permite: MFA_REMEMBER_DEVICE_DAYS)")


class WebAuthnRegisterFinishIn(_Base):
    webauthn_challenge_token: Optional[TextoToken] = Field(None, description="Token de reto WebAuthn emitido al iniciar el registro")
    # `credential` es el payload PublicKeyCredential del browser; lo dejamos
    # como dict porque su estructura la valida `webauthn` más abajo.
    credential: Optional[Dict[str, Any]] = Field(None, description="PublicKeyCredential serializado por el navegador")
    name: Optional[str] = Field(default=None, max_length=largo_de_columna("webauthn_credentials.name"), description="Nombre amigable para la credencial")


class WebAuthnAuthStartIn(_Base):
    mfa_challenge_token: Optional[TextoToken] = Field(None, description="Token de reto MFA emitido en el login")


class WebAuthnAuthFinishIn(_Base):
    mfa_challenge_token: Optional[TextoToken] = Field(None, description="Token de reto MFA emitido en el login")
    webauthn_challenge_token: Optional[TextoToken] = Field(None, description="Token de reto WebAuthn emitido al iniciar la autenticación")
    credential: Optional[Dict[str, Any]] = Field(None, description="PublicKeyCredential de respuesta del autenticador")


# ── auth_sso ──────────────────────────────────────────────────────────────────

class SSOCallbackIn(_Base):
    code: Optional[TextoToken] = Field(None, description="Authorization code devuelto por el IdP")
    state: Optional[TextoToken] = Field(None, description="Parámetro state para prevenir CSRF (token firmado, no un código)")
    redirect_uri: Optional[TextoUrl] = Field(None, description="URI de redirección registrada en el IdP")


# ── endpoints/mfa.py (orgs, slack, budgets, estimates, pdf) ───────────────────

class AssignUserOrgIn(_Base):
    user_id: Optional[str] = Field(None, description="ID del usuario a asignar a la organización", max_length=largo_de_columna("audit_logs.user_id"))


class SlackTestIn(_Base):
    config_id: Optional[str] = Field(None, description="ID de la configuración de Slack a probar", max_length=largo_de_columna("slack_notification_logs.config_id"))
    channel: Optional[str] = Field(None, description="Canal de Slack destino para el test", max_length=largo_de_columna("slack_notification_logs.channel"))
    message: Optional[TextoLargo] = Field(None, description="Mensaje de prueba a enviar")


class SlackNotifyIn(_Base):
    channel: Optional[str] = Field(None, description="Canal de Slack destino", max_length=largo_de_columna("slack_notification_logs.channel"))
    message: Optional[TextoLargo] = Field(None, description="Mensaje a notificar")
    event_type: Optional[str] = Field(None, description="Tipo de evento que origina la notificación", max_length=largo_de_columna("slack_notification_logs.event_type"))
    source_id: Optional[str] = Field(None, description="ID de la entidad origen del evento", max_length=largo_de_columna("slack_notification_logs.source_id"))


class AcceptFlagIn(_Base):
    """Toggle de aceptación usado en accept_estimate / accept_triage.

    Default `True` reproduce exactamente el `payload.get("accepted", True)`
    original.
    """
    accepted: bool = Field(True, description="Indica si se acepta o rechaza la propuesta")


class ExportPdfIn(_Base):
    source_id: Optional[str] = Field(None, description="ID del recurso a exportar a PDF", max_length=largo_de_columna("pdf_export_jobs.source_id"))
    export_type: Optional[str] = Field(None, description="Tipo de exportación PDF solicitada", max_length=largo_de_columna("pdf_export_jobs.export_type"))
    company_name: Optional[str] = Field(default=None, max_length=200, description="Nombre de la empresa para la cabecera del PDF")
    primary_color: Optional[str] = Field(default=None, max_length=20, description="Color primario en formato hex para el PDF")
    logo_b64: Optional[TextoDocumento] = Field(None, description="Logotipo de la empresa codificado en base64")
