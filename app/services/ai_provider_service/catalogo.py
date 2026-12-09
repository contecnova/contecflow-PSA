"""Catalogo de proveedores y modelos (de `app/core/ai_models.json`), modelos retirados y normalizacion de URLs base.

Parte de `app.services.ai_provider_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import os
import json

from app.core.config import settings

def _normalize_openai_base(base_url: str) -> str:
    base = (base_url or "").rstrip("/")
    if base.endswith("/chat/completions"):
        return base[: -len("/chat/completions")]
    return base


def _normalize_ollama_base(base_url: str) -> str:
    base = (base_url or "").rstrip("/")
    if base.endswith("/api/chat"):
        return base[: -len("/api/chat")]
    return base

# ── Catálogo de modelos por proveedor ─────────────────────────────────────────
# Auditoria 2026-11: los modelos y sus precios ($/M tokens, usados para el coste
# de cada llamada) estaban escritos aqui; cambian cada pocos meses y obligaban a
# tocar codigo. Ahora salen de `app/core/ai_models.json`, y una instalacion puede
# usar el suyo con `AI_MODELS_CATALOG_PATH` sin desplegar codigo.
_MODELOS_POR_DEFECTO = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "core", "ai_models.json")


def _cargar_modelos() -> dict:
    ruta = settings.AI_MODELS_CATALOG_PATH or _MODELOS_POR_DEFECTO
    with open(ruta, encoding="utf-8") as fichero:
        return json.load(fichero)


_MODELOS = _cargar_modelos()


def _modelos(proveedor: str) -> list:
    return _MODELOS.get(proveedor, [])


PROVIDER_CATALOG: dict = {}
"""Catálogo de proveedores de IA (PENDIENTE 8, 04-12-2026: IA agnóstica en toda la plataforma).

