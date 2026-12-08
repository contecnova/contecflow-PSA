"""¿Qué proveedor de IA es «local»? (D6: lo confidencial solo con IA local o sin generar).

Un proveedor es local si su tipo está en `CONOCIMIENTO_PROVEEDORES_LOCALES` (por defecto
`ollama`) o si su dirección es la propia máquina o una red privada (literal `localhost`, IP de
bucle, privada o de enlace local). No se resuelven nombres: un nombre público que apunte a una
IP privada no cuenta como local (no se puede comprobar sin conectarse, y fallar cerrado es lo
seguro: entonces lo confidencial no se genera, solo se dan extractos).

Lo usan la pregunta con cita (`preguntar.py`) y el servicio de vectores (`vectores.py`), que
tampoco manda texto por encima del tope a un proveedor de vectores externo.
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import urlparse

from app.services.conocimiento import ajustes


def _tipo(proveedor) -> str:
    return str(getattr(getattr(proveedor, "provider", ""), "value", getattr(proveedor, "provider", "")) or "").lower()


def _host_local(url: Optional[str]) -> bool:
    if not url:
        return False
    host = (urlparse(url if "//" in url else f"//{url}").hostname or "").lower()
    if not host:
        return False
    if host == "localhost" or host.endswith(".localhost"):
        return True
    # La clasificación de IP es la del guardia central de salidas (un solo sitio).
    from app.core.outbound_url import es_ip_de_red_local
    return es_ip_de_red_local(host)


def tipos_locales(db, org) -> set[str]:
    return {t.strip().lower() for t in ajustes.texto(db, "CONOCIMIENTO_PROVEEDORES_LOCALES", org).split(",") if t.strip()}


def es_local(db, org, proveedor) -> bool:
    if proveedor is None:
        return False
    if _tipo(proveedor) in tipos_locales(db, org):
        # Ollama sin dirección propia usa la de plataforma (`OLLAMA_BASE_URL`): la del despliegue.
        return True
    # PENDIENTE 8: los marcados «local» en el catálogo (Ollama, LM Studio, vLLM, servidor de transcripción…)
    # cuentan como locales con su dirección por defecto; con una dirección propia, manda esa dirección.
    from app.services.ai_provider_service.catalogo import PROVIDER_CATALOG
    base = getattr(proveedor, "api_base_url", None)
    if not base and (PROVIDER_CATALOG.get(_tipo(proveedor)) or {}).get("local"):
        return True
    return _host_local(base)


def proveedor_local(db, org) -> Optional[object]:
    """El primer proveedor local activo y disponible de la empresa (o de plataforma), por prioridad."""
    from sqlalchemy import or_

    from app.models.ai_providers import AIProvider
    from app.services.ai_provider_service.resolucion import _disponible
    q = db.query(AIProvider).filter(AIProvider.is_active.is_(True), _disponible(db))
    q = q.filter(or_(AIProvider.organization_id == org, AIProvider.organization_id.is_(None))) if org \
        else q.filter(AIProvider.organization_id.is_(None))
    for p in q.order_by(AIProvider.priority.asc(), AIProvider.created_at.asc()).all():
        if es_local(db, org, p):
            return p
    return None


def nombre(proveedor) -> Optional[str]:
    if proveedor is None:
        return None
    return f"{_tipo(proveedor)}:{getattr(proveedor, 'name', '')}"[:100]
