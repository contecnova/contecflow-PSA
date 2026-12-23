import bcrypt
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
from app.core.config import settings
from app.models.client_portal import ClientUser

logger = logging.getLogger(__name__)


# Las claves JWT las gestiona un servicio (BD, rotacion). `app/core` no importa
# servicios al cargarse (auditoria 2026-11, #43): se cargan al usarlas.
def get_jwt_signing_key():
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.key_management import get_jwt_signing_key as _clave
    return _clave()


def get_jwt_verification_keys(kid=None):
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.key_management import get_jwt_verification_keys as _claves
    return _claves(kid) if kid else _claves()


ALGORITHM = settings.JWT_ALGORITHM


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def get_password_hash(password: str) -> str:
    # BCRYPT_ROUNDS configurable; default 12. Subir a 14+ en producción.
    rounds = getattr(settings, "BCRYPT_ROUNDS", 12)
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=rounds)).decode()


def validate_password_policy(password: str, db=None, org_id: Optional[str] = None) -> tuple[bool, Optional[str]]:
    """Validate password against configured policy and return (ok, error_message).

    When ``db`` is provided the policy resolves through the runtime-flags
    service (UI overrides → env fallback). When called without ``db`` (legacy
    callers) it falls back to the env values directly.
    """
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.settings_service import get_runtime_namespace
    if db is not None:
        _p = get_runtime_namespace(db, {
            "MIN_PASSWORD_LENGTH": "int",
            "PASSWORD_REQUIRE_UPPERCASE": "bool",
            "PASSWORD_REQUIRE_LOWERCASE": "bool",
            "PASSWORD_REQUIRE_DIGIT": "bool",
            "PASSWORD_REQUIRE_SPECIAL": "bool",
        }, org_id=org_id)
    else:
        _p = settings
    if len(password) < _p.MIN_PASSWORD_LENGTH:
        return False, f"La contraseña debe tener al menos {_p.MIN_PASSWORD_LENGTH} caracteres"
    if _p.PASSWORD_REQUIRE_UPPERCASE and not re.search(r"[A-Z]", password):
        return False, "La contraseña debe incluir al menos una letra mayúscula"
    if _p.PASSWORD_REQUIRE_LOWERCASE and not re.search(r"[a-z]", password):
        return False, "La contraseña debe incluir al menos una letra minúscula"
    if _p.PASSWORD_REQUIRE_DIGIT and not re.search(r"\d", password):
        return False, "La contraseña debe incluir al menos un número"
    if _p.PASSWORD_REQUIRE_SPECIAL and not re.search(r"[^A-Za-z0-9]", password):
        return False, "La contraseña debe incluir al menos un carácter especial"
    return True, None


def codigo_de_politica_de_contrasena(mensaje: str | None) -> tuple[str, dict]:
    """(codigo, params) del mensaje de `validate_password_policy` (19-11-2026):
    la interfaz lo traduce (`err_srv.<codigo>`); `detail` sigue con el texto."""
    texto = mensaje or ""
    m = re.search(r"al menos (\d+) caracteres", texto)
    if m:
        return "contrasena_min_caracteres", {"n": int(m.group(1))}
    for clave, codigo in (("mayúscula", "contrasena_sin_mayuscula"), ("minúscula", "contrasena_sin_minuscula"),
                          ("número", "contrasena_sin_numero"), ("especial", "contrasena_sin_especial")):
        if clave in texto:
            return codigo, {}
    return "contrasena_no_cumple_politica", {}


_JWT_RESERVED_CLAIMS = {"sub", "exp", "iat", "type", "jti"}


def _token_ttl_minutes(db=None, org_id: Optional[str] = None) -> int:
    if db is not None:
        # import tardío: los tests sustituyen `get_runtime_int`
        from app.services.settings_service import get_runtime_int
        expire = get_runtime_int(db, "ACCESS_TOKEN_EXPIRE_MINUTES", org_id) or settings.ACCESS_TOKEN_EXPIRE_MINUTES
        max_m  = get_runtime_int(db, "ACCESS_TOKEN_MAX_MINUTES",    org_id) or settings.ACCESS_TOKEN_MAX_MINUTES
    else:
        expire = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        max_m  = settings.ACCESS_TOKEN_MAX_MINUTES
    return min(expire, max_m)


def _refresh_ttl_days(db=None, org_id: Optional[str] = None) -> int:
    if db is not None:
        # import tardío: los tests sustituyen `get_runtime_int`
        from app.services.settings_service import get_runtime_int
        return get_runtime_int(db, "REFRESH_TOKEN_EXPIRE_DAYS", org_id) or settings.REFRESH_TOKEN_EXPIRE_DAYS
    return settings.REFRESH_TOKEN_EXPIRE_DAYS


def create_access_token(subject: str, extra: dict = None, expires_delta: timedelta = None, db=None, org_id: Optional[str] = None) -> str:
    delta = expires_delta if expires_delta is not None else timedelta(minutes=_token_ttl_minutes(db, org_id))
    expire = datetime.now(timezone.utc) + delta
    safe_extra = {k: v for k, v in (extra or {}).items() if k not in _JWT_RESERVED_CLAIMS}
    payload = {"sub": subject, "exp": expire, "type": "access", **safe_extra}
    kid, key = get_jwt_signing_key()
    return jwt.encode(payload, key, algorithm=ALGORITHM, headers={"kid": kid})


