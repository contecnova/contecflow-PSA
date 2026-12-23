from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.dinero import a_decimal
from app.db.session import is_postgres
from app.models.billing_reports import Invoice, InvoiceStatus
from app.models.bookings import ExchangeRate
from app.models.exchange_rates_log import CurrencyConversionLog
from app.models.expenses import Expense
import logging
from app.core.codigos_de_error import error
from app.db.rls import NINGUNA
from bisect import bisect_right
from sqlalchemy import String, column, func, true, values

logger = logging.getLogger(__name__)


def list_exchange_rates(
    db: Session,
    base_currency: Optional[str] = None,
    target_currency: Optional[str] = None,
) -> list:
    q = db.query(ExchangeRate)
    if base_currency:
        q = q.filter(ExchangeRate.from_currency == base_currency.upper())
    if target_currency:
        q = q.filter(ExchangeRate.to_currency == target_currency.upper())
    from app.services.exchange_rate_service import PROPIOS_PRIMERO
    return q.order_by(ExchangeRate.effective_date.desc(), PROPIOS_PRIMERO).limit(200).all()


def upsert_exchange_rate(
    db: Session,
    from_currency: str,
    to_currency: str,
    rate: float,
    effective_date: date,
    source: str = "manual",
) -> tuple:
    """Returns (rate_obj, created: bool, previous_snapshot: dict|None).

    Revisión 2026-11: el tipo manual es de la empresa de la sesión (sin empresa:
    global). Antes actualizaba el primero que encontrara, también el global.
    """
    from app.services.exchange_rate_service import org_de_la_sesion, solo_de
    org = org_de_la_sesion(db)
    existing_q = solo_de(db.query(ExchangeRate), org).filter(
        ExchangeRate.from_currency == from_currency,
        ExchangeRate.to_currency == to_currency,
        ExchangeRate.effective_date == effective_date,
    )
    if is_postgres():
        existing_q = existing_q.with_for_update()
    existing = existing_q.first()
    if existing:
        previous = {
            "id": existing.id,
            "rate": existing.rate,
            "source": existing.source,
            "effective_date": str(existing.effective_date),
        }
        existing.rate = rate
        existing.source = source
        db.commit()
        db.refresh(existing)
        return existing, False, previous
    rate_obj = ExchangeRate(
        organization_id=org,
        from_currency=from_currency,
        to_currency=to_currency,
        rate=rate,
        effective_date=effective_date,
        source=source,
    )
    db.add(rate_obj)
    db.commit()
    db.refresh(rate_obj)
    return rate_obj, True, None


def registrar_tipo_de_cambio(
    db: Session,
    current_user,
    *,
    from_currency: str,
    to_currency: str,
    rate: float,
    effective_date: date,
    source: str = "manual",
) -> tuple:
    """Alta o actualizacion manual del tipo, con su auditoria, y confirma.

    Devuelve (rate_obj, created).
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    rate_obj, created, previous_snapshot = upsert_exchange_rate(
        db,
        from_currency=from_currency,
        to_currency=to_currency,
        rate=rate,
        effective_date=effective_date,
        source=source,
    )
    audit_log(
        db,
        current_user,
        "CREATE" if created else "UPDATE",
        "exchange_rates",
        rate_obj.id,
        f"{rate_obj.from_currency}->{rate_obj.to_currency}@{rate_obj.effective_date}",
        old_values=previous_snapshot,
        new_values={
            "id": rate_obj.id,
            "rate": rate_obj.rate,
            "source": rate_obj.source,
            "effective_date": str(rate_obj.effective_date),
        },
    )
    db.commit()
    return rate_obj, created


def borrar_tipo_de_cambio(db: Session, current_user, rate_id: str) -> None:
    """Borra un tipo propio. Los comunes (BCE, OpenExchangeRates) los comparten todas las empresas: no se borran aquí."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    from app.services.exchange_rate_service import es_propio
    tipo = db.query(ExchangeRate).filter(ExchangeRate.id == rate_id).first()
    if tipo is None:
        raise error(404, "no_encontrado", que="tipo_de_cambio")
    if not es_propio(db, tipo):
        raise error(403, "tipo_de_cambio_comun")
    audit_log(db, current_user, "DELETE", "exchange_rates", tipo.id,
              f"{tipo.from_currency}->{tipo.to_currency}@{tipo.effective_date}",
              old_values={"rate": tipo.rate, "source": tipo.source, "effective_date": str(tipo.effective_date)})
    db.delete(tipo)
    db.commit()


