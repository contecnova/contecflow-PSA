"""Audio de las reuniones en disco local (`uploads/reuniones/<empresa>/<reunión>/`).

Aparte del almacén de documentos a propósito: el audio vive poco (retención
corta, `retention.audio_days`), no tiene versiones y no debe salir a S3 de
documentos con otra retención. La clave es relativa y se valida contra la
raíz (sin `..`), igual que `LocalFileStorage.get_file_bytes`.
"""
from __future__ import annotations

import uuid
from pathlib import Path

from app.core.config import settings

RAIZ = Path(__file__).resolve().parents[3] / settings.UPLOAD_DIR / "reuniones"

_EXTENSIONES = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mpeg": "mp3", "audio/mp4": "m4a",
                "audio/wav": "wav", "audio/x-wav": "wav", "video/webm": "webm"}


def _ruta(clave: str) -> Path:
    raiz = RAIZ.resolve()
    ruta = (raiz / clave).resolve()
    if not ruta.is_relative_to(raiz):
        raise PermissionError("clave fuera del almacén de reuniones")
    return ruta


def guardar(org: str, reunion_id: str, seq: int, datos: bytes, mime: str) -> str:
    ext = _EXTENSIONES.get((mime or "").split(";")[0].strip().lower(), "bin")
    clave = f"{org or 'sin-empresa'}/{reunion_id}/{seq:05d}-{uuid.uuid4().hex[:8]}.{ext}"
    ruta = _ruta(clave)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(datos)
    return clave


def leer(clave: str) -> bytes:
    return _ruta(clave).read_bytes()


def borrar(clave: str) -> bool:
    ruta = _ruta(clave)
    if ruta.exists():
        ruta.unlink()
        return True
    return False


def borrar_prefijo(prefijo: str) -> int:
    """Borra la carpeta `prefijo` entera (`<empresa>/`). PENDIENTE 99: la baja de una empresa."""
    from app.services.s3_service import borrar_carpeta_local
    return borrar_carpeta_local(RAIZ, prefijo)
