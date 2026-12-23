"""STT (Speech-to-Text) factory.

Uso típico:
    from app.services.stt import transcribe_audio
    result = transcribe_audio(audio_bytes, filename, content_type, language=idioma(db, user_id=..., org_id=...))
    print(result.text, result.provider)

Settings relevantes (todos opcionales):
  - ``STT_PROVIDER``           — ia | whisper_local | openai | azure | google; vacío (por defecto) = el primero
    disponible en ``ORDEN_AUTOMATICO`` (PENDIENTE 8, 04-12-2026: ya no se asume OpenAI)
  - ``ia``: cualquier proveedor del centro de IA con voz a texto (``hub_stt.py``; ``STT_PROVEEDOR_ID``, ``STT_MODELO``)
  - ``STT_FALLBACK_PROVIDERS`` — lista CSV: "azure,whisper_local"
  - Credenciales según provider (ver clases en este package).

Item #51: antes el sistema estaba force-hardcoded a OpenAI. Esta capa permite
intercambiar providers sin tocar endpoints y configurar fallbacks ordenados.
"""
from __future__ import annotations

import logging
from typing import Iterable, List, Optional

from app.core.config import settings
from app.services.stt.azure_stt import AzureSTTProvider
from app.services.stt.base import STTError, STTProvider, STTResult
from app.services.stt.google_stt import GoogleSTTProvider
from app.services.stt.hub_stt import HubSTTProvider
from app.services.stt.openai_stt import OpenAISTTProvider
from app.services.stt.whisper_local_stt import WhisperLocalSTTProvider
from app.core.codigos_de_error import ErrorConCodigo
import inspect

logger = logging.getLogger(__name__)


_PROVIDER_REGISTRY = {
    "ia":            HubSTTProvider,
    "openai":        OpenAISTTProvider,
    "azure":         AzureSTTProvider,
    "google":        GoogleSTTProvider,
    "whisper_local": WhisperLocalSTTProvider,
}


def _setting(name: str, default: str = "", db=None, org_id=None) -> str:
    """Resolve a setting with org → global runtime → env precedence.

    Used by the STT factory so admins can switch provider / fallbacks via
    Settings → Sistema → Config. dinámica → IA without redeploy.
    """
    if db is not None:
        try:
            from app.services.settings_service import get_runtime_str
            v = get_runtime_str(db, name, org_id)
            if v:
                return v
        except Exception:  # motivo: ajuste opcional: se usa el valor por defecto
            logger.debug("_setting: fallo best-effort ignorado", exc_info=True)
    return getattr(settings, name, None) or default


def list_known_providers() -> List[str]:
    return list(_PROVIDER_REGISTRY.keys())


#: Sin `STT_PROVIDER`, se prueba en este orden y se usa el primero con credenciales: el centro de IA (los locales
#: primero), whisper local y los conectores propios que tengan clave. Ninguno se impone.
ORDEN_AUTOMATICO = ("ia", "whisper_local", "openai", "azure", "google")


def candidatos(db=None, org_id=None) -> List[str]:
    """Los STT a probar en orden: `STT_PROVIDER` (o el orden automático) y `STT_FALLBACK_PROVIDERS`."""
    primero = _setting("STT_PROVIDER", "", db=db, org_id=org_id).strip().lower()
    lista = [primero] if primero else list(ORDEN_AUTOMATICO)
    resto = _setting("STT_FALLBACK_PROVIDERS", "", db=db, org_id=org_id)
    lista += [p.strip().lower() for p in resto.split(",") if p.strip()]
    salida: List[str] = []
    for p in lista:
        if p in _PROVIDER_REGISTRY and p not in salida:
            salida.append(p)
    return salida


def get_stt_provider(name: Optional[str] = None, db=None, org_id=None) -> STTProvider:
    """Devuelve la instancia del provider solicitado. Sin argumento → usa
    ``STT_PROVIDER`` (runtime → env); sin él, el primero disponible del orden automático.
    """
    chosen = (name or _setting("STT_PROVIDER", "", db=db, org_id=org_id)).strip().lower()
    if not chosen:
        for nombre in ORDEN_AUTOMATICO:
            cls = _PROVIDER_REGISTRY[nombre]
            proveedor = cls(db=db, org_id=org_id) if _accepts_db(cls) else cls()
            if proveedor.is_available():
                return proveedor
        chosen = ORDEN_AUTOMATICO[0]
    cls = _PROVIDER_REGISTRY.get(chosen)
    if cls is None:
        raise ErrorConCodigo("proveedor_no_soportado", detail=f"STT provider desconocido: '{chosen}'. "
            f"Opciones: {', '.join(_PROVIDER_REGISTRY.keys())}", proveedor=chosen)
    return cls(db=db, org_id=org_id) if _accepts_db(cls) else cls()


