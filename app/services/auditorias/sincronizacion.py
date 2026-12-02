"""Auditorías F4: registro de la sincronización desde el móvil (docs/AUDITORIAS.md §13).

Las rutas de F2 (empezar, respuestas, evidencias, firmas, enviar) aceptan un bloque `sin_conexion`
({dispositivo, lote, capturado_desde, capturado_hasta}) y lo dejan en la auditoría encadenada (`SYNC_OFFLINE`).
Vivía en `sin_conexion.py`, que depende de `ejecucion.py`, y `ejecucion.py` lo importaba dentro de cada función
(ciclo escondido; auditoría 2026-11 de arquitectura, #43; 01-12-2026). Aquí solo depende de `nucleo` y `comun`.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.auditorias import AudAuditoria
from app.services.auditorias.comun import auditar
from app.services.auditorias.nucleo import ahora, fecha_hora, iso


def _meta_de_sincronizacion(datos: Optional[dict]) -> Optional[dict]:
    if not isinstance(datos, dict):
        return None
    desde = fecha_hora(datos.get("capturado_desde"), "capturado_desde")
    hasta = fecha_hora(datos.get("capturado_hasta"), "capturado_hasta") or desde
    return {"dispositivo": (str(datos.get("dispositivo") or "")[:200]) or None,
            "lote": (str(datos.get("lote") or "")[:80]) or None,
            "capturado_desde": iso(desde), "capturado_hasta": iso(hasta)}


def registrar_sincronizacion(db: Session, usuario, a: AudAuditoria, que: str, datos: Optional[dict],
                             n: Optional[int] = None) -> None:
    """Deja en la auditoría encadenada lo que llega del dispositivo tras trabajar sin conexión (sin hacer commit:
    va en la misma transacción que el cambio)."""
    meta = _meta_de_sincronizacion(datos)
    if meta is None:
        return
    a.sin_conexion = True
    if meta["dispositivo"]:
        a.dispositivo = meta["dispositivo"][:120]
    auditar(db, usuario, "SYNC_OFFLINE", "auditoria", a.id, a.codigo,
            meta={**meta, "que": que, "n": n, "sincronizado_en": iso(ahora())})
