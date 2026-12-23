"""Cifrado en reposo con KMS conectable por empresa (PENDIENTE 54, docs/seguridad/cifrado_en_reposo.md).

- `proveedores`: local (clave de `.env`), AWS KMS, Azure Key Vault y Google Cloud KMS; se conectan otros con
  `proveedores.registrar`.
- `sobres`: claves de datos por empresa envueltas por el KMS; cifrado de secretos (`env1:`) y de ficheros (`CFENV1`).
- `servicio`: alta, rotación, recifrado y comprobación con auditoría; `informe`: el informe firmado y verificable.
"""
from __future__ import annotations

from typing import Optional
from app.core.encryption import encrypt_value


def cifrar_secreto(db, org: Optional[str], texto: str) -> str:
    """Un secreto de la empresa: con su clave (sobre) si la tiene; si no, como siempre (`encrypt_value`)."""
    # import tardío: ciclo con app.services.cifrado
    from app.services.cifrado import sobres
    if org:
        envuelto = sobres.cifrar_texto(org, texto, db)
        if envuelto:
            return envuelto
    return encrypt_value(texto)
