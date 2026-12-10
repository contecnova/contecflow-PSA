"""Whisper local: la orden según el binario y el tiempo máximo por ajuste (PENDIENTE 47).

Con un binario falso que imita el contrato de cada CLI (escribe `<audio>.txt`), sin Whisper real.
Contra un servidor Whisper real (API de OpenAI): tests/docker/test_stt_whisper_docker.py.
"""
from __future__ import annotations

import os
import stat
import subprocess
import sys

import pytest


def _binario(carpeta, nombre: str) -> str:
    """Un «whisper» de pega: busca el audio y escribe su .txt donde lo dejaría cada CLI.

    10-12-2026 (PENDIENTE 62): era un guion `#!/bin/sh`, que Windows no ejecuta (WinError 193); ahora el falso es
    Python (portable) y en Windows se lanza con un `.bat` del mismo nombre (el tipo de CLI se deduce del nombre).
    """
    guion = os.path.join(carpeta, nombre + "_falso.py")
    with open(guion, "w", encoding="utf-8") as f:
        f.write(f"""#!{sys.executable}
import os, sys
a = sys.argv[1:]
if a[0] == "-m":   # whisper.cpp: -m M -l L -otxt -of SALIDA -np -f AUDIO
    open(a[6] + ".txt", "w").write("hola desde whisper.cpp")
else:              # openai-whisper: AUDIO --model M --language L --output_format txt --output_dir D
    base = os.path.splitext(os.path.basename(a[0]))[0]
    open(os.path.join(a[8], base + ".txt"), "w").write("hola desde openai-whisper")
""")
    if os.name == "nt":
        ruta = os.path.join(carpeta, nombre + ".bat")
        with open(ruta, "w") as f:
            f.write(f'@"{sys.executable}" "{guion}" %*\n')
        return ruta
    ruta = os.path.join(carpeta, nombre)
    os.replace(guion, ruta)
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
