"""Ajustes del sistema de actualizaciones: una sola lista de valores por defecto. Solo biblioteca estándar.

La aplicación los lee de `settings` (mixin `app/core/config_groups/actualizaciones_config.py`, que toma de aquí
los valores por defecto) y `scripts/actualizar.py`, que corre en el anfitrión sin la aplicación, del entorno y del
`.env` de la instalación con `combinar`. Documentados en `.env.example` y docs/DESPLIEGUE.md.
"""
from __future__ import annotations

from pathlib import Path
from typing import Mapping

# Versión de fábrica de este código: la que informa la API (`VERSION` de `app/core/config.py`, que la toma de aquí)
# y la que toma el ejecutor del anfitrión cuando el `.env` no fija `VERSION` (antes daba 0.0.0 y la orden aprobada
# no casaba con la versión instalada que veía la aplicación).
VERSION_DE_FABRICA = "23.10.0"

DEFECTOS: dict[str, object] = {
    # Origen de las versiones publicadas: API de GitHub Releases del repositorio o carpeta con versiones/<v>/.
    "ACTUALIZACIONES_ORIGEN": "https://api.github.com/repos/contecnova/contecflow-psa/releases",
    "ACTUALIZACIONES_TOKEN": "",
    "ACTUALIZACIONES_PREPUBLICACIONES": False,
    # Carpeta de trabajo (órdenes, descargas, copias previas, diario y versión instalada). Relativa a la raíz.
    "ACTUALIZACIONES_DIR": "backups/actualizaciones",
    # Firmantes permitidos de la instalación (ancla de confianza local; formato allowed_signers).
    "ACTUALIZACIONES_FIRMANTES": "versiones/firmantes_permitidos",
    # docker (por defecto, = producción) o local (setup dev / instalación sin Docker).
    "ACTUALIZACIONES_MODO": "docker",
    # anfitrion: lo aplica `setup actualizar` / `scripts/actualizar.py vigilar` en el servidor;
    # proceso: la API lanza el ejecutor en segundo plano al aprobar (solo instalaciones locales).
    "ACTUALIZACIONES_EJECUTOR": "anfitrion",
    "ACTUALIZACIONES_CMD_MIGRAR": "",
    "ACTUALIZACIONES_CMD_REINICIO": "",
    "ACTUALIZACIONES_CMD_PARAR": "",
    "ACTUALIZACIONES_URL_SALUD": "",
    "ACTUALIZACIONES_SALUD_INTENTOS": 30,
    "ACTUALIZACIONES_SALUD_ESPERA_S": 10,
    "ACTUALIZACIONES_TIMEOUT_S": 60,
    "ACTUALIZACIONES_PASO_TIMEOUT_S": 3600,
    "ACTUALIZACIONES_MAX_MB": 2048,
    "ACTUALIZACIONES_CONSULTA_CADA_S": 21600,
    "ACTUALIZACIONES_EXIGIR_CAB": False,
    "ACTUALIZACIONES_COPIAS_CONSERVAR": 3,
    "ACTUALIZACIONES_CONSERVAR": ".env,.git,backups,uploads,.venv,venv,frontend/node_modules,logs",
    "ACTUALIZACIONES_VIGILAR_CADA_S": 60,
}


#: Ajustes de la instalación que también usa el ejecutor. `PUBLIC_URL` y `WEB_PORT` (23-12-2026, PENDIENTE 160): la
#: salud en Docker, donde el `.env` que crea setup no trae `BACKEND_URL` (ver `ejecutor.url_de_salud`).
EXTRA = ("SECRET_KEY", "BACKEND_URL", "VERSION", "PUBLIC_URL", "WEB_PORT")


def _leer_env(ruta: Path) -> dict[str, str]:
    valores: dict[str, str] = {}
    try:
        lineas = ruta.read_text(encoding="utf-8").splitlines()
    except OSError:
        return valores
    for linea in lineas:
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        valores[clave.strip()] = valor.strip().strip('"').strip("'")
    return valores


def combinar(entorno: Mapping[str, str], raiz: Path) -> dict[str, object]:
    """Ajustes para el ejecutor del anfitrión: `entorno` (el del proceso, que pasa `scripts/actualizar.py`),
    después `.env` de la instalación, después los de fábrica. Incluye `SECRET_KEY` (firma de las órdenes),
    `BACKEND_URL` y `VERSION`."""
    env = _leer_env(Path(raiz) / ".env")
    salida: dict[str, object] = {}
    for clave in [*DEFECTOS, *EXTRA]:
        bruto = entorno.get(clave) or env.get(clave)
        defecto = VERSION_DE_FABRICA if clave == "VERSION" else DEFECTOS.get(clave, "")
        if bruto is None or bruto == "":
            salida[clave] = defecto
        elif isinstance(defecto, bool):
            salida[clave] = bruto.strip().lower() in ("1", "true", "yes", "si", "sí", "on")
        elif isinstance(defecto, int):
            salida[clave] = int(bruto)
        else:
            salida[clave] = bruto
    return salida


def de_settings(settings) -> dict[str, object]:
    """Los mismos ajustes leídos de la configuración de la aplicación."""
    return {clave: getattr(settings, clave, DEFECTOS.get(clave, ""))
            for clave in [*DEFECTOS, *EXTRA]}


def entero(ajustes: Mapping, clave: str) -> int:
    return int(ajustes.get(clave) or DEFECTOS[clave])
