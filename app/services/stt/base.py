"""STT (Speech-to-Text) provider abstraction.

Item #51: Antes el sistema solo soportaba OpenAI/Whisper hardcoded. Esta capa
extrae la interfaz para que distintas implementaciones (OpenAI, Azure Speech,
Google Speech-to-Text, whisper.cpp local) puedan ser intercambiadas vía
``settings.STT_PROVIDER`` sin tocar los endpoints que las consumen.

Modelo simple — sin async, sin streaming, una llamada blocking que recibe
``audio_bytes`` y devuelve texto. Los streaming/realtime se manejarían en
otra capa si se necesitaran (no es el caso hoy).
"""
from __future__ import annotations

import abc
from dataclasses import dataclass
from typing import Optional


class STTError(Exception):
    """Error genérico de transcripción. Mantiene el provider y el status code
    HTTP devuelto por la API remota (cuando aplica) para que el caller pueda
    decidir si reintentar con otro provider o devolver el error al user."""

    def __init__(self, provider: str, message: str, status_code: int | None = None) -> None:
        super().__init__(f"[{provider}] {message}")
        self.provider = provider
        self.status_code = status_code


@dataclass
class STTResult:
    text: str
    provider: str
    model: str | None = None
    duration_ms: int | None = None
    language: str | None = None


class STTProvider(abc.ABC):
    """Interface mínima que toda implementación STT debe satisfacer."""

    name: str = "abstract"

    @abc.abstractmethod
    def is_available(self) -> bool:
        """Devuelve True si las credenciales/binarios necesarios están
        configurados. Permite al factory descartar providers no listos sin
        intentar la llamada y fallar."""

    @abc.abstractmethod
    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str,
        content_type: str,
        language: Optional[str] = None,
    ) -> STTResult:
        """Transcribe el audio recibido. Lanza ``STTError`` en fallo."""


def cuerpo_de_transcripcion(proveedor: str, resp, etiqueta: str = "") -> dict:
    """El JSON de un `POST …/audio/transcriptions` (OpenAI y compatibles) o `STTError` (PENDIENTE 47, 09-12-2026).

    Probado contra whisper.cpp `whisper-server` en Docker: ante un audio ilegible responde **200** con
    `{"error": "failed to read audio data"}`; OpenAI responde 4xx con `{"error": {"message": …}}`; un proxy delante
    puede devolver HTML. Antes el 200 con `error` se tomaba por «audio sin habla» y una respuesta que no era JSON
    escapaba como `ValueError`, sin pasar al proveedor de reserva. El cuerpo remoto va solo al log, no al mensaje.
    """
    import logging

    quien = etiqueta or proveedor
    if resp.status_code != 200:
        logging.getLogger(__name__).info("STT %s: HTTP %s %s", quien, resp.status_code, resp.text[:300])
        raise STTError(proveedor, f"{quien} devolvió {resp.status_code}", status_code=resp.status_code)
    try:
        cuerpo = resp.json()
    except ValueError as exc:
        logging.getLogger(__name__).info("STT %s: respuesta no JSON %s", quien, resp.text[:300])
        raise STTError(proveedor, f"{quien}: respuesta no JSON", status_code=502) from exc
    if not isinstance(cuerpo, dict):
        raise STTError(proveedor, f"{quien}: respuesta inesperada", status_code=502)
    error = cuerpo.get("error")
    if error:
        motivo = error.get("message") if isinstance(error, dict) else error
        logging.getLogger(__name__).info("STT %s: error en la respuesta: %s", quien, str(motivo)[:300])
        raise STTError(proveedor, f"{quien}: el servidor no pudo transcribir el audio", status_code=422)
    return cuerpo
