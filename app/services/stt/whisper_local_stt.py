"""Whisper local STT provider: el CLI de Python ``whisper`` (openai-whisper) o ``whisper-cli`` de whisper.cpp.

Útil para despliegues on-prem / compliance que no admiten enviar audio a la
nube. Lento sin GPU pero gratis y sin red. PENDIENTE 47: antes solo se
construía la orden del CLI de Python (``--model``, ``--output_format``…) aunque
el docstring hablaba de whisper.cpp, que usa otras opciones (``-m <fichero>
-l <idioma> -otxt -of <salida> -f <audio>``) y fallaba. Ahora se usa la que
corresponde al binario. Probado con whisper.cpp real en Docker
(``tests/docker/test_stt_whisper_docker.py``, agente W2). Un servidor de Whisper
con la API de OpenAI (el contenedor ``whisper`` de tests/docker) se usa con el
STT ``ia`` (proveedor ``stt_local``) o con ``openai`` y ``OPENAI_API_URL``.

Configuración (todos en `Settings`):
  - ``WHISPER_LOCAL_BIN`` (si no, ``WHISPER_BIN``; default: ``whisper``)
  - ``WHISPER_LOCAL_MODEL`` (si no, ``WHISPER_MODEL``; default: ``base``). Con whisper.cpp, la ruta del ``.bin``.
  - ``WHISPER_LOCAL_LANGUAGE`` (default: ``es``)
  - ``WHISPER_LOCAL_TIPO``: ``whisper`` | ``whisper.cpp``; vacío = por el nombre del binario
  - ``WHISPER_LOCAL_TIMEOUT_SEGUNDOS``: tiempo máximo por audio
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from typing import Optional

from app.core.config import settings
from app.services.stt.base import STTError, STTProvider, STTResult

logger = logging.getLogger(__name__)

#: Formatos que whisper.cpp lee sin ffmpeg (medido con `whisper-cli` en Docker: wav y mp3).
FORMATOS_WHISPER_CPP = frozenset({"wav", "mp3", "flac", "ogg"})


def es_whisper_cpp(binario: str) -> bool:
    """Si el binario es whisper.cpp: `WHISPER_LOCAL_TIPO` o, vacío, por el nombre (`whisper-cli`, `main`…)."""
    tipo = (settings.WHISPER_LOCAL_TIPO or "").strip().lower()
    if tipo:
        return tipo in ("whisper.cpp", "whisper_cpp", "cpp")
    nombre = os.path.basename(binario or "").lower()
    return nombre.startswith("whisper-cli") or nombre in ("main", "whisper-cpp", "whisper.cpp")


class WhisperLocalSTTProvider(STTProvider):
    name = "whisper_local"

    def __init__(
        self,
        binary: Optional[str] = None,
        model: Optional[str] = None,
        language: Optional[str] = None,
    ) -> None:
        self._binary = binary or settings.WHISPER_LOCAL_BIN or settings.WHISPER_BIN or "whisper"
        self._model = model or settings.WHISPER_LOCAL_MODEL or settings.WHISPER_MODEL or "base"
        self._language = language or settings.WHISPER_LOCAL_LANGUAGE or settings.DEFAULT_LANGUAGE

    def es_whisper_cpp(self) -> bool:
        """`whisper-cli` (o el antiguo `main`) de whisper.cpp, que tiene otras opciones."""
        return es_whisper_cpp(self._binary)

    def orden(self, audio: str, carpeta: str, idioma: str) -> list[str]:
        """La orden según el binario; las dos dejan `<audio sin extensión>.txt`."""
        if self.es_whisper_cpp():
            return [self._binary, "-m", self._model, "-l", idioma, "-otxt",
                    "-of", audio.rsplit(".", 1)[0], "-np", "-f", audio]
        return [self._binary, audio, "--model", self._model, "--language", idioma,
                "--output_format", "txt", "--output_dir", carpeta]

    def is_available(self) -> bool:
        return shutil.which(self._binary) is not None

    def _audio(self, audio_bytes: bytes, filename: str) -> tuple[bytes, str]:
        """El audio y su extensión (solo letras y números). whisper.cpp no lee el webm del navegador: a wav con ffmpeg."""
        ext = "".join(c for c in (filename.rsplit(".", 1)[-1] if "." in filename else "") if c.isalnum()).lower()[:5]
        ext = ext or "wav"
        if self.es_whisper_cpp() and ext not in FORMATOS_WHISPER_CPP:
            # import tardío: ciclo con app.services.conocimiento.medios
            from app.services.conocimiento.medios import _ffmpeg_a_wav
            wav = _ffmpeg_a_wav(audio_bytes, filename)
            if wav:
                return wav, "wav"
        return audio_bytes, ext

    def transcribe(self, audio_bytes, filename, content_type, language=None):
        if not self.is_available():
            raise STTError(self.name, f"Binario '{self._binary}' no encontrado en PATH")

        audio_bytes, ext = self._audio(audio_bytes, filename)
        idioma = language or self._language
        with tempfile.TemporaryDirectory() as td:
            in_path = os.path.join(td, f"input.{ext}")
            with open(in_path, "wb") as f:
                f.write(audio_bytes)
            cmd = self.orden(in_path, td, idioma)
            limite = int(settings.WHISPER_LOCAL_TIMEOUT_SEGUNDOS)
            try:
                subprocess.run(cmd, check=True, capture_output=True, timeout=limite)
            except subprocess.TimeoutExpired as exc:
                raise STTError(self.name, f"Timeout (>{limite} s) ejecutando whisper local", status_code=504) from exc
            except subprocess.CalledProcessError as exc:
                logger.info("whisper local: %s", (exc.stderr or b"").decode("utf-8", errors="ignore")[:300])
                raise STTError(self.name, f"whisper local falló (código {exc.returncode})", status_code=422) from exc
            except FileNotFoundError as exc:
                raise STTError(self.name, f"Binario '{self._binary}' no encontrado") from exc

            txt_path = in_path.rsplit(".", 1)[0] + ".txt"
            if not os.path.exists(txt_path):
                # whisper.cpp ante un audio ilegible sale con 0 y sin .txt (medido en Docker): no se pudo transcribir.
                raise STTError(self.name, "Whisper local no produjo .txt de salida", status_code=422)
            with open(txt_path, encoding="utf-8") as f:
                text = f.read().strip()
            if not text:
                raise STTError(self.name, "Resultado vacío")

            return STTResult(text=text, provider=self.name, model=os.path.basename(self._model), language=idioma)
