"""Llamada gobernada al proveedor de IA de la empresa (docs/MOTOR_ANALITICO.md §11.3).

Siempre por `call_ai` (módulo `analitica`): proveedor y modelo de la empresa (ruta «Por
función» del Hub de IA), respaldo entre proveedores, guardarraíles de entrada y salida,
redacción del contexto, registro de uso (`AIUsageLog`) y tope diario general. Antes de cada
llamada se mira además el tope propio del motor (`ANALITICA_GASTO_DIARIO_USD`).

`call_ai` devuelve texto: el JSON se extrae con `_parse_llm_json` (quita vallas de código y
comas colgantes). Lo que cuesta cada llamada se lee después del `AIUsageLog` que ella misma
escribe (tokens y USD), para guardarlo en la pregunta.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from app.services.analitica.pregunta.limites import MODULO_IA, AjustesPregunta, comprobar_gasto

logger = logging.getLogger("contecflow.analitica")


@dataclass
class Uso:
    llamadas: int = 0
    tokens: int = 0
    coste: float = 0.0
    modelos: list = field(default_factory=list)

    def sumar(self, otro: "Uso") -> None:
        self.llamadas += otro.llamadas
        self.tokens += otro.tokens
        self.coste += otro.coste
        self.modelos.extend(m for m in otro.modelos if m not in self.modelos)


class IANoDisponible(Exception):
    """Sin proveedor, proveedor caído o petición bloqueada por los guardarraíles."""

    def __init__(self, codigo: str, aviso: str = ""):
        super().__init__(codigo)
        self.codigo = codigo
        self.aviso = aviso


def _uso_desde(db, org: str, user_id: Optional[str], desde: datetime) -> Uso:
    from sqlalchemy import func
    from app.db.session import sin_filtro_de_tenant
    from app.models.ai_providers import AIUsageLog
    try:
        with sin_filtro_de_tenant(db):
            q = db.query(func.count(AIUsageLog.id), func.sum(AIUsageLog.tokens_in), func.sum(AIUsageLog.tokens_out),
                         func.sum(AIUsageLog.cost_usd)).filter(
                AIUsageLog.organization_id == org, AIUsageLog.module == MODULO_IA, AIUsageLog.created_at >= desde)
            if user_id:
                q = q.filter(AIUsageLog.user_id == user_id)
            n, t_in, t_out, coste = q.one()
            modelos = [m for (m,) in db.query(AIUsageLog.model).filter(
                AIUsageLog.organization_id == org, AIUsageLog.module == MODULO_IA,
                AIUsageLog.created_at >= desde).distinct() if m]
        return Uso(int(n or 0), int((t_in or 0) + (t_out or 0)), float(coste or 0), modelos)
    except Exception:  # noqa: BLE001  la contabilidad no tumba la respuesta
        logger.debug("analitica: no se pudo leer el uso de IA", exc_info=True)
        return Uso(1)


def llamar(db, usuario, org: str, sistema: str, mensaje: str, ajustes: AjustesPregunta,
           historial: Optional[list] = None) -> tuple[str, Uso]:
    """Texto del modelo y su uso. `IANoDisponible` si no hay respuesta utilizable."""
    from app.services.ai_provider_service import call_ai, es_aviso_de_ia
    from app.services.ai_provider_service.gobernanza import es_bloqueo_de_entrada

    comprobar_gasto(db, org, ajustes)
    mensajes = [*(historial or []), {"role": "user", "content": mensaje}]
    desde = datetime.now(timezone.utc) - timedelta(seconds=1)
    try:
        texto = call_ai(db, mensajes, system=sistema, module=MODULO_IA, user_id=getattr(usuario, "id", None),
                        max_tokens=ajustes.tokens_max, organization_id=org,
                        is_superadmin=False)
    except Exception as exc:  # noqa: BLE001  el tope general sube tal cual; lo demás, como IA no disponible
        from app.services.ai_provider_service import PresupuestoDeIAAgotado
        if isinstance(exc, PresupuestoDeIAAgotado):
            raise
        logger.warning("analitica: fallo al llamar a la IA", exc_info=True)
        raise IANoDisponible("analitica_ia_no_disponible") from exc
    uso = _uso_desde(db, org, getattr(usuario, "id", None), desde)
    if es_aviso_de_ia(texto):
        raise IANoDisponible("analitica_ia_no_disponible", str(texto)[:200])
    if es_bloqueo_de_entrada(texto):
        raise IANoDisponible("analitica_ia_bloqueada", str(texto)[:200])
    return str(texto or ""), uso


def llamar_json(db, usuario, org: str, sistema: str, mensaje: str, ajustes: AjustesPregunta,
                historial: Optional[list] = None) -> tuple[Optional[dict], str, Uso]:
    """El primer objeto JSON de la respuesta (o None si no lo hay), el texto y el uso."""
    texto, uso = llamar(db, usuario, org, sistema, mensaje, ajustes, historial)
    return extraer_json(texto), texto, uso


def extraer_json(texto: str) -> Optional[dict]:
    from app.services.ai_modules._base import _parse_llm_json
    try:
        datos: Any = _parse_llm_json(texto or "")
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None
