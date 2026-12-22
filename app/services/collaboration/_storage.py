"""
File storage abstraction.

Local: writes under uploads/collaboration/{org}/{conversation}/{key}
S3/MinIO: future plug-in.

All callers use:
  storage.save(...)            -> StoredFile
  storage.read(...)            -> bytes
  storage.signed_url(...)      -> str (URL valid for X seconds)
  storage.delete(...)
  storage.compute_sha256(...)  -> hex
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Optional

logger = logging.getLogger(__name__)

from app.core.config import settings  # noqa: E402  (hallazgo 16: estas variables están en Settings)

UPLOADS_ROOT = Path(settings.UPLOADS_DIR)
COLLAB_ROOT = UPLOADS_ROOT / "collaboration"
COLLAB_ROOT.mkdir(parents=True, exist_ok=True)


@dataclass
class StoredFile:
    storage_provider: str
    storage_key: str
    size_bytes: int
    sha256: Optional[str] = None


# 09-12-2026 (PENDIENTE 48): enlaces firmados AUTOCONTENIDOS. Antes el token era un handle opaco guardado en un
# diccionario en memoria del proceso; con varios workers (Docker arranca la API con `--workers 4`) el token emitido
# por un worker no existía en los otros y la descarga daba 404 en ~3 de cada 4 peticiones (imágenes del chat; visto
# con los E2E). Ahora el token es un Fernet (cifrado y autenticado) con la clave del fichero, el modo y la caducidad:
# lo valida cualquier worker o réplica sin estado compartido, no revela la ruta interna y no hay nada que purgar.
_CONTEXTO_DE_FIRMA = b"contecflow:colaboracion:enlace-firmado:v1"


def _fernet():
    import base64
    import hashlib
    from cryptography.fernet import Fernet
    clave = hashlib.sha256(_CONTEXTO_DE_FIRMA + b"\0" + settings.SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(clave))


class FileStorage:
    """Local file storage. Subclass / swap to plug S3/MinIO."""

    provider: str = "local"

    def _abs(self, key: str) -> Path:
        base = COLLAB_ROOT.resolve()
        target = (base / key).resolve()
        if not str(target).startswith(str(base) + os.sep):
            raise PermissionError("Access denied: path outside collaboration upload root")
        return target

    def save(self, key: str, fp: BinaryIO) -> StoredFile:
        target = self._abs(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256()
        size = 0
        with target.open("wb") as out:
            while True:
                chunk = fp.read(64 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                h.update(chunk)
                out.write(chunk)
        return StoredFile(
            storage_provider=self.provider,
            storage_key=key,
            size_bytes=size,
            sha256=h.hexdigest(),
        )

    def save_bytes(self, key: str, data: bytes) -> StoredFile:
        target = self._abs(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return StoredFile(
            storage_provider=self.provider,
            storage_key=key,
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
        )

    def read(self, key: str) -> bytes:
        try:
            return self._abs(key).read_bytes()
        except FileNotFoundError as exc:
            # 02-12-2026: registro sin fichero (perdido antes de que /app/uploads tuviera volumen): 404, no 500.
            logger.warning("collab storage: falta el fichero de %s", key)
            from app.core.codigos_de_error import error
            raise error(404, "adjunto_no_encontrado") from exc

    def open(self, key: str) -> BinaryIO:
        try:
            return self._abs(key).open("rb")
        except FileNotFoundError as exc:
            # 02-12-2026: el registro existe y el fichero no (p. ej. perdido antes de que /app/uploads tuviera
            # volumen persistente): «Adjunto no encontrado» (404), no un 500.
            logger.warning("collab storage: falta el fichero de %s", key)
            from app.core.codigos_de_error import error
            raise error(404, "adjunto_no_encontrado") from exc

    def exists(self, key: str) -> bool:
        return self._abs(key).exists()

    def delete(self, key: str, estricto: bool = False) -> None:
        """`estricto` (PENDIENTE 99): mismo contrato que el de S3; en disco solo se calla «no estaba»."""
        try:
            self._abs(key).unlink()
        # intentional: cleanup path, logging would cascade
        except FileNotFoundError:
            pass

    def delete_prefix(self, prefijo: str) -> int:
        """Borra la carpeta `prefijo` entera (`<empresa>/`, `portal-chat/<empresa>/`...). PENDIENTE 99: la baja."""
        from app.services.s3_service import borrar_carpeta_local
        return borrar_carpeta_local(COLLAB_ROOT, prefijo)

    def size(self, key: str) -> int:
        try:
            return self._abs(key).stat().st_size
        except FileNotFoundError:
            return 0

    # ── Signed URLs ──────────────────────────────────────────────────────────
    def signed_url(self, key: str, *, ttl_seconds: int = 3600, mode: str = "download") -> str:
        carga = json.dumps({"k": key, "m": mode, "e": int(time.time()) + int(ttl_seconds)}, separators=(",", ":"))
        token = _fernet().encrypt(carga.encode("utf-8")).decode("ascii")
        return f"/api/v1/collaboration/files/by-token/{token}"

    @staticmethod
    def resolve_token(token: str) -> Optional[dict]:
        """`{key, mode, expires_at}` si el token es auténtico y no ha caducado; si no, None."""
        from cryptography.fernet import InvalidToken
        try:
            datos = json.loads(_fernet().decrypt(token.encode("ascii")))
        except (InvalidToken, ValueError, UnicodeError):
            return None
        if not isinstance(datos, dict) or int(datos.get("e", 0)) < time.time():
            return None
        return {"key": datos.get("k"), "mode": datos.get("m"), "expires_at": datos.get("e")}


def _build_storage() -> FileStorage:
    backend = (settings.COLLAB_STORAGE_BACKEND or "local").lower()
    if backend == "local":
        return FileStorage()
    if backend in {"s3", "minio"}:
        try:
            from app.services.collaboration._storage_s3 import S3FileStorage
            return S3FileStorage()
        except Exception as exc:
            logger.warning("S3 backend unavailable, fallback local: %s", exc)
            return FileStorage()
    return FileStorage()


storage: FileStorage = _build_storage()


# ── AV / DLP hooks ───────────────────────────────────────────────────────────
_EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


def _scan_with_clamd(data: bytes) -> tuple[str, dict] | None:
    """Conecta a clamd via TCP o socket UNIX. Devuelve None si no disponible."""
    host = settings.CLAMAV_HOST
    port = int(settings.CLAMAV_PORT)
    socket_path = settings.CLAMAV_SOCKET  # /var/run/clamav/clamd.sock
    timeout = float(settings.CLAMAV_TIMEOUT)
    try:
        import socket
        if socket_path:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            sock.connect(socket_path)
        else:
            sock = socket.create_connection((host, port), timeout=timeout)
        try:
            # INSTREAM protocol: zINSTREAM\\0 + (size u32 BE + chunk)+ + size 0
            sock.sendall(b"zINSTREAM\0")
            chunk = data
            sock.sendall(len(chunk).to_bytes(4, "big") + chunk)
            sock.sendall((0).to_bytes(4, "big"))
            buf = b""
            while True:
                part = sock.recv(4096)
                if not part:
                    break
                buf += part
            response = buf.decode(errors="replace").strip("\0\r\n ")
        finally:
            try:
                sock.close()
            except Exception:
                logger.exception("Error cerrando socket clamd")
        if response.endswith("OK"):
            return "clean", {"clamd_response": response}
        if "FOUND" in response:
            sig = response.split(":", 1)[-1].rsplit(" ", 1)[0].strip()
            return "infected", {"clamd_response": response, "signature": sig}
        return "skipped", {"clamd_response": response, "reason": "unexpected response"}
    except Exception as exc:
        logger.warning("clamd unreachable: %s", exc)
        return None


def scan_with_av(data: bytes) -> tuple[str, dict]:
    """Devuelve (status, details). status: clean|infected|skipped.

    Si CLAMAV_ENABLED=1 intenta conectar a clamd (TCP o socket UNIX). Si la
    conexión falla cae al chequeo dev (firma EICAR explícita). Si está
    deshabilitado, marca como 'skipped' con reason."""
    if settings.CLAMAV_ENABLED:
        result = _scan_with_clamd(data)
        if result is not None:
            return result
        # A24 (auditoría 22-11-2026): con el antivirus ACTIVADO y clamd caído se
        # falla CERRADO: «unavailable» (quien llama bloquea o pone en cuarentena
        # hasta poder escanear). Antes se daba por bueno con la firma EICAR.
        if _EICAR in data:
            return "infected", {"signature": "EICAR-Test-File", "note": "fallback scan"}
        return "unavailable", {"reason": "clamd unreachable: fail closed"}
    # AV disabled — quick local-dev scan against EICAR signature
    if _EICAR in data:
        return "infected", {"signature": "EICAR-Test-File"}
    return "skipped", {"reason": "AV disabled (dev)"}


_DLP_PATTERNS = [
    ("credit_card", r"\b(?:\d[ -]*?){13,16}\b"),
    ("iban", r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),
    ("dni_es", r"\b\d{8}[A-Za-z]\b"),
    ("api_token", r"(?i)(?:secret|api[_-]?key|token)[\"'=:\s]+[A-Za-z0-9_\-]{16,}"),
    ("password", r"(?i)password[\"'=:\s]+\S{6,}"),
]


def scan_dlp(text: str) -> tuple[str, list[dict]]:
    """Returns (status, findings). status: allowed|flagged|blocked."""
    import re

    import hashlib
    findings = []
    for name, pat in _DLP_PATTERNS:
        for m in re.finditer(pat, text or ""):
            # A24 (auditoría 22-11-2026): ni un fragmento del dato (antes 32
            # caracteres: media tarjeta, el IBAN entero, el DNI): posición,
            # longitud y huella para poder localizarlo y cotejarlo.
            findings.append({"rule": name, "start": m.start(), "length": len(m.group(0)),
                             "sha256": hashlib.sha256(m.group(0).encode()).hexdigest()[:16]})
    if not findings:
        return "allowed", []
    if any(f["rule"] in {"credit_card", "iban"} for f in findings):
        return "blocked", findings
    return "flagged", findings
