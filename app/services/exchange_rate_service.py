"""
Exchange rate service — fetches daily rates from the European Central Bank (ECB)
free XML feed and optionally from OpenExchangeRates if an App ID is configured.

Usage:
  from app.services.exchange_rate_service import sync_ecb_rates
  updated = await sync_ecb_rates(db)

ECB endpoint: https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml
Returns EUR-based rates for ~30 major currencies, updated each business day ~16:00 CET.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Optional
from contextlib import contextmanager

import httpx
from app.core import timeutil

# defusedxml protects against XXE / billion-laughs attacks when parsing the ECB feed.
# It is listed in requirements.txt; the stdlib fallback is kept only for offline tests.
try:
    from defusedxml.ElementTree import fromstring as _xml_fromstring
except ImportError:  # pragma: no cover
    from xml.etree.ElementTree import fromstring as _xml_fromstring  # type: ignore

from sqlalchemy.orm import Session

from app.models.bookings import ExchangeRate

logger = logging.getLogger(__name__)

# PENDIENTE 47: la dirección del BCE sale de `TIPOS_BCE_URL` (antes fija aquí).
ECB_NS  = "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"

# Auditoría 22-11-2026: `ECB_CURRENCIES` (sin uso; incluía HRK, retirada) eliminada:
# las monedas son las que publique el BCE en cada fichero.

def org_de_la_sesion(db: Session):
    """La empresa a la que pertenece lo que se escribe ahora (None: global)."""
    from app.db.rls import tenant_de
    return tenant_de(getattr(db, "info", {}) or {}) or None


def solo_de(q, org):
    """Solo los tipos de esa empresa (None: solo los globales). Para escribir."""
    return q.filter(ExchangeRate.organization_id == org) if org else q.filter(ExchangeRate.organization_id.is_(None))


#: A igual fecha, el tipo propio de la empresa antes que el global.
PROPIOS_PRIMERO = ExchangeRate.organization_id.is_(None)


@contextmanager
def _escritura_de_tipos_publicos(db: Session):
    """Los tipos públicos (BCE, OpenExchangeRates) son filas GLOBALES, comunes a todas las empresas.

    29-11-2026 (revisión multitenant): desde una sesión de empresa, la guarda de
    escrituras corta el cambio de una fila global (`valor_sistema_no_editable`) y el
    sellado haría propias las nuevas. Refrescar los tipos públicos es la excepción
    declarada (el administrador de divisas lo hace para todas, como antes): se
    escribe sin filtro, y lo que se escribe es solo `organization_id IS NULL`.
    """
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        yield


def sync_ecb_rates(db: Session, force: bool = False) -> dict:
    """
    Fetch the ECB daily reference rates and upsert into the exchange_rates table.
    All rates are EUR-based (EUR = 1.0).

    Returns:
        {"ok": True, "date": "YYYY-MM-DD", "upserted": N, "skipped": N, "source": "ecb"}
    """
    try:
        from app.services.settings_service import outbound_http_timeout
        from app.core.config import settings
        from app.core.reintentos_http import con_reintentos
        with httpx.Client(timeout=outbound_http_timeout(db, default=15.0)) as client:
            resp = con_reintentos(lambda: client.get(settings.TIPOS_BCE_URL), que="BCE")
            resp.raise_for_status()
    except Exception as exc:
        logger.error("ECB rate fetch failed: %s", exc)
        return {"ok": False, "error": str(exc), "source": "ecb"}

    try:
        root = _xml_fromstring(resp.content)  # noqa: S314
        cube_time = root.find(f".//{{{ECB_NS}}}Cube[@time]")
        if cube_time is None:
            return {"ok": False, "error": "Unexpected ECB XML format", "source": "ecb"}

        rate_date_str = cube_time.attrib.get("time")
        rate_date = date.fromisoformat(rate_date_str)

        # Check if we already have today's data unless forced
        if not force:
            existing = solo_de(db.query(ExchangeRate), None).filter(
                ExchangeRate.from_currency == "EUR",
                ExchangeRate.effective_date == rate_date,
            ).first()
            if existing:
                return {"ok": True, "date": str(rate_date), "upserted": 0,
                        "skipped": 1, "source": "ecb", "note": "already up to date"}

        with _escritura_de_tipos_publicos(db):
            upserted = 0
            # Always upsert EUR→EUR = 1.0 as anchor
            _upsert_pair(db, "EUR", "EUR", 1.0, rate_date)
            upserted += 1

            for cube in cube_time.findall(f"{{{ECB_NS}}}Cube"):
                currency = cube.attrib.get("currency", "").upper()
                rate_str = cube.attrib.get("rate")
                if not currency or not rate_str:
                    continue
                try:
                    rate_val = float(rate_str)
                except ValueError:
                    continue
                if rate_val <= 0:   # M5: una cotización 0 ya no deshace todo el sync
                    logger.warning("ECB: cotización no válida para %s: %s", currency, rate_str)
                    continue

                # EUR → CURRENCY
                _upsert_pair(db, "EUR", currency, rate_val, rate_date)
                # CURRENCY → EUR (inverse)
                _upsert_pair(db, currency, "EUR", 1.0 / rate_val, rate_date)
                upserted += 2

            db.commit()
        logger.info("ECB rates synced: %d pairs for %s", upserted, rate_date)
        return {"ok": True, "date": str(rate_date), "upserted": upserted,
                "skipped": 0, "source": "ecb"}

    except Exception as exc:
        db.rollback()
        logger.error("ECB rate parse/upsert failed: %s", exc)
        return {"ok": False, "error": str(exc), "source": "ecb"}


def _upsert_pair(db: Session, from_c: str, to_c: str, rate: float,
                 eff_date: date) -> None:
    # Handle pending objects first (important when session autoflush=False in tests).
    for pending in db.new:
        if not isinstance(pending, ExchangeRate):
            continue
        if (
            pending.from_currency == from_c
            and pending.to_currency == to_c
            and pending.effective_date == eff_date
        ):
            pending.rate = rate
            pending.source = "ecb"
            return

    existing = solo_de(db.query(ExchangeRate), None).filter(   # el BCE escribe el tipo global
        ExchangeRate.from_currency == from_c,
        ExchangeRate.to_currency == to_c,
        ExchangeRate.effective_date == eff_date,
    ).first()
    if existing:
        existing.rate = rate
        existing.source = "ecb"
    else:
        db.add(ExchangeRate(
            from_currency=from_c,
            to_currency=to_c,
            rate=rate,
            effective_date=eff_date,
            source="ecb",
        ))


def sync_openexchangerates(db: Session, app_id: str,
                           base: str = "USD") -> dict:
    """
    Fetch latest rates from OpenExchangeRates (requires a free App ID).
    Stores USD-based rates (or selected base).
    """
    # M5 (auditoría 22-11-2026): el App ID va en la cabecera `Authorization: Token …`
    # (admitida por la API de OpenExchangeRates), no en la URL que registra httpx.
    # PENDIENTE 47: base configurable (`OPEN_EXCHANGE_RATES_URL`), reintentos ante 429, el
    # código de error del proveedor (`invalid_app_id`, `not_allowed_on_this_plan`: una base
    # distinta de USD en el plan gratuito…) en vez del texto de la excepción, y la fecha del
    # `timestamp` de la respuesta (antes, la de hoy aunque el dato fuera de ayer).
    from app.core.config import settings
    from app.core.reintentos_http import con_reintentos
    url = f"{settings.OPEN_EXCHANGE_RATES_URL.rstrip('/')}/latest.json"
    try:
        from app.services.settings_service import outbound_http_timeout
        with httpx.Client(timeout=outbound_http_timeout(db, default=15.0)) as client:
            resp = con_reintentos(lambda: client.get(url, params={"base": base},
                                                     headers={"Authorization": f"Token {app_id}"}),
                                  que="OpenExchangeRates")
    except httpx.HTTPError as exc:
        logger.error("OpenExchangeRates fetch failed: %s", type(exc).__name__)
        return {"ok": False, "error": type(exc).__name__, "source": "openexchangerates"}
    if resp.status_code != 200:
        try:
            codigo = (resp.json() or {}).get("message")
        except ValueError:
            codigo = None
        return {"ok": False, "error": str(codigo or f"HTTP {resp.status_code}")[:100], "status": resp.status_code,
                "source": "openexchangerates"}
    data = resp.json()

    rates_dict: dict = data.get("rates", {})
    marca = data.get("timestamp")
    rate_date = (datetime.fromtimestamp(int(marca), tz=timezone.utc).date()
                 if isinstance(marca, (int, float)) else timeutil.today())
    upserted = 0

    with _escritura_de_tipos_publicos(db):
        for currency, rate_val in rates_dict.items():
            if not isinstance(rate_val, (int, float)) or rate_val <= 0:
                continue
            _upsert_pair(db, base.upper(), currency.upper(), float(rate_val), rate_date)
            if float(rate_val) > 0:
                _upsert_pair(db, currency.upper(), base.upper(),
                             1.0 / float(rate_val), rate_date)
            upserted += 2

        db.commit()
    return {"ok": True, "date": str(rate_date), "upserted": upserted,
            "skipped": 0, "source": "openexchangerates"}


def get_rate(db: Session, from_c: str, to_c: str,
             as_of: Optional[date] = None) -> Optional[float]:
    """Return the latest exchange rate for a pair, optionally as of a given date."""
    from_c = from_c.upper()
    to_c   = to_c.upper()
    if from_c == to_c:
        return 1.0

    # Some test/session setups disable autoflush; flush explicitly so newly upserted
    # rates in the same transaction are visible to this read.
    db.flush()

    # Auditoría 22-11-2026 (A41): delega en el resolutor único (None si no hay).
    from app.services.currency_rates_service import tipo_de_cambio
    return tipo_de_cambio(db, from_c, to_c, as_of or timeutil.today())
