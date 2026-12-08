"""Asigna a su empresa las filas de `app_settings` escritas como globales antes del 29-11-2026.

Uso (desde la raíz, con el `.env` de la instalación):

    venv/bin/python scripts/asignar_filas_globales.py                 # solo informa (no escribe)
    venv/bin/python scripts/asignar_filas_globales.py --aplicar       # asigna y confirma
    venv/bin/python scripts/asignar_filas_globales.py --informe x.json

Qué hace y por qué: `app/services/filas_globales.py` y docs/seguridad/multitenant.md §6.6.
Idempotente (solo mira filas sin empresa). Deja constancia de TODO en el informe
JSON (por defecto `docs/seguridad/informes/filas_globales_<fecha>.json`): las
asignadas, las que no se pueden atribuir y los conflictos. Haz copia antes
(`scripts/copia_antes_de_migrar.py`).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import app.models  # noqa: E402,F401 — registra todas las tablas
from app.db.contexto_de_tenant import declarar_sistema  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services.filas_globales import asignar, resumen  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--aplicar", action="store_true", help="escribe (sin esto, solo informa)")
    p.add_argument("--informe", help="ruta del informe JSON")
    p.add_argument("--solo-si-hay", action="store_true",
                   help="sin filas que tratar, ni informe ni salida (lo usa scripts/migrar.py en cada setup)")
    args = p.parse_args(argv)

    ahora = datetime.now(timezone.utc)
    ruta = Path(args.informe) if args.informe else (
        RAIZ / "docs" / "seguridad" / "informes" / f"filas_globales_{ahora:%Y%m%d_%H%M%S}.json")
    with SessionLocal() as db:
        declarar_sistema(db, "script: asignar a su empresa las filas globales de app_settings")
        informe = asignar(db, aplicar=args.aplicar)
    if args.solo_si_hay and not informe:
        return 0
    datos = {"fecha": ahora.isoformat(), "aplicado": args.aplicar, "resumen": resumen(informe), "filas": informe}
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"aplicado": args.aplicar, "resumen": datos["resumen"], "informe": str(ruta)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
