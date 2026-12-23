"""Cifrado de sobres por empresa (PENDIENTE 54, docs/seguridad/cifrado_en_reposo.md §3).

- Cada empresa tiene claves de datos (DEK, AES-256) versionadas en `claves_de_cifrado`, guardadas ENVUELTAS por la
  clave maestra de su KMS (`proveedores.py`). La versión `activa` cifra lo nuevo; las `retiradas` solo descifran.
- Texto (secretos): `env1:<empresa>:<versión>:<base64(nonce || cifrado)>`. AES-256-GCM con la empresa y la versión
  como dato asociado: un criptograma copiado a otra empresa no se descifra.
- Ficheros: cabecera `CFENV1` + empresa (36) + versión (4 bytes) + nonce (12) + cifrado. Misma regla.
- Caché en memoria de las DEK desenvueltas (`KMS_CACHE_SEGUNDOS`); se vacía al rotar.
- Rotar: nueva DEK (versión n+1) y la anterior pasa a `retirada`; `recifrar_texto` pasa un secreto a la activa.
"""
from __future__ import annotations

import base64
import hashlib
import logging
import hmac
import os
import struct
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

from app.core.codigos_de_error import error
from app.core.config import settings
from app.services.cifrado import proveedores
from app.models.claves_de_cifrado import ClaveDeCifrado
from sqlalchemy.exc import OperationalError, ProgrammingError

logger = logging.getLogger(__name__)

PREFIJO_TEXTO = "env1:"
CABECERA_FICHERO = b"CFENV1"
_LARGO_EMPRESA = 36
_TEXTO_DE_HUELLA = b"contecflow/kms/huella/v1"

_cache: dict[tuple[str, int], tuple[float, bytes]] = {}
_activas: dict[str, tuple[float, Optional[int]]] = {}
_cerrojo = threading.Lock()


def huella_de(dek: bytes) -> str:
    """Valor de comprobación de una DEK (no la revela): HMAC-SHA256 de un texto fijo."""
    return hmac.new(dek, _TEXTO_DE_HUELLA, hashlib.sha256).hexdigest()


def olvidar(org: Optional[str] = None) -> None:
    with _cerrojo:
        for clave in [k for k in _cache if org is None or k[0] == org]:
            _cache.pop(clave, None)
        if org is None:
            _activas.clear()
        else:
            _activas.pop(org, None)


@contextmanager
def _sesion(org: str):
    # import tardío: los tests sustituyen `worker_db_session`
    from app.db.session import publicar_empresa, worker_db_session
    with worker_db_session() as db:
        publicar_empresa(db, org)
        yield db


def _fila(db, org: str, version: Optional[int] = None):
    q = db.query(ClaveDeCifrado).filter(ClaveDeCifrado.organization_id == org)
    q = q.filter(ClaveDeCifrado.version == version) if version is not None else q.filter(ClaveDeCifrado.estado == "activa")
    return q.order_by(ClaveDeCifrado.version.desc()).first()


def desenvolver(fila) -> bytes:
    """La DEK en claro de una fila, comprobada con su huella."""
    try:
        dek = proveedores.proveedor(fila.proveedor, fila.referencia).desenvolver(base64.b64decode(fila.dek_envuelta))
    except Exception as exc:  # el SDK de cada nube lanza sus propias excepciones
        if getattr(exc, "status_code", None):
            raise
        raise error(502, "kms_desenvolver_fallo", proveedor=fila.proveedor) from exc
    if not hmac.compare_digest(huella_de(dek), fila.huella):
        raise error(502, "kms_huella_no_coincide", version=fila.version)
    return dek


def _dek(org: str, version: int, db=None) -> bytes:
    ahora = time.monotonic()
    with _cerrojo:
        guardada = _cache.get((org, version))
    if guardada and guardada[0] > ahora:
        return guardada[1]
    if db is not None:
        fila = _fila(db, org, version)
        dek = desenvolver(fila) if fila else None
    else:
        with _sesion(org) as propia:
            fila = _fila(propia, org, version)
            dek = desenvolver(fila) if fila else None
    if dek is None:
        raise error(409, "kms_clave_no_encontrada", version=version)
    with _cerrojo:
        _cache[(org, version)] = (ahora + max(0, settings.KMS_CACHE_SEGUNDOS), dek)
    return dek


def version_activa(org: Optional[str], db=None) -> Optional[int]:
    """La versión activa de la empresa (None: no tiene clave y se cifra como siempre)."""
    if not org:
        return None
    ahora = time.monotonic()
    with _cerrojo:
        guardada = _activas.get(org)
    if guardada and guardada[0] > ahora:
        return guardada[1]
    try:
        if db is not None:
            fila = _fila(db, org)
        else:
            with _sesion(org) as propia:
                fila = _fila(propia, org)
    except (OperationalError, ProgrammingError):
        # Base sin la migración 288 (o sin tablas): no hay claves de empresa; se cifra como siempre.
        logger.warning("cifrado: claves_de_cifrado no legible; sin sobre de empresa", exc_info=True)
        return None
    version = fila.version if fila else None
    with _cerrojo:
        _activas[org] = (ahora + max(0, settings.KMS_CACHE_SEGUNDOS), version)
    return version


def _aad(org: str, version: int) -> bytes:
    return f"{org}:{version}".encode()


# ── Texto ─────────────────────────────────────────────────────────────────────

