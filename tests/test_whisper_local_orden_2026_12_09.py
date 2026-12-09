"""Whisper local: la orden según el binario y el tiempo máximo por ajuste (PENDIENTE 47).

Con un binario falso que imita el contrato de cada CLI (escribe `<audio>.txt`), sin Whisper real.
Contra un servidor Whisper real (API de OpenAI): tests/docker/test_stt_whisper_docker.py.
"""
from __future__ import annotations

import os
import stat
import subprocess

import pytest


def _binario(carpeta, nombre: str) -> str:
    """Un «whisper» de pega: busca el audio y escribe su .txt donde lo dejaría cada CLI."""
    ruta = os.path.join(carpeta, nombre)
    with open(ruta, "w") as f:
        f.write("""#!/bin/sh
if [ "$1" = "-m" ]; then   # whisper.cpp: -m M -l L -otxt -of SALIDA -f AUDIO
  echo "hola desde whisper.cpp" > "$7.txt"
else                       # openai-whisper: AUDIO --model M --language L --output_format txt --output_dir D
  base=$(basename "$1"); echo "hola desde openai-whisper" > "$9/${base%.*}.txt"
fi
""")
    os.chmod(ruta, os.stat(ruta).st_mode | stat.S_IEXEC)
    return ruta


@pytest.mark.parametrize("nombre,texto", [("whisper", "hola desde openai-whisper"),
                                          ("whisper-cli", "hola desde whisper.cpp")])
def test_la_orden_de_cada_cli(tmp_path, nombre, texto):
    from app.services.stt.whisper_local_stt import WhisperLocalSTTProvider
    p = WhisperLocalSTTProvider(binary=_binario(str(tmp_path), nombre), model="/modelos/ggml-base.bin", language="es")
    r = p.transcribe(b"RIFF....WAVE", "llamada.wav", "audio/wav")
    assert r.text == texto and r.provider == "whisper_local"


def test_el_tiempo_maximo_sale_del_ajuste(monkeypatch, tmp_path):
    from app.core.config import settings
    from app.services.stt import whisper_local_stt
    from app.services.stt.base import STTError
    vistos = {}

    def run(cmd, **kw):
        vistos.update(kw)
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    monkeypatch.setattr(settings, "WHISPER_LOCAL_TIMEOUT_SEGUNDOS", 42)
    monkeypatch.setattr(whisper_local_stt.subprocess, "run", run)
    p = whisper_local_stt.WhisperLocalSTTProvider(binary=_binario(str(tmp_path), "whisper"))
    with pytest.raises(STTError, match="42 s"):
        p.transcribe(b"x", "a.wav", "audio/wav")
    assert vistos["timeout"] == 42
