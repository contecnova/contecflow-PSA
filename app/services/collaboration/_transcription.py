"""Transcripción audio→texto para subtítulos en tiempo real y resúmenes.

Voz a texto: la factoría común (`app.services.stt`), con el proveedor que elija la empresa (cualquiera del
centro de IA con voz a texto, whisper local o los conectores propios); sin ninguno, "" (subtítulos vacíos).
"""
from __future__ import annotations

import logging
from typing import Optional
from app.core.config import settings  # topes de tokens de IA (19-11-2026)
import json
import re
from app.services.formato_regional import instruccion_de_idioma_para

logger = logging.getLogger(__name__)


def transcribe_audio_chunk(data: bytes, filename: str = "chunk.webm", db=None, org_id=None,
                           user_id=None) -> str:
    """Devuelve el texto transcrito o "".

    Item #51 y PENDIENTE 8: solo la factoría STT común (`STT_PROVIDER` y respaldos, o el orden automático).

    Auditoría 2026-11 (hallazgo 30): el idioma era `"es"` fijo; ahora es el del
    usuario (o el de su organización), con `"es"` solo como último respaldo.
    """
    # import tardío: los tests sustituyen `idioma`
    from app.services.formato_regional import idioma
    lang = idioma(db, user_id=user_id, org_id=org_id)
    try:
        from app.services.stt import transcribe_audio as _factory_transcribe, STTError as _STTError
        # Revisión 2026-11: con la empresa, usa SU configuración de STT y su tope.
        result = _factory_transcribe(data, filename, "audio/webm", language=lang, db=db, org_id=org_id)
        return (result.text or "").strip()
    except _STTError as exc:
        logger.warning("Factory STT failed for chunk: %s", exc)
    except Exception as exc:
        logger.warning("Factory STT crash for chunk: %s", exc)

    # PENDIENTE 8 (04-12-2026): sin respaldo propio. La factoría común ya prueba todos los proveedores disponibles
    # (centro de IA, whisper local y los conectores con clave); antes aquí se llamaba a OpenAI por su cuenta.
    return ""


# ── Resumen post-llamada (mejor IA si hay) ──────────────────────────────────
def summarize_text(text: str, db=None, organization_id=None) -> tuple[str, list[dict]]:
    """Devuelve (summary, action_items).

    Revisión 2026-11: el resumen llamaba a OpenAI directamente con la clave del
    `.env` (sin el proveedor de la empresa, sin tope, sin registro de uso ni
    guardarraíles). Ahora va por `call_ai` con la empresa de la llamada; sin IA,
    el resumen heurístico de siempre.
    """
    if not text:
        return "", []
    if db is not None and organization_id:
        result = _summarize_con_call_ai(text, db, organization_id)
        if result:
            return result
    # Fallback heurístico
    sentences = [s.strip() for s in re.split(r"[.!?]\s+", text) if len(s.strip()) > 20]
    summary = "• " + "\n• ".join(sentences[:5]) if sentences else text[:280]
    actions = []
    for s in sentences:
        low = s.lower()
        if any(kw in low for kw in ("acción", "tarea", "todo", "asignar", "antes del", "deadline")):
            actions.append({"text": s[:200]})
    return summary, actions


def _summarize_con_call_ai(text: str, db, organization_id) -> Optional[tuple[str, list[dict]]]:
    from app.services.ai_provider_service import PresupuestoDeIAAgotado, call_ai, es_aviso_de_ia
    try:
        crudo = call_ai(db, [{"role": "user", "content": f"Resume esta reunión y extrae las acciones:\n\n{text[:8000]}"}],
                        system=("Resumes reuniones. Responde SOLO JSON con las claves 'summary' (texto) y "
                                "'actions' (lista de {text, owner}). "
                                # 18-11-2026: idioma de la empresa (antes, castellano fijo).
                                + instruccion_de_idioma_para(db, org_id=organization_id)),
                        module="meeting_assistant", organization_id=organization_id, is_superadmin=False,
                        max_tokens=settings.AI_MEDIUM_ANSWER_MAX_TOKENS)
    except PresupuestoDeIAAgotado:
        logger.info("resumen de reunión: tope diario de IA alcanzado; resumen heurístico")
        return None
    if not crudo or es_aviso_de_ia(crudo) or crudo.startswith("["):
        return None
    try:
        datos = json.loads(crudo.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip())
        return str(datos.get("summary", "")), list(datos.get("actions", []))
    except (ValueError, AttributeError):
        return crudo.strip(), []