# ── Empresa de los tipos (PENDIENTE 20, 06-12-2026) ─────────────────────────
#
# Los tipos de cambio son de una empresa o globales (BCE, OpenExchangeRates). La consulta confiaba en el filtro de
# empresa de la sesión: en una sesión sin empresa (tareas de fondo que recorren todo) veía los tipos PROPIOS de todas
# las empresas y, a igual fecha, cogía el de cualquiera. Ahora toda consulta de tipos se acota en el propio SQL a la
# empresa (sus tipos y los globales): la que se indique (`tipos_de_la_empresa`, `organization_id=`) o la de la
# sesión; sin empresa, solo los globales.

_ORG_DE_TIPOS: ContextVar[Optional[str]] = ContextVar("org_de_los_tipos_de_cambio", default=None)


def org_de_los_tipos(db: Session) -> Optional[str]:
    """La empresa cuyos tipos valen ahora (None: solo los globales)."""
    org = _ORG_DE_TIPOS.get()
    if org:
        return org
    from app.services.exchange_rate_service import org_de_la_sesion
    org = org_de_la_sesion(db)
    return None if not org or org == NINGUNA else str(org)


@contextmanager
def tipos_de_la_empresa(organization_id: Optional[str]):
    """Dentro del bloque, los tipos son los de `organization_id` (y los globales), sea cual sea la sesión."""
    marca = _ORG_DE_TIPOS.set(str(organization_id) if organization_id else None)
    try:
        yield
    finally:
        _ORG_DE_TIPOS.reset(marca)


def _de_la_empresa(q, org: Optional[str]):
    if org:
        return q.filter(or_(ExchangeRate.organization_id == org, ExchangeRate.organization_id.is_(None)))
    return q.filter(ExchangeRate.organization_id.is_(None))


def _fila_vigente(db: Session, de: str, a: str, fecha: date) -> Optional[ExchangeRate]:
    """La fila `de`→`a` vigente a `fecha` (la última con fecha ≤ la pedida; a igual fecha, la de la empresa antes
    que la global). Pieza interna del resolutor único: fuera de aquí se usa `tipo_de_cambio` / `tipo_exacto`.

    PENDIENTE 129 (22-12-2026): antes `get_rate` y `get_rate_inverse` (públicas); facturas y la política de
    gastos las llamaban por su cuenta (directo → inverso, sin el cruce por EUR) y `exchange_rate_service`
    tenía otro `get_rate`. Ahora todos pasan por el resolutor.
    """
    return (
        _de_la_empresa(db.query(ExchangeRate), org_de_los_tipos(db))
        .filter(
            ExchangeRate.from_currency == de,
            ExchangeRate.to_currency == a,
            ExchangeRate.effective_date <= fecha,
        )
        .order_by(ExchangeRate.effective_date.desc(), ExchangeRate.organization_id.is_(None))
        .first()
    )


# ── Resolutor ÚNICO de tipos de cambio (auditoría 22-11-2026, A41) ─────────
#
# Había cuatro (`get_rate`/`resolve_rate` aquí, `exchange_rate_service.get_rate`
# y `profitability_service.get_fx_rate`) y tres devolvían 1,0 en silencio si no
# había tipo: USD→GBP o una moneda sin tipo cargado se convertía 1:1 y entraba
# en coste, margen y EVM sin que nadie lo viera. Ahora todos pasan por
# `tipo_de_cambio`:
#
#   directo → inverso → cruzado por la moneda pivote (EUR, la base del BCE)
#
# y, si no hay, devuelve None. Quien llama decide: un cálculo puntual
# (convertir, política) da error explícito (`resolve_rate`); un agregado
# (rentabilidad, costes, informes) usa `tipo_o_aviso`, que anota el par que
# falta en `TiposQueFaltan` para que la respuesta lo diga.

