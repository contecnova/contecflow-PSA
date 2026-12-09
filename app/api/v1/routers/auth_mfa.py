"""
Auth MFA Router — Two-factor authentication: TOTP setup/verify and WebAuthn (passkeys).
"""
from fastapi import APIRouter, Depends, HTTPException, Response, Body, Request
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from typing import Optional
import json
import logging

from app.db.session import get_db, sesion_de_sistema
from app.core.deps import get_current_user
from app.core.config import settings
from app.core.ratelimit import limiter
from app.core.encryption import encrypt_value, decrypt_value
from app.models.user import User
from app.schemas.auth_payloads import (
    MfaCodeIn, MfaValidateIn, ReautenticacionIn,
    WebAuthnRegisterFinishIn, WebAuthnAuthStartIn, WebAuthnAuthFinishIn,
)
from app.services.session_security import register_or_rotate_user_session

import app.services.auth_service as _svc
from app.services.auth_service import (
    soc_svc as _soc_svc,
    read_mfa_challenge as _read_mfa_challenge,
    consume_mfa_challenge as _consume_mfa_challenge,
    b64url_encode as _b64url_encode,
    b64url_decode as _b64url_decode,
    create_ephemeral_token as _create_ephemeral_token,
    read_ephemeral_token as _read_ephemeral_token,
)
from app.api.cookies_de_sesion import set_auth_cookies as _set_auth_cookies
from app.core.network import extract_client_ip as _client_ip
from app.core.codigos_de_error import error_http
from app.services.textos_de_salida import texto

logger = logging.getLogger(__name__)
router = APIRouter()


# ── TOTP Setup and Verification ───────────────────────────────────────────────
# Auditoria 2026-11: habia un segundo sistema TOTP en `/api/v1/mfa/*` (tabla
# `mfa_configs`) que el login no miraba. Se retiro; la pantalla /mfa usa estas
# rutas y los codigos de respaldo son del usuario (`mfa_backup_codes.user_id`).

@router.get("/mfa/status", summary="Estado del segundo factor del usuario actual")
def mfa_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _svc.estado_de_mfa(db, current_user)


