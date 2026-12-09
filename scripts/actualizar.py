#!/usr/bin/env python3
"""Ejecutor de las actualizaciones aprobadas en Configuración → Actualizaciones (PENDIENTE 53).

La aplicación no se reinstala a sí misma desde la petición web: al aprobarse una solicitud (con separación de
funciones) deja una **orden firmada** en `ACTUALIZACIONES_DIR/ordenes/`, y este script la aplica en el servidor
(descarga, firma, copia previa, instalación, migraciones, reinicio, salud y vuelta atrás automática). Ver
`app/services/actualizaciones/ejecutor.py` y docs/DESPLIEGUE.md («Actualizaciones desde Configuración»).

    setup.sh actualizar            setup.bat actualizar          # aplica lo aprobado (una pasada)
    python scripts/actualizar.py aplicar
    python scripts/actualizar.py vigilar                         # servicio: mira cada ACTUALIZACIONES_VIGILAR_CADA_S
    python scripts/actualizar.py estado                          # versión instalada y órdenes pendientes

Solo usa la biblioteca estándar (y `cryptography` si está): corre en el anfitrión de Docker sin la aplicación.
Salida 0 si no había nada o todo terminó bien; 1 si alguna quedó revertida o fallida; 2 si no se pudo empezar.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from app.services.actualizaciones import ajustes as aj  # noqa: E402
from app.services.actualizaciones import ejecutor as eje  # noqa: E402


def _salida_utf8() -> None:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass


def aplicar(raiz: Path) -> int:
    ajustes = aj.combinar(os.environ, raiz)
    try:
        resultados = eje.aplicar_pendientes(raiz, ajustes)
    except eje.PasoFallido as e:
        print(f"[actualizar] ERROR: {e}", file=sys.stderr)
        return 2
    if not resultados:
        print("[actualizar] No hay actualizaciones aprobadas pendientes.")
        return 0
    for r in resultados:
        print(f"[actualizar] {r.get('codigo')}: {r.get('desde')} → {r.get('hasta')}: {r['estado']}"
              + (f" ({r.get('motivo')})" if r.get("motivo") else ""))
    return 0 if all(r["estado"] == "completada" for r in resultados) else 1


def vigilar(raiz: Path) -> int:
    cada = max(aj.entero(aj.combinar(os.environ, raiz), "ACTUALIZACIONES_VIGILAR_CADA_S"), 10)
    print(f"[actualizar] Vigilando las órdenes aprobadas cada {cada} s (Ctrl+C para parar).")
    while True:
        aplicar(raiz)
        time.sleep(cada)


def estado(raiz: Path) -> int:
    ajustes = aj.combinar(os.environ, raiz)
    trabajo = eje.carpeta_de_trabajo(raiz, ajustes)
    print(f"[actualizar] Versión instalada: {eje.leer_instalada(raiz, ajustes)['version']}")
    pendientes = eje.ordenes_pendientes(trabajo)
    print(f"[actualizar] Órdenes pendientes: {len(pendientes)}")
    for o in pendientes:
        print(f"  {o.get('codigo')}: {o.get('desde')} → {o.get('hasta')} (aprobada {o.get('aprobada_el')})")
    return 0


def main(argv: list[str] | None = None) -> int:
    _salida_utf8()
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("orden", choices=("aplicar", "vigilar", "estado"), nargs="?", default="aplicar")
    p.add_argument("--raiz", default=str(RAIZ), help="carpeta de la instalación (por defecto, la de este script)")
    a = p.parse_args(argv)
    raiz = Path(a.raiz).resolve()
    return {"aplicar": aplicar, "vigilar": vigilar, "estado": estado}[a.orden](raiz)


if __name__ == "__main__":
    sys.exit(main())