def _accepts_db(cls) -> bool:
    """True if the provider __init__ accepts a ``db`` kwarg (post-migration)."""
    try:
        return "db" in inspect.signature(cls.__init__).parameters
    except (TypeError, ValueError):
        return False


def _ordered_providers(db=None, org_id=None) -> Iterable[STTProvider]:
    """Genera providers en orden: primario + fallbacks configurados.

    ``STT_PROVIDER`` + ``STT_FALLBACK_PROVIDERS`` resuelven primero via
    Settings → Config. dinámica → IA y luego al env.
    """
    for name in candidatos(db=db, org_id=org_id):
        try:
            cls = _PROVIDER_REGISTRY[name]
            provider = cls(db=db, org_id=org_id) if _accepts_db(cls) else cls()
        except Exception as exc:
            logger.warning("STT provider '%s' falló al instanciar: %s", name, exc)
            continue
        if provider.is_available():
            yield provider
        else:
            logger.info("STT provider '%s' configurado pero sin credenciales — skip", name)


# Bytes por segundo con los que se estima la duracion cuando el proveedor no la
# devuelve: 16 kB/s (128 kbit/s). Un WAV de 16 kHz mono (32 kB/s) sale por el
# doble de su duracion: la estimacion peca de cara, nunca de gratis.
BYTES_POR_SEGUNDO_ESTIMADOS = 16_000


def coste_estimado_usd(audio_bytes: Optional[bytes], resultado=None, db=None, org_id=None) -> float:
    """Coste de una transcripcion (ronda 2 auditoria 2026-11-22).

    Antes la voz costaba 0 y el tope diario de gasto en IA no la frenaba.
    Minutos = `duration_ms` del proveedor o, sin el, el tamano del audio a
    `BYTES_POR_SEGUNDO_ESTIMADOS`; precio = `STT_COSTE_USD_POR_MINUTO`.
    """
    try:
        precio = float(_setting("STT_COSTE_USD_POR_MINUTO", "", db=db, org_id=org_id)
                       or getattr(settings, "STT_COSTE_USD_POR_MINUTO", 0.006))
    except (TypeError, ValueError):
        precio = float(getattr(settings, "STT_COSTE_USD_POR_MINUTO", 0.006))
    ms = getattr(resultado, "duration_ms", None)
    if ms:
        segundos = ms / 1000.0
    else:
        segundos = len(audio_bytes or b"") / BYTES_POR_SEGUNDO_ESTIMADOS
    return round(max(0.0, precio) * segundos / 60.0, 6)


def _apuntar_uso(db, org_id, proveedor: str, resultado, error, audio_bytes: Optional[bytes] = None) -> None:
    if db is None or not org_id:
        return
    from app.services.ai_provider_service import _registrar_uso
    coste = coste_estimado_usd(audio_bytes, resultado, db=db, org_id=org_id) if resultado is not None else 0
    _registrar_uso(db, None, {"model": getattr(resultado, "model", None) or proveedor, "tokens_in": 0,
                              "tokens_out": 0, "cost_usd": coste},
                   user_id=None, module="voice", latency=0, error_msg=error[:500] if error else None,
                   organization_id=org_id)


def transcribe_audio(
    audio_bytes: bytes,
    filename: str,
    content_type: str,
    language: Optional[str] = None,
    db=None,
    org_id=None,
) -> STTResult:
    """Transcribe usando el provider primario; si falla, recorre los fallbacks.

    Cuando se llama con ``db`` (recomendado desde endpoints), el factory
    resuelve provider/fallbacks/credenciales contra la BD; si no, usa env.
    """
    last_error: STTError | None = None
    attempted = 0
    # Revisión 2026-11: con empresa, la transcripción respeta su tope diario de
    # gasto en IA y queda apuntada en `ai_usage_logs` (módulo `voice`). Ronda 2
    # (23-11-2026): el coste se estima (`coste_estimado_usd`), antes iba a 0.
    if db is not None and org_id:
        from app.services.ai_provider_service import _exigir_presupuesto
        _exigir_presupuesto(db, org_id)
    for provider in _ordered_providers(db=db, org_id=org_id):
        attempted += 1
        try:
            resultado = provider.transcribe(audio_bytes, filename, content_type, language=language)
            _apuntar_uso(db, org_id, provider.name, resultado, None, audio_bytes)
            return resultado
        except STTError as exc:
            _apuntar_uso(db, org_id, provider.name, None, str(exc))
            logger.warning("STT provider '%s' falló: %s", provider.name, exc)
            last_error = exc
            continue

    if attempted == 0:
        raise STTError(
            "factory",
            "Ningún STT provider está disponible. Configura credenciales para "
            f"al menos uno de: {', '.join(_PROVIDER_REGISTRY.keys())}",
        )
    assert last_error is not None  # defensive  # noqa: S101
    raise last_error


__all__ = [
    "STTError",
    "STTProvider",
    "STTResult",
    "get_stt_provider",
    "list_known_providers",
    "transcribe_audio",
]
