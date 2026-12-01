"""Verificación de firmas de los webhooks entrantes: una sola implementación (D-17, 01-12-2026).

Cada emisor firma a su manera (cabecera, prefijo, hex o base64, qué se firma), pero las piezas son
siempre las mismas: un HMAC sobre unos bytes, comparado en tiempo constante, o un token compartido.
Aquí viven esas piezas; los adaptadores de cada proveedor (GitHub, GitLab, Stripe, Jira, Slack,
WhatsApp, DocuSign, Adobe Sign, Zoom, Recall, Twilio, disparadores y canal del chat) solo deciden qué
bytes y qué cabecera.

Reglas comunes:
- comparación SIEMPRE con `hmac.compare_digest` (nunca `==`: filtra por tiempo);
- sin secreto configurado, la firma no vale (nunca «sin secreto = abierto»);
- valores vacíos o `None` no valen.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
from typing import Iterable, Optional, Union

Bytes = Union[bytes, str]

_ALGORITMOS = {"sha1": hashlib.sha1, "sha256": hashlib.sha256, "sha512": hashlib.sha512}


def _b(valor: Bytes) -> bytes:
    return valor if isinstance(valor, bytes) else (valor or "").encode()


def hmac_bytes(secreto: Bytes, mensaje: Bytes, algoritmo: str = "sha256") -> bytes:
    """HMAC en bruto de `mensaje` con `secreto`."""
    return hmac.new(_b(secreto), _b(mensaje), _ALGORITMOS[algoritmo]).digest()


def hmac_hex(secreto: Bytes, mensaje: Bytes, algoritmo: str = "sha256") -> str:
    """HMAC en hexadecimal (GitHub, Slack, WhatsApp, Stripe, Zoom, disparadores)."""
    return hmac.new(_b(secreto), _b(mensaje), _ALGORITMOS[algoritmo]).hexdigest()


def hmac_b64(secreto: Bytes, mensaje: Bytes, algoritmo: str = "sha256") -> str:
    """HMAC en base64 (DocuSign, Twilio, Recall/Svix)."""
    return base64.b64encode(hmac_bytes(secreto, mensaje, algoritmo)).decode()


def iguales(a: Optional[Bytes], b: Optional[Bytes]) -> bool:
    """Comparación en tiempo constante; vacío o `None` nunca es igual."""
    if not a or not b:
        return False
    return hmac.compare_digest(_b(a), _b(b))


def alguna_igual(esperada: Optional[Bytes], recibidas: Iterable[Optional[Bytes]]) -> bool:
    """`True` si alguna de `recibidas` es igual a `esperada` (cabeceras con varias firmas)."""
    resultado = False
    for r in recibidas:
        resultado |= iguales(esperada, r)   # sin cortocircuito: mismo tiempo con o sin acierto
    return resultado


def verificar_hmac(secreto: Optional[Bytes], mensaje: Bytes, recibida: Optional[str], *, prefijo: str = "",
                   codificacion: str = "hex", algoritmo: str = "sha256") -> bool:
    """`recibida` == prefijo + HMAC(`secreto`, `mensaje`) en `codificacion` (hex o base64)."""
    if not secreto or not recibida:
        return False
    calculada = hmac_hex(secreto, mensaje, algoritmo) if codificacion == "hex" else hmac_b64(secreto, mensaje, algoritmo)
    return iguales(prefijo + calculada, recibida.strip())


def verificar_token(esperado: Optional[Bytes], recibido: Optional[Bytes]) -> bool:
    """Token compartido (Jira, alertas de monitorización, correo entrante, verify token de Meta)."""
    if isinstance(recibido, str):
        recibido = recibido.strip()
    return iguales(esperado, recibido)


def huella(token: Optional[str]) -> str:
    """SHA-256 hexadecimal de un token (lo único que se guarda del token del canal del chat)."""
    return hashlib.sha256((token or "").encode()).hexdigest()
