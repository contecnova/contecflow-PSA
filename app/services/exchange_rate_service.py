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

from app.db.buscar_texto import contiene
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


def es_propio(db: Session, tipo: ExchangeRate) -> bool:
    """Lo puede borrar quien lo puede escribir: la empresa de la sesión (sin empresa, los comunes)."""
    return tipo.organization_id == org_de_la_sesion(db)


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


# ── Histórico del BCE y estado (PENDIENTE 77, docs/PRESUPUESTOS_Y_DIVISAS.md) ─────────────────────

#: Filas por INSERT al cargar el histórico.
LOTE_HISTORICO = 2000


def _cubos_por_dia(root) -> list[tuple[date, list[tuple[str, float]]]]:
    """[(día, [(moneda, tipo EUR→moneda)])] de un XML del BCE (diario o histórico); sin cotizaciones no válidas."""
    salida = []
    for cubo in root.iter(f"{{{ECB_NS}}}Cube"):
        dia = cubo.attrib.get("time")
        if not dia:
            continue
        pares = []
        for c in cubo.findall(f"{{{ECB_NS}}}Cube"):
            try:
                valor = float(c.attrib.get("rate", ""))
            except ValueError:
                continue
            moneda = c.attrib.get("currency", "").upper()
            if moneda and valor > 0:
                pares.append((moneda, valor))
        salida.append((date.fromisoformat(dia), pares))
    return salida


def _desde_por_defecto(db: Session) -> Optional[date]:
    from app.services.settings_service import get_runtime_str
    valor = (get_runtime_str(db, "EXCHANGE_RATES_HISTORY_FROM") or "").strip()
    try:
        return date.fromisoformat(valor) if valor else None
    except ValueError:
        logger.warning("EXCHANGE_RATES_HISTORY_FROM no es una fecha: %r", valor)
        return None


def _ya_cargados(db: Session, desde: Optional[date]) -> set:
    q = solo_de(db.query(ExchangeRate.from_currency, ExchangeRate.to_currency, ExchangeRate.effective_date), None)
    q = q.filter((ExchangeRate.from_currency == "EUR") | (ExchangeRate.to_currency == "EUR"))
    if desde:
        q = q.filter(ExchangeRate.effective_date >= desde)
    return {(f, t, d) for f, t, d in q.all()}


def _filas_nuevas(dias, existentes: set) -> list[dict]:
    """Las filas globales EUR→moneda y moneda→EUR (y EUR→EUR) que aún no están."""
    import uuid
    filas = []
    for dia, pares in dias:
        for de, a, valor in [("EUR", "EUR", 1.0)] + [p for m, v in pares for p in (("EUR", m, v), (m, "EUR", 1.0 / v))]:
            if (de, a, dia) not in existentes:
                filas.append({"id": str(uuid.uuid4()), "organization_id": None, "from_currency": de, "to_currency": a,
                              "rate": valor, "effective_date": dia, "source": "ecb"})
    return filas


def cargar_historico_bce(db: Session, desde: Optional[str] = None) -> dict:
    """Carga el histórico del BCE (`TIPOS_BCE_HISTORICO_URL`, gratuito, desde 1999) en los tipos globales.

    Idempotente: solo inserta los días y pares que faltan (los que ya están no se tocan, tampoco los de la
    empresa). `desde` (AAAA-MM-DD) o `EXCHANGE_RATES_HISTORY_FROM` acotan el primer día. Devuelve
    `{"ok", "dias", "insertados", "desde", "hasta"}`; un fallo de descarga, `{"ok": False, "error"}`."""
    from app.core.config import settings
    from app.core.reintentos_http import con_reintentos
    from app.services.settings_service import outbound_http_timeout
    primero = date.fromisoformat(desde) if desde else _desde_por_defecto(db)
    try:
        with httpx.Client(timeout=outbound_http_timeout(db, default=60.0)) as client:
            resp = con_reintentos(lambda: client.get(settings.TIPOS_BCE_HISTORICO_URL), que="BCE histórico")
            resp.raise_for_status()
        dias = [d for d in _cubos_por_dia(_xml_fromstring(resp.content)) if not primero or d[0] >= primero]  # noqa: S314
    except Exception as exc:
        logger.error("Histórico del BCE: %s", exc)
        return {"ok": False, "error": type(exc).__name__, "source": "ecb"}
    if not dias:
        return {"ok": False, "error": "sin_datos", "source": "ecb"}
    with _escritura_de_tipos_publicos(db):
        filas = _filas_nuevas(dias, _ya_cargados(db, primero or min(d for d, _ in dias)))
        for i in range(0, len(filas), LOTE_HISTORICO):
            db.execute(ExchangeRate.__table__.insert(), filas[i:i + LOTE_HISTORICO])
        if filas:
            # PENDIENTE 79: la inserción en bloque no pasa por el guardado del ORM; los meses cerrados del resumen de
            # imputaciones que conviertan con estas monedas se marcan para reconvertir (mientras, se calculan en vivo).
            from app.db.resumen_de_imputaciones import invalidar_conversion
            invalidar_conversion(db.connection(), desde=min(f["effective_date"] for f in filas),
                                 monedas={m for f in filas for m in (f["from_currency"], f["to_currency"])})
        db.commit()
    logger.info("Histórico del BCE: %d filas nuevas en %d días", len(filas), len(dias))
    from app.db.estadisticas import analizar_tablas  # PENDIENTE 79, pieza 7: carga en bloque → estadísticas ya
    analizar_tablas(["exchange_rates"], len(filas))
    return {"ok": True, "source": "ecb", "dias": len(dias), "insertados": len(filas),
            "desde": str(min(d for d, _ in dias)), "hasta": str(max(d for d, _ in dias))}


