"""Voz a texto contra whisper.cpp real en Docker (PENDIENTE 47, agente W2).

Servicio `whisper` del compose (perfil `stt`): `whisper-server` con la ruta de OpenAI
`/v1/audio/transcriptions` y el modelo tiny. Se prueba el código de producción:

- el STT `ia` (proveedor `stt_local` del centro de IA), el `openai` apuntando aquí y el servidor
  local de la base de conocimiento (`verbose_json` con segmentos);
- que un audio ilegible (whisper.cpp responde **200** con `{"error": …}`) es un `STTError` 422 y
  no «audio sin habla»;
- `whisper-cli` (whisper.cpp) como STT `whisper_local` y en la base de conocimiento, ejecutado
  dentro de la misma imagen con la carpeta temporal compartida.

El audio es `samples/jfk.wav` de la propia imagen de whisper.cpp (dominio público).
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import tempfile
from types import SimpleNamespace

import pytest

from tests.docker.conftest import CARPETA, exigir

FRASE = "fellow americans"


def _contenedor() -> str:
    r = subprocess.run(["docker", "ps", "--filter", "label=com.docker.compose.service=whisper",
                        "--filter", "publish=18000", "--format", "{{.ID}} {{.Image}}"],
                       capture_output=True, text=True, timeout=30)
    linea = (r.stdout or "").strip().splitlines()
    if not linea:
        pytest.skip("contenedor `whisper` del compose no encontrado")
    return linea[0]


@pytest.fixture(scope="module")
def servidor():
    puerto = exigir("whisper", plazo=120)
    if not shutil.which("docker"):
        pytest.skip("sin docker")
    ident, imagen = _contenedor().split(" ", 1)
    destino = os.path.join(tempfile.mkdtemp(), "jfk.wav")
    subprocess.run(["docker", "cp", f"{ident}:/app/samples/jfk.wav", destino], check=True, timeout=60)
    with open(destino, "rb") as f:
        audio = f.read()
    return SimpleNamespace(url=f"http://127.0.0.1:{puerto}/v1", imagen=imagen, audio=audio)


@pytest.fixture
def local_permitido(monkeypatch):
    """El servidor es local: se declara host interno permitido (como haría el operador)."""
    from app.core.config import settings
    monkeypatch.setattr(settings, "OUTBOUND_PRIVATE_HOSTS_ALLOWED", "localhost,127.0.0.1", raising=False)


def _hub(url: str):
    from app.services.stt.hub_stt import HubSTTProvider
    p = HubSTTProvider()
    p._proveedor = SimpleNamespace(provider="stt_local", api_base_url=url, api_key=None, default_model="tiny")
    p._modelo = "whisper-1"
    return p


def test_stt_ia_con_servidor_local(servidor, local_permitido):
    r = _hub(servidor.url).transcribe(servidor.audio, "jfk.wav", "audio/wav", language="en")
    assert FRASE in r.text.lower() and r.provider == "ia:stt_local"


def test_stt_openai_apuntando_al_servidor(servidor, monkeypatch):
    from app.core.config import settings
    from app.services.stt.openai_stt import OpenAISTTProvider
    monkeypatch.setattr(settings, "OPENAI_API_URL", servidor.url)
    r = OpenAISTTProvider(api_key="clave-de-prueba", model="whisper-1").transcribe(
        servidor.audio, "jfk.wav", "audio/wav", language="en")
    assert FRASE in r.text.lower()


def test_audio_ilegible_es_error_y_no_vacio(servidor, local_permitido):
    from app.services.stt.base import STTError
    with pytest.raises(STTError) as e:
        _hub(servidor.url).transcribe(b"esto no es audio", "x.wav", "audio/wav", language="en")
    assert e.value.status_code == 422 and "no pudo transcribir" in str(e.value)


def test_base_de_conocimiento_con_segmentos(servidor, monkeypatch):
    from app.services.conocimiento import medios
    monkeypatch.setattr(medios, "_url_local", lambda db, org: servidor.url)
    monkeypatch.setattr(medios, "_ffmpeg_a_wav", lambda raw, nombre: None)
    r = medios._servidor_local(None, "org", servidor.audio, "jfk.wav", "en")
    assert r["segmentos"] and r["aproximada"] is False
    assert FRASE in " ".join(s["texto"] for s in r["segmentos"]).lower()
    assert r["segmentos"][-1]["fin"] and r["duracion_s"] == pytest.approx(11.0, abs=0.5)


@pytest.fixture
def whisper_cli(servidor, tmp_path, monkeypatch):
    """`whisper-cli` de la imagen, con la carpeta temporal y el modelo montados en la misma ruta."""
    temporal = tempfile.gettempdir()
    modelos = str(CARPETA / "salida" / "whisper")
    envoltorio = tmp_path / "whisper-cli"
    envoltorio.write_text("#!/bin/sh\n"
                          f'exec docker run --rm -v "{temporal}:{temporal}" -v "{modelos}:/modelos:ro" '
                          f'--entrypoint ./build/bin/whisper-cli {servidor.imagen} "$@"\n')
    envoltorio.chmod(envoltorio.stat().st_mode | stat.S_IEXEC)
    from app.core.config import settings
    monkeypatch.setattr(settings, "WHISPER_LOCAL_BIN", str(envoltorio))
    monkeypatch.setattr(settings, "WHISPER_LOCAL_MODEL", "/modelos/ggml-tiny.bin")
    monkeypatch.setattr(settings, "WHISPER_LOCAL_TIPO", "")
    return str(envoltorio)


def test_whisper_local_con_whisper_cpp(servidor, whisper_cli):
    from app.services.stt.whisper_local_stt import WhisperLocalSTTProvider
    p = WhisperLocalSTTProvider()
    assert p.es_whisper_cpp() and p.is_available()
    r = p.transcribe(servidor.audio, "jfk.wav", "audio/wav", language="en")
    assert FRASE in r.text.lower() and r.model == "ggml-tiny.bin"


def test_whisper_local_audio_ilegible(servidor, whisper_cli):
    from app.services.stt.base import STTError
    from app.services.stt.whisper_local_stt import WhisperLocalSTTProvider
    with pytest.raises(STTError) as e:
        WhisperLocalSTTProvider().transcribe(b"esto no es audio", "x.wav", "audio/wav", language="en")
    assert e.value.status_code == 422


def test_base_de_conocimiento_con_whisper_cli(servidor, whisper_cli):
    from app.services.conocimiento import medios
    r = medios._whisper_cli(servidor.audio, "jfk.wav", "en")
    assert r["segmentos"] and r["idioma"] == "en"
    assert FRASE in " ".join(s["texto"] for s in r["segmentos"]).lower()
    assert r["duracion_s"] == pytest.approx(10.5, abs=1.0)
