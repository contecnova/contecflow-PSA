"""Vulnerabilidades de dependencias aceptadas con motivo (PENDIENTE 103, 22-12-2026).

Fuente única: `docs/seguridad/vulnerabilidades_aceptadas.json`. La usan `scripts/release.py` (separa las aceptadas
de las que bloquean), `scripts/ci_local.sh` y `make pip-audit` (`--ignore-vuln` de las vigentes).

Una aceptación vale mientras:
- no haya pasado su `revisar_antes` (pasado ese día vuelve a bloquear hasta que alguien la revise), y
- ninguno de sus nombres `sin_uso` aparezca en `app/` ni `scripts/` (lo vigila
  `tests/test_vulnerabilidades_aceptadas_103.py`).

    python scripts/vulnerabilidades_aceptadas.py            # imprime los argumentos --ignore-vuln de las vigentes
    python scripts/vulnerabilidades_aceptadas.py --listar   # tabla legible
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FICHERO = RAIZ / "docs" / "seguridad" / "vulnerabilidades_aceptadas.json"


def cargar() -> list[dict]:
    return json.loads(FICHERO.read_text(encoding="utf-8")).get("vulnerabilidades") or []


def vigentes(hoy: date | None = None) -> list[dict]:
    """Las aceptaciones cuyo `revisar_antes` no ha pasado."""
    hoy = hoy or date.today()
    return [v for v in cargar() if date.fromisoformat(v["revisar_antes"]) >= hoy]


def ids_vigentes(hoy: date | None = None) -> set[str]:
    return {v["id"] for v in vigentes(hoy)}


def argumentos_pip_audit(hoy: date | None = None) -> list[str]:
    args: list[str] = []
    for vid in sorted(ids_vigentes(hoy)):
        args += ["--ignore-vuln", vid]
    return args


def main(argv: list[str]) -> int:
    if "--listar" in argv:
        hoy = date.today()
        for v in cargar():
            estado = "vigente" if date.fromisoformat(v["revisar_antes"]) >= hoy else "CADUCADA"
            print(f"{v['id']}  {v['paquete']} {v['version']}  {estado} (revisar antes de {v['revisar_antes']})")
            print(f"    {v['motivo']}")
        return 0
    print(" ".join(argumentos_pip_audit()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
