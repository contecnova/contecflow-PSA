"""
Field-level encryption helpers for sensitive model data.

Usage:
    from app.core.encryption import encrypt_value, decrypt_value

    # Store encrypted:
    user.hourly_rate_enc = encrypt_value(str(hourly_rate))
    # Read decrypted:
    rate = decrypt_value(user.hourly_rate_enc)

The encryption key is derived from `settings.SECRET_KEY` using PBKDF2 (v1 legacy)
or HKDF with a per-record random salt (v2, current default).

v2 format: "v2:<base64-salt>.<fernet-token>"
v1 format: raw Fernet token (no prefix)  — still decryptable for backward compat.
"""
import base64
import logging
import os
from typing import Optional

from app.core.config import settings
import hashlib

logger = logging.getLogger("contecflow.encryption")


def _kms_enabled() -> bool:
    return settings.KMS_PROVIDER.lower() == "aws" and bool(settings.AWS_KMS_KEY_ID)


def _kms_client():
    # import tardío: boto3 no se carga al arrancar
    import boto3

    kwargs = {}
    if settings.AWS_KMS_REGION:
        kwargs["region_name"] = settings.AWS_KMS_REGION
    return boto3.client("kms", **kwargs)

def claves_secretas() -> list[str]:
    """SECRET_KEY y despues las anteriores (SECRET_KEY_PREVIOUS).

    Auditoria 2026-11: cambiar SECRET_KEY dejaba ilegible todo lo cifrado.
    Ahora se descifra con cualquiera de estas y se cifra siempre con la actual.
    """
    anteriores = [c.strip() for c in (settings.SECRET_KEY_PREVIOUS or "").split(",") if c.strip()]
    return [settings.SECRET_KEY] + [c for c in anteriores if c != settings.SECRET_KEY]


# ── v1 legacy: deterministic global key ───────────────────────────────────────

def _derive_key(secret: Optional[str] = None) -> bytes:
    """Derive a 32-byte Fernet key from SECRET_KEY via PBKDF2 (v1 legacy)."""
    # import tardío: cryptography.hazmat.primitives.kdf.pbkdf2 no se carga al arrancar
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import hashes
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"contecflow_field_enc_v1",
        iterations=100_000,
    )
    return base64.urlsafe_b64encode(kdf.derive((secret or settings.SECRET_KEY).encode()))


_KEY: Optional[bytes] = None


def _get_key() -> bytes:
    global _KEY
    if _KEY is None:
        _KEY = _derive_key()
    return _KEY


#: Prefijos de lo cifrado por esta capa: el ÚNICO sitio que los enumera (PENDIENTE 140). v3: llavero propio;
#: v2: derivada de SECRET_KEY; kmsv1: KMS global; env1: sobre por empresa (PENDIENTE 54).
PREFIJOS_CIFRADOS = ("v3:", "v2:", "kmsv1:", "env1:")


def esta_cifrado(valor) -> bool:
    return isinstance(valor, str) and valor.startswith(PREFIJOS_CIFRADOS)


# ── v3 (PENDIENTE 140): llavero propio, independiente de SECRET_KEY ───────────

_INFO_V3 = b"contecflow_field_enc_v3"
_avisado_sin_llavero = False


def claves_de_campo() -> list[tuple[str, bytes]]:
    """[(id, clave)] de `FIELD_ENCRYPTION_KEYS` en orden (la primera cifra). Las mal formadas se ignoran con aviso."""
    salida = []
    for trozo in (getattr(settings, "FIELD_ENCRYPTION_KEYS", "") or "").split(","):
        trozo = trozo.strip()
        if not trozo:
            continue
        try:
            clave = base64.b64decode(trozo, validate=True)
        except (ValueError, TypeError):
            clave = b""
        if len(clave) != 32:
            logger.warning("FIELD_ENCRYPTION_KEYS: una clave no es base64 de 32 bytes; se ignora")
            continue
        salida.append((hashlib.sha256(clave).hexdigest()[:12], clave))
    return salida


def _clave_v3(clave: bytes, salt: bytes) -> bytes:
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import hashes
    # import tardío: cryptography.hazmat.primitives.kdf.hkdf no se carga al arrancar
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return base64.urlsafe_b64encode(HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=_INFO_V3).derive(clave))


def _cifrar_v3(plaintext: str, kid: str, clave: bytes) -> str:
    # import tardío: cryptography.fernet no se carga al arrancar
    from cryptography.fernet import Fernet
    salt = os.urandom(16)
    token = Fernet(_clave_v3(clave, salt)).encrypt(plaintext.encode()).decode()
    return f"v3:{kid}:{base64.urlsafe_b64encode(salt).decode()}.{token}"


def _descifrar_v3(ciphertext: str) -> str:
    # import tardío: cryptography.fernet no se carga al arrancar
    from cryptography.fernet import Fernet, InvalidToken
    kid, resto = ciphertext[3:].split(":", 1)
    salt_b64, token = resto.split(".", 1)
    por_id = dict(claves_de_campo())
    if kid not in por_id:
        raise InvalidToken()
    return Fernet(_clave_v3(por_id[kid], base64.urlsafe_b64decode(salt_b64 + "=="))).decrypt(token.encode()).decode()


