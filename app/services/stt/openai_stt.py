"""OpenAI Speech-to-Text provider (Whisper / gpt-4o-transcribe).

API: POST {OPENAI_API_URL}/audio/transcriptions
  - Multipart form: file + model
  - Auth: Bearer {OPENAI_API_KEY}
  - Modelos: ``gpt-4o-mini-transcribe`` (default tras Wave E),
    ``gpt-4o-transcribe``, ``whisper-1`` (legacy).
"""
from __future__ import annotations

from typing import Optional

import httpx

from app.core.config import settings
from app.services.stt.base import STTError, STTProvider, STTResult, cuerpo_de_transcripcion
import logging
from app.services.settings_service import outbound_ai_timeout
from app.core.reintentos_http import con_reintentos

logger = logging.getLogger(__name__)

def clave_openai_de_proceso() -> str:
    """`OPENAI_API_KEY` de `Settings`.

    PENDIENTE 8 (04-12-2026): fuera la clave «heredada» que se copiaba de la base (cogía el primer proveedor OpenAI
    de cualquier empresa, sin filtrar por empresa ni descifrar). Un proveedor del centro de IA se usa por el STT `ia`.
    """
    return settings.OPENAI_API_KEY


class OpenAISTTProvider(STTProvider):
    name = "openai"

    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, db=None, org_id=None) -> None:
        ui_model = None
        ui_key = None
        if db is not None:
            try:
                from app.services.settings_service import get_runtime_str
                from app.services.integration_credentials_service import get_credential
                ui_model = get_runtime_str(db, "OPENAI_STT_MODEL", org_id)
                ui_key   = get_credential(db, "ai_providers", "openai_api_key", org_id=org_id)
            except Exception:  # motivo: ajuste opcional: se usa el valor por defecto
                logger.debug("__init__: fallo best-effort ignorado", exc_info=True)
        self._model = (
            model
            or ui_model
            or settings.OPENAI_STT_MODEL
            or type(settings).model_fields["OPENAI_STT_MODEL"].default
        )
        self._api_key = api_key or ui_key or clave_openai_de_proceso()
        self._base_url = settings.OPENAI_API_URL or type(settings).model_fields["OPENAI_API_URL"].default

    def is_available(self) -> bool:
        return bool(self._api_key)

    def transcribe(self, audio_bytes, filename, content_type, language=None):
        if not self.is_available():
            raise STTError(self.name, "OPENAI_API_KEY not configured")

        data = {"model": self._model}
        if language:
            data["language"] = language

        try:
            with httpx.Client(timeout=outbound_ai_timeout(default=60)) as client:
                # PENDIENTE 47: 429/503 con `Retry-After` se reintentan (reintentos comunes de los conectores).
                resp = con_reintentos(lambda: client.post(
                    f"{self._base_url}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    files={"file": (filename, audio_bytes, content_type or "audio/wav")},
                    data=data,
                ), que="STT openai")
        except httpx.TimeoutException as exc:
            raise STTError(self.name, "Timeout esperando respuesta", status_code=504) from exc
        except Exception as exc:
            raise STTError(self.name, f"Error de red: {type(exc).__name__}") from exc

        text = (cuerpo_de_transcripcion(self.name, resp).get("text") or "").strip()
        if not text:
            raise STTError(self.name, "Resultado vacío (audio sin habla detectable)", status_code=422)

        return STTResult(text=text, provider=self.name, model=self._model, language=language)
