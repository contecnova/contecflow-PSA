"""Siembra «historia»: la demo como si llevase 10 años en uso (contrato en LEEME.md).

`sembrar_historia()` descubre los módulos de este paquete que definan `ORDEN: int` y
`sembrar(db, ctx) -> dict[str, int]`, y los ejecuta por ORDEN (y nombre) con un único
`Contexto` compartido. Nadie más edita este fichero: para añadir datos, añade un módulo.

- Idempotente por módulo: al acabar, cada módulo deja una entrada `SEED_HISTORIA` en la
  cadena de auditoría (`audit_logs`, resource=`historia.<módulo>`, con el recuento por
  tabla). Si esa entrada ya existe, el módulo no se repite. Los módulos con
  `SIEMPRE = True` (el relleno `zz_relleno`) se ejecutan siempre: son idempotentes solos.
- Cada módulo va en su propia transacción: si falla, se deshace él solo, se informa
  y la siembra sigue con los demás (sin tumbar `setup demo`).
"""
from __future__ import annotations

import importlib
import logging
import pkgutil
import sys
import time
import traceback
from app.core.entorno import exigir_entorno_no_productivo
from app.db.seed_parts._sesion import sesion_de_siembra
from app.models.enterprise import AuditLog
from sqlalchemy import select

logger = logging.getLogger(__name__)

ACCION = "SEED_HISTORIA"


def _modulos() -> list:
    paquete = sys.modules[__name__]
    encontrados = []
    for info in pkgutil.iter_modules(paquete.__path__):
        if info.name.startswith("_"):
            continue
        modulo = importlib.import_module(f"{__name__}.{info.name}")
        if isinstance(getattr(modulo, "ORDEN", None), int) and callable(getattr(modulo, "sembrar", None)):
            encontrados.append(modulo)
    return sorted(encontrados, key=lambda m: (m.ORDEN, m.__name__))


def _ya_sembrado(db, ctx, nombre: str) -> bool:
    return db.execute(select(AuditLog.id).where(AuditLog.action == ACCION, AuditLog.resource == nombre,
                                                AuditLog.organization_id == ctx.org_id).limit(1)).first() is not None


def _dejar_rastro(db, ctx, nombre: str, recuento: dict, segundos: float) -> None:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, None, ACCION, nombre, resource_name=f"Siembra de demostración ({nombre})",
              new_values={k: v for k, v in sorted(recuento.items()) if v},
              metadata={"segundos": round(segundos, 1), "desde": ctx.inicio.isoformat(), "hasta": ctx.hoy.isoformat()},
              organization_id=ctx.org_id, user_name="Siembra de demostración")


def sembrar_historia(solo: list[str] | None = None, forzar: bool = False) -> dict[str, dict[str, int]]:
    """Ejecuta los módulos de historia. Devuelve {módulo: {tabla: filas creadas}}."""
    # import tardío: ciclo con app.db.seed_parts.historia._contexto
    from app.db.seed_parts.historia._contexto import Contexto

    exigir_entorno_no_productivo("Sembrar la historia de la demostración")
    db = sesion_de_siembra()
    resultado: dict[str, dict[str, int]] = {}
    try:
        ctx = Contexto(db)
        if not ctx.org_id:
            print("  historia: no hay empresa de demo; nada que sembrar (¿se ejecutó app.db.seed?)")
            return resultado
        for modulo in _modulos():
            nombre = "historia." + modulo.__name__.rsplit(".", 1)[-1]
            if solo and nombre.split(".", 1)[1] not in solo:
                continue
            siempre = bool(getattr(modulo, "SIEMPRE", False))
            if not forzar and not siempre and _ya_sembrado(db, ctx, nombre):
                print(f"  = {nombre}: ya sembrado, se omite")
                continue
            t0 = time.monotonic()
            try:
                recuento = modulo.sembrar(db, ctx) or {}
                # 13-12-2026: un módulo SIEMPRE que no creó nada no deja rastro (repetir = 0 filas nuevas).
                if not (siempre and not any(v for v in recuento.values() if isinstance(v, int))):
                    _dejar_rastro(db, ctx, nombre, recuento, time.monotonic() - t0)
                db.commit()
            except Exception as exc:  # un módulo roto no tumba la siembra
                db.rollback()
                logger.exception("historia: falló %s", nombre)
                print(f"  ! {nombre}: FALLÓ ({type(exc).__name__}: {str(exc).splitlines()[0][:300]})")
                traceback.print_exc(limit=3)
                resultado[nombre] = {"__error__": 1}
                continue
            resultado[nombre] = recuento
            total = sum(v for v in recuento.values() if isinstance(v, int))
            print(f"  ✓ {nombre}: {total} filas en {len(recuento)} tablas ({time.monotonic() - t0:.1f} s)")
    finally:
        db.close()
    return resultado