MONEDA_PIVOTE = "EUR"

_FALTAN: ContextVar[Optional[set]] = ContextVar("tipos_de_cambio_que_faltan", default=None)


_TABLA: ContextVar[Optional["TablaDeTipos"]] = ContextVar("tabla_de_tipos_precargada", default=None)


class TablaDeTipos:
    """Tipos precargados para un cálculo EN BLOQUE (auditoría 22-11-2026, §7.2).

    ``with TablaDeTipos(db): ...``: mientras dura el bloque, `tipo_de_cambio`
    (el resolutor único) resuelve en memoria con las MISMAS reglas que
    `_fila_vigente` —último tipo con fecha ≤ la pedida; a igual
    fecha, el de la empresa antes que el global— y la misma cadena directo →
    inverso → cruzado por EUR. Una consulta por moneda nueva que aparece (no por
    fecha ni por proyecto): el margen de 500 proyectos con imputaciones de 300
    días en tres monedas son tres consultas de tipos, no 900.
    """

    def __init__(self, db: Session, desde: Optional[date] = None) -> None:
        self.db = db
        self.org = org_de_los_tipos(db)   # PENDIENTE 20: la tabla es de UNA empresa
        # PENDIENTE 79 (13-12-2026): con `desde`, de cada par solo los tipos desde esa fecha y el último anterior
        # (no la serie entera: 10 años de tipos diarios son ~52 000 filas por moneda). Si luego se pide una fecha
        # anterior, se carga la serie entera de lo ya cargado (`_ampliar`): la respuesta es siempre la misma.
        self._desde = desde
        self._monedas: set = set()
        self._pares: dict = {}       # (de, a) -> ([fechas asc], [tipos])
        self._marca = None

    def __enter__(self) -> "TablaDeTipos":
        if _TABLA.get() is None:
            self._marca = _TABLA.set(self)
        return self

    def __exit__(self, *exc) -> None:
        if self._marca is not None:
            _TABLA.reset(self._marca)
            self._marca = None

    def _cargar(self, *monedas: str) -> None:
        nuevas = {m for m in monedas if m} - self._monedas
        if not nuevas:
            return
        if self._desde is not None and not self._monedas:
            # PENDIENTE 79: con ventana, la primera carga trae ya las monedas habituales (`SUPPORTED_CURRENCIES`):
            # son pocas filas por par y así el panel hace una consulta de tipos, no una por moneda que aparece.
            nuevas |= _monedas_habituales()
        self._traer(nuevas)

    def precargar(self, monedas) -> None:
        """Trae de una vez los tipos de esas monedas y de ninguna más (quien ya sabe cuáles va a convertir). Con una
        sola no hay nada que convertir y no consulta."""
        pedidas = {m.upper() for m in monedas if m}
        if len(pedidas) > 1 and pedidas - self._monedas:
            self._traer(pedidas - self._monedas)

    def _traer(self, nuevas: set) -> None:
        todas = self._monedas | nuevas | {MONEDA_PIVOTE}
        nuevas = todas - self._monedas
        self._monedas = set(todas)
        # PENDIENTE 78 (13-12-2026): solo los pares en los que entra alguna moneda nueva; los de las ya cargadas
        # están en `_pares` (antes se releían todos: con 10 años de tipos diarios, ~13 000 filas por moneda nueva).
        filas = self._filas(todas, nuevas)
        por_par: dict = {}
        for de, a, fecha, tipo, org in filas:
            if not tipo:
                continue
            dias = por_par.setdefault((de, a), {})
            # A igual fecha, el propio (org no nula) antes que el global: como `_fila_vigente`.
            if fecha not in dias or (org is not None and dias[fecha][1] is None):
                dias[fecha] = (a_decimal(tipo), org)
        for par, dias in por_par.items():
            fechas = sorted(dias)
            self._pares[par] = (fechas, [dias[f][0] for f in fechas])

    def _filas(self, todas: set, nuevas: set) -> list:
        """`(de, a, fecha, tipo, empresa)` de los pares con alguna moneda nueva (desde `_desde` y el anterior)."""
        columnas = (ExchangeRate.from_currency, ExchangeRate.to_currency, ExchangeRate.effective_date,
                    ExchangeRate.rate, ExchangeRate.organization_id)
        pares = (ExchangeRate.from_currency.in_(todas), ExchangeRate.to_currency.in_(todas),
                 or_(ExchangeRate.from_currency.in_(nuevas), ExchangeRate.to_currency.in_(nuevas)))
        q = _de_la_empresa(self.db.query(*columnas), self.org).filter(*pares)
        if self._desde is None:
            return q.all()
        recientes = q.filter(ExchangeRate.effective_date >= self._desde)
        return recientes.union_all(self._ultimos_anteriores(todas, nuevas, columnas)).all()

    def _ultimos_anteriores(self, todas: set, nuevas: set, columnas: tuple):
        """El último tipo anterior a `_desde` de cada par, con la regla de `_fila_vigente`: a igual fecha, el propio
        antes que el global. En PostgreSQL, una búsqueda por índice por par (LATERAL … LIMIT 1, no recorre la
        serie); en SQLite (pruebas), con `row_number()`."""
        condiciones = (ExchangeRate.effective_date < self._desde, ExchangeRate.rate.isnot(None), ExchangeRate.rate != 0)
        orden = (ExchangeRate.effective_date.desc(), ExchangeRate.organization_id.is_(None))
        if self.db.get_bind().dialect.name == "postgresql":
            pares = sorted((de, a) for de in todas for a in todas if de != a and (de in nuevas or a in nuevas))
            lista = values(column("de", String), column("a", String), name="pares").data(pares)
            ultimo = _de_la_empresa(self.db.query(*columnas), self.org).filter(
                ExchangeRate.from_currency == lista.c.de, ExchangeRate.to_currency == lista.c.a,
                *condiciones).order_by(*orden).limit(1).subquery().lateral("ultimo")
            return self.db.query(ultimo.c.from_currency, ultimo.c.to_currency, ultimo.c.effective_date,
                                 ultimo.c.rate, ultimo.c.organization_id).select_from(lista).join(ultimo, true())
        pares = (ExchangeRate.from_currency.in_(todas), ExchangeRate.to_currency.in_(todas),
                 or_(ExchangeRate.from_currency.in_(nuevas), ExchangeRate.to_currency.in_(nuevas)))
        n = func.row_number().over(partition_by=(ExchangeRate.from_currency, ExchangeRate.to_currency),
                                   order_by=orden).label("n")
        previo = _de_la_empresa(self.db.query(*columnas, n), self.org).filter(*pares, *condiciones).subquery()
        return self.db.query(previo.c.from_currency, previo.c.to_currency, previo.c.effective_date, previo.c.rate,
                             previo.c.organization_id).filter(previo.c.n == 1)

    def acotar(self, desde: date) -> None:
        """Desde ahora la tabla carga los tipos desde `desde` (solo si aún no ha cargado nada)."""
        if not self._monedas:
            self._desde = desde

    def _ampliar(self) -> None:
        """Una fecha anterior a `_desde`: se vuelve a cargar la serie entera de las monedas ya pedidas."""
        monedas = self._monedas - {MONEDA_PIVOTE}
        self._desde, self._monedas, self._pares = None, set(), {}
        self._cargar(*monedas)

    def _ultimo(self, de: str, a: str, fecha: date) -> Optional[Decimal]:
        if self._desde is not None and fecha < self._desde:
            self._ampliar()
        fechas, tipos = self._pares.get((de, a), ((), ()))
        i = bisect_right(fechas, fecha) - 1 if fechas else -1
        return tipos[i] if i >= 0 else None

    def directo_o_inverso(self, de: str, a: str, fecha: date) -> Optional[Decimal]:
        self._cargar(de, a)
        directo = self._ultimo(de, a, fecha)
        if directo is not None:
            return directo
        inverso = self._ultimo(a, de, fecha)
        return _UNO / inverso if inverso else None


