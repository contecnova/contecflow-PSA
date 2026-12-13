"""Respaldo local del almacén (sin S3): límites por tipo y cuota total (PENDIENTE 76, docs/ALMACENAMIENTO.md §local).

Todo fichero va por `app/services/s3_service.py`. Con S3 configurado (`AWS_S3_*`, también MinIO con
`AWS_S3_ENDPOINT_URL`) va al bucket y se descarga o se ve (vídeo) con URL firmada. Sin S3 se guarda en `uploads/`,
que es solo para pruebas y demo, con dos frenos para que el disco no se llene:

- **por fichero y tipo** (`ALMACEN_LOCAL_MAX_MB_POR_TIPO`, p. ej. `video:200,documento:50`): más grande, 413
  `almacen_local_fichero_grande`;
- **cuota total** (`ALMACEN_LOCAL_CUOTA_MB`): si el fichero la supera, 507 `almacen_local_lleno`. Desde
  `ALMACEN_LOCAL_AVISO_PCT` % Configuración → Almacenamiento lo avisa (`estado()`), junto al aviso fijo de que se
  está en almacenamiento local y de cómo pasar a S3 (`scripts/migrar_almacen_a_s3.py`, `setup migrar-almacen-s3`).

Medir `uploads/` recorre el árbol: se hace como mucho cada `_CADUCIDAD_S` y entre medias se suma lo escrito.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Optional

from app.core.config import settings

_MB = 1024 * 1024
_CADUCIDAD_S = 60.0

#: Tipo de cada extensión (lo demás, `otro`).
_TIPOS = {
    "video": {"mp4", "webm", "mov", "m4v", "ogv", "3gp"},
    "presentacion": {"ppt", "pptx", "odp", "key"},
    "documento": {"pdf", "doc", "docx", "odt", "txt", "md", "csv", "xls", "xlsx", "ods", "json", "xml", "rtf"},
    "imagen": {"png", "jpg", "jpeg", "gif", "webp", "svg", "tif", "tiff"},
}

_cerrojo = threading.Lock()
_cache: dict = {"bytes": None, "en": 0.0}


def raiz() -> Path:
    from app.services.s3_service import _LOCAL_UPLOAD_ROOT
    return _LOCAL_UPLOAD_ROOT


def tipo_de(nombre: Optional[str]) -> str:
    ext = (nombre or "").rsplit(".", 1)[-1].lower() if nombre and "." in nombre else ""
    return next((t for t, exts in _TIPOS.items() if ext in exts), "otro")


def limites() -> dict[str, int]:
    """MB máximos por tipo, de `ALMACEN_LOCAL_MAX_MB_POR_TIPO` (`tipo:MB` separados por comas)."""
    salida: dict[str, int] = {}
    for parte in str(settings.ALMACEN_LOCAL_MAX_MB_POR_TIPO or "").split(","):
        if ":" in parte:
            tipo, mb = parte.split(":", 1)
            try:
                salida[tipo.strip()] = max(0, int(float(mb.strip())))
            except ValueError:
                continue
    return salida


def _medir() -> int:
    total = 0
    base = raiz()
    if not base.exists():
        return 0
    for carpeta, _dirs, ficheros in os.walk(base):
        for f in ficheros:
            try:
                total += os.path.getsize(os.path.join(carpeta, f))
            except OSError:
                continue
    return total


def uso_bytes(refrescar: bool = False) -> int:
    with _cerrojo:
        if refrescar or _cache["bytes"] is None or time.monotonic() - _cache["en"] > _CADUCIDAD_S:
            _cache["bytes"], _cache["en"] = _medir(), time.monotonic()
        return int(_cache["bytes"])


def sumar(tam: int) -> None:
    with _cerrojo:
        if _cache["bytes"] is not None:
            _cache["bytes"] += int(tam)


def comprobar(tam: int, nombre: Optional[str]) -> None:
    """Antes de escribir `tam` bytes en local: límite del tipo y cuota total (errores con código)."""
    from app.core.codigos_de_error import error
    tipo = tipo_de(nombre)
    max_mb = limites().get(tipo, limites().get("otro", 0))
    if max_mb and tam > max_mb * _MB:
        raise error(413, "almacen_local_fichero_grande", max_mb=max_mb, tipo=tipo)
    cuota_mb = int(settings.ALMACEN_LOCAL_CUOTA_MB or 0)
    if cuota_mb and uso_bytes() + tam > cuota_mb * _MB:
        raise error(507, "almacen_local_lleno", usado_mb=round(uso_bytes() / _MB), cuota_mb=cuota_mb)


def estado() -> dict:
    """Lo que enseña Configuración → Almacenamiento: si se está en local, cuánto ocupa y si avisar."""
    from app.services.s3_service import LocalFileStorage, almacen_de_plataforma
    local = isinstance(almacen_de_plataforma, LocalFileStorage)
    cuota_mb = int(settings.ALMACEN_LOCAL_CUOTA_MB or 0)
    usado = uso_bytes(refrescar=True) if local else 0
    pct = round(100 * usado / (cuota_mb * _MB), 1) if local and cuota_mb else None
    aviso_pct = int(settings.ALMACEN_LOCAL_AVISO_PCT or 0)
    return {"local": local, "usado_mb": round(usado / _MB, 1), "cuota_mb": cuota_mb or None, "pct": pct,
            "aviso_pct": aviso_pct, "aviso": bool(local and pct is not None and pct >= aviso_pct),
            "lleno": bool(local and pct is not None and pct >= 100), "limites_mb": limites()}