def create_mfa_challenge_token(subject: str, org: Optional[str] = None) -> str:
    """Short-lived token used to complete MFA after password validation.

    `org`: la empresa ya decidida al entrar; la sesion que se abra tras el
    segundo factor sera de esa empresa.
    """
    expire = datetime.now(timezone.utc) + timedelta(minutes=5)
    jti = str(uuid.uuid4())
    payload = {
        "sub": subject,
        "exp": expire,
        "type": "mfa_challenge",
        "purpose": "login",
        "jti": jti,
    }
    if org:
        payload["org"] = org
    kid, key = get_jwt_signing_key()
    return jwt.encode(payload, key, algorithm=ALGORITHM, headers={"kid": kid}), jti


def create_refresh_token(subject: str, db=None, org_id: Optional[str] = None,
                         org: Optional[str] = None) -> tuple[str, str]:
    """Returns (token, jti). The jti must be stored per-user for rotation validation.

    `org`: la empresa activa de la sesion; el refresco la conserva.
    """
    expire = datetime.now(timezone.utc) + timedelta(days=_refresh_ttl_days(db, org_id))
    jti = str(uuid.uuid4())
    kid, key = get_jwt_signing_key()
    token = jwt.encode(
        {"sub": subject, "exp": expire, "type": "refresh", "jti": jti, **({"org": org} if org else {})},
        key,
        algorithm=ALGORITHM,
        headers={"kid": kid},
    )
    return token, jti


def decode_token(token: str, verificar_caducidad: bool = True) -> Optional[dict]:
    """Datos del JWT o None. `verificar_caducidad=False` (PENDIENTE 162): la firma se comprueba igual, pero el
    `exp` lo mira quien llama con el reloj único (`timeutil`); para tokens propios firmados con ese reloj."""
    opciones = None if verificar_caducidad else {"verify_exp": False}
    try:
        keys = get_jwt_verification_keys()
        kid = None
        try:
            kid = jwt.get_unverified_header(token).get("kid")
        # intentional: best-effort fallback, log noise outweighs diagnostic value
        except Exception:
            # PENDIENTE 55 [A2]: un token mal formado es entrada del cliente; con `warning` y traza, cada
            # petición basura escribía una traza completa (el ZAP las multiplicó). Sin traza y en debug.
            logger.debug("decode_token: cabecera de token no legible")
            kid = None

        if kid and kid not in keys:
            # 23-11-2026 (02 A37): kid que no está en la caché = lo acaba de
            # rotar otro proceso; se recarga el llavero una vez.
            keys = get_jwt_verification_keys(kid=kid)
        if kid and kid in keys:
            return jwt.decode(token, keys[kid], algorithms=[ALGORITHM], options=opciones)

        # Fallback for legacy tokens without kid or stale kid values
        for key in keys.values():
            try:
                return jwt.decode(token, key, algorithms=[ALGORITHM], options=opciones)
            # intentional: best-effort fallback, log noise outweighs diagnostic value
            except Exception:
                logger.debug("decode_token: excepcion ignorada", exc_info=True)
                continue
        return None
    except jwt.ExpiredSignatureError:
        logger.debug("JWT token expired")
        return None
    except jwt.PyJWTError as e:
        logger.warning(f"JWT decode failed: {e}")
        return None


def decode_token_de_peticion(request, token: str) -> Optional[dict]:
    """`decode_token` una sola vez por petición (memo en `request.state`).

    Auditoría 22-11-2026 (01 B11): el límite de peticiones, la zona horaria, las
    guardas globales (GRC/ABAC residuales), `get_current_user` y la pista del log
    decodificaban el mismo JWT hasta cinco veces por petición. El memo vive en la
    petición: no sobrevive a ella, así que una clave retirada o un token caducado
    no se aceptan por caché en la petición siguiente. Devuelve una copia.
    """
    estado = getattr(request, "state", None)
    memo = getattr(estado, "_jwt_memo", None) if estado is not None else None
    if memo is None:
        memo = {}
        if estado is not None:
            try:
                estado._jwt_memo = memo
            except Exception:  # un estado sin atributos: sin memo
                logger.debug("decode_token_de_peticion: excepcion ignorada", exc_info=True)
    if token not in memo:
        memo[token] = decode_token(token)
    datos = memo[token]
    return dict(datos) if isinstance(datos, dict) else datos


def verify_client_token(token: str, db):
    """Verify a client portal JWT token and return the ClientUser.

    Uses the dedicated CLIENT_PORTAL_SECRET key only — never the backend
    JWT signing keys — so client tokens cannot be accepted as backend
    user tokens and vice-versa.
    """
    try:
        payload = jwt.decode(token, settings.CLIENT_PORTAL_SECRET, algorithms=[ALGORITHM])
        if payload.get("type") != "client":
            return None
        uid = payload.get("sub")
        if not uid:
            return None
        # Auditoria 2026-11 (#23): contacto desactivado o token revocado al
        # cerrar sesion -> fuera, en cada peticion.
        from app.services.client_portal_service.autenticacion import token_de_cliente_revocado
        if token_de_cliente_revocado(payload):
            return None
        return db.query(ClientUser).filter(ClientUser.id == uid, ClientUser.is_active == True).first()
    except Exception as e:
        logger.debug(f"Client token validation failed: {e}", exc_info=False)
        return None


# Auditoría 22-11-2026 (01 §4, M9): se retira la guarda a mano de los endpoints de ABAC
# (`verify_admin_or_governance_role`): esas rutas exigen `gobierno.administrar` en la firma.
