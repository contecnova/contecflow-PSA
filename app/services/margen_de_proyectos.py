"""Ingreso, coste y margen de proyectos: el cálculo ÚNICO y en bloque (auditoría 22-11-2026, §7.2).

Había cuatro cálculos de margen que daban cifras distintas en pantallas distintas:

- el panel (``dashboard_service.get_profitability``): horas × ``billing_rate`` −
  ``cost_amount`` sin convertir, sin gastos, subcontrata ni ALM;
- rentabilidad (``profitability_service.calc_project_profitability``): el bueno,
  pero varias consultas por proyecto;
- la evolución del margen (``evolucion_del_margen``): las mismas reglas
  repartidas por fecha, con su propio código;
- el BI (``metrics.costs.margin_by_project`` y el KPI de margen medio del OLAP):
  otra vez horas × tarifa, o rentabilidad proyecto a proyecto (N+1).

Y el EVM (``evm_service.coste_real``) tenía su propio AC (sin ``is_active`` ni
moneda). Ahora todos salen de aquí. Reglas (las de rentabilidad):

- **Coste de personal**: cada imputación activa, ``cost_amount`` (o, sin él,
  horas × ``hourly_rate_snapshot``), convertida a la moneda de la empresa con
  el tipo de su fecha (por la moneda de la persona y, si es la de la empresa,
  por la del proyecto: ``coste_de_imputacion_en_moneda``).
- **Gastos y subcontrata**: ``costes_de_proyecto.partidas_externas``.
- **Licencias y equipos**: ``alm_costes.lineas`` del periodo, convertidas al
  último día del tramo.
- **Ingreso**: ``profitability_service.partidas_de_ingreso`` (tablas de tarifas
  → ``billing_rate`` → hitos facturados en ``billed_at``).
- **Margen** = ingreso − coste; ``margin_pct`` None sin ingreso.

Consultas: un número FIJO por llamada, sea uno o quinientos proyectos
(imputaciones, personas, hitos, tarifas ×3, gastos ×3, partes, proveedores, ALM,
una de tipos de cambio por moneda distinta: ``currency_rates_service.TablaDeTipos``)
— lo comprueba ``tests/test_margen_unico_2026_11_23.py``.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from functools import cache
from typing import Callable, Hashable, Iterable, Optional

from sqlalchemy.orm import Session

#: Cifras acumuladas por proyecto y tramo. `total_cost` y el margen se derivan.
CAMPOS = ("revenue", "hours", "billable_hours", "internal_cost", "expenses_cost", "subcontract_cost", "alm_cost")
COSTES = ("internal_cost", "expenses_cost", "subcontract_cost", "alm_cost")


class _Imp:
    """Horas y coste de una persona en un proyecto (de un día o de un mes), para el ingreso por tarifa."""

    __slots__ = ("project_id", "date", "hours", "is_billable", "user", "cost")

    def __init__(self, project_id, fecha, horas, facturable, coste, usuario) -> None:
        self.project_id, self.date, self.user = project_id, fecha, usuario
        self.hours, self.is_billable, self.cost = float(horas or 0), bool(facturable), float(coste or 0)


class _Persona:
    __slots__ = ("id", "currency", "job_title", "hourly_rate")

    def __init__(self, fila) -> None:
        self.id, self.currency, self.job_title, self.hourly_rate = fila.id, fila.currency, fila.job_title, fila.hourly_rate


def cerrar(d: dict) -> dict:
    """Totales derivados de unas cifras: coste total, margen y % (None sin ingreso)."""
    ingreso = round(float(d.get("revenue", 0.0)), 2)
    coste = round(sum(float(d.get(c, 0.0)) for c in COSTES), 2)
    margen = round(ingreso - coste, 2)
    salida = {c: round(float(d.get(c, 0.0)), 2) for c in CAMPOS}
    salida.update({"revenue": ingreso, "total_cost": coste, "margin": margen,
                   "margin_pct": round(margen / ingreso * 100, 1) if ingreso > 0 else None})
    return salida


def _filtrar_periodo(q, columna, desde: Optional[date], hasta: Optional[date]):
    """Añade a la consulta los límites del periodo que vengan (cada uno opcional)."""
    if desde:
        q = q.filter(columna >= desde)
    if hasta:
        q = q.filter(columna <= hasta)
    return q


def _monedas_de_proyectos(db: Session, proyectos: list) -> dict:
    """``{pid: moneda de su empresa}``, una consulta por empresa distinta."""
    from app.services.settings_service.por_empresa import moneda_de_empresa

    monedas_org: dict = {}
    moneda: dict = {}
    for pr in proyectos:
        if pr.organization_id not in monedas_org:
            monedas_org[pr.organization_id] = moneda_de_empresa(db, registro=pr)
        moneda[pr.id] = monedas_org[pr.organization_id]
    return moneda


def _imputaciones_y_personas(db: Session, proyectos: list, moneda: dict, desde: Optional[date], hasta: Optional[date],
                             meses_partidos: Optional[set]) -> tuple[list, dict]:
    """Horas y coste de las imputaciones activas, sumados en la base, y ``{uid: _Persona}`` de sus autores.

    16-12-2026: antes llegaba a Python cada imputación (160.000 en el KPI de margen medio con la demo de 10 años: 7 s).
    Tarifa, cambio e ingreso son proporcionales a las horas del día, así que se suma por proyecto, persona,
    facturable y **mes**; se baja a **día** solo donde el valor depende de él: lo que hay que convertir de moneda
    (con el tipo de su fecha) y los `meses_partidos` (una tarifa empieza o acaba a mitad). `meses_partidos` None:
    siempre por día (tramos más cortos que un mes). Cada fila lleva una fecha suya, la primera del grupo.
    """
    from sqlalchemy import and_, case, extract, func, literal, or_
    from app.models.imputation import Imputation
    from app.models.user import User

    ids = [pr.id for pr in proyectos]
    anio, mes, dia = (extract(parte, Imputation.date) for parte in ("year", "month", "day"))
    por_dia = literal(True)
    if meses_partidos is not None:
        de_moneda: dict = defaultdict(list)
        for pr in proyectos:
            de_moneda[moneda[pr.id]].append(pr.id)
        # Cada condición se evalúa en todas las imputaciones: solo las que hacen falta (una empresa, una moneda).
        en_divisa = [pr.id for pr in proyectos if (pr.currency or moneda[pr.id]) != moneda[pr.id]]
        convierte = [Imputation.project_id.in_(en_divisa)] if en_divisa else []
        convierte += [and_(User.currency.isnot(None), User.currency != mon,
                           *([Imputation.project_id.in_(pids)] if len(de_moneda) > 1 else []))
                      for mon, pids in de_moneda.items()]
        por_dia = or_(*convierte, *[and_(anio == a, mes == m) for a, m in sorted(meses_partidos)])
    q = db.query(Imputation.project_id, Imputation.user_id, Imputation.is_billable,
                 func.min(Imputation.date).label("date"), func.sum(Imputation.hours).label("hours"),
                 func.sum(_coste_bruto_sql()).label("cost")).outerjoin(User, User.id == Imputation.user_id).filter(
        Imputation.project_id.in_(ids), Imputation.is_active.is_(True))
    filas = _filtrar_periodo(q, Imputation.date, desde, hasta).group_by(
        Imputation.project_id, Imputation.user_id, Imputation.is_billable, anio, mes,
        case((por_dia, dia), else_=0)).all()
    uids = {f.user_id for f in filas if f.user_id}
    personas = ({u.id: _Persona(u) for u in db.query(User.id, User.currency, User.job_title, User.hourly_rate)
                 .filter(User.id.in_(uids)).all()} if uids else {})
    return filas, personas


def _hitos_facturados(db: Session, ids: list, desde: Optional[date], hasta: Optional[date]) -> dict:
    """``{pid: [hito]}`` de los hitos activos facturados en el periodo."""
    from app.models.financial import ProjectMilestone

    hitos: dict = defaultdict(list)
    hq = db.query(ProjectMilestone).filter(
        ProjectMilestone.project_id.in_(ids), ProjectMilestone.is_active.is_(True),
        ProjectMilestone.is_billed.is_(True))
    for m in _filtrar_periodo(hq, ProjectMilestone.billed_at, desde, hasta).all():
        hitos[m.project_id].append(m)
    return hitos


def _sumar_imputaciones(db: Session, filas: list, personas: dict, por_id: dict, moneda: dict,
                        clave: Callable, datos: dict, activos: dict, fx: dict) -> dict:
    """Horas y coste de personal por tramo; devuelve ``{pid: [_Imp]}`` para el ingreso."""
    from app.services.profitability_service import coste_de_imputacion_en_moneda

    imps_de: dict = defaultdict(list)
    moneda_del_proyecto = {pid: getattr(pr, "currency", None) or moneda[pid] for pid, pr in por_id.items()}
    for pid, uid, facturable, fecha, horas, coste in filas:
        imp = _Imp(pid, fecha, horas, facturable, coste, personas.get(uid))
        k = clave(fecha)
        d = datos[pid][k]
        d["hours"] += imp.hours
        if imp.is_billable:
            d["billable_hours"] += imp.hours
        d["internal_cost"] += coste_de_imputacion_en_moneda(
            db, imp.cost, imp.user.currency if imp.user else None, moneda_del_proyecto[pid], moneda[pid], fecha, fx)
        activos[k].add(pid)
        imps_de[pid].append(imp)
    return imps_de


def _sumar_ingresos(db: Session, tarifas, por_id: dict, imps_de: dict, hitos: dict, clave: Callable,
                    dentro: Callable, datos: dict) -> None:
    """Ingreso por tarifas / ``billing_rate`` / hitos facturados, repartido por tramo."""
    from app.services.profitability_service import partidas_de_ingreso

    for pid, pr in por_id.items():
        for fecha, importe in partidas_de_ingreso(db, pr, imps_de.get(pid, []), hitos.get(pid, []),
                                                  tarifas.hay_tarifas(pr.organization_id), tarifas.tarifa):
            if dentro(fecha):
                datos[pid][clave(fecha)]["revenue"] += float(importe or 0)


def _sumar_externos(db: Session, ids: list, moneda: dict, desde: Optional[date], hasta: Optional[date],
                    clave: Callable, dentro: Callable, datos: dict) -> None:
    """Gastos y subcontrata, una tanda por moneda de empresa."""
    from app.services.costes_de_proyecto import partidas_externas

    por_moneda: dict = defaultdict(list)
    for pid in ids:
        por_moneda[moneda[pid]].append(pid)
    campo = {"gastos": "expenses_cost", "subcontrata": "subcontract_cost"}
    for mon, pids in por_moneda.items():
        for pid, fecha, tipo, importe in partidas_externas(db, pids, mon, desde, hasta):
            if dentro(fecha):
                datos[pid][clave(fecha)][campo.get(tipo, "subcontract_cost")] += float(importe or 0)


def _sumar_alm(db: Session, tramos: Iterable[tuple], ids: list, por_id: dict, moneda: dict,
               datos: dict, fx: dict) -> None:
    """Coste de licencias y equipos por tramo, convertido al último día de cada tramo."""
    from app.services import alm_costes

    # 15-12-2026: los recursos se leen una vez para todos los tramos (antes, unas 12 consultas por mes).
    recursos = alm_costes.Recursos(db, project_ids=ids, solo_importes=True)
    for k, ini, fin in tramos:
        for li in recursos.lineas(ini, fin):
            if li.project_id in por_id and li.amount:
                datos[li.project_id][k]["alm_cost"] += alm_costes._convertir(
                    db, li.amount, li.currency, moneda[li.project_id], fin, fx)


def cifras_por_tramo(
    db: Session,
    proyectos: list,
    desde: Optional[date] = None,
    hasta: Optional[date] = None,
    *,
    clave: Optional[Callable[[date], Hashable]] = None,
    tramos: Optional[Iterable[tuple]] = None,
    por_meses: bool = False,
) -> tuple[dict, dict, dict]:
    """``({pid: {clave: {campo: importe}}}, {clave: {pid con imputación}}, {pid: moneda})``.

    ``clave(fecha)`` reparte cada partida en su tramo (sin ella, un único tramo
    ``"total"``); ``tramos`` = ``[(clave, primer día, último día)]`` para el
    coste de ALM, que se calcula por días. ``por_meses``: ningún tramo de ``clave`` parte un
    mes (permite sumar por mes en la base). Todo en la moneda de la empresa de
    cada proyecto. Los tipos que falten quedan en el ``TiposQueFaltan`` activo.
    """
    from app.core import timeutil
    from app.services import alm_costes
    from app.services.currency_rates_service import TablaDeTipos
    from app.services.rate_card_service import TarifasPrecargadas

    datos: dict = defaultdict(lambda: defaultdict(lambda: dict.fromkeys(CAMPOS, 0.0)))
    activos: dict = defaultdict(set)
    if not proyectos:
        return datos, activos, {}
    por_meses = por_meses or clave is None
    clave = cache(clave or (lambda _f: "total"))
    if tramos is None:
        tramos = [("total", desde or alm_costes.ORIGEN, hasta or timeutil.today())]

    def dentro(f) -> bool:
        return f is not None and (desde is None or f >= desde) and (hasta is None or f <= hasta)

    por_id = {pr.id: pr for pr in proyectos}
    ids = list(por_id)
    moneda = _monedas_de_proyectos(db, proyectos)

    with TablaDeTipos(db, desde):
        tarifas = TarifasPrecargadas(db, proyectos)
        filas, personas = _imputaciones_y_personas(db, proyectos, moneda, desde, hasta,
                                                   tarifas.meses_partidos() if por_meses else None)
        hitos = _hitos_facturados(db, ids, desde, hasta)
        fx: dict = {}
        imps_de = _sumar_imputaciones(db, filas, personas, por_id, moneda, clave, datos, activos, fx)
        _sumar_ingresos(db, tarifas, por_id, imps_de, hitos, clave, dentro, datos)
        _sumar_externos(db, ids, moneda, desde, hasta, clave, dentro, datos)
        _sumar_alm(db, tramos, ids, por_id, moneda, datos, fx)
    return datos, activos, moneda


def margen_en_bloque(db: Session, proyectos: list, desde: Optional[date] = None,
                     hasta: Optional[date] = None) -> dict:
    """``{project_id: cifras}`` del periodo, con ``CAMPOS`` + ``total_cost``,
    ``margin``, ``margin_pct``, ``currency`` y ``fx_warnings`` (los pares sin tipo
    de todo el bloque: se contaron 1:1 y se avisa)."""
    from app.services.currency_rates_service import TiposQueFaltan
    with TiposQueFaltan() as faltan:
        datos, _, moneda = cifras_por_tramo(db, proyectos, desde, hasta)
    avisos = sorted(faltan)
    salida = {}
    for pr in proyectos:
        suma = dict.fromkeys(CAMPOS, 0.0)
        for d in datos.get(pr.id, {}).values():
            for c in CAMPOS:
                suma[c] += d[c]
        salida[pr.id] = {**cerrar(suma), "currency": moneda.get(pr.id), "fx_warnings": avisos}
    return salida


def _coste_bruto_sql():
    """La expresión SQL de `_coste_bruto`: ``cost_amount`` o, sin él, horas × tarifa de la foto (0 sin tarifa)."""
    from sqlalchemy import func
    from app.models.imputation import Imputation
    return func.coalesce(Imputation.cost_amount, Imputation.hours * Imputation.hourly_rate_snapshot, 0)


def _coste_de_personal(db: Session, por_id: dict, moneda: dict, desde: Optional[date], hasta: Optional[date],
                       fx: dict, org_resumen: Optional[str] = None) -> tuple[dict, dict]:
    """``({pid: coste de personal}, {pid: personas distintas})`` en la moneda de la empresa, sumado en la base.

    PENDIENTE 78 (13-12-2026): la regla es la de `_sumar_imputaciones` (`coste_de_imputacion_en_moneda`), pero sin
    traer cada imputación a Python (≈125 000 en el panel con la demo de 10 años). La base suma por proyecto y
    persona; solo lo que hay que convertir (persona o proyecto en otra moneda) se vuelve a pedir por día, porque el
    tipo de cambio es el de la fecha de cada imputación.

    PENDIENTE 79 (13-12-2026, pieza 2): con `org_resumen` (toda la historia de una empresa), lo anterior a su
    frontera sale del acumulado del resumen mensual (`resumen_de_imputaciones`) y lo de después se suma por día en
    la misma consulta; una pareja cuyo acumulado no está convertido con sus monedas de hoy se calcula entera en
    vivo (una consulta más, solo entonces). El trabajo se reparte en `_CostePersonal`.
    """
    calculo = _CostePersonal(db, por_id, moneda, desde, hasta, fx)
    filas = calculo.filas_del_resumen(org_resumen) if org_resumen is not None else calculo.filas_en_vivo()
    calculo.clasificar(filas)
    calculo.sumar()
    return calculo.coste, {pid: len(calculo.personas.get(pid, ())) for pid in calculo.ids}


class _CostePersonal:
    """El cálculo de `_coste_de_personal`, por pasos: filas (resumen o en vivo), clasificación y suma."""

    def __init__(self, db: Session, por_id: dict, moneda: dict, desde: Optional[date], hasta: Optional[date],
                 fx: dict):
        self.db, self.por_id, self.moneda, self.desde, self.hasta, self.fx = db, por_id, moneda, desde, hasta, fx
        self.ids = list(por_id)
        self.divisa: dict = {}
        self.coste = dict.fromkeys(self.ids, 0.0)
        self.personas: dict = defaultdict(set)
        self.por_dia: list = []          # lo vivo que se convierte por día
        self.entero: set = set()         # parejas que se convierten enteras, en vivo
        self.convertido: dict = defaultdict(float)

    def _acotar(self, q):
        from app.models.imputation import Imputation
        return _filtrar_periodo(q, Imputation.date, self.desde, self.hasta)

    def filas_del_resumen(self, org_resumen: str) -> list:
        from app.services.resumen_de_imputaciones import coste_y_personas
        filas = coste_y_personas(self.db, self.ids, org_resumen)
        frontera = None
        for f in filas:
            self.divisa[f[1]] = f[9]
            frontera = f[10]
        _acotar_tipos(self.db, frontera)
        return filas

    def filas_en_vivo(self) -> list:
        from sqlalchemy import func
        from app.models.imputation import Imputation
        from app.models.user import User
        q = self.db.query(Imputation.project_id, Imputation.user_id, func.sum(_coste_bruto_sql())).filter(
            Imputation.project_id.in_(self.ids), Imputation.is_active.is_(True))
        filas = [(pid, uid, None, None, None, None, suma, None, 1)
                 for pid, uid, suma in self._acotar(q).group_by(Imputation.project_id, Imputation.user_id).all()]
        uids = {f[1] for f in filas if f[1]}
        if uids:
            self.divisa = dict(self.db.query(User.id, User.currency).filter(User.id.in_(uids)).all())
        return filas

    def efectiva(self, pid, uid) -> str:
        """La moneda de la que se convierte (la misma que `coste_de_imputacion_en_moneda`)."""
        from app.services.resumen_de_imputaciones import moneda_de_origen
        return moneda_de_origen(self.moneda[pid], self.divisa.get(uid), getattr(self.por_id[pid], "currency", None))

    def convertir(self, pid, uid, fecha, suma) -> float:
        from app.services.profitability_service import coste_de_imputacion_en_moneda
        pr = self.por_id[pid]
        return coste_de_imputacion_en_moneda(self.db, suma, self.divisa.get(uid),
                                             getattr(pr, "currency", None) or self.moneda[pid], self.moneda[pid],
                                             fecha, self.fx)

    def clasificar(self, filas) -> None:
        for pid, uid, origen, destino, conv, dia, bruto, suma_convertida, n, *_ in filas:
            if uid and n:
                self.personas[pid].add(uid)
            self._clasificar_fila(pid, uid, (origen, destino), conv, dia, bruto, suma_convertida)

    def _clasificar_fila(self, pid, uid, pareja, conv, dia, bruto, suma_convertida) -> None:
        if self.efectiva(pid, uid) == self.moneda[pid]:
            self.coste[pid] += float(bruto or 0.0)
        elif conv is None and dia is not None:
            # La unión con el resumen pierde el tipo en SQLite (la fecha llega como texto).
            self.por_dia.append((pid, uid, date.fromisoformat(dia) if isinstance(dia, str) else dia, bruto))
        elif conv and pareja == (self.efectiva(pid, uid), self.moneda[pid]):
            self.convertido[(pid, uid)] += float(suma_convertida or 0.0)
        else:
            self.entero.add((pid, uid))      # sin resumen, o acumulado con otras monedas: por día y entero

    def sumar(self) -> None:
        for (pid, uid), importe in self.convertido.items():
            if (pid, uid) not in self.entero:
                self.coste[pid] += importe
        for pid, uid, dia, suma in self.por_dia:
            if (pid, uid) not in self.entero:
                self.coste[pid] += self.convertir(pid, uid, dia, suma)
        if self.entero:
            self._sumar_enteras()

    def _sumar_enteras(self) -> None:
        from sqlalchemy import func
        from app.models.imputation import Imputation
        pids = sorted({p for p, _ in self.entero})
        usuarios = sorted({u for _, u in self.entero if u})
        q = self.db.query(Imputation.project_id, Imputation.user_id, Imputation.date,
                          func.sum(_coste_bruto_sql())).filter(
            Imputation.project_id.in_(pids), Imputation.user_id.in_(usuarios), Imputation.is_active.is_(True))
        for pid, uid, fecha, suma in self._acotar(q).group_by(Imputation.project_id, Imputation.user_id,
                                                               Imputation.date).all():
            if (pid, uid) in self.entero:
                self.coste[pid] += self.convertir(pid, uid, fecha, suma)


def _acotar_tipos(db: Session, desde: Optional[date]) -> None:
    """PENDIENTE 79: con el resumen, lo que se convierte es de la frontera en adelante (y ALM, a hoy): la tabla de
    tipos activa carga desde ahí (si luego se pide una fecha anterior, se amplía sola)."""
    from app.services.currency_rates_service import _tabla_de
    from app.services.resumen_de_imputaciones import PRINCIPIO
    tabla = _tabla_de(db)
    if tabla is not None and desde is not None and desde > PRINCIPIO:
        tabla.acotar(desde)


def costes_en_bloque(db: Session, proyectos: list, desde: Optional[date] = None,
                     hasta: Optional[date] = None) -> dict:
    """``{project_id: coste total}`` del periodo: el ``total_cost`` de `margen_en_bloque` sin calcular el ingreso."""
    return costes_y_equipos_en_bloque(db, proyectos, desde, hasta)[0]


def costes_y_equipos_en_bloque(db: Session, proyectos: list, desde: Optional[date] = None,
                               hasta: Optional[date] = None) -> tuple[dict, dict]:
    """``({project_id: coste total}, {project_id: personas con imputaciones activas})`` del periodo.

    PENDIENTE 78 (13-12-2026, demo de 10 años): el panel de dirección (KPIs y salud de proyectos) solo usa el coste,
    y `margen_en_bloque` calculaba además el ingreso tarifa a tarifa (≈2 s de los ≈2 s de cada petición). Mismas
    reglas: personal (`_coste_de_personal`), gastos y subcontrata, licencias y equipos; con los avisos de tipos que
    falten en el `TiposQueFaltan` activo, como `cifras_por_tramo`.
    """
    from app.core import timeutil
    from app.services import alm_costes
    from app.services.currency_rates_service import TablaDeTipos

    if not proyectos:
        return {}, {}
    datos: dict = defaultdict(lambda: defaultdict(lambda: dict.fromkeys(CAMPOS, 0.0)))
    por_id = {pr.id: pr for pr in proyectos}
    ids = list(por_id)
    moneda = _monedas_de_proyectos(db, proyectos)

    def total(_f) -> str:
        return "total"

    def dentro(f) -> bool:
        return f is not None and (desde is None or f >= desde) and (hasta is None or f <= hasta)

    # PENDIENTE 79: sin periodo y de una empresa, lo anterior a la frontera sale del resumen mensual.
    from app.services.resumen_de_imputaciones import empresa_con_resumen
    org_resumen = (empresa_con_resumen(db, {pr.organization_id for pr in proyectos})
                   if desde is None and hasta is None else None)
    with TablaDeTipos(db, desde):
        fx: dict = {}
        personal, personas = _coste_de_personal(db, por_id, moneda, desde, hasta, fx, org_resumen)
        for pid, importe in personal.items():
            datos[pid]["total"]["internal_cost"] += importe
        _sumar_externos(db, ids, moneda, desde, hasta, total, dentro, datos)
        tramos = [("total", desde or alm_costes.ORIGEN, hasta or timeutil.today())]
        _sumar_alm(db, tramos, ids, por_id, moneda, datos, fx)
    return {pr.id: cerrar(datos[pr.id]["total"])["total_cost"] for pr in proyectos}, personas