def _monedas_habituales() -> set:
    from app.core.config import settings
    return {m.strip().upper() for m in str(getattr(settings, "SUPPORTED_CURRENCIES", "") or "").split(",") if m.strip()}


def _tabla_de(db: Session):
    """La tabla precargada si es de esta sesión y de la misma empresa (si no, se consulta)."""
    tabla = _TABLA.get()
    return tabla if tabla is not None and tabla.db is db and tabla.org == org_de_los_tipos(db) else None


_UNO = Decimal(1)


def _directo_o_inverso(db: Session, de: str, a: str, fecha: date) -> Optional[Decimal]:
    tabla = _tabla_de(db)
    if tabla is not None:
        return tabla.directo_o_inverso(de, a, fecha)
    r = _fila_vigente(db, de, a, fecha)
    if r and r.rate:
        return a_decimal(r.rate)
    r2 = _fila_vigente(db, a, de, fecha)
    if r2 and r2.rate:
        return _UNO / a_decimal(r2.rate)
    return None


def tipo_exacto(db: Session, de: str, a: str, fecha: date,
                organization_id: Optional[str] = None) -> Optional[Decimal]:
    """EL resolutor de tipos de cambio (PENDIENTE 129): `de`→`a` a `fecha` en `Decimal` (directo, inverso o
    cruzado por EUR); None si no hay. Para importes de dinero (`app/core/dinero.py`: `dinero.convertir`).

    `organization_id`: la empresa cuyos tipos valen (por defecto, la de la sesión; ver `org_de_los_tipos`)."""
    if organization_id:
        with tipos_de_la_empresa(organization_id):
            return tipo_exacto(db, de, a, fecha)
    de, a = (de or "").upper(), (a or "").upper()
    if not de or not a or de == a:
        return _UNO
    directo = _directo_o_inverso(db, de, a, fecha)
    if directo is not None:
        return directo
    tabla = _tabla_de(db)
    if tabla is not None:
        tabla._cargar(de, a)   # una sola consulta trae también los pares con EUR
    if MONEDA_PIVOTE not in (de, a):
        de_pivote = _directo_o_inverso(db, de, MONEDA_PIVOTE, fecha)
        pivote_a = _directo_o_inverso(db, MONEDA_PIVOTE, a, fecha) if de_pivote is not None else None
        if de_pivote is not None and pivote_a is not None:
            return de_pivote * pivote_a
    return None


