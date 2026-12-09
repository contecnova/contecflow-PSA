"""Vídeo y audio en el índice: transcripción propia y cita por segundo (F5, D11; docs/DOCUMENTOS.md §27.2).

D11: solo grabaciones y ficheros subidos al gestor (nada de URL ni yt-dlp), transcritos con el STT
propio. Una versión de vídeo o audio no se «extrae»: se transcribe aquí, en segundo plano, y sus
segmentos (`[{ini, fin, texto}]`, en segundos) llegan al índice como bloques con `segundo_ini` y
`segundo_fin`; la cita abre el reproductor en ese segundo (`/documents?doc=…&segundo=…`).

**D6 (nada confidencial a servicios externos).** Con la clasificación EFECTIVA del documento:

1. Primero, siempre, lo **local**: `faster-whisper` (extra opcional de Python), el binario `whisper`
   (`WHISPER_LOCAL_BIN`, salida JSON con segmentos) o un servidor de transcripción compatible con
   OpenAI en la red propia (`CONOCIMIENTO_STT_URL_LOCAL`, o un proveedor LOCAL del Hub de IA con su
   dirección, `proveedores.es_local`: solo direcciones privadas, sin resolver nombres).
2. Si no hay local y la clasificación **no pasa** del tope de la IA externa
   (`CONOCIMIENTO_MAX_CLASIF_EXTERNA`), el STT configurado de la empresa (`STT_PROVIDER` y sus
   respaldos, `app/services/stt`), con su tope de gasto y su registro de uso. Ese STT solo da texto:
   los segundos se reparten por longitud y la transcripción queda marcada como `aproximada`.
3. Si pasa del tope y no hay local (o no hay ningún STT): **no se manda a nadie**; estado
   `sin_proveedor`, visible en la ficha y en la salud del índice. La tarea `documentos-transcribir`
   lo vuelve a mirar cada 5 minutos por si ya hay proveedor.

Estados: `pendiente` → `en_curso` → `hecha` (o `pendiente` para reintentar, `fallida` tras
`CONOCIMIENTO_REINTENTOS_MAX`, `sin_proveedor`, `borrada`). Con la transcripción hecha, el documento
vuelve a «pendiente» en el índice y se indexa.

**Cola**: `transcribir_en_fondo` va a la cola Celery propia `documentos`; sin Redis NO se ejecuta en la
petición (`encolar(..., _sin_cola="planificador")`): la recoge la tarea periódica, que sin Redis corre
en el ejecutor propio «documentos» de APScheduler.

**GRC**: auditoría `TRANSCRIBE` (documento, versión, proveedor, local, estado, duración; nunca el
texto) y `TRANSCRIPT_DELETE`. La voz es **dato personal** (RGPD): la copia de acceso lleva dónde hay
transcripciones de lo que la persona subió o pidió transcribir (ubicación, no contenido); la supresión
anonimiza quién la pidió; borrarla a petición (`borrar`, administrador del documento) quita sus
segmentos y sus fragmentos salvo bloqueo legal (tipo `documentos_transcripciones`). Sigue a su
documento: se borra con él al purgarlo.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from typing import Optional

from app.services.conocimiento import ajustes

logger = logging.getLogger(__name__)

ESTADOS = ("pendiente", "en_curso", "hecha", "sin_proveedor", "fallida", "borrada")
#: Estados que la tarea periódica vuelve a intentar.
POR_HACER = ("pendiente", "sin_proveedor")
_FRASE = re.compile(r"(?<=[.!?。！？])\s+")


def _ahora():
    return datetime.now(timezone.utc)


# ── Lo que pide la fuente `documento` ────────────────────────────────────────

def activo(db, org) -> bool:
    return ajustes.booleano(db, "CONOCIMIENTO_TRANSCRIBIR", org)


def de_la_version(db, org, version_id):
    from app.models.conocimiento import DocumentoTranscripcion as T
    return db.query(T).filter(T.organization_id == org, T.version_id == version_id).first()


def asegurar(db, org, doc, version, *, usuario=None, reiniciar: bool = False):
    """La fila de la transcripción de `version` (nueva en `pendiente` si no había). No confirma."""
    from app.models.conocimiento import DocumentoTranscripcion as T
    fila = de_la_version(db, org, version.id)
    if fila is None:
        fila = T(organization_id=org, documento_id=doc.id, version_id=version.id, estado="pendiente", intentos=0,
                 solicitada_por=getattr(usuario, "id", None))
        db.add(fila)
        db.flush()
    elif reiniciar:
        fila.estado, fila.intentos, fila.error = "pendiente", 0, None
        fila.solicitada_por = getattr(usuario, "id", None) or fila.solicitada_por
    return fila


def encolar_transcripcion(db, org, transcripcion_id: str) -> None:
    """Tras confirmar: a la cola `documentos`; sin Redis, a la tarea periódica (no en la petición)."""
    from app.core.segundo_plano import SIN_COLA_PLANIFICADOR, encolar
    try:
        encolar(transcribir_en_fondo, transcripcion_id, _organizacion=org, _sin_cola=SIN_COLA_PLANIFICADOR)
    except Exception:  # noqa: BLE001  la tarea periódica la recoge igual
        logger.warning("medios: no se pudo encolar la transcripción %s", transcripcion_id, exc_info=True)


def extraccion_de(db, org, doc, version):
    """La `Extraccion` de un medio: sus segmentos si está transcrito; si no, la pide y avisa."""
    from app.services.conocimiento.extraer import Bloque, Extraccion
    from app.services.conocimiento.indice import TRANSCRIPCION_PENDIENTE
    if not activo(db, org):
        return Extraccion(aviso="transcripcion_desactivada")
    aj = ajustes.entero(db, "CONOCIMIENTO_MEDIO_MB_MAX", org, 1)
    if version.file_size and version.file_size > aj * 1024 * 1024:
        return Extraccion(aviso="fichero_demasiado_grande")
    fila = de_la_version(db, org, version.id)
    if fila is not None and fila.estado == "hecha":
        bloques = [Bloque(texto=s.get("texto") or "", parrafo=i, segundo_ini=_num(s.get("ini")),
                          segundo_fin=_num(s.get("fin")))
                   for i, s in enumerate(fila.segmentos or [], start=1) if (s.get("texto") or "").strip()]
        return Extraccion(bloques=bloques, extractor=f"transcripcion:{fila.proveedor or '-'}"[:40])
    if fila is not None and fila.estado in ("borrada", "fallida"):
        return Extraccion(aviso=f"transcripcion_{fila.estado}")
    nueva = fila is None
    fila = asegurar(db, org, doc, version)
    if nueva:
        from sqlalchemy import event
        sesion = db

        @event.listens_for(sesion, "after_commit", once=True)
        def _tras_confirmar(_s, _id=fila.id):   # nunca con un cambio deshecho
            encolar_transcripcion(sesion, org, _id)
    return Extraccion(aviso=TRANSCRIPCION_PENDIENTE)


def _num(v) -> Optional[float]:
    try:
        return None if v is None else round(float(v), 2)
    except (TypeError, ValueError):
        return None


# ── Proveedores ──────────────────────────────────────────────────────────────

def _idioma_de(db, org, doc) -> Optional[str]:
    from app.services.conocimiento.idioma import de_la_empresa
    return de_la_empresa(db, org)


def _ffmpeg_a_wav(raw: bytes, nombre: str) -> Optional[bytes]:
    """Audio mono 16 kHz con ffmpeg (si está instalado); `None` si no se puede."""
    binario = shutil.which("ffmpeg")
    if not binario:
        return None
    ext = os.path.splitext(nombre or "")[1][:6] or ".bin"
    with tempfile.TemporaryDirectory() as td:
        entrada, salida = os.path.join(td, f"entrada{ext}"), os.path.join(td, "salida.wav")
        with open(entrada, "wb") as f:
            f.write(raw)
        try:
            subprocess.run([binario, "-y", "-loglevel", "error", "-i", entrada, "-vn", "-ac", "1", "-ar", "16000",
                            salida], check=True, capture_output=True, timeout=1800)
        except Exception:  # noqa: BLE001
            logger.info("medios: ffmpeg no pudo sacar el audio", exc_info=True)
            return None
        with open(salida, "rb") as f:
            return f.read()


def _duracion(raw: bytes, nombre: str) -> Optional[float]:
    binario = shutil.which("ffprobe")
    if not binario:
        return None
    ext = os.path.splitext(nombre or "")[1][:6] or ".bin"
    with tempfile.TemporaryDirectory() as td:
        ruta = os.path.join(td, f"m{ext}")
        with open(ruta, "wb") as f:
            f.write(raw)
        try:
            r = subprocess.run([binario, "-v", "error", "-show_entries", "format=duration", "-of",
                                "default=noprint_wrappers=1:nokey=1", ruta], check=True, capture_output=True, timeout=120)
            return float(r.stdout.decode().strip() or 0) or None
        except Exception:  # noqa: BLE001
            logger.debug("_duracion: excepcion ignorada", exc_info=True)
            return None


def _segmentos_de(lista) -> list[dict]:
    salida = []
    for s in lista or []:
        texto = " ".join(str((s.get("text") if isinstance(s, dict) else getattr(s, "text", "")) or "").split())
        ini = s.get("start") if isinstance(s, dict) else getattr(s, "start", None)
        fin = s.get("end") if isinstance(s, dict) else getattr(s, "end", None)
        if texto:
            salida.append({"ini": _num(ini) or 0.0, "fin": _num(fin), "texto": texto})
    return salida


def _faster_whisper(raw: bytes, nombre: str, idioma: Optional[str]) -> Optional[dict]:
    try:
        from faster_whisper import WhisperModel
    except Exception:  # noqa: BLE001  extra opcional
        logger.debug("_faster_whisper: excepcion ignorada", exc_info=True)
        return None
    from app.core.config import settings
    modelo = settings.WHISPER_LOCAL_MODEL or settings.WHISPER_MODEL or "base"
    ext = os.path.splitext(nombre or "")[1][:6] or ".bin"
    with tempfile.TemporaryDirectory() as td:
        ruta = os.path.join(td, f"m{ext}")
        with open(ruta, "wb") as f:
            f.write(raw)
        segmentos, info = WhisperModel(modelo, device="auto", compute_type="int8").transcribe(ruta, language=idioma)
        lista = _segmentos_de(list(segmentos))
    return {"proveedor": f"faster-whisper:{modelo}", "segmentos": lista, "idioma": getattr(info, "language", idioma),
            "duracion_s": getattr(info, "duration", None), "aproximada": False}


def segmentos_de_whisper_cpp(datos: dict) -> dict:
    """El JSON de `whisper-cli -oj` (`transcription[].offsets` en ms y `result.language`) con la forma de openai-whisper."""
    segmentos = [{"start": (t.get("offsets") or {}).get("from", 0) / 1000.0,
                  "end": (t.get("offsets") or {}).get("to", 0) / 1000.0, "text": t.get("text") or ""}
                 for t in datos.get("transcription") or []]
    return {"segments": segmentos, "language": (datos.get("result") or {}).get("language")}


def _whisper_cli(raw: bytes, nombre: str, idioma: Optional[str]) -> Optional[dict]:
    from app.core.config import settings
    binario = settings.WHISPER_LOCAL_BIN or settings.WHISPER_BIN or "whisper"
    if not shutil.which(binario):
        return None
    modelo = settings.WHISPER_LOCAL_MODEL or settings.WHISPER_MODEL or "base"
    ext = (os.path.splitext(nombre or "")[1][:6] or ".wav").lower()
    with tempfile.TemporaryDirectory() as td:
        ruta = os.path.join(td, f"entrada{ext}")
        with open(ruta, "wb") as f:
            f.write(raw)
        from app.services.stt.whisper_local_stt import es_whisper_cpp
        cpp = es_whisper_cpp(binario)
        if cpp:  # PENDIENTE 47: whisper.cpp (`whisper-cli`) tiene otras opciones y otro JSON (probado en Docker)
            cmd = [binario, "-m", modelo, "-oj", "-of", os.path.join(td, "entrada"), "-np", "-f", ruta,
                   "-l", idioma or "auto"]
        else:
            cmd = [binario, ruta, "--model", modelo, "--output_format", "json", "--output_dir", td]
            if idioma:
                cmd += ["--language", idioma]
        subprocess.run(cmd, check=True, capture_output=True, timeout=3600)
        salida = os.path.join(td, "entrada.json")
        if not os.path.exists(salida):
            return None
        with open(salida, encoding="utf-8") as f:
            datos = json.load(f)
    if cpp:
        datos = segmentos_de_whisper_cpp(datos)
    lista = _segmentos_de(datos.get("segments"))
    return {"proveedor": f"whisper:{modelo}", "segmentos": lista, "idioma": datos.get("language") or idioma,
            "duracion_s": lista[-1]["fin"] if lista else None, "aproximada": False}


def _url_local(db, org) -> Optional[str]:
    """Servidor de transcripción local: el ajuste o la dirección de un proveedor LOCAL del Hub de IA."""
    from app.services.conocimiento import proveedores
    url = ajustes.texto(db, "CONOCIMIENTO_STT_URL_LOCAL", org)
    if url:
        return url.rstrip("/") if proveedores._host_local(url) else None
    p = proveedores.proveedor_local(db, org)
    base = getattr(p, "api_base_url", None) if p is not None else None
    return base.rstrip("/") if base and proveedores._host_local(base) else None


def _servidor_local(db, org, raw: bytes, nombre: str, idioma: Optional[str]) -> Optional[dict]:
    url = _url_local(db, org)
    if not url:
        return None
    import httpx
    from app.core.config import settings
    from app.services.settings_service import outbound_ai_timeout
    modelo = settings.STT_MODELO or settings.WHISPER_LOCAL_MODEL or settings.WHISPER_MODEL  # PENDIENTE 8: sin modelo fijo
    audio = _ffmpeg_a_wav(raw, nombre)
    datos = {"model": modelo, "response_format": "verbose_json"}
    if idioma:
        datos["language"] = idioma
    ficheros = {"file": ("audio.wav", audio, "audio/wav") if audio else (nombre or "medio", raw,
                                                                       "application/octet-stream")}
    from app.core.reintentos_http import con_reintentos
    from app.services.stt.base import cuerpo_de_transcripcion
    # PENDIENTE 47: 429/503 con `Retry-After` se reintentan; un 200 con `error` (whisper.cpp) es un fallo, no vacío.
    r = con_reintentos(lambda: httpx.post(f"{url}/audio/transcriptions", data=datos, files=ficheros,
                                          timeout=outbound_ai_timeout(db, default=3600)), que="STT local")
    cuerpo = cuerpo_de_transcripcion("local", r)
    lista = _segmentos_de(cuerpo.get("segments"))
    aproximada = False
    if not lista and (cuerpo.get("text") or "").strip():
        lista, aproximada = repartir(cuerpo["text"], cuerpo.get("duration")), True
    return {"proveedor": f"local:{url}"[:100], "segmentos": lista, "idioma": cuerpo.get("language") or idioma,
            "duracion_s": cuerpo.get("duration"), "aproximada": aproximada}


def repartir(texto: str, duracion: Optional[float]) -> list[dict]:
    """Un texto sin tiempos en frases con segundos repartidos por longitud (tiempos aproximados)."""
    frases = [f.strip() for f in _FRASE.split(" ".join((texto or "").split())) if f.strip()]
    if not frases:
        return []
    total = sum(len(f) for f in frases) or 1
    duracion = float(duracion or 0)
    salida, t = [], 0.0
    for f in frases:
        tramo = duracion * len(f) / total if duracion else 0.0
        salida.append({"ini": round(t, 2), "fin": round(t + tramo, 2) if duracion else None, "texto": f})
        t += tramo
    return salida


def _stt_de_la_empresa(db, org, raw: bytes, nombre: str, mime: Optional[str], idioma: Optional[str]) -> Optional[dict]:
    """STT configurado (puede ser externo): solo se llama si la clasificación lo permite (D6)."""
    from app.services.stt import STTError, transcribe_audio
    audio = _ffmpeg_a_wav(raw, nombre)
    try:
        r = transcribe_audio(audio or raw, "audio.wav" if audio else (nombre or "medio"),
                             "audio/wav" if audio else (mime or "application/octet-stream"),
                             language=idioma, db=db, org_id=org)
    except STTError as exc:
        if "Ningún STT provider" in str(exc):
            return None
        raise
    duracion = (r.duration_ms / 1000.0) if r.duration_ms else _duracion(raw, nombre)
    return {"proveedor": f"{r.provider}:{r.model or ''}"[:100], "segmentos": repartir(r.text, duracion),
            "idioma": r.language or idioma, "duracion_s": duracion, "aproximada": True, "externo": True}


def _transcribir_bytes(db, org, raw: bytes, nombre: str, mime: Optional[str], idioma: Optional[str],
                       externo_permitido: bool) -> tuple[Optional[dict], str]:
    """`(resultado, motivo)`: primero lo local; lo externo solo si la clasificación lo permite."""
    for local in (_faster_whisper, _whisper_cli):
        hecho = local(raw, nombre, idioma)
        if hecho is not None:
            return {**hecho, "local": True}, ""
    hecho = _servidor_local(db, org, raw, nombre, idioma)
    if hecho is not None:
        return {**hecho, "local": True}, ""
    if not externo_permitido:
        return None, "sin_stt_local"
    hecho = _stt_de_la_empresa(db, org, raw, nombre, mime, idioma)
    if hecho is not None:
        return {**hecho, "local": False}, ""
    return None, "sin_stt"


# ── El trabajo ───────────────────────────────────────────────────────────────

def transcribir(db, org: str, transcripcion_id: str) -> dict:
    """Transcribe una versión. Solo avanza desde `pendiente`/`sin_proveedor` (idempotente). Confirma."""
    from app.db.session import sin_filtro_de_tenant
    from app.models.conocimiento import DocumentoTranscripcion as T
    from app.models.documents import Document, DocumentVersion
    from app.services.documentos.comun import CLASIFICACIONES, RECURSO, auditar, por_encima, tope_ia_externa
    from app.services.documentos.servicio import clasificacion_efectiva
    from app.services.s3_service import file_storage

    fila = db.query(T).filter(T.id == transcripcion_id, T.organization_id == org).first()
    if fila is None or fila.estado not in POR_HACER:
        return {"estado": getattr(fila, "estado", "no_existe")}
    with sin_filtro_de_tenant(db):
        doc = db.query(Document).filter(Document.id == fila.documento_id, Document.organization_id == org).first()
        version = db.query(DocumentVersion).filter(DocumentVersion.id == fila.version_id).first()
    if doc is None or version is None or doc.eliminado_en is not None:
        return {"estado": "sin_documento"}
    if not activo(db, org):
        return {"estado": fila.estado, "motivo": "transcripcion_desactivada"}

    clasificacion = clasificacion_efectiva(db, doc)
    externo_permitido = not (clasificacion in CLASIFICACIONES and por_encima(clasificacion, tope_ia_externa(db, org)))
    maximo = ajustes.entero(db, "CONOCIMIENTO_REINTENTOS_MAX", org, 1)
    fila.estado, fila.intentos = "en_curso", (fila.intentos or 0) + 1
    db.commit()
    try:
        raw = file_storage.get_file_bytes(version.file_key)
        resultado, motivo = _transcribir_bytes(db, org, raw, version.file_name or "", version.file_mime_type,
                                               _idioma_de(db, org, doc), externo_permitido)
    except Exception as exc:  # noqa: BLE001  binario roto, servidor caído, fichero perdido: se reintenta
        db.rollback()
        fila = db.get(T, transcripcion_id)
        fila.estado = "fallida" if (fila.intentos or 0) >= maximo else "pendiente"
        fila.error = f"{type(exc).__name__}: {exc}"[:500]
        auditar(db, None, "TRANSCRIBE", RECURSO, doc.id, doc.title, org=org, metadatos={
            "version_id": version.id, "estado": fila.estado, "error": type(exc).__name__})
        db.commit()
        logger.warning("medios: falló la transcripción %s", transcripcion_id, exc_info=True)
        return {"estado": fila.estado, "error": fila.error}

    if resultado is None:
        fila.estado, fila.error, fila.intentos = "sin_proveedor", motivo, 0
        db.commit()
        return {"estado": "sin_proveedor", "motivo": motivo}

    fila.estado = "hecha"
    fila.segmentos = resultado.get("segmentos") or []
    fila.proveedor = (resultado.get("proveedor") or "")[:100]
    fila.local = bool(resultado.get("local"))
    fila.idioma = (resultado.get("idioma") or None) and str(resultado["idioma"])[:10]
    fila.duracion_s = _num(resultado.get("duracion_s"))
    fila.aproximada = bool(resultado.get("aproximada"))
    fila.error = None
    auditar(db, None, "TRANSCRIBE", RECURSO, doc.id, doc.title, org=org, metadatos={
        "version_id": version.id, "estado": "hecha", "proveedor": fila.proveedor, "local": fila.local,
        "segmentos": len(fila.segmentos), "duracion_s": fila.duracion_s, "aproximada": fila.aproximada,
        "clasificacion": clasificacion})
    from app.services.conocimiento import indice
    indice.marcar_pendiente(db, org, "documento", doc.id)
    db.commit()
    try:
        from app.core.segundo_plano import encolar
        encolar(indice.indexar_en_fondo, "documento", doc.id, _organizacion=org)
    except Exception:  # noqa: BLE001  lo recoge `conocimiento-reintentar`
        logger.warning("medios: no se pudo encolar el indexado de %s", doc.id, exc_info=True)
    return {"estado": "hecha", "segmentos": len(fila.segmentos), "local": fila.local}


def transcribir_en_fondo(db, transcripcion_id: str) -> dict:
    """Lo que se encola (cola `documentos`): una transcripción, en la empresa del contexto."""
    org = (getattr(db, "info", None) or {}).get("organization_id")
    if not org:
        return {"estado": "sin_empresa"}
    return transcribir(db, org, transcripcion_id)


def transcribir_pendientes(db, org: str) -> dict:
    """Tarea `documentos-transcribir`: las pendientes (y las sin proveedor) por lotes."""
    from app.models.conocimiento import DocumentoTranscripcion as T
    if not activo(db, org):
        return {"hechas": 0, "motivo": "desactivada"}
    lote = ajustes.entero(db, "CONOCIMIENTO_LOTE_TRANSCRIPCION", org, 1)
    ids = [i for (i,) in db.query(T.id).filter(T.organization_id == org, T.estado.in_(POR_HACER))
           .order_by(T.created_at).limit(lote)]
    informe: dict = {}
    for i in ids:
        try:
            r = transcribir(db, org, i)
        except Exception:  # noqa: BLE001  una rota no frena al resto
            db.rollback()
            logger.warning("medios: transcripción %s rota", i, exc_info=True)
            r = {"estado": "error"}
        informe[r.get("estado", "?")] = informe.get(r.get("estado", "?"), 0) + 1
    return informe


# ── Pantalla, RGPD y purga ───────────────────────────────────────────────────

def es_medio_de(version) -> bool:
    from app.services.conocimiento.extraer import es_medio
    return version is not None and es_medio(version.file_name or "", version.file_mime_type)


def estado(db, org, doc, version) -> dict:
    """Lo que ve la ficha (`GET /documents/{id}/transcripcion`)."""
    if not es_medio_de(version):
        return {"es_medio": False, "estado": None, "segmentos": []}
    fila = de_la_version(db, org, version.id)
    if fila is None:
        return {"es_medio": True, "estado": None, "segmentos": [], "version_id": version.id}
    return {"es_medio": True, "estado": fila.estado, "proveedor": fila.proveedor, "local": bool(fila.local),
            "idioma": fila.idioma, "duracion_s": fila.duracion_s, "aproximada": bool(fila.aproximada),
            "segmentos": fila.segmentos or [], "error": fila.error, "intentos": fila.intentos,
            "actualizado_en": (fila.updated_at or fila.created_at).isoformat() if (fila.updated_at or fila.created_at)
            else None, "version_id": fila.version_id}


def pedir(db, usuario, org, doc, version) -> dict:
    """Transcribir de nuevo (editor del documento). Auditado. Confirma."""
    from app.core.codigos_de_error import error
    from app.services.documentos.comun import RECURSO, auditar
    if not es_medio_de(version):
        raise error(422, "documento_no_es_medio")
    if not activo(db, org):
        raise error(409, "transcripcion_desactivada")
    fila = asegurar(db, org, doc, version, usuario=usuario, reiniciar=True)
    auditar(db, usuario, "TRANSCRIBE_REQUEST", RECURSO, doc.id, doc.title, metadatos={"version_id": version.id})
    db.commit()
    encolar_transcripcion(db, org, fila.id)
    return estado(db, org, doc, version)


def borrar(db, usuario, org, doc) -> dict:
    """Borra las transcripciones del documento y sus fragmentos (RGPD: voz de personas), salvo bloqueo
    legal (409). Quedan como `borrada` (sin segmentos) para no volver a transcribir solas. Confirma."""
    from app.core.codigos_de_error import error
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    from app.models.conocimiento import DocumentoTranscripcion as T
    from app.services.conocimiento import indice
    from app.services.documentos.comun import RECURSO, auditar
    filas = db.query(T).filter(T.organization_id == org, T.documento_id == doc.id).all()
    bloqueos = bloqueos_activos(db, org) if filas else []
    if any(bloqueos and _bloqueo_de("documentos_transcripciones", f, bloqueos) for f in filas):
        raise error(409, "documento_bajo_bloqueo_legal")
    for f in filas:
        f.estado, f.segmentos, f.error, f.intentos = "borrada", None, None, 0
    r = indice.retirar(db, org, "documento", doc.id)
    doc.estado_indice = "sin_texto"
    auditar(db, usuario, "TRANSCRIPT_DELETE", RECURSO, doc.id, doc.title, metadatos={
        "transcripciones": len(filas), "fragmentos_borrados": r.get("borrados"), "retenidos": r.get("retenidos")})
    db.commit()
    return {"borradas": len(filas), "fragmentos": r.get("borrados", 0), "retenidos": r.get("retenidos", 0)}


def al_purgar(db, org, documento_id: str) -> int:
    """El documento se purgó: sus transcripciones se van con él (salvo bloqueo legal). No confirma."""
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    from app.models.conocimiento import DocumentoTranscripcion as T
    filas = db.query(T).filter(T.organization_id == org, T.documento_id == documento_id).all()
    bloqueos = bloqueos_activos(db, org) if filas else []
    n = 0
    for f in filas:
        if bloqueos and _bloqueo_de("documentos_transcripciones", f, bloqueos):
            continue
        db.delete(f)
        n += 1
    return n


def copia_rgpd(db, user_id: str) -> list[dict]:
    """Dónde hay transcripciones de lo que la persona subió o pidió transcribir (ubicación, no texto)."""
    from sqlalchemy import or_
    from app.models.conocimiento import DocumentoTranscripcion as T
    from app.models.documents import DocumentVersion
    subidas = db.query(DocumentVersion.id).filter(DocumentVersion.created_by == user_id)
    filas = db.query(T).filter(or_(T.solicitada_por == user_id, T.version_id.in_(subidas))).all()
    return [{"documento_id": f.documento_id, "version_id": f.version_id, "estado": f.estado,
             "proveedor": f.proveedor, "local": bool(f.local), "duracion_s": f.duracion_s,
             "creada": f.created_at.isoformat() if f.created_at else None} for f in filas]


def suprimir_rgpd(db, user_id: str) -> int:
    """Anonimiza quién pidió la transcripción. La transcripción es de la empresa (sigue a su documento,
    art. 17.3.b/e); si la voz de la persona debe borrarse, se usa `borrar` sobre el documento."""
    from app.models.conocimiento import DocumentoTranscripcion as T
    return db.query(T).filter(T.solicitada_por == user_id).update({T.solicitada_por: None},
                                                                  synchronize_session=False)