def estado(db: Session) -> dict:
    """Estado de los tipos de cambio para Configuración → Divisas y el aviso de tipos antiguos.

    Última fecha publicada por el BCE (tipos globales), cuándo se escribió, primera fecha, monedas,
    filas, si la actualización automática está activa y si los tipos son antiguos (más de
    `EXCHANGE_RATES_STALE_DAYS` días)."""
    from sqlalchemy import func as f

    from app.services.settings_service import get_runtime_bool, get_runtime_int
    globales = solo_de(db.query(ExchangeRate), None).filter(ExchangeRate.source == "ecb")
    ultima, primera, escrita, filas = globales.with_entities(
        f.max(ExchangeRate.effective_date), f.min(ExchangeRate.effective_date), f.max(ExchangeRate.created_at),
        f.count(ExchangeRate.id)).one()
    monedas = (globales.filter(ExchangeRate.from_currency == "EUR", ExchangeRate.effective_date == ultima)
               .with_entities(f.count(ExchangeRate.id)).scalar() if ultima else 0)
    limite = int(get_runtime_int(db, "EXCHANGE_RATES_STALE_DAYS", default=5) or 0)
    dias = (timeutil.today() - ultima).days if ultima else None
    return {"ultima_fecha": str(ultima) if ultima else None, "primera_fecha": str(primera) if primera else None,
            "actualizado_en": escrita.isoformat() if escrita else None, "filas": int(filas or 0),
            "monedas": int(monedas or 0), "dias_sin_actualizar": dias, "dias_aviso": limite,
            "antiguos": ultima is None or (limite > 0 and dias is not None and dias > limite),
            "actualizacion_automatica": bool(get_runtime_bool(db, "EXCHANGE_RATES_AUTO_UPDATE", default=False))}


def pedir_sincronizacion_bce(db: Session, usuario, *, force: bool = False):
    """Petición de Configuración → Divisas: deja rastro en la cadena (PENDIENTE 77), confirma y encola la descarga del
    BCE en el worker (sin cola, la hace aquí). Devuelve lo de `encolar` (`EN_COLA` o el resultado)."""
    from app.core.segundo_plano import encolar
    from app.services.audit import audit_log
    audit_log(db, usuario, "SYNC", "exchange_rates", None, "BCE", new_values={"force": force})
    db.commit()
    return encolar(sync_ecb_rates, force=force, _sesion=db)


def pedir_historico_bce(db: Session, usuario, desde: Optional[date] = None):
    """Como `pedir_sincronizacion_bce`, para el histórico del BCE desde `desde` (idempotente)."""
    from app.core.segundo_plano import encolar
    from app.services.audit import audit_log
    texto = str(desde) if desde else None
    audit_log(db, usuario, "SYNC", "exchange_rates", None, "BCE histórico", new_values={"desde": texto})
    db.commit()
    return encolar(cargar_historico_bce, desde=texto, _sesion=db)


def buscar(db: Session, q: str = "", pagina: int = 1, por_pagina: int = 50) -> dict:
    """Tabla de tipos con buscador (código de moneda o fecha AAAA-MM-DD), la más reciente primero."""
    consulta = db.query(ExchangeRate)
    texto = (q or "").strip().upper()
    if len(texto) == 10 and texto[4] == "-":
        try:
            consulta = consulta.filter(ExchangeRate.effective_date == date.fromisoformat(texto))
        except ValueError:
            pass
    elif texto:
        consulta = consulta.filter(contiene(ExchangeRate.from_currency, texto) | contiene(ExchangeRate.to_currency, texto))
    total = consulta.count()
    filas = (consulta.order_by(ExchangeRate.effective_date.desc(), PROPIOS_PRIMERO, ExchangeRate.from_currency,
                               ExchangeRate.to_currency)
             .offset((max(pagina, 1) - 1) * por_pagina).limit(por_pagina).all())
    return {"total": total, "pagina": max(pagina, 1), "por_pagina": por_pagina,
            "items": [{"clave": r.id, "de": r.from_currency, "a": r.to_currency, "tipo": float(r.rate),
                       "fecha": str(r.effective_date), "origen": r.source or "manual",
                       "propio": r.organization_id is not None} for r in filas]}
