"""Columna de texto cifrada en la base (PENDIENTE 17, 06-12-2026).

Para un dato secreto pequeño que vive en la propia fila (p. ej. las credenciales de prueba de una UAT): se guarda con
`app.core.encryption.encrypt_value` (sal por fila, KMS si está configurado) y se lee descifrado. Lo antiguo en claro
se sigue leyendo (`decrypt_value` lo devuelve tal cual) hasta que la migración lo cifra.
"""
from __future__ import annotations

from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

_PREFIJOS = ("v2:", "kmsv1:", "env1:")  # env1: sobre por empresa (PENDIENTE 54)


class TextoCifrado(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None or value == "":
            return value
        if isinstance(value, str) and value.startswith(_PREFIJOS):
            return value   # ya cifrado (copia de otra fila)
        from app.core.encryption import encrypt_value
        return encrypt_value(str(value))

    def process_result_value(self, value, dialect):
        if not value:
            return value
        from app.core.encryption import decrypt_value
        return decrypt_value(value)