def necesita_recifrar(valor: Optional[str]) -> bool:
    """Lo cifrado con la clave derivada de SECRET_KEY (v1/v2) o con una clave del llavero que ya no es la primera."""
    if not valor or not claves_de_campo():
        return False
    if valor.startswith("v2:") or valor.startswith("gAAAAA"):
        return True
    return valor.startswith("v3:") and not valor.startswith(f"v3:{claves_de_campo()[0][0]}:")


# ── v2 current: per-record HKDF key ───────────────────────────────────────────

def _derive_record_key(salt: bytes, secret: Optional[str] = None) -> bytes:
    """Derive a per-record 32-byte Fernet key from SECRET_KEY + random salt via HKDF."""
    # import tardío: cryptography.hazmat.primitives.kdf.hkdf no se carga al arrancar
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import hashes
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        info=b"contecflow_field_enc_v2",
    )
    return base64.urlsafe_b64encode(hkdf.derive((secret or settings.SECRET_KEY).encode()))


def encrypt_value(plaintext: str) -> str:
    """Encrypt `plaintext` → v2 ciphertext with per-record salt.

    Format: ``v2:<base64url(16-byte-salt)>.<fernet-token>``
    """
    try:
        if _kms_enabled():
            client = _kms_client()
            enc = client.encrypt(KeyId=settings.AWS_KMS_KEY_ID, Plaintext=plaintext.encode())
            blob = base64.urlsafe_b64encode(enc["CiphertextBlob"]).decode()
            return f"kmsv1:{blob}"

        llavero = claves_de_campo()
        if llavero:                     # PENDIENTE 140: el llavero propio manda
            return _cifrar_v3(plaintext, *llavero[0])
        global _avisado_sin_llavero
        if not _avisado_sin_llavero and settings.ENVIRONMENT in ("production", "staging"):
            _avisado_sin_llavero = True
            logger.warning("Cifrado de campos con la clave derivada de SECRET_KEY: define FIELD_ENCRYPTION_KEYS "
                           "(docs/seguridad/cifrado_en_reposo.md) y recifra con scripts/recifrar_campos.py")
        from cryptography.fernet import Fernet
        salt = os.urandom(16)
        key = _derive_record_key(salt)
        token = Fernet(key).encrypt(plaintext.encode()).decode()
        salt_b64 = base64.urlsafe_b64encode(salt).decode()
        return f"v2:{salt_b64}.{token}"
    except Exception as exc:
        logger.error(f"Encryption failed: {exc}")
        raise


def _descifrar_v2(ciphertext: str) -> str:
    """Formato v2: sal HKDF por registro; prueba la clave actual y las anteriores (rotación)."""
    # import tardío: cryptography.fernet no se carga al arrancar
    from cryptography.fernet import Fernet, InvalidToken
    salt_b64, token = ciphertext[3:].split(".", 1)
    salt = base64.urlsafe_b64decode(salt_b64 + "==")  # pad for urlsafe_b64decode
    for secreto in claves_secretas():
        try:
            return Fernet(_derive_record_key(salt, secreto)).decrypt(token.encode()).decode()
        except InvalidToken:
            continue
    raise InvalidToken()


def _descifrar_heredado(ciphertext: str) -> str:
    """Compatibilidad: 1) clave v1 determinista (actual y anteriores); 2) si no, era texto sin cifrar."""
    # import tardío: cryptography.fernet no se carga al arrancar
    from cryptography.fernet import Fernet
    for secreto in claves_secretas():
        try:
            clave = _get_key() if secreto == settings.SECRET_KEY else _derive_key(secreto)
            return Fernet(clave).decrypt(ciphertext.encode()).decode()
        except Exception:
            logger.debug("decrypt_value: excepcion ignorada", exc_info=True)
            continue
    logger.warning("Decrypt fallback: treating legacy value as plaintext")
    return ciphertext


def decrypt_value(ciphertext: str) -> Optional[str]:
    """Decrypt v2 (per-record salt) or v1 (global key) ciphertext.

    Returns None on failure.
    """
    if not ciphertext:
        return None
    try:
        if ciphertext.startswith("env1:"):
            # PENDIENTE 54: sobre con la clave de datos de la empresa (docs/seguridad/cifrado_en_reposo.md).
            from app.services.cifrado.sobres import descifrar_texto
            return descifrar_texto(ciphertext)
        if ciphertext.startswith("kmsv1:"):
            blob_b64 = ciphertext[6:]
            blob = base64.urlsafe_b64decode(blob_b64.encode())
            client = _kms_client()
            dec = client.decrypt(CiphertextBlob=blob)
            return dec["Plaintext"].decode()

        if ciphertext.startswith("v3:"):
            return _descifrar_v3(ciphertext)
        if ciphertext.startswith("v2:"):
            return _descifrar_v2(ciphertext)
        return _descifrar_heredado(ciphertext)
    except Exception as exc:
        logger.warning(f"Decryption failed (value may be unencrypted plaintext): {exc}")
        return None
