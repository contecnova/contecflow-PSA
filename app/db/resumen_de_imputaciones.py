"""Mantenimiento del resumen mensual de imputaciones al escribir (PENDIENTE 79, pieza 2; migración 371).

Docs: docs/RENDIMIENTO.md («Resumen mensual de imputaciones»). El resumen (`app/models/resumen_de_imputaciones.py`)
es derivado; aquí está lo que lo rehace por SQL (sin traer imputaciones a Python) y los enganches del ORM:

- **Imputaciones** (`after_flush`): cada alta, cambio o baja de una imputación de un mes YA resumido (anterior al
  `hasta` de su empresa) rehace en el acto la clave (proyecto, persona, mes) de antes y la de después, con SQL sobre
  la misma conexión y en la misma transacción. Las columnas en bruto quedan exactas; el coste convertido queda
  `convertido = false` y, hasta que la tarea lo convierta, la lectura lo calcula en vivo para esa persona.
- **Tipos de cambio** (`after_flush`): un tipo nuevo, cambiado o borrado con fecha anterior al mes en curso marca
  `convertido = false` en los meses desde esa fecha de las filas cuya moneda de origen o destino es una de las del
  par (también los cruces por EUR). La empresa del tipo acota (uno global: todas).
- Lo que el ORM no ve (SQL a mano, `query().update()`, restaurar una copia) no se refleja hasta
  `python -m app.services.resumen_de_imputaciones reconstruir` (lo hacen `setup` tras la demo y la migración en
  cada arranque con `actualizar`, que rehace las empresas sin resumen y las que no cuadran: `descuadre`).

Las tarifas no entran: el coste de una imputación es su foto (`cost_amount` / `hourly_rate_snapshot`); cambiar una
tarifa no cambia imputaciones ya hechas (si un servicio las recalcula, lo hace por el ORM y el enganche lo ve).
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Iterable, Optional

from sqlalchemy import and_, case, cast, delete, event, func, insert, literal, null, select, update, Date
from sqlalchemy.orm import Session

from app.core import timeutil

logger = logging.getLogger(__name__)


# ── Meses ──────────────────────────────────────────────────────────────────────

def mes_de(fecha: date) -> date:
    return fecha.replace(day=1)


def mes_siguiente(mes: date) -> date:
    return (mes.replace(day=28) + timedelta(days=4)).replace(day=1)


def mes_actual() -> date:
    """El mes en curso en UTC: el `hasta` de la tarea nunca pasa de aquí (así no depende de la zona de nadie)."""
    return mes_de(timeutil.utcnow().date())


def expr_mes(columna, dialecto: str):
    """Primer día del mes de `columna` en SQL (PostgreSQL o SQLite)."""
    if dialecto == "postgresql":
        return cast(func.date_trunc("month", columna), Date)
    return func.date(columna, "start of month")


# ── Rehacer por SQL ────────────────────────────────────────────────────────────

def coste_bruto_sql():
    """`cost_amount` o, sin él, horas × tarifa de la foto (0 sin tarifa): la regla del coste de personal."""
    from app.models.imputation import Imputation
    return func.coalesce(Imputation.cost_amount, Imputation.hours * Imputation.hourly_rate_snapshot, 0)


def sin_tarifa_sql():
    """La imputación no tiene coste ni tarifa en su foto: su coste bruto es 0."""
    from app.models.imputation import Imputation
    return and_(Imputation.cost_amount.is_(None), func.coalesce(Imputation.hourly_rate_snapshot, 0) == 0)


def _agregado(dialecto: str, condiciones: list, moneda_empresa: Optional[str]):
    """SELECT de las filas del resumen de las imputaciones que cumplen `condiciones` (agrupado por la clave).

    Con `moneda_empresa`, la pareja de monedas sale en el mismo SQL (la regla de
    `resumen_de_imputaciones.moneda_de_origen`) y lo que no cambia de moneda queda ya convertido (el bruto); lo
    que sí, pendiente de la conversión día a día. Sin ella (el enganche del flush), todo pendiente."""
    from app.models.imputation import Imputation as I
    from app.models.project import Project as P
    from app.models.user import User as U
    activa = I.is_active.is_(True)
    mes = expr_mes(I.date, dialecto)
    tarea = func.coalesce(I.task_id, "")
    coste = func.sum(case((activa, coste_bruto_sql()), else_=0.0))
    if moneda_empresa:
        m = literal(moneda_empresa)
        de_persona = func.coalesce(func.nullif(U.currency, ""), m)
        origen = case((de_persona != m, de_persona), else_=func.coalesce(func.nullif(P.currency, ""), m))
        pareja = (origen, m, case((origen == m, coste), else_=null()), case((origen == m, True), else_=False))
        agrupar = (U.currency, P.currency)
    else:
        pareja, agrupar = (null(), null(), null(), literal(False)), ()
    q = select(
        I.project_id, I.user_id, tarea, mes, I.organization_id,
        func.sum(case((activa, I.hours), else_=0.0)), coste, func.sum(case((activa, 1), else_=0)),
        func.sum(case((and_(activa, I.is_billable.is_(True)), I.hours), else_=0.0)),
        func.sum(case((and_(activa, sin_tarifa_sql()), I.hours), else_=0.0)),
        func.sum(I.hours), func.sum(I.cost_amount), func.count(), *pareja, func.now(),
    ).where(*condiciones)
    if moneda_empresa:
        q = q.select_from(I).outerjoin(U, U.id == I.user_id).outerjoin(P, P.id == I.project_id)
    return q.group_by(I.project_id, I.user_id, tarea, mes, I.organization_id, *agrupar)


_COLUMNAS = ("project_id", "user_id", "task_id", "mes", "organization_id", "horas", "coste", "imputaciones",
             "horas_facturables", "horas_sin_tarifa", "horas_todas", "importe_todas", "imputaciones_todas",
             "moneda_origen", "moneda_destino", "coste_convertido", "convertido", "actualizado_en")


def rehacer(conexion, *, organization_id: Optional[str] = None, desde: Optional[date] = None,
            hasta: Optional[date] = None, project_id: Optional[str] = None, user_id: Optional[str] = None,
            moneda_empresa: Optional[str] = None) -> int:
    """Borra y vuelve a calcular las filas del resumen del ámbito dado (meses `desde` ≤ mes < `hasta`).

    Todo en SQL (INSERT … SELECT … GROUP BY): con 20 años de imputaciones no pasa ni una fila por Python.
    Devuelve las filas escritas."""
    from app.models.imputation import Imputation as I
    from app.models.resumen_de_imputaciones import ResumenImputacionMes as R
    dialecto = conexion.dialect.name
    filtro_r, filtro_i = [], []
    for col_r, col_i, valor in ((R.organization_id, I.organization_id, organization_id),
                                (R.project_id, I.project_id, project_id), (R.user_id, I.user_id, user_id)):
        if valor is not None:
            filtro_r.append(col_r == valor)
            filtro_i.append(col_i == valor)
    if desde is not None:
        filtro_r.append(R.mes >= desde)
        filtro_i.append(I.date >= desde)
    if hasta is not None:
        filtro_r.append(R.mes < hasta)
        filtro_i.append(I.date < hasta)
    conexion.execute(delete(R).where(*filtro_r))
    r = conexion.execute(insert(R).from_select(list(_COLUMNAS), _agregado(dialecto, filtro_i, moneda_empresa)))
    return max(int(r.rowcount or 0), 0)


def rehacer_totales(conexion, *, organization_id: str, hasta: date, project_id: Optional[str] = None,
                    user_id: Optional[str] = None) -> int:
    """Rehace `resumen_imputaciones_total` (la suma de los meses anteriores a `hasta`) del ámbito dado, por SQL.

    `convertido` del total es verdadero solo si todos sus meses lo están y con una sola pareja de monedas."""
    from app.models.resumen_de_imputaciones import ResumenImputacionMes as R, ResumenImputacionTotal as T
    filtro_r = [R.organization_id == organization_id, R.mes < hasta]
    filtro_t = [T.organization_id == organization_id]
    for col_r, col_t, valor in ((R.project_id, T.project_id, project_id), (R.user_id, T.user_id, user_id)):
        if valor is not None:
            filtro_r.append(col_r == valor)
            filtro_t.append(col_t == valor)
    al_dia = and_(func.min(case((R.convertido.is_(True), 1), else_=0)) == 1,
                  func.min(R.moneda_origen) == func.max(R.moneda_origen),
                  func.min(R.moneda_destino) == func.max(R.moneda_destino),
                  func.count(R.moneda_origen) == func.count(), func.count(R.moneda_destino) == func.count())
    sumas = select(
        R.project_id, R.user_id, R.task_id, R.organization_id, func.sum(R.horas), func.sum(R.coste),
        func.sum(R.imputaciones), func.sum(R.horas_facturables), func.sum(R.horas_sin_tarifa),
        func.sum(R.horas_todas), func.sum(R.importe_todas), func.sum(R.imputaciones_todas),
        func.min(R.moneda_origen), func.min(R.moneda_destino), func.sum(R.coste_convertido),
        case((al_dia, True), else_=False), func.now(),
    ).where(*filtro_r).group_by(R.project_id, R.user_id, R.task_id, R.organization_id)
    conexion.execute(delete(T).where(*filtro_t))
    r = conexion.execute(insert(T).from_select(
        [c for c in _COLUMNAS if c != "mes"], sumas))
    return max(int(r.rowcount or 0), 0)


def descuadre(conexion, *, organization_id: str, hasta: date) -> Optional[dict]:
    """Las cifras que no cuadran del resumen de la empresa, para el log (None si coincide con sus imputaciones
    anteriores a `hasta`).

    15-12-2026: `actualizar` se fiaba del estado guardado; con uno que no era suyo (la carga de la demo inventaba la
    fila, una copia restaurada a medias) el resumen quedaba incompleto para siempre y el panel daba costes de menos
    en 141 de 338 proyectos. Son tres sumas en SQL: imputaciones, meses y acumulado."""
    from app.models.imputation import Imputation as I
    from app.models.resumen_de_imputaciones import ResumenImputacionMes as R, ResumenImputacionTotal as T
    if hasta.day != 1:
        return {"hasta": hasta.isoformat()}   # la frontera es siempre un día 1: esta no la puso el resumen
    coste = func.sum(case((I.is_active.is_(True), coste_bruto_sql()), else_=0.0))
    reales = conexion.execute(select(func.count(), func.sum(I.hours), coste).where(
        I.organization_id == organization_id, I.date < hasta)).one()
    for nombre, tabla, extra in (("meses", R, [R.mes < hasta]), ("acumulado", T, [])):
        guardado = conexion.execute(select(
            func.sum(tabla.imputaciones_todas), func.sum(tabla.horas_todas), func.sum(tabla.coste),
        ).where(tabla.organization_id == organization_id, *extra)).one()
        n, horas, importe = (float(v or 0) for v in guardado)
        real_n, real_horas, real_importe = (float(v or 0) for v in reales)
        # Los importes se guardan con 6 decimales: el redondeo admitido crece con las filas, nunca por debajo de 1.
        if n != real_n or abs(horas - real_horas) > 1 or abs(importe - real_importe) > max(1.0, real_n * 1e-5):
            return {"tabla": nombre, "imputaciones": n, "horas": horas, "coste": round(importe, 2),
                    "reales": [real_n, real_horas, round(real_importe, 2)]}
    return None


def leer_hasta(conexion, organizaciones: Iterable[str], bloquear: bool = False) -> dict:
    """`{empresa: hasta}` de las empresas con resumen (`bloquear`: FOR UPDATE en PostgreSQL)."""
    from app.models.resumen_de_imputaciones import ResumenImputacionEstado as E
    orgs = sorted({o for o in organizaciones if o})
    if not orgs:
        return {}
    q = select(E.organization_id, E.hasta).where(E.organization_id.in_(orgs))
    if bloquear and conexion.dialect.name == "postgresql":
        q = q.with_for_update()
    return {o: h for o, h in conexion.execute(q).all()}


# ── Enganches del ORM ──────────────────────────────────────────────────────────

def _valores(obj, campo: str, nombre: str) -> list:
    """El valor actual y, si cambió en este flush (o se borra), el anterior."""
    from sqlalchemy import inspect
    actual = getattr(obj, campo, None)
    if nombre == "new":
        return [actual]
    historia = inspect(obj).attrs[campo].history
    anteriores = list(historia.deleted or ())
    if nombre == "deleted":
        return anteriores or [actual]
    return [actual] + anteriores


def _claves_de_imputacion(obj, nombre: str) -> set:
    """`{(empresa, proyecto, persona, mes)}` que toca el cambio de una imputación (antes y después)."""
    claves = set()
    orgs = _valores(obj, "organization_id", nombre)
    proyectos = _valores(obj, "project_id", nombre)
    personas = _valores(obj, "user_id", nombre)
    fechas = [f for f in _valores(obj, "date", nombre) if isinstance(f, date)]
    for o in orgs:
        for p in proyectos:
            for u in personas:
                for f in fechas:
                    if o and p and u:
                        claves.add((o, p, u, mes_de(f)))
    return claves


def _cambios(session: Session):
    from app.models.bookings import ExchangeRate
    from app.models.imputation import Imputation
    claves, tipos = set(), []
    for nombre, objetos in (("new", session.new), ("dirty", session.dirty), ("deleted", session.deleted)):
        for obj in objetos:
            if isinstance(obj, Imputation):
                if nombre != "dirty" or session.is_modified(obj, include_collections=False):
                    claves |= _claves_de_imputacion(obj, nombre)
            elif isinstance(obj, ExchangeRate):
                fechas = [f for f in _valores(obj, "effective_date", nombre) if isinstance(f, date)]
                monedas = {m.upper() for c in ("from_currency", "to_currency")
                           for m in _valores(obj, c, nombre) if m}
                orgs = set(_valores(obj, "organization_id", nombre))
                if fechas and monedas:
                    tipos.append((min(fechas), monedas, orgs))
    return claves, tipos


def _tras_flush(session: Session, flush_context=None) -> None:
    claves, tipos = _cambios(session)
    tope = mes_actual()
    claves = {c for c in claves if c[3] < tope}
    tipos = [t for t in tipos if mes_de(t[0]) < tope]
    if not claves and not tipos:
        return   # lo de siempre (imputar este mes): ni una consulta más
    conexion = session.connection()
    if claves:
        hasta = leer_hasta(conexion, {c[0] for c in claves}, bloquear=True)
        parejas = set()
        for org, pid, uid, mes in sorted(claves):
            if org in hasta and mes < hasta[org]:
                rehacer(conexion, organization_id=org, project_id=pid, user_id=uid, desde=mes,
                        hasta=mes_siguiente(mes))
                parejas.add((org, pid, uid))
        for org, pid, uid in sorted(parejas):
            rehacer_totales(conexion, organization_id=org, hasta=hasta[org], project_id=pid, user_id=uid)
    for fecha, monedas, orgs in tipos:
        invalidar_conversion(conexion, desde=mes_de(fecha), monedas=monedas,
                             organizaciones=None if None in orgs else orgs)


def invalidar_conversion(conexion, *, desde: date, monedas: set, organizaciones: Optional[set] = None) -> int:
    """Marca para reconvertir los meses desde `desde` (y su acumulado) de lo que convierte con alguna de `monedas`.

    Bloquea antes el estado de las empresas (como la tarea), para que una conversión en curso no lo pise."""
    from app.models.resumen_de_imputaciones import (ResumenImputacionEstado as E, ResumenImputacionMes as R,
                                                    ResumenImputacionTotal as T)
    bloqueo = select(E.organization_id)
    if organizaciones:
        bloqueo = bloqueo.where(E.organization_id.in_(sorted(organizaciones)))
    if conexion.dialect.name == "postgresql":
        conexion.execute(bloqueo.with_for_update())
    n = 0
    for tabla, extra in ((R, [R.mes >= desde]), (T, [])):
        condiciones = [*extra, tabla.convertido.is_(True), tabla.moneda_origen != tabla.moneda_destino,
                       (tabla.moneda_origen.in_(monedas)) | (tabla.moneda_destino.in_(monedas))]
        if organizaciones:
            condiciones.append(tabla.organization_id.in_(sorted(organizaciones)))
        r = conexion.execute(update(tabla).where(and_(*condiciones)).values(convertido=False))
        n += max(int(r.rowcount or 0), 0)
    return n


def registrar() -> None:
    if not event.contains(Session, "after_flush", _tras_flush):
        event.listen(Session, "after_flush", _tras_flush)
