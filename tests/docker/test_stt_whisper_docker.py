"""STT contra un servidor Whisper real con la API de OpenAI (PENDIENTE 47).

Contenedor `whisper` del compose (perfil `stt`, speaches 0.8.3 con faster-whisper). El
proveedor de producción `openai` con `OPENAI_API_URL` apuntando al contenedor: así se usa un
Whisper local sin mandar audio fuera. La primera vez descarga el modelo de Hugging Face
(`POST /v1/models/{modelo}`), así que necesita salida a huggingface.co.
"""
from __future__ import annotations

import io
import math
import struct
import wave

import httpx
import pytest

from tests.docker.conftest import exigir

MODELO = "Systran/faster-whisper-tiny"


def _tono_wav(segundos=1.0, hz=440, muestras=16000) -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(muestras)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * hz * i / muestras)))
                               for i in range(int(segundos * muestras))))
    return b.getvalue()


def test_transcribe_con_el_proveedor_openai_contra_whisper_local(monkeypatch):
    from app.core.config import settings
    from app.services.stt.base import STTError
    from app.services.stt.openai_stt import OpenAISTTProvider
    puerto = exigir("whisper", plazo=60)
    base = f"http://127.0.0.1:{puerto}/v1"
    r = httpx.post(f"{base}/models/{MODELO}", timeout=600)
    if r.status_code >= 400 and r.status_code != 409:
        pytest.skip(f"el servidor no pudo descargar el modelo (HTTP {r.status_code}): sin salida a huggingface.co")
    monkeypatch.setattr(settings, "OPENAI_API_URL", base)
    p = OpenAISTTProvider(model=MODELO, api_key="no-hace-falta")
    try:
        res = p.transcribe(_tono_wav(), "tono.wav", "audio/wav", language="es")
    except STTError as e:
        assert "Resultado vacío" in str(e) or "vac" in str(e).lower(), e   # un tono no tiene palabras
        return
    assert res.provider == "openai" and res.model == MODELO
