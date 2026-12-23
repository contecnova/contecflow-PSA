"""Ajustes del índice de conocimiento (Config. dinámica, grupo `conocimiento`; sin números en el código).

Todos tienen defecto en `app/core/config.py` (`CONOCIMIENTO_*`) y se pueden cambiar por empresa
en Configuración → Índice de conocimiento. Documentados en docs/REFERENCIA_DE_AJUSTES.md y en
docs/DOCUMENTOS.md §23.
"""
from __future__ import annotations
import logging

from dataclasses import dataclass
from typing import Optional

#: Módulo de IA (`MODULOS_DE_IA`): proveedor por función, interruptor y tope del Gobierno de IA,
#: registro de uso (`AIUsageLog.module`) y tope de gasto propio.
MODULO_IA = "conocimiento"

#: Canales por los que llega una búsqueda o una pregunta (auditoría y límites).
CANALES = ("pantalla", "nexus", "mcp", "service_desk", "portal")
#: Canales cuya salida la lee OTRO modelo de IA (el de Nexus o el agente del cliente MCP): lo
#: que esté por encima del tope de la IA externa no se les devuelve en claro (D6).
CANALES_HACIA_IA = ("nexus", "mcp")


def _crudo(db, clave: str, org):
    from app.core.config import settings
    # import tardío: los tests sustituyen `get_runtime_str`
    from app.services.settings_service import get_runtime_str
    try:
        leido = get_runtime_str(db, clave, org) if db is not None else None
    except Exception:  # sin tabla de ajustes (arranque, pruebas): el defecto
        logging.getLogger(__name__).debug("_crudo: excepcion ignorada", exc_info=True)
        leido = None
    return leido if leido not in (None, "") else getattr(settings, clave, None)


def texto(db, clave: str, org) -> str:
    valor = _crudo(db, clave, org)
    return "" if valor is None else str(valor).strip()


def entero(db, clave: str, org, minimo: int = 0) -> int:
    try:
        return max(minimo, int(float(_crudo(db, clave, org))))
    except (TypeError, ValueError):
        from app.core.config import settings
        return max(minimo, int(getattr(settings, clave)))


def real(db, clave: str, org, minimo: float = 0.0) -> float:
    try:
        return max(minimo, float(_crudo(db, clave, org)))
    except (TypeError, ValueError):
        from app.core.config import settings
        return max(minimo, float(getattr(settings, clave)))


def booleano(db, clave: str, org) -> bool:
    valor = _crudo(db, clave, org)
    if isinstance(valor, bool):
        return valor
    return str(valor).strip().lower() in ("1", "true", "si", "sí", "yes", "on")


@dataclass(frozen=True)
class AjustesDeIndice:
    caracteres: int
    solape: int
    fragmentos_max: int
    paginas_max: int
    ocr_paginas_max: int
    fichero_mb_max: int
    reintentos_max: int
    lote: int


@dataclass(frozen=True)
class AjustesDeBusqueda:
    top_k: int
    candidatos_max: int
    rrf_k: int
    umbral_similitud: float
    extracto: int
    umbral_imagen: float = 0.0     # PENDIENTE 50: similitud mínima texto → imagen (otra escala que texto → texto)


@dataclass(frozen=True)
class AjustesDePregunta:
    por_minuto: int
    gasto_diario: float
    tokens_max: int
    temperatura: float


def de_indice(db, org: Optional[str]) -> AjustesDeIndice:
    caracteres = entero(db, "CONOCIMIENTO_FRAGMENTO_CARACTERES", org, 200)
    return AjustesDeIndice(
        caracteres=caracteres,
        solape=min(entero(db, "CONOCIMIENTO_FRAGMENTO_SOLAPE", org), caracteres // 2),
        fragmentos_max=entero(db, "CONOCIMIENTO_FRAGMENTOS_MAX", org, 1),
        paginas_max=entero(db, "CONOCIMIENTO_PAGINAS_MAX", org, 1),
        ocr_paginas_max=entero(db, "CONOCIMIENTO_OCR_PAGINAS_MAX", org),
        fichero_mb_max=entero(db, "CONOCIMIENTO_FICHERO_MB_MAX", org, 1),
        reintentos_max=entero(db, "CONOCIMIENTO_REINTENTOS_MAX", org, 1),
        lote=entero(db, "CONOCIMIENTO_LOTE_REINDEXADO", org, 1),
    )


def de_busqueda(db, org: Optional[str]) -> AjustesDeBusqueda:
    return AjustesDeBusqueda(
        top_k=entero(db, "CONOCIMIENTO_TOP_K", org, 1),
        candidatos_max=entero(db, "CONOCIMIENTO_CANDIDATOS_MAX", org, 10),
        rrf_k=entero(db, "CONOCIMIENTO_RRF_K", org, 1),
        umbral_similitud=min(1.0, real(db, "CONOCIMIENTO_UMBRAL_SIMILITUD", org)),
        extracto=entero(db, "CONOCIMIENTO_EXTRACTO_CARACTERES", org, 40),
        umbral_imagen=min(1.0, real(db, "CONOCIMIENTO_UMBRAL_IMAGEN", org)),
    )


def de_pregunta(db, org: Optional[str]) -> AjustesDePregunta:
    return AjustesDePregunta(
        por_minuto=entero(db, "CONOCIMIENTO_PREGUNTAS_POR_MINUTO", org),
        gasto_diario=real(db, "CONOCIMIENTO_GASTO_DIARIO_USD", org),
        tokens_max=entero(db, "CONOCIMIENTO_TOKENS_MAX", org, 100),
        temperatura=min(2.0, real(db, "CONOCIMIENTO_TEMPERATURA", org)),
    )
