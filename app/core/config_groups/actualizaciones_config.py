"""
Sistema de actualizaciones de la plataforma (PENDIENTE 53, docs/DECISIONES.md §4).

Los valores por defecto viven en `app/core/actualizaciones_ajustes.py` (una sola lista), porque también los usa
`scripts/actualizar.py` en el anfitrión sin la aplicación. Documentados en `.env.example`,
docs/REFERENCIA_DE_AJUSTES.md y docs/DESPLIEGUE.md («Actualizaciones desde Configuración»). Son de la instalación,
no de una empresa: solo el `.env` (no hay edición en caliente).

NOTE: This is a *mixin* — see `app.core.config_groups` package docstring.
"""
from pydantic import Field

from app.core.actualizaciones_ajustes import DEFECTOS as _D


class ActualizacionesSettingsMixin:
    ACTUALIZACIONES_ORIGEN: str = Field(default=_D["ACTUALIZACIONES_ORIGEN"], description="Origen de las versiones publicadas: API de GitHub Releases o carpeta con versiones/<v>/.")
    ACTUALIZACIONES_TOKEN: str = Field(default=_D["ACTUALIZACIONES_TOKEN"], description="Token de lectura del origen (repositorio privado). Secreto: solo en .env.")
    ACTUALIZACIONES_PREPUBLICACIONES: bool = Field(default=_D["ACTUALIZACIONES_PREPUBLICACIONES"], description="Ofrecer también prepublicaciones (-rc).")
    ACTUALIZACIONES_DIR: str = Field(default=_D["ACTUALIZACIONES_DIR"], description="Carpeta de trabajo: órdenes, descargas, copias previas, diario y versión instalada.")
    ACTUALIZACIONES_FIRMANTES: str = Field(default=_D["ACTUALIZACIONES_FIRMANTES"], description="Firmantes permitidos de la instalación (allowed_signers) para la firma del manifiesto.")
    ACTUALIZACIONES_MODO: str = Field(default=_D["ACTUALIZACIONES_MODO"], description="docker o local: cómo se copian la base, se migra y se reinicia.")
    ACTUALIZACIONES_EJECUTOR: str = Field(default=_D["ACTUALIZACIONES_EJECUTOR"], description="anfitrion (setup actualizar / actualizar.py vigilar) o proceso (la API lo lanza al aprobar).")
    ACTUALIZACIONES_CMD_MIGRAR: str = Field(default=_D["ACTUALIZACIONES_CMD_MIGRAR"], description="Orden de migración en modo local (vacío: python scripts/migrar.py).")
    ACTUALIZACIONES_CMD_PARAR: str = Field(default=_D["ACTUALIZACIONES_CMD_PARAR"], description="Orden que para la aplicación antes de la copia previa (vacío: api, worker y beat en Docker; setup dev stop en local).")
    ACTUALIZACIONES_CMD_REINICIO: str = Field(default=_D["ACTUALIZACIONES_CMD_REINICIO"], description="Orden de reinicio (vacío: setup dev stop/start en local, docker_stack.py reconstruir en Docker).")
    ACTUALIZACIONES_URL_SALUD: str = Field(default=_D["ACTUALIZACIONES_URL_SALUD"], description="URL de salud tras reiniciar (vacío: BACKEND_URL/health).")
    ACTUALIZACIONES_SALUD_INTENTOS: int = Field(default=_D["ACTUALIZACIONES_SALUD_INTENTOS"], description="Intentos de la comprobación de salud.")
    ACTUALIZACIONES_SALUD_ESPERA_S: int = Field(default=_D["ACTUALIZACIONES_SALUD_ESPERA_S"], description="Segundos entre intentos de salud.")
    ACTUALIZACIONES_TIMEOUT_S: int = Field(default=_D["ACTUALIZACIONES_TIMEOUT_S"], description="Tiempo máximo de cada consulta o descarga del origen.")
    ACTUALIZACIONES_PASO_TIMEOUT_S: int = Field(default=_D["ACTUALIZACIONES_PASO_TIMEOUT_S"], description="Tiempo máximo de la migración y del reinicio.")
    ACTUALIZACIONES_MAX_MB: int = Field(default=_D["ACTUALIZACIONES_MAX_MB"], description="Tamaño máximo de cada descarga (MB).")
    ACTUALIZACIONES_CONSULTA_CADA_S: int = Field(default=_D["ACTUALIZACIONES_CONSULTA_CADA_S"], description="Segundos que vale la última consulta al origen antes de repetirla.")
    ACTUALIZACIONES_EXIGIR_CAB: bool = Field(default=_D["ACTUALIZACIONES_EXIGIR_CAB"], description="Exigir referencia del cambio aprobado por el CAB para proponer.")
    ACTUALIZACIONES_COPIAS_CONSERVAR: int = Field(default=_D["ACTUALIZACIONES_COPIAS_CONSERVAR"], description="Copias previas que se conservan (llevan datos personales).")
    ACTUALIZACIONES_CONSERVAR: str = Field(default=_D["ACTUALIZACIONES_CONSERVAR"], description="Rutas que la instalación de una versión nunca toca (separadas por comas).")
    ACTUALIZACIONES_VIGILAR_CADA_S: int = Field(default=_D["ACTUALIZACIONES_VIGILAR_CADA_S"], description="Segundos entre comprobaciones de `scripts/actualizar.py vigilar`.")
