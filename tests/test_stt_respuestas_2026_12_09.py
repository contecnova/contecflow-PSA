"""STT sin Docker (PENDIENTE 47, agente W2): respuestas de `/audio/transcriptions` y whisper.cpp.

Las respuestas imitan las medidas contra whisper.cpp real (`tests/docker/test_stt_whisper_docker.py`):
200 con `{"error": "failed to read audio data"}`; y las de OpenAI (4xx con `{"error": {"message": …}}`,
429 con `Retry-After`).
"""
from __future__ import annotations

import httpx
import pytest

from app.core import reintentos_http
from app.services.stt.base import STTError, cuerpo_de_transcripcion


def _resp(status, **kw):
    return httpx.Response(status, request=httpx.Request("POST", "http://stt.local/v1/audio/transcriptions"), **kw)


def test_200_con_error_de_whisper_cpp_es_422():
    with pytest.raises(STTError) as e:
        cuerpo_de_transcripcion("ia", _resp(200, json={"error": "failed to read audio data"}))
    assert e.value.status_code == 422


def test_error_de_openai_no_se_copia_al_mensaje():
    with pytest.raises(STTError) as e:
        cuerpo_de_transcripcion("openai", _resp(400, json={"error": {"message": "secreto-del-proveedor"}}))
    assert e.value.status_code == 400 and "secreto" not in str(e.value)


def test_respuesta_no_json_es_stterror_y_no_valueerror():
    with pytest.raises(STTError) as e:
        cuerpo_de_transcripcion("openai", _resp(200, text="<html>proxy</html>"))
    assert e.value.status_code == 502


def test_openai_reintenta_429_con_retry_after(monkeypatch):
    from app.services.stt import openai_stt
    llamadas, esperas = [], []

    def manejador(req):
        llamadas.append(req)
        if len(llamadas) == 1:
            return httpx.Response(429, headers={"Retry-After": "2"}, json={"error": {"message": "rate"}})
        return httpx.Response(200, json={"text": " hola "})

    real = httpx.Client
    monkeypatch.setattr(openai_stt.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(manejador)))
    monkeypatch.setattr(reintentos_http, "dormir", esperas.append)
    r = openai_stt.OpenAISTTProvider(api_key="k", model="m").transcribe(b"x", "a.wav", "audio/wav", language="es")
    assert r.text == "hola" and len(llamadas) == 2 and esperas == [2.0]
    assert llamadas[1].headers["Authorization"] == "Bearer k"


def test_hub_reintenta_503_y_traduce_el_error(monkeypatch):
    from types import SimpleNamespace

    from app.services.ai_provider_service import clientes
    from app.services.stt.hub_stt import HubSTTProvider
    respuestas = [_resp(503), _resp(200, json={"error": "failed to read audio data"})]
    monkeypatch.setattr(clientes, "_http", lambda *a, **kw: respuestas.pop(0))
    monkeypatch.setattr(reintentos_http, "dormir", lambda s: None)
    p = HubSTTProvider()
    p._proveedor = SimpleNamespace(provider="stt_local", api_base_url="http://stt.local/v1", api_key=None)
    p._modelo = "tiny"
    with pytest.raises(STTError) as e:
        p.transcribe(b"x", "a.wav", "audio/wav")
    assert e.value.status_code == 422 and not respuestas


def test_whisper_cpp_por_nombre_o_ajuste(monkeypatch):
    from app.core.config import settings
    from app.services.stt.whisper_local_stt import es_whisper_cpp
    monkeypatch.setattr(settings, "WHISPER_LOCAL_TIPO", "")
    assert es_whisper_cpp("/opt/whisper.cpp/build/bin/whisper-cli") and not es_whisper_cpp("whisper")
    monkeypatch.setattr(settings, "WHISPER_LOCAL_TIPO", "whisper.cpp")
    assert es_whisper_cpp("mi-envoltorio")


def test_orden_de_whisper_cpp(monkeypatch, tmp_path):
    """Las opciones de `whisper-cli` (las de openai-whisper las rechaza) y el .txt que deja con `-of`."""
    from app.core.config import settings
    from app.services.stt import whisper_local_stt as w
    monkeypatch.setattr(settings, "WHISPER_LOCAL_TIPO", "")
    vistas = []

    def ejecutar(cmd, **kw):
        vistas.append(cmd)
        base = cmd[cmd.index("-of") + 1]
        with open(base + ".txt", "w", encoding="utf-8") as f:
            f.write(" hola ")

    monkeypatch.setattr(w.subprocess, "run", ejecutar)
    monkeypatch.setattr(w.shutil, "which", lambda b: "/usr/bin/" + b)
    r = w.WhisperLocalSTTProvider(binary="whisper-cli", model="/m/ggml-tiny.bin").transcribe(
        b"x", "../../a.wav", "audio/wav", language="es")
    assert r.text == "hola" and r.model == "ggml-tiny.bin"
    cmd = vistas[0]
    assert cmd[:5] == ["whisper-cli", "-m", "/m/ggml-tiny.bin", "-l", "es"] and "-otxt" in cmd and "--model" not in cmd
    assert cmd[-1].endswith("input.wav")


def test_segmentos_de_whisper_cpp():
    from app.services.conocimiento.medios import _segmentos_de, segmentos_de_whisper_cpp
    datos = segmentos_de_whisper_cpp({"result": {"language": "en"}, "transcription": [
        {"offsets": {"from": 0, "to": 10500}, "text": " And so, my fellow Americans"}]})
    assert datos["language"] == "en"
    assert _segmentos_de(datos["segments"]) == [{"ini": 0.0, "fin": 10.5, "texto": "And so, my fellow Americans"}]
