"""Ficheros de las rutas de Auditorías: leer la subida con el tope de la empresa y responder con un fichero.

Antes vivían en `endpoints/auditorias.py` y `auditorias_sin_conexion.py` / `auditorias_externos.py` los
importaban dentro de cada función, cerrando un ciclo con `auditorias.py`, que los monta (auditoría
2026-11 de arquitectura, #43). Aquí los importan todos arriba.
"""
from __future__ import annotations

from typing import Optional

from fastapi import UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.uploads import read_upload_within_limit_sync, safe_filename
from app.services.settings_service import get_runtime_int


def leer_con_tope(db: Session, organizacion_id: Optional[str], fichero: UploadFile) -> bytes:
    """El fichero con el tope de tamaño de la empresa (el mismo de `/documents/upload`)."""
    maximo = get_runtime_int(db, "MAX_FILE_SIZE_MB", organizacion_id) or settings.MAX_FILE_SIZE_MB
    return read_upload_within_limit_sync(fichero, int(maximo) * 1024 * 1024)


def respuesta_de_fichero(contenido: bytes, tipo: str, nombre: str) -> Response:
    return Response(content=contenido, media_type=tipo,
                    headers={"Content-Disposition": f'inline; filename="{safe_filename(nombre, fallback="fichero")}"',
                             "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})