def tipo_de_cambio(db: Session, de: str, a: str, fecha: date,
                   organization_id: Optional[str] = None) -> Optional[float]:
    """`tipo_exacto` como `float`, para los cálculos agregados que siguen en `float` (rentabilidad, previsión,
    políticas). Misma regla y misma fuente; None si no hay tipo."""
    t = tipo_exacto(db, de, a, fecha, organization_id)
    return None if t is None else float(t)


class TiposQueFaltan:
    """`with TiposQueFaltan() as faltan: ...` → `faltan` = {"USD→GBP@2026-01-31", …}
    con los pares que `tipo_o_aviso` no encontró dentro del bloque."""

    def __enter__(self) -> set:
        self._set: set = set()
        self._marca = _FALTAN.set(self._set)
        return self._set

    def __exit__(self, *exc) -> None:
        _FALTAN.reset(self._marca)


def tipo_o_aviso(db: Session, de: str, a: str, fecha: date, organization_id: Optional[str] = None) -> float:
    """Para AGREGADOS: el tipo, o 1,0 con aviso EXPLÍCITO (log + `TiposQueFaltan`).

    El importe no se descarta (el total no se hunde), pero el hueco queda
    anotado y la respuesta lo enseña (`avisos_de_divisa` / `missing_rates`).
    """
    t = tipo_de_cambio(db, de, a, fecha, organization_id)
    if t is not None:
        return t
    par = f"{(de or '').upper()}→{(a or '').upper()}@{fecha.isoformat() if fecha else ''}"
    logger.warning("sin tipo de cambio %s: se cuenta 1:1 y se avisa", par)
    faltan = _FALTAN.get()
    if faltan is not None:
        faltan.add(par)
    return 1.0


