"""Tipos de cambio de la demo (PENDIENTE 77, docs/PRESUPUESTOS_Y_DIVISAS.md).

ORDEN 12 (antes de finanzas, que convierte importes con ellos):

- activa la actualización automática de los tipos del BCE (`EXCHANGE_RATES_AUTO_UPDATE`, ajuste global: lo lee
  el trabajo `actualizar-tipos-de-cambio` del worker a las 16:30), si nadie lo ha fijado ya;
- carga el **histórico real** del BCE (`eurofxref-hist.xml`, gratuito) desde el inicio de la demo, para que cada
  coste se convierta al tipo de su fecha. Sin red (instalación aislada), se informa y la demo sigue con los tipos
  sembrados por finanzas; «Cargar histórico» en Configuración → Divisas lo hace después.
"""
from __future__ import annotations
from app.db.session import sin_filtro_de_tenant
from app.models.settings import AppSetting

ORDEN = 12


def _activar_actualizacion(db) -> int:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.settings_service import invalidate_cache
    hay = db.query(AppSetting.id).filter(AppSetting.key == "EXCHANGE_RATES_AUTO_UPDATE",
                                         AppSetting.organization_id.is_(None)).first()
    if hay:
        return 0
    db.add(AppSetting(organization_id=None, key="EXCHANGE_RATES_AUTO_UPDATE", value="true",
                      description="Demo: tipos del BCE cada día (PENDIENTE 77)"))
    db.flush()
    invalidate_cache("EXCHANGE_RATES_AUTO_UPDATE")
    return 1


def sembrar(db, ctx) -> dict[str, int]:
    from app.services.exchange_rate_service import cargar_historico_bce
    with sin_filtro_de_tenant(db):
        ajustes = _activar_actualizacion(db)
    db.commit()
    resultado = cargar_historico_bce(db, desde=ctx.inicio.isoformat())
    if not resultado.get("ok"):
        print(f"    (histórico del BCE no disponible: {resultado.get('error')}; se carga luego desde Divisas)")
    return {"app_settings": ajustes, "exchange_rates": int(resultado.get("insertados") or 0)}
