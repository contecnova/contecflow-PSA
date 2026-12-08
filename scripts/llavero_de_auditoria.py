"""Llavero de la cadena de auditoría en el `.env` (PENDIENTE 21, 06-12-2026).

`AUDIT_CHAIN_KEYS` (claves HMAC de 32 bytes en base64, separadas por comas; la primera firma, todas verifican)
separa la cadena de auditoría de `SECRET_KEY`: rotar `SECRET_KEY` ya no deja filas `unknown_key`.

- `asegurar(leer, poner, secreto)`: lo llaman `scripts/preparar_local.py` (setup.bat/setup.sh) y
  `scripts/docker_stack.py`. Si falta el llavero lo crea con una clave nueva y, detrás, las que se usaban hasta
  ahora (derivadas de `SECRET_KEY` y de `SECRET_KEY_PREVIOUS`): lo ya firmado sigue verificando aunque luego se
  rote `SECRET_KEY`. Si ya existe, no lo toca.
- `python scripts/llavero_de_auditoria.py rotar`: pone una clave nueva DELANTE y conserva las anteriores.

Sin importar la aplicación (corre antes de instalar dependencias).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import sys
from pathlib import Path
from typing import Callable

CLAVE = "AUDIT_CHAIN_KEYS"
RAIZ = Path(__file__).resolve().parents[1]


def _nueva() -> str:
    return base64.b64encode(os.urandom(32)).decode()


def heredada(secreto: str) -> str:
    """La clave que `app/db/cadena_auditoria.py` derivaba de `secreto` (misma fórmula)."""
    return base64.b64encode(hmac.new(secreto.encode(), b"contecflow/audit-chain/v1", hashlib.sha256).digest()).decode()


def asegurar(leer: Callable[[str], str], poner: Callable[[str, str], None]) -> bool:
    """Crea el llavero si falta. Devuelve True si lo ha creado."""
    if (leer(CLAVE) or "").strip():
        return False
    secretos = [leer("SECRET_KEY") or ""] + [s.strip() for s in (leer("SECRET_KEY_PREVIOUS") or "").split(",")]
    claves = [_nueva()] + [heredada(s) for s in secretos if s and len(s) >= 16]
    poner(CLAVE, ",".join(dict.fromkeys(claves)))
    return True


def rotar(leer: Callable[[str], str], poner: Callable[[str, str], None]) -> None:
    actuales = [c.strip() for c in (leer(CLAVE) or "").split(",") if c.strip()]
    if not actuales:
        asegurar(leer, poner)
        return
    poner(CLAVE, ",".join([_nueva()] + actuales))


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("asegurar", "rotar"):
        print("uso: python scripts/llavero_de_auditoria.py asegurar|rotar")
        return 2
    sys.path.insert(0, str(RAIZ / "scripts"))
    from docker_stack import ENV, Env   # mismo lector/escritor del .env que el resto del setup
    env = Env(ENV)
    if argv[0] == "rotar":
        rotar(env.leer, env.poner)
        print(f"{CLAVE}: clave nueva delante; las anteriores se conservan (siguen verificando)")
    else:
        print(f"{CLAVE}: {'creado' if asegurar(env.leer, env.poner) else 'ya estaba'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
