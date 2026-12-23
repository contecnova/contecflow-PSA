"""Proveedores KMS conectables (PENDIENTE 54, docs/seguridad/cifrado_en_reposo.md §2).

Cada proveedor sabe ENVOLVER y DESENVOLVER una clave de datos (DEK) con la clave maestra (KEK) que nombra
`referencia`. La DEK en claro no sale de la memoria del proceso; el KMS de la nube no la guarda.

- `local`: AES-256-GCM con `KMS_LOCAL_MASTER_KEY` (32 bytes en base64, solo en `.env`); las anteriores de
  `KMS_LOCAL_MASTER_KEY_PREVIOUS` solo desenvuelven. Para instalaciones sin nube y para desarrollo.
- `aws`: AWS KMS `Encrypt`/`Decrypt` con el ARN o alias de la clave (credenciales del entorno, como boto3).
- `azure`: Azure Key Vault `wrap_key`/`unwrap_key` con la URL de la clave (credencial por defecto de Azure).
- `gcp`: Google Cloud KMS `encrypt`/`decrypt` con el nombre del recurso de la clave (credenciales por defecto).

Los SDK de Azure y GCP son opcionales: si faltan, 422 `kms_sdk_no_instalado`. Las pruebas registran un KMS doble
con `registrar(nombre, fabrica)`; la prueba con un KMS real la hace el usuario (PENDIENTE 54).
"""
from __future__ import annotations

import base64
import hashlib
import os
from typing import Callable, Optional, Protocol

from app.core.codigos_de_error import error
from app.core.config import settings


class ProveedorKMS(Protocol):
    def envolver(self, dek: bytes) -> bytes: ...

    def desenvolver(self, sobre: bytes) -> bytes: ...


def _clave_local(texto: str) -> bytes:
    texto = (texto or "").strip()
    try:
        crudo = base64.b64decode(texto, validate=True)
        if len(crudo) == 32:
            return crudo
    except (ValueError, TypeError):  # motivo: valor no valido: se ignora
        pass
    # Una frase de paso: se deriva (SHA-256). Se avisa en el informe de cifrado («clave_local_derivada»).
    return hashlib.sha256(texto.encode()).digest()


def clave_local_configurada() -> bool:
    return bool((settings.KMS_LOCAL_MASTER_KEY or "").strip())


class KMSLocal:
    """Envoltura con AES-256-GCM: `nonce(12) || cifrado+etiqueta`; la referencia va como dato asociado."""

    def __init__(self, referencia: Optional[str]):
        if not clave_local_configurada():
            raise error(422, "kms_local_sin_clave")
        self.aad = (referencia or "local").encode()
        anteriores = [c for c in (settings.KMS_LOCAL_MASTER_KEY_PREVIOUS or "").split(",") if c.strip()]
        self.claves = [_clave_local(settings.KMS_LOCAL_MASTER_KEY)] + [_clave_local(c) for c in anteriores]

    def envolver(self, dek: bytes) -> bytes:
        # import tardío: cryptography.hazmat.primitives.ciphers.aead no se carga al arrancar
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        nonce = os.urandom(12)
        return nonce + AESGCM(self.claves[0]).encrypt(nonce, dek, self.aad)

    def desenvolver(self, sobre: bytes) -> bytes:
        # import tardío: cryptography.exceptions no se carga al arrancar
        from cryptography.exceptions import InvalidTag
        # import tardío: cryptography.hazmat.primitives.ciphers.aead no se carga al arrancar
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        for clave in self.claves:
            try:
                return AESGCM(clave).decrypt(sobre[:12], sobre[12:], self.aad)
            except InvalidTag:
                continue
        raise error(502, "kms_desenvolver_fallo", proveedor="local")


class KMSAws:
    def __init__(self, referencia: Optional[str]):
        if not referencia:
            raise error(422, "kms_referencia_obligatoria", proveedor="aws")
        # import tardío: boto3 no se carga al arrancar
        import boto3
        self.referencia = referencia
        self.cliente = boto3.client("kms", **({"region_name": settings.AWS_KMS_REGION} if settings.AWS_KMS_REGION else {}))

    def envolver(self, dek: bytes) -> bytes:
        return self.cliente.encrypt(KeyId=self.referencia, Plaintext=dek)["CiphertextBlob"]

    def desenvolver(self, sobre: bytes) -> bytes:
        return self.cliente.decrypt(CiphertextBlob=sobre, KeyId=self.referencia)["Plaintext"]


class KMSAzure:
    def __init__(self, referencia: Optional[str]):
        if not referencia:
            raise error(422, "kms_referencia_obligatoria", proveedor="azure")
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.keys.crypto import CryptographyClient
        except ImportError as exc:
            raise error(422, "kms_sdk_no_instalado", proveedor="azure",
                                 paquete="azure-identity azure-keyvault-keys") from exc
        self.cliente = CryptographyClient(referencia, credential=DefaultAzureCredential())
        self.algoritmo = settings.KMS_AZURE_ALGORITMO

    def envolver(self, dek: bytes) -> bytes:
        return self.cliente.wrap_key(self.algoritmo, dek).encrypted_key

    def desenvolver(self, sobre: bytes) -> bytes:
        return self.cliente.unwrap_key(self.algoritmo, sobre).key


class KMSGcp:
    def __init__(self, referencia: Optional[str]):
        if not referencia:
            raise error(422, "kms_referencia_obligatoria", proveedor="gcp")
        try:
            from google.cloud import kms
        except ImportError as exc:
            raise error(422, "kms_sdk_no_instalado", proveedor="gcp",
                                 paquete="google-cloud-kms") from exc
        self.referencia = referencia
        self.cliente = kms.KeyManagementServiceClient()

    def envolver(self, dek: bytes) -> bytes:
        return self.cliente.encrypt(request={"name": self.referencia, "plaintext": dek}).ciphertext

    def desenvolver(self, sobre: bytes) -> bytes:
        return self.cliente.decrypt(request={"name": self.referencia, "ciphertext": sobre}).plaintext


_FABRICAS: dict[str, Callable[[Optional[str]], ProveedorKMS]] = {
    "local": KMSLocal, "aws": KMSAws, "azure": KMSAzure, "gcp": KMSGcp,
}


def registrar(nombre: str, fabrica: Callable[[Optional[str]], ProveedorKMS]) -> None:
    """Conecta otro proveedor (o un doble en las pruebas) con el mismo contrato."""
    _FABRICAS[nombre] = fabrica


def nombres() -> list[str]:
    return list(_FABRICAS)


def proveedor(nombre: str, referencia: Optional[str]) -> ProveedorKMS:
    fabrica = _FABRICAS.get(nombre)
    if fabrica is None:
        raise error(422, "kms_proveedor_no_valido", proveedor=nombre, validos=", ".join(_FABRICAS))
    return fabrica(referencia)