@router.post("/mfa/setup", summary="Iniciar configuración 2FA — genera secreto TOTP")
@limiter.limit("5/minute")
def mfa_setup(
    request: Request,
    payload: Optional[ReautenticacionIn] = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Genera un secreto TOTP y devuelve QR para el autenticador.

    Auditoria 2026-11 (#21): con el 2FA ya activo, reconfigurarlo lo apaga hasta
    verificar el nuevo codigo; por eso pide la contrasena actual o un codigo
    TOTP valido (`{"password": ...}` o `{"code": ...}`).
    """
    from app.services.seguridad_de_cuentas.mfa import metodo_permitido
    metodo_permitido(db, current_user, "totp")
    if current_user.mfa_enabled:
        _svc.exigir_reautenticacion(db, current_user,
                                    password=payload.password if payload else None,
                                    code=payload.code if payload else None)
    try:
        import pyotp
    except ImportError:
        raise error_http(500, "dependencia_no_instalada", detail="pyotp no instalado — ejecuta: pip install pyotp", paquete="pyotp")

    try:
        import qrcode
    except ImportError:
        raise error_http(500, "dependencia_no_instalada", detail="qrcode no instalado — ejecuta: pip install qrcode[pil]", paquete="qrcode")

    try:
        import io
        import base64
        import qrcode
        from app.services.settings_service import get_runtime_str
        _project_name = get_runtime_str(db, "PROJECT_NAME", getattr(current_user, "organization_id", None)) or settings.PROJECT_NAME
        secret = pyotp.random_base32()
        totp   = pyotp.TOTP(secret)
        uri    = totp.provisioning_uri(
            name=current_user.email,
            issuer_name=_project_name,
        )
        qr_img = qrcode.make(uri)
        buf = io.BytesIO()
        qr_img.save(buf, format="PNG")
        qr_b64 = base64.b64encode(buf.getvalue()).decode()
        qr_url = f"data:image/png;base64,{qr_b64}"
        _svc.guardar_secreto_de_mfa(db, current_user, encrypt_value(secret))
        # El TOTP anterior deja de valer, y sus codigos de respaldo con el.
        _svc.borrar_codigos_de_respaldo(db, current_user)
        current_user.mfa_verified_at = None
        _svc.commit_db(db)
        return {
            "secret":           secret,
            "provisioning_uri": uri,
            "qr_url":           qr_url,
            "issuer":           _project_name,
            "email":            current_user.email,
        }
    except ImportError as ie:
        logger.error("ImportError en MFA setup: %s", ie, exc_info=True)
        raise error_http(500, "dependencia_no_instalada", detail=f"Dependencia faltante en 2FA: {ie}", paquete="2FA")
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        logger.error("MFA setup error: %s\nTraceback:\n%s", e, tb)
        msg = str(e) if settings.ENVIRONMENT == "development" else "Error al configurar 2FA"
        raise error_http(500, "mfa_configuracion_error", detail=msg)


@router.post("/mfa/verify-setup", summary="Verificar código TOTP y activar 2FA")
@limiter.limit("5/minute")
def mfa_verify_setup(
    request: Request,
    payload: MfaCodeIn = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Verifica el código de 6 dígitos del autenticador y activa 2FA."""
    try:
        import pyotp
    except ImportError:
        raise error_http(500, "dependencia_no_instalada", detail="pyotp no instalado", paquete="pyotp")

    code   = (payload.code or "").strip()
    raw_secret = current_user.mfa_secret
    secret = decrypt_value(raw_secret) if raw_secret else None

    if not secret:
        raise error_http(400, "mfa_iniciar_configuracion", detail="Primero inicia la configuración con /mfa/setup")
    if not code:
        raise error_http(400, "mfa_codigo_requerido", detail="Código requerido")

    totp  = pyotp.TOTP(secret)
    valid = totp.verify(code, valid_window=1)  # permite ±30s

    if not valid:
        raise error_http(400, "mfa_codigo_incorrecto_hora", detail="Código incorrecto o expirado. Asegúrate de que la hora del dispositivo es correcta.")

    current_user.mfa_enabled = True
    current_user.mfa_verified_at = datetime.now(timezone.utc)
    codigos = _svc.generar_codigos_de_respaldo(db, current_user)
    from app.services.audit import audit_log
    audit_log(db, current_user, "MFA_ENABLED", "users", current_user.id, current_user.email)
    _svc.commit_db(db)

    return {"ok": True, "message": texto("mfa.activada"),
            "backup_codes": codigos,
            "warning": texto("mfa.guarda_codigos")}


_MFA_MAX_FALLOS_POR_RETO = 5


def _paso_totp(totp, code: str):
    """El paso de 30 s (±1) en que `code` es valido, o None."""
    import time

    if not code:
        return None
    ahora = time.time()
    for desfase in (0, -1, 1):
        instante = ahora + desfase * totp.interval
        if totp.verify(code, for_time=instante, valid_window=0):
            return totp.timecode(datetime.fromtimestamp(instante, tz=timezone.utc))
    return None


def _codigo_mfa_valido(db: Session, user, totp, code: str) -> bool:
    """El código TOTP (sin repetir paso) o, si no vale, un código de respaldo (que se consume)."""
    # Auditoria 2026-11: un codigo TOTP valido se podia reutilizar dentro de su
    # ventana. Se guarda el paso aceptado y no se admite ninguno igual o anterior.
    paso = _paso_totp(totp, code)
    if paso is not None and (user.mfa_last_timestep is None or paso > user.mfa_last_timestep):
        user.mfa_last_timestep = paso
        return True
    # Codigos de respaldo que entrega `verify-setup` al activarse.
    return _svc.consumir_codigo_de_respaldo(db, user, code)


def _rechazar_codigo_mfa(db: Session, request: Request, user, challenge_row) -> None:
    """Código incorrecto: aviso al SOC, un fallo más en el reto (agotado, se consume) y 401."""
    try:
        soc = _soc_svc(db, user)
        if soc:
            soc.mfa_failed(user_id=user.id, ip=_client_ip(request), method="totp")
    except Exception:
        logger.warning("SOC mfa_failed audit raised for user=%s", user.id, exc_info=True)
    # Auditoria 2026-11: el reto no tenia contador; con la contrasena ya
    # sabida, el unico freno era 10/min por IP. Agotado, hay que volver a
    # hacer login.
    challenge_row.failed_attempts = (challenge_row.failed_attempts or 0) + 1
    agotado = challenge_row.failed_attempts >= _MFA_MAX_FALLOS_POR_RETO
    if agotado:
        _consume_mfa_challenge(challenge_row)
    _svc.commit_db(db)
    if agotado:
        raise error_http(401, "mfa_demasiados_intentos", detail="Demasiados intentos. Vuelve a iniciar sesión.")
    raise error_http(401, "mfa_codigo_incorrecto", detail="Código 2FA incorrecto")


def _avisar_soc_de_entrada_con_mfa(db: Session, request: Request, user) -> None:
    try:
        soc = _soc_svc(db, user)
        if soc:
            soc.login_success(
                user_id=user.id,
                ip=_client_ip(request),
                ua=request.headers.get("User-Agent", ""),
            )
    except Exception:
        logger.warning("SOC login_success audit raised for user=%s during MFA validate", user.id, exc_info=True)


@router.post("/mfa/validate", summary="Validar código TOTP durante el login")
@limiter.limit("10/minute")
def mfa_validate(
    request: Request,
    response: Response,
    payload: MfaValidateIn = Body(...),
    db: Session = Depends(sesion_de_sistema("login: segundo factor")),
):
    """Valida el código TOTP durante el proceso de login."""
    try:
        import pyotp
    except ImportError:
        raise error_http(500, "dependencia_no_instalada", detail="pyotp no instalado", paquete="pyotp")

    challenge_token = payload.mfa_challenge_token
    code    = (payload.code or "").strip()

    if not challenge_token:
        raise error_http(400, "mfa_challenge_requerido", detail="mfa_challenge_token requerido")

    challenge_data, challenge_row = _read_mfa_challenge(db, challenge_token)
    user_id = challenge_data.get("sub")

    user = _svc.lookup_user_by_id_active(db, user_id)
    if not user:
        raise error_http(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    if not user.mfa_enabled or not user.mfa_secret:
        raise error_http(400, "mfa_sin_totp", detail="Este usuario no tiene TOTP activo. Usa autenticación WebAuthn/passkey.")
    from app.services.seguridad_de_cuentas.mfa import metodo_permitido
    metodo_permitido(db, user, "totp")

    totp  = pyotp.TOTP(decrypt_value(user.mfa_secret) or "")
    if not _codigo_mfa_valido(db, user, totp, code):
        _rechazar_codigo_mfa(db, request, user, challenge_row)

    from app.services import entrada_service as _entrada
    org = _entrada.confirmar(db, user, request, challenge_data.get("org"))
    access_token, new_refresh_token, new_jti = _entrada.emitir_tokens(user, org)
    _consume_mfa_challenge(challenge_row)
    register_or_rotate_user_session(
        db=db,
        user_id=user.id,
        request=request,
        refresh_token_jti=new_jti,
        auth_method="totp",
    )
    _avisar_soc_de_entrada_con_mfa(db, request, user)
    # 23-11-2026: recordar este dispositivo (si la empresa lo permite).
    recordado = None
    if payload.remember_device:
        from app.services.seguridad_de_cuentas.mfa import recordar
        recordado = recordar(db, user, _client_ip(request), request.headers.get("User-Agent"))
    _svc.commit_db(db)

    _set_auth_cookies(response, access_token, new_refresh_token)
    if recordado:
        from app.services.seguridad_de_cuentas.mfa import COOKIE_DISPOSITIVO
        response.set_cookie(COOKIE_DISPOSITIVO, recordado[0], max_age=recordado[1], path="/api/v1/auth",
                            **{**_svc.COOKIE_OPTS, "samesite": "strict"})

    # 23-11-2026: el usuario completo (capacidades y `account_security`): la
    # pantalla decide con eso si pide el cambio de contrasena o el MFA.
    from app.core.modulos import con_rutas_cerradas
    from app.schemas.users import UserPublic
    return {
        "access_token":  access_token,
        "refresh_token": new_refresh_token,
        "token_type":    "bearer",
        "user": UserPublic.model_validate(con_rutas_cerradas(db, user)).model_dump(mode="json"),
    }


@router.post("/mfa/disable", summary="Desactivar 2FA")
@limiter.limit("5/minute")
def mfa_disable(
    request: Request,
    payload: MfaCodeIn = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Desactiva 2FA. Requiere confirmar con el código actual."""
    try:
        import pyotp
    except ImportError:
        raise error_http(500, "dependencia_no_instalada", detail="pyotp no instalado", paquete="pyotp")

    code = payload.code.strip()
    if not current_user.mfa_enabled:
        raise error_http(400, "mfa_no_activado", detail="2FA no estaba activado")

    totp  = pyotp.TOTP(decrypt_value(current_user.mfa_secret) or "")
    valid = totp.verify(code, valid_window=1)

    if not valid:
        raise error_http(401, "mfa_codigo_incorrecto", detail="Código incorrecto")

    # 23-11-2026: si la politica le exige MFA y se quedaria sin factor, no.
    from app.services.seguridad_de_cuentas.mfa import puede_quitarse_el_factor
    puede_quitarse_el_factor(db, current_user, "totp")
    current_user.mfa_secret = None
    current_user.mfa_verified_at = None
    _svc.borrar_codigos_de_respaldo(db, current_user)
    from app.services.audit import audit_log
    audit_log(db, current_user, "MFA_DISABLED", "users", current_user.id, current_user.email,
              ip_address=_client_ip(request) or None)
    from app.services.seguridad_de_cuentas import alertas as _alertas
    _alertas.a_los_admins(db, current_user.organization_id, "seguridad.alerta.mfa_desactivado",
                          usuario=current_user.email or current_user.username)
    has_passkeys = _svc.user_has_passkeys(db, current_user.id)
    current_user.mfa_enabled = bool(has_passkeys)
    _svc.commit_db(db)
    if has_passkeys:
        return {"ok": True, "message": texto("mfa.totp_desactivado_con_passkeys")}
    return {"ok": True, "message": texto("mfa.desactivada")}


# ── WebAuthn / Passkey Registration ───────────────────────────────────────────

@router.post("/mfa/webauthn/register/start", summary="Iniciar registro de passkey (WebAuthn)")
@limiter.limit("10/minute")
def webauthn_register_start(
    request: Request,
    payload: Optional[ReautenticacionIn] = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Auditoria 2026-11 (#21): una passkey nueva es un segundo factor nuevo:
    # se pide la contrasena actual o un codigo TOTP, no solo la sesion.
    from app.services.seguridad_de_cuentas.mfa import metodo_permitido
    metodo_permitido(db, current_user, "webauthn")
    _svc.exigir_reautenticacion(db, current_user,
                                password=payload.password if payload else None,
                                code=payload.code if payload else None)
    _svc.commit_db(db)  # el paso TOTP aceptado no se puede reutilizar
    try:
        from webauthn import generate_registration_options, options_to_json
        from webauthn.helpers.structs import (
            AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor, ResidentKeyRequirement,
            UserVerificationRequirement,
        )
    except ImportError:
        raise error_http(503, "dependencia_no_instalada", detail="webauthn no instalado — ejecuta: pip install webauthn", paquete="webauthn")

    existing = _svc.get_active_user_credentials(db, current_user.id)
    exclude_credentials = [
        PublicKeyCredentialDescriptor(id=_b64url_decode(c.credential_id)) for c in existing
    ]
    from app.services.settings_service import get_runtime_str
    _rp_name = get_runtime_str(db, "WEBAUTHN_RP_NAME", getattr(current_user, "organization_id", None)) or settings.WEBAUTHN_RP_NAME
    options = generate_registration_options(
        rp_id=settings.WEBAUTHN_RP_ID,
        rp_name=_rp_name,
        user_id=current_user.id.encode(),
        user_name=current_user.email,
        user_display_name=current_user.full_name,
        exclude_credentials=exclude_credentials,
        # Auditoria 2026-11: credencial descubrible (si el autenticador puede)
        # para poder entrar sin escribir usuario ni contrasena.
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
    )
    challenge = _b64url_encode(options.challenge)
    challenge_token = _create_ephemeral_token(
        token_type="webauthn_register_challenge",  # noqa: S106
        subject=current_user.id,
        challenge=challenge,
    )
    return {
        "options": json.loads(options_to_json(options)),
        "webauthn_challenge_token": challenge_token,
    }


@router.post("/mfa/webauthn/register/finish", summary="Finalizar registro de passkey (WebAuthn)")
@limiter.limit("10/minute")
def webauthn_register_finish(
    request: Request,
    payload: WebAuthnRegisterFinishIn = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        from webauthn import verify_registration_response
    except ImportError:
        raise error_http(503, "dependencia_no_instalada", detail="webauthn no instalado — ejecuta: pip install webauthn", paquete="webauthn")

    challenge_token = payload.webauthn_challenge_token
    credential = payload.credential
    nickname = payload.name
    if not challenge_token or not credential:
        raise error_http(400, "webauthn_datos_obligatorios", detail="webauthn_challenge_token y credential son obligatorios", campos="webauthn_challenge_token, credential")

    token_data = _read_ephemeral_token(challenge_token, "webauthn_register_challenge")
    if token_data.get("sub") != current_user.id:
        raise error_http(403, "webauthn_challenge_ajeno", detail="El challenge no pertenece al usuario autenticado")

    try:
        verification = verify_registration_response(
            credential=credential,
            expected_challenge=token_data.get("challenge", ""),
            expected_rp_id=settings.WEBAUTHN_RP_ID,
            expected_origin=settings.WEBAUTHN_ORIGIN,
            require_user_verification=True,
        )
    except Exception as exc:
        raise error_http(400, "webauthn_registro_no_valido", detail=f"Registro WebAuthn inválido: {exc}")

    credential_id = _b64url_encode(verification.credential_id)
    _svc.upsert_webauthn_credential(
        db=db,
        current_user_id=current_user.id,
        credential_id=credential_id,
        public_key=_b64url_encode(verification.credential_public_key),
        sign_count=int(verification.sign_count),
        transports=json.dumps(credential.get("response", {}).get("transports", [])),
        nickname=nickname,
    )
    # 2026-11: un alta de TOTP a medias (secreto guardado, sin verificar) tiene
    # mfa_enabled=False. Si aqui se pone True, el login pediria un TOTP que el
    # usuario nunca confirmo. Se descarta el secreto pendiente: el alta de TOTP
    # se vuelve a empezar.
    if current_user.mfa_secret and not current_user.mfa_enabled:
        current_user.mfa_secret = None
    current_user.mfa_enabled = True
    # Revisión GRC 2026-11b: alta y baja de passkey son cambios del segundo
    # factor, igual que MFA_ENABLED/MFA_DISABLED, y no dejaban rastro.
    from app.services.audit import audit_log
    audit_log(db, current_user, "PASSKEY_ADDED", "users", current_user.id, current_user.email,
              new_values={"credential_id": credential_id, "name": nickname})
    _svc.commit_db(db)
    return {"ok": True, "message": texto("ok.passkey_registrada")}


@router.get("/mfa/webauthn/credentials", summary="Listar passkeys registradas")
def webauthn_list_credentials(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    creds = _svc.get_active_user_credentials(db, current_user.id)
    return [
        {
            "id": c.id,
            "name": c.name,
            "created_at": c.created_at,
            "last_used_at": c.last_used_at,
        }
        for c in creds
    ]


@router.patch("/mfa/webauthn/credentials/{credential_id}", summary="Renombrar passkey")
def webauthn_rename_credential(
    credential_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cred = _svc.get_active_webauthn_credential(db, credential_id, current_user.id)
    if not cred:
        raise error_http(404, "no_encontrado", detail="Passkey no encontrada", que="llave_de_acceso")
    nombre = str(payload.get("name") or "").strip()[:100]
    if not nombre:
        raise error_http(422, "nombre_vacio")
    cred.name = nombre
    _svc.commit_db(db)
    return {"ok": True, "id": cred.id, "name": cred.name}


@router.delete("/mfa/webauthn/credentials/{credential_id}", summary="Eliminar passkey")
def webauthn_delete_credential(
    credential_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cred = _svc.get_active_webauthn_credential(db, credential_id, current_user.id)
    if not cred:
        raise error_http(404, "no_encontrado", detail="Passkey no encontrada", que="llave_de_acceso")
    from app.services.seguridad_de_cuentas.mfa import puede_quitarse_el_factor
    puede_quitarse_el_factor(db, current_user, "webauthn")
    cred.is_active = False
    remaining = _svc.has_remaining_active_credentials(db, current_user.id, credential_id)
    if not remaining and not current_user.mfa_secret:
        current_user.mfa_enabled = False
    from app.services.audit import audit_log
    audit_log(db, current_user, "PASSKEY_REMOVED", "users", current_user.id, current_user.email,
              old_values={"credential_id": cred.id, "name": cred.name},
              new_values={"mfa_enabled": bool(current_user.mfa_enabled)})
    _svc.commit_db(db)
    return {"ok": True}


# ── WebAuthn / Passkey Authentication ─────────────────────────────────────────

@router.post("/mfa/webauthn/authenticate/start", summary="Iniciar login con passkey")
@limiter.limit("15/minute")
def webauthn_auth_start(
    request: Request,
    payload: WebAuthnAuthStartIn = Body(...),
    db: Session = Depends(sesion_de_sistema("login: segundo factor")),
):
    try:
        from webauthn import generate_authentication_options, options_to_json
        from webauthn.helpers.structs import PublicKeyCredentialDescriptor, UserVerificationRequirement
    except ImportError:
        raise error_http(503, "dependencia_no_instalada", detail="webauthn no instalado — ejecuta: pip install webauthn", paquete="webauthn")

    mfa_challenge_token = payload.mfa_challenge_token
    if not mfa_challenge_token:
        raise error_http(400, "mfa_challenge_requerido", detail="mfa_challenge_token requerido")

    mfa_data, _ = _read_mfa_challenge(db, mfa_challenge_token)
    user_id = mfa_data.get("sub")
    user = _svc.lookup_user_by_id_active(db, user_id)
    if not user:
        raise error_http(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")

    creds = _svc.get_active_user_credentials(db, user.id)
    if not creds:
        raise error_http(400, "sin_passkeys")

    allow_credentials = [
        PublicKeyCredentialDescriptor(id=_b64url_decode(c.credential_id))
        for c in creds
    ]
    options = generate_authentication_options(
        rp_id=settings.WEBAUTHN_RP_ID,
        allow_credentials=allow_credentials,
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    challenge = _b64url_encode(options.challenge)
    webauthn_challenge_token = _create_ephemeral_token(
        token_type="webauthn_auth_challenge",  # noqa: S106
        subject=user.id,
        challenge=challenge,
    )

    return {
        "options": json.loads(options_to_json(options)),
        "webauthn_challenge_token": webauthn_challenge_token,
    }


@router.post("/mfa/webauthn/authenticate/finish", summary="Finalizar login con passkey")
@limiter.limit("15/minute")
def webauthn_auth_finish(
    request: Request,
    response: Response,
    payload: WebAuthnAuthFinishIn = Body(...),
    db: Session = Depends(sesion_de_sistema("login: segundo factor")),
):
    try:
        from webauthn import verify_authentication_response
    except ImportError:
        raise error_http(503, "dependencia_no_instalada", detail="webauthn no instalado — ejecuta: pip install webauthn", paquete="webauthn")

    mfa_challenge_token = payload.mfa_challenge_token
    webauthn_challenge_token = payload.webauthn_challenge_token
    credential = payload.credential
    if not mfa_challenge_token or not webauthn_challenge_token or not credential:
        raise error_http(400, "webauthn_datos_obligatorios", detail="mfa_challenge_token, webauthn_challenge_token y credential son obligatorios", campos="mfa_challenge_token, webauthn_challenge_token, credential")

    mfa_data, challenge_row = _read_mfa_challenge(db, mfa_challenge_token)
    user_id = mfa_data.get("sub")

    webauthn_data = _read_ephemeral_token(webauthn_challenge_token, "webauthn_auth_challenge")
    if webauthn_data.get("sub") != user_id:
        raise error_http(401, "webauthn_challenge_no_valido", detail="webauthn_challenge_token inválido")

    credential_id = credential.get("id")
    if not credential_id:
        raise error_http(400, "webauthn_credencial_no_valida", detail="Credential inválida")

    cred = _svc.get_webauthn_credential_for_auth(db, user_id, credential_id)
    if not cred:
        raise error_http(401, "passkey_no_reconocida")

    try:
        verification = verify_authentication_response(
            credential=credential,
            expected_challenge=webauthn_data.get("challenge", ""),
            expected_rp_id=settings.WEBAUTHN_RP_ID,
            expected_origin=settings.WEBAUTHN_ORIGIN,
            credential_public_key=_b64url_decode(cred.public_key),
            credential_current_sign_count=cred.sign_count,
            require_user_verification=True,
        )
    except Exception as exc:
        raise error_http(401, "webauthn_autenticacion_no_valida", detail=f"Autenticación WebAuthn inválida: {exc}")

    user = _svc.lookup_user_by_id_active(db, user_id)
    if not user:
        raise error_http(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")

    cred.sign_count = int(getattr(verification, "new_sign_count", cred.sign_count))
    cred.last_used_at = datetime.now(timezone.utc)

    from app.services import entrada_service as _entrada
    org = _entrada.confirmar(db, user, request, mfa_data.get("org"))
    access_token, new_refresh_token, new_jti = _entrada.emitir_tokens(user, org)
    _consume_mfa_challenge(challenge_row)
    register_or_rotate_user_session(
        db=db,
        user_id=user.id,
        request=request,
        refresh_token_jti=new_jti,
        auth_method="webauthn",
    )
    _svc.commit_db(db)

    _set_auth_cookies(response, access_token, new_refresh_token)
    return {
        "access_token":  access_token,
        "refresh_token": new_refresh_token,
        "token_type":    "bearer",
        "user": {
            "id": user.id, "email": user.email,
            "full_name": user.full_name,
            "role": user.role.value if hasattr(user.role, "value") else str(user.role),
        }
    }


# ── Passkey sin contrasena ───────────────────────────────────────────────────
# Auditoria 2026-11: el boton «Entrar con passkey» del login llamaba a
# /auth/login con la contrasena vacia: 401 y un intento fallido mas en la
# cuenta. Ahora hay un flujo propio: el navegador ofrece las passkeys
# descubribles de este sitio, el usuario elige una y verifica (huella, PIN) y
# la credencial identifica al usuario. La verificacion de usuario es
# obligatoria, asi que cuenta como dos factores (tener el dispositivo y
# desbloquearlo): no se pide TOTP despues.

def _sin_contrasena_permitido(db: Session) -> bool:
    from app.services.settings_service import get_runtime_bool
    v = get_runtime_bool(db, "PASSKEY_PASSWORDLESS_ENABLED")
    return settings.PASSKEY_PASSWORDLESS_ENABLED if v is None else bool(v)


@router.post("/passkey/login/start", summary="Iniciar acceso con passkey (sin contraseña)")
@limiter.limit("15/minute")
def passkey_login_start(request: Request, db: Session = Depends(sesion_de_sistema("login: passkey"))):
    try:
        from webauthn import generate_authentication_options, options_to_json
        from webauthn.helpers.structs import UserVerificationRequirement
    except ImportError:
        raise error_http(503, "dependencia_no_instalada", detail="webauthn no instalado — ejecuta: pip install webauthn", paquete="webauthn")
    if not _sin_contrasena_permitido(db):
        raise error_http(403, "passkey_sin_contrasena_desactivado")
    options = generate_authentication_options(
        rp_id=settings.WEBAUTHN_RP_ID,
        allow_credentials=[],
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    token = _create_ephemeral_token(
        token_type="webauthn_passwordless_challenge",  # noqa: S106
        subject="passwordless",
        challenge=_b64url_encode(options.challenge),
    )
    return {"options": json.loads(options_to_json(options)), "webauthn_challenge_token": token}


@router.post("/passkey/login/finish", summary="Completar acceso con passkey (sin contraseña)")
@limiter.limit("15/minute")
def passkey_login_finish(
    request: Request,
    response: Response,
    payload: dict = Body(...),
    db: Session = Depends(sesion_de_sistema("login: passkey")),
):
    try:
        from webauthn import verify_authentication_response
    except ImportError:
        raise error_http(503, "dependencia_no_instalada", detail="webauthn no instalado — ejecuta: pip install webauthn", paquete="webauthn")
    if not _sin_contrasena_permitido(db):
        raise error_http(403, "passkey_sin_contrasena_desactivado")
    credential = payload.get("credential") or {}
    datos = _read_ephemeral_token(payload.get("webauthn_challenge_token") or "", "webauthn_passwordless_challenge")
    cred = _svc.get_credential_by_credential_id(db, credential.get("id") or "")
    if not cred or not cred.is_active:
        raise error_http(401, "passkey_no_reconocida")
    try:
        verification = verify_authentication_response(
            credential=credential,
            expected_challenge=datos.get("challenge", ""),
            expected_rp_id=settings.WEBAUTHN_RP_ID,
            expected_origin=settings.WEBAUTHN_ORIGIN,
            credential_public_key=_b64url_decode(cred.public_key),
            credential_current_sign_count=cred.sign_count,
            require_user_verification=True,
        )
    except Exception as exc:
        raise error_http(401, "webauthn_autenticacion_no_valida", detail=f"Autenticación WebAuthn inválida: {exc}")
    user = _svc.lookup_user_by_id_active(db, cred.user_id)
    if not user:
        raise error_http(401, "usuario_no_encontrado_o_inactivo")
    from app.services import entrada_service as _entrada
    try:
        org = _entrada.decidir(db, user, request)
    except _entrada.EleccionPendiente as pendiente:
        # La passkey ya prueba quien es: falta elegir empresa, como tras la contrasena.
        _svc.commit_db(db)
        from app.schemas.users import UserPublic
        return {"token_type": "bearer", "organization_selection_required": True,
                "organizations": [_entrada.resumen(o) for o in pendiente.organizaciones],
                "selection_token": _entrada.token_de_eleccion(user),
                "user": UserPublic.model_validate(user).model_dump(mode="json")}

    cred.sign_count = int(getattr(verification, "new_sign_count", cred.sign_count))
    cred.last_used_at = datetime.now(timezone.utc)
    access_token, new_refresh_token, new_jti = _entrada.emitir_tokens(user, org)
    register_or_rotate_user_session(db=db, user_id=user.id, request=request,
                                    refresh_token_jti=new_jti, auth_method="passkey")
    _svc.commit_db(db)
    _set_auth_cookies(response, access_token, new_refresh_token)
    from app.core.modulos import con_rutas_cerradas
    from app.schemas.users import UserPublic
    return {"token_type": "bearer", "user": UserPublic.model_validate(con_rutas_cerradas(db, user)).model_dump(mode="json")}