def resolve_rate(db: Session, from_c: str, to_c: str, ref_date: date) -> float:
    """Tipo de `from_c`→`to_c`; sin tipo, error 409 (antes 1,0 en silencio)."""
    t = tipo_de_cambio(db, from_c, to_c, ref_date)
    if t is None:
        raise error(409, "tipo_de_cambio_no_configurado", desde=from_c, hasta=to_c)
    return t


def resolve_rate_with_snapshot(db: Session, from_c: str, to_c: str, ref_date: date) -> dict:
    """Resolve FX rate plus immutable snapshot metadata used for auditing.

    Sin tipo: `rate` None y `source` "fallback" (antes 1,0): quien llama decide.
    """
    if from_c == to_c:
        return {"rate": 1.0, "rate_id": None, "rate_date": str(ref_date), "source": "identity"}

    direct = _fila_vigente(db, from_c, to_c, ref_date)
    if direct:
        return {"rate": direct.rate, "rate_id": direct.id, "rate_date": str(direct.effective_date),
                "source": direct.source}

    inverse = _fila_vigente(db, to_c, from_c, ref_date)
    if inverse and inverse.rate:
        return {"rate": 1.0 / inverse.rate, "rate_id": inverse.id, "rate_date": str(inverse.effective_date),
                "source": f"inverse:{inverse.source}"}

    cruzado = tipo_de_cambio(db, from_c, to_c, ref_date)
    if cruzado is not None:
        return {"rate": cruzado, "rate_id": None, "rate_date": str(ref_date), "source": f"cross:{MONEDA_PIVOTE}"}

    return {"rate": None, "rate_id": None, "rate_date": str(ref_date), "source": "fallback"}


def log_currency_conversion(
    db: Session,
    *,
    organization_id: Optional[str],
    entity_type: str,
    entity_id: str,
    from_currency: str,
    to_currency: str,
    original_amount: float,
    converted_amount: float,
    rate_used: float,
    rate_date: date,
) -> None:
    db.add(
        CurrencyConversionLog(
            organization_id=organization_id,
            entity_type=entity_type,
            entity_id=entity_id,
            from_currency=from_currency,
            to_currency=to_currency,
            original_amount=original_amount,
            converted_amount=converted_amount,
            rate_used=rate_used,
            rate_date=rate_date,
        )
    )


def registrar_conversion(db: Session, **datos) -> None:
    """`log_currency_conversion` y confirma: la traza de una conversion pedida por la API."""
    log_currency_conversion(db, **datos)
    db.commit()


def get_report_data(
    db: Session,
    target: str,
    ref_date: date,
) -> tuple:
    """(facturas, gastos) del informe multimoneda A `ref_date`.

    Auditoría 22-11-2026 (baja): antes ignoraba los parámetros. Ahora solo lo
    emitido o gastado hasta `ref_date` (el tipo se toma a esa fecha) y sin
    gastos borrados; `target` solo decide la conversión (la hace quien llama).
    """
    invoices = db.query(Invoice).filter(Invoice.status != InvoiceStatus.cancelled,
                                        Invoice.issue_date <= ref_date).all()
    expenses = db.query(Expense).filter(Expense.is_active.isnot(False), Expense.expense_date <= ref_date).all()
    return invoices, expenses