def cifrar_texto(org: str, texto: str, db=None) -> Optional[str]:
    """`env1:...` con la clave activa de la empresa; None si la empresa no tiene clave."""
    version = version_activa(org, db)
    if version is None:
        return None
    # import tardío: cryptography.hazmat.primitives.ciphers.aead no se carga al arrancar
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    cifrado = AESGCM(_dek(org, version, db)).encrypt(nonce, texto.encode(), _aad(org, version))
    return f"{PREFIJO_TEXTO}{org}:{version}:{base64.urlsafe_b64encode(nonce + cifrado).decode()}"


def partes(valor: str) -> tuple[str, int, bytes]:
    try:
        org, version, cuerpo = valor[len(PREFIJO_TEXTO):].split(":", 2)
        return org, int(version), base64.urlsafe_b64decode(cuerpo.encode())
    except (ValueError, TypeError) as exc:
        raise error(422, "kms_sobre_no_valido") from exc


def descifrar_texto(valor: str, db=None) -> str:
    # import tardío: cryptography.exceptions no se carga al arrancar
    from cryptography.exceptions import InvalidTag
    # import tardío: cryptography.hazmat.primitives.ciphers.aead no se carga al arrancar
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    org, version, cuerpo = partes(valor)
    try:
        return AESGCM(_dek(org, version, db)).decrypt(cuerpo[:12], cuerpo[12:], _aad(org, version)).decode()
    except InvalidTag as exc:
        raise error(422, "kms_sobre_no_valido") from exc


def recifrar_texto(valor: str, db=None) -> Optional[str]:
    """El mismo secreto con la clave activa de su empresa (None si ya lo está o no hay activa)."""
    org, version, _ = partes(valor)
    activa = version_activa(org, db)
    if activa is None or activa == version:
        return None
    return cifrar_texto(org, descifrar_texto(valor, db), db)


# ── Ficheros ──────────────────────────────────────────────────────────────────

def es_fichero_cifrado(datos: bytes) -> bool:
    return datos[:len(CABECERA_FICHERO)] == CABECERA_FICHERO


def cifrar_bytes(org: Optional[str], datos: bytes) -> bytes:
    """Los bytes con la clave activa de la empresa; tal cual si no tiene clave o está apagado."""
    if not org or not settings.CIFRADO_FICHEROS_LOCALES or es_fichero_cifrado(datos):
        return datos
    version = version_activa(org)
    if version is None:
        return datos
    # import tardío: cryptography.hazmat.primitives.ciphers.aead no se carga al arrancar
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    cifrado = AESGCM(_dek(org, version)).encrypt(nonce, datos, _aad(org, version))
    return CABECERA_FICHERO + org.encode().ljust(_LARGO_EMPRESA)[:_LARGO_EMPRESA] + struct.pack(">I", version) + nonce + cifrado


def cabecera_de(datos: bytes) -> tuple[str, int]:
    inicio = len(CABECERA_FICHERO)
    org = datos[inicio:inicio + _LARGO_EMPRESA].decode().strip()
    (version,) = struct.unpack(">I", datos[inicio + _LARGO_EMPRESA:inicio + _LARGO_EMPRESA + 4])
    return org, version


def descifrar_bytes(datos: bytes) -> bytes:
    if not es_fichero_cifrado(datos):
        return datos
    # import tardío: cryptography.exceptions no se carga al arrancar
    from cryptography.exceptions import InvalidTag
    # import tardío: cryptography.hazmat.primitives.ciphers.aead no se carga al arrancar
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    org, version = cabecera_de(datos)
    resto = datos[len(CABECERA_FICHERO) + _LARGO_EMPRESA + 4:]
    try:
        return AESGCM(_dek(org, version)).decrypt(resto[:12], resto[12:], _aad(org, version))
    except InvalidTag as exc:
        raise error(422, "kms_sobre_no_valido") from exc


# ── Alta y rotación ───────────────────────────────────────────────────────────

def crear_version(db, org: str, proveedor: str, referencia: Optional[str], user_id: Optional[str]):
    """Nueva DEK envuelta por el KMS indicado; la activa anterior pasa a `retirada`. No confirma."""
    if proveedor not in proveedores.nombres():
        raise error(422, "kms_proveedor_no_valido", proveedor=proveedor, validos=", ".join(proveedores.nombres()))
    dek = os.urandom(32)
    try:
        sobre = proveedores.proveedor(proveedor, referencia).envolver(dek)
    except Exception as exc:
        if getattr(exc, "status_code", None):
            raise
        raise error(502, "kms_envolver_fallo", proveedor=proveedor) from exc
    ultima = db.query(ClaveDeCifrado.version).filter(ClaveDeCifrado.organization_id == org) \
        .order_by(ClaveDeCifrado.version.desc()).first()
    ahora = datetime.now(timezone.utc)
    for anterior in db.query(ClaveDeCifrado).filter(ClaveDeCifrado.organization_id == org,
                                                    ClaveDeCifrado.estado == "activa"):
        anterior.estado, anterior.retirada_el = "retirada", ahora
    fila = ClaveDeCifrado(organization_id=org, version=(ultima[0] if ultima else 0) + 1, proveedor=proveedor,
                          referencia=(referencia or None), dek_envuelta=base64.b64encode(sobre).decode(),
                          huella=huella_de(dek), estado="activa", creada_por_user_id=user_id, comprobada_el=ahora)
    db.add(fila)
    db.flush()
    olvidar(org)
    return fila
