"""Voz a texto con un proveedor del centro de IA (PENDIENTE 8, 04-12-2026: IA agnóstica).

Antes la voz a texto solo conocía 4 proveedores propios (OpenAI, Azure, Google, whisper local) con sus claves
aparte, y «openai» era el de por defecto. Ahora cualquier proveedor del centro de IA con la capacidad `stt` del
catálogo (`app/core/ai_models.json`): OpenAI, Azure, Groq, DeepInfra, SiliconFlow, un servidor local compatible
(`stt_local`: faster-whisper-server, speaches, LocalAI…) o cualquier compatible con OpenAI. Todos hablan el mismo
`POST {base}/audio/transcriptions` (multipart: `file` y `model`).

Qué proveedor: `STT_PROVEEDOR_ID` (por empresa) o, sin él, el primero activo y disponible de la empresa (o de
plataforma) con `stt`, con los locales primero. Qué modelo: `STT_MODELO` (por empresa); sin él, el modelo por
defecto del proveedor solo si es únicamente de voz a texto. Sin modelo no está disponible (no se inventa ninguno).
"""
from __future__ import annotations

import logging
from typing import Optional

from app.services.stt.base import STTError, STTProvider, STTResult, cuerpo_de_transcripcion

logger = logging.getLogger(__name__)


def _ajuste(db, nombre: str, org_id) -> str:
    try:
        from app.services.settings_service import get_runtime_str
        return (get_runtime_str(db, nombre, org_id) or "").strip()
    except Exception:  # noqa: BLE001
        logger.debug("hub_stt: ajuste %s no leído", nombre, exc_info=True)
        return ""


def _tipo(p) -> str:
    return str(getattr(p.provider, "value", p.provider) or "")


def proveedor_de_stt(db, org_id):
    """El proveedor del centro de IA que transcribe para la empresa, o None."""
    if db is None:
        return None
    from sqlalchemy import or_

    from app.models.ai_providers import AIProvider
    from app.services.ai_provider_service.catalogo import tiene_capacidad
    from app.services.ai_provider_service.resolucion import _disponible
    q = db.query(AIProvider).filter(AIProvider.is_active.is_(True), _disponible(db))
    q = q.filter(or_(AIProvider.organization_id == org_id, AIProvider.organization_id.is_(None))) if org_id \
        else q.filter(AIProvider.organization_id.is_(None))
    ident = _ajuste(db, "STT_PROVEEDOR_ID", org_id)
    if ident:
        p = q.filter(AIProvider.id == ident).first()
        return p if p is not None and tiene_capacidad(_tipo(p), "stt") else None
    candidatos = [p for p in q.order_by(AIProvider.priority.asc(), AIProvider.created_at.asc()).all()
                  if tiene_capacidad(_tipo(p), "stt")]
    if not candidatos:
        return None
    from app.services.conocimiento.proveedores import es_local
    locales = [p for p in candidatos if es_local(db, org_id, p)]
    return (locales or candidatos)[0]


class HubSTTProvider(STTProvider):
    """Transcribe con el proveedor del centro de IA elegido (`ia`)."""

    name = "ia"

    def __init__(self, db=None, org_id=None) -> None:
        self._db = db
        self._org = org_id
        self._proveedor = None
        self._modelo = ""
        try:
            self._proveedor = proveedor_de_stt(db, org_id)
        except Exception:  # noqa: BLE001  sin base o sin tabla: no disponible
            logger.debug("hub_stt: sin proveedor", exc_info=True)
        if self._proveedor is not None:
            # Sin `STT_MODELO`, el modelo por defecto del proveedor solo si es de voz a texto y nada más (el de
            # un proveedor de chat es un modelo de chat y la transcripción fallaría).
            from app.services.ai_provider_service.catalogo import PROVIDER_CATALOG
            solo_stt = (PROVIDER_CATALOG.get(_tipo(self._proveedor)) or {}).get("capacidades") == ["stt"]
            self._modelo = _ajuste(db, "STT_MODELO", org_id) or ((self._proveedor.default_model or "") if solo_stt else "")

    def is_available(self) -> bool:
        return self._proveedor is not None and bool(self._modelo)

    def es_local(self) -> bool:
        """Si el audio se queda en la propia red (para las reuniones sin STT externo permitido)."""
        if self._proveedor is None:
            return False
        from app.services.conocimiento.proveedores import es_local
        return es_local(self._db, self._org, self._proveedor)

    def transcribe(self, audio_bytes, filename, content_type, language=None):
        if not self.is_available():
            raise STTError(self.name, "sin proveedor de IA con voz a texto o sin modelo (STT_MODELO)")
        import httpx

        from app.core.encryption import decrypt_value
        from app.services.ai_provider_service.catalogo import PROVIDER_CATALOG, _normalize_openai_base
        from app.services.ai_provider_service.clientes import _http, espera_de_ia
        p = self._proveedor
        tipo = _tipo(p)
        base = _normalize_openai_base(p.api_base_url or (PROVIDER_CATALOG.get(tipo) or {}).get("base_url", ""))
        if not base:
            raise STTError(self.name, f"{tipo}: sin dirección")
        clave = decrypt_value(p.api_key) if p.api_key else ""
        datos = {"model": self._modelo}
        if language:
            datos["language"] = language
        from app.core.reintentos_http import con_reintentos
        try:
            # PENDIENTE 47: 429/503 con `Retry-After` se reintentan (reintentos comunes de los conectores).
            resp = con_reintentos(lambda: _http(
                "POST", f"{base}/audio/transcriptions",
                headers={"Authorization": f"Bearer {clave}"} if clave else {},
                files={"file": (filename, audio_bytes, content_type or "audio/wav")}, data=datos,
                timeout=espera_de_ia("OUTBOUND_AI_TIMEOUT_SECONDS")), que=f"STT {tipo}")
        except httpx.TimeoutException as exc:
            raise STTError(self.name, "Timeout esperando respuesta", status_code=504) from exc
        except Exception as exc:  # noqa: BLE001
            raise STTError(self.name, f"Error de red: {type(exc).__name__}") from exc
        texto = (cuerpo_de_transcripcion(self.name, resp, tipo).get("text") or "").strip()
        if not texto:
            raise STTError(self.name, "Resultado vacío (audio sin habla detectable)", status_code=422)
        return STTResult(text=texto, provider=f"{self.name}:{tipo}", model=self._modelo, language=language)


def disponible(db, org_id) -> Optional[HubSTTProvider]:
    p = HubSTTProvider(db=db, org_id=org_id)
    return p if p.is_available() else None