Antes eran 8 proveedores escritos aquí y en varios sitios más (vectores, ticket al PR, voz a texto, la guía de la
pantalla). Ahora es un DATO: `_proveedores` de `app/core/ai_models.json` (o del de `AI_MODELS_CATALOG_PATH`), con la
familia de API de cada uno (`anthropic` | `openai` | `gemini` | `ollama`), su dirección, sus capacidades (`chat`,
`embeddings`, `stt`, `vision`), si es local y su descripción por idioma. Añadir un proveedor es añadir una entrada; la
lista de modelos la da el propio proveedor (descubrimiento) y la del catálogo es solo la de partida y los precios.
"""


def _url_de(clave: str, entrada: dict) -> str:
    ajuste = entrada.get("ajuste_url")
    url = (getattr(settings, ajuste, "") if ajuste else "") or entrada.get("base_url") or ""
    # Ollama: la dirección del ajuste es la del servidor; la de chat lleva /api/chat (compatibilidad).
    return url + "/api/chat" if entrada.get("familia") == "ollama" and url and not url.endswith("/api/chat") else url


for _clave, _entrada in (_MODELOS.get("_proveedores") or {}).items():
    PROVIDER_CATALOG[_clave] = {
        "name": _entrada.get("name") or _clave,
        "icon": "",
        "color": _entrada.get("color") or "",
        "familia": _entrada.get("familia") or "openai",
        "capacidades": list(_entrada.get("capacidades") or ["chat"]),
        "local": bool(_entrada.get("local")),
        "requiere_clave": bool(_entrada.get("requiere_clave", True)),
        "descripcion": dict(_entrada.get("descripcion") or {}),
        "models": _modelos(_clave),
        "base_url": _url_de(_clave, _entrada),
        "key_hint": _entrada.get("key_hint") or "",
        "docs_url": _entrada.get("docs_url") or "",
    }


def familia_de(tipo) -> str:
    """Familia de API del tipo de proveedor (`anthropic` | `openai` | `gemini` | `ollama`).

    Un tipo que no está en el catálogo se trata como compatible con OpenAI: es lo que ofrecen casi todos.
    """
    tipo = getattr(tipo, "value", tipo)
    return (PROVIDER_CATALOG.get(str(tipo or "")) or {}).get("familia") or "openai"


def tiene_capacidad(tipo, capacidad: str) -> bool:
    tipo = getattr(tipo, "value", tipo)
    entrada = PROVIDER_CATALOG.get(str(tipo or ""))
    return entrada is None or capacidad in entrada.get("capacidades", [])


def proveedores_con(capacidad: str) -> list[str]:
    """Tipos de proveedor del catálogo que ofrecen `capacidad` (`chat`, `embeddings`, `stt`, `vision`)."""
    return [k for k, v in PROVIDER_CATALOG.items() if capacidad in v.get("capacidades", [])]


def requiere_clave(tipo) -> bool:
    tipo = getattr(tipo, "value", tipo)
    return bool((PROVIDER_CATALOG.get(str(tipo or "")) or {}).get("requiere_clave", True))


def es_tipo_conocido(tipo) -> bool:
    return str(getattr(tipo, "value", tipo) or "") in PROVIDER_CATALOG


def modelo_por_defecto(tipo) -> str:
    """Modelo de partida de un tipo de proveedor cuando ni el proveedor ni el ajuste dicen cuál (PENDIENTE 8).

    Sale del catálogo, no del código: el marcado `predeterminado` o, sin marca, el más barato por entrada; sin
    modelos en el catálogo (locales, compatibles), cadena vacía y manda la lista que dé el propio proveedor.
    """
    modelos = (PROVIDER_CATALOG.get(str(getattr(tipo, "value", tipo) or "")) or {}).get("models") or []
    if not modelos:
        return ""
    marcado = next((m for m in modelos if m.get("predeterminado")), None)
    elegido = marcado or min(modelos, key=lambda m: float(m.get("cost_in") or 0))
    return str(elegido.get("id") or "")

#: PENDIENTE 50 (09-12-2026): la opción local de partida por uso (`chat`, `vision`, `imagen`, `imagen_texto`) para lo
#: confidencial (D6), de `_locales_por_defecto` del catálogo. Es un dato cambiable, no una elección del código.
LOCALES_POR_DEFECTO: dict = {k: str(v) for k, v in (_MODELOS.get("_locales_por_defecto") or {}).items()
                             if not k.startswith("_") and v}


def modelo_local_por_defecto(uso: str, tipo=None) -> str:
    """El modelo local de partida para `uso`; con `tipo`, solo si ese tipo de proveedor lo tiene en su lista del
    catálogo (un servidor compatible sin lista no recibe un nombre que quizá no tenga: manda el suyo)."""
    modelo = LOCALES_POR_DEFECTO.get(uso, "")
    if not modelo or tipo is None:
        return modelo
    modelos = (PROVIDER_CATALOG.get(str(getattr(tipo, "value", tipo) or "")) or {}).get("models") or []
    return modelo if any(m.get("id") == modelo for m in modelos) else ""


# ── Modelos retirados por proveedor ───────────────────────────────────────────
# 19-11-2026: salen del mismo catálogo (`_retirados` de app/core/ai_models.json o
# del de AI_MODELS_CATALOG_PATH): retirar un modelo ya no exige tocar código.
#: PENDIENTE 40 (09-12-2026): precios de los modelos de vectores (`_vectores` del catálogo), aparte de los de chat.
PRECIOS_DE_VECTORES: dict = {p: list(v or []) for p, v in (_MODELOS.get("_vectores") or {}).items()}

_DEPRECATED_MODELS: dict = {p: set(v or []) for p, v in (_MODELOS.get("_retirados") or {}).items()}


def _validate_model(provider: str, model: str) -> None:
    deprecated = _DEPRECATED_MODELS.get(provider, set())
    if model in deprecated:
        raise Exception(
            f"El modelo '{model}' ha sido retirado por el proveedor '{provider}' y ya no está disponible. "
            "Por favor, actualiza la configuración del proveedor IA con un modelo vigente."
        )
