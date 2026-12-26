"""Horas y coste de las imputaciones de una lista de proyectos, sumados en la base para el margen (PENDIENTE 89).

Docs: docs/RENDIMIENTO.md. Lo usa `margen_de_proyectos.cifras_por_tramo`.

Tarifa, cambio e ingreso son proporcionales a las horas del día, así que se suma por proyecto, persona, facturable y
**mes**; se baja a **día** solo donde el valor depende de él: los proyectos en otra moneda (su ingreso se convierte
con el tipo de cada fecha) y los meses partidos (una tarifa empieza o acaba a mitad). El coste no se convierte: se
guarda ya en la moneda de la empresa (PENDIENTE 172).

Con el resumen mensual (`resumen_de_imputaciones`), los meses cerrados salen de él y solo se suman en vivo:

- desde la frontera del resumen, los meses partidos y los que el periodo corta a medias;
- los proyectos en otra moneda, enteros.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import NamedTuple, Optional

from sqlalchemy import and_, case, extract, false, func, literal, not_, or_
from sqlalchemy.orm import Session

from app.db.resumen_de_imputaciones import coste_bruto_sql, mes_de, mes_siguiente
from app.models.imputation import Imputation
from app.models.user import User

#: Con más cambios de tarifa que estos, el resumen se lee por mes y no por tramo sin cambios.
_MAX_CORTES = 40


class Fila(NamedTuple):
    """Una suma; `fecha` es una suya (la primera)."""
    project_id: str
    user_id: str
    facturable: bool
    fecha: date
    horas: float
    coste: float


class Persona:
    __slots__ = ("id", "currency", "job_title", "hourly_rate")

    def __init__(self, fila) -> None:
        self.id, self.currency, self.job_title, self.hourly_rate = fila.id, fila.currency, fila.job_title, fila.hourly_rate


def personas(db: Session, uids: set) -> dict[str, Persona]:
    if not uids:
        return {}
    return {u.id: Persona(u) for u in db.query(User.id, User.currency, User.job_title, User.hourly_rate)
            .filter(User.id.in_(uids)).all()}


def sumadas(db: Session, proyectos: list, moneda: dict, desde: Optional[date], hasta: Optional[date],
            cambios: Optional[dict], por_meses: bool) -> tuple[list[Fila], dict[str, Persona]]:
    """Las sumas y sus autores. `cambios`: los días en que cambia alguna tarifa y a qué proyectos
    (`TarifasPrecargadas.cambios`), o None si los tramos son más cortos que un mes (todo por día). `por_meses`: hace falta saber el mes (si no, basta con no mezclar tarifas)."""
    suma = _Suma(db, proyectos, moneda, desde, hasta, cambios)
    frontera = suma.frontera()
    if frontera is None:
        filas = suma.en_vivo()
        return filas, personas(db, {f.user_id for f in filas})
    return suma.con_resumen(frontera, por_meses)


class _Suma:
    def __init__(self, db: Session, proyectos: list, moneda: dict, desde: Optional[date], hasta: Optional[date],
                 cambios: Optional[dict]):
        self.db, self.proyectos, self.desde, self.hasta = db, proyectos, desde, hasta
        self.ids = [pr.id for pr in proyectos]
        #: Proyectos en otra moneda que su empresa: siempre por día.
        self.en_divisa = sorted(pr.id for pr in proyectos if (pr.currency or moneda[pr.id]) != moneda[pr.id])
        self.cambios = cambios
        #: {mes: ids de proyectos, o None si todos} donde la tarifa cambia a mitad de mes.
        self.partidos: dict = {}
        for dia, pids in (cambios or {}).items():
            if dia.day != 1:
                self._anotar(mes_de(dia), pids)

    def _anotar(self, mes: date, pids: Optional[set]) -> None:
        antes = self.partidos.get(mes, set())
        self.partidos[mes] = None if pids is None or antes is None else antes | pids

    @staticmethod
    def _de(pids: Optional[set], columna) -> list:
        """La condición «de estos proyectos» (ninguna si son todos)."""
        return [] if pids is None else [columna.in_(sorted(pids))]

    # ── En vivo ───────────────────────────────────────────────────────────────

    def _del_periodo(self, q, columna):
        if self.desde:
            q = q.filter(columna >= self.desde)
        if self.hasta:
            q = q.filter(columna <= self.hasta)
        return q

    def _por_dia(self, anio, mes):
        """Condición «esta imputación se suma por día»."""
        if self.cambios is None:
            return literal(True)
        en_divisa = [Imputation.project_id.in_(self.en_divisa)] if self.en_divisa else []
        return or_(false(), *en_divisa, *[and_(anio == m.year, mes == m.month, *self._de(pids, Imputation.project_id))
                                for m, pids in sorted(self.partidos.items())])

    def en_vivo(self, *condiciones) -> list[Fila]:
        anio, mes, dia = (extract(parte, Imputation.date) for parte in ("year", "month", "day"))
        q = self.db.query(
            Imputation.project_id, Imputation.user_id, Imputation.is_billable, func.min(Imputation.date),
            func.sum(Imputation.hours), func.sum(coste_bruto_sql())).filter(
            Imputation.project_id.in_(self.ids), Imputation.is_active.is_(True), *condiciones)
        return [Fila(*f) for f in self._del_periodo(q, Imputation.date).group_by(
            Imputation.project_id, Imputation.user_id, Imputation.is_billable, anio, mes,
            case((self._por_dia(anio, mes), dia), else_=0)).all()]

    # ── Con el resumen ────────────────────────────────────────────────────────

    def frontera(self) -> Optional[date]:
        """El primer mes sin resumir, o None si el resumen no sirve aquí."""
        from app.services import resumen_de_imputaciones as resumen
        if self.cambios is None:
            return None
        org = resumen.empresa_con_resumen(self.db, {pr.organization_id for pr in self.proyectos})
        f = resumen.frontera(self.db, org) if org else resumen.PRINCIPIO
        return f if f > resumen.PRINCIPIO else None

    def _en_vivo(self, frontera: date) -> dict:
        """``{mes: proyectos, o None si todos}`` de los meses ya resumidos que hay que sumar en vivo: una tarifa cambia
        a mitad o el periodo los corta."""
        meses = dict(self.partidos)
        if self.desde and self.desde.day != 1:
            meses[mes_de(self.desde)] = None
        if self.hasta and (self.hasta + timedelta(days=1)).day != 1:
            meses[mes_de(self.hasta)] = None
        return {m: pids for m, pids in sorted(meses.items()) if m < frontera and (pids is None or pids)}

    def _tramo(self, proyecto, columna, por_meses: bool) -> tuple:
        """Agrupación de los meses cerrados: cada mes, o el año y las tarifas que ya han cambiado."""
        anio, mes = extract("year", columna), extract("month", columna)
        # Los cambios del 1 de enero ya los separa el año.
        cambios = [(c, pids) for c, pids in sorted(self.cambios.items()) if (c.month, c.day) != (1, 1)]
        if por_meses or len(cambios) > _MAX_CORTES:
            return anio, mes
        de_todos = [case((columna >= c, 1), else_=0) for c, pids in cambios if pids is None]
        de_algunos = [(c, pids) for c, pids in cambios if pids]
        if de_algunos:
            # Primero si el proyecto es de los que tienen excepciones: en los demás no se mira ninguna fecha.
            excepciones = sum(case((and_(columna >= c, *self._de(pids, proyecto)), 1), else_=0) for c, pids in de_algunos)
            de_todos.append(case((proyecto.in_(sorted(set().union(*(p for _, p in de_algunos)))), excepciones), else_=0))
        return anio, *([sum(de_todos)] if de_todos else [])

    def con_resumen(self, frontera: date, por_meses: bool) -> tuple[list[Fila], dict[str, Persona]]:
        from app.models.resumen_de_imputaciones import ResumenImputacionMes as R
        from app.services.margen_de_proyectos import _acotar_tipos  # import tardío: ciclo con margen_de_proyectos
        en_vivo = self._en_vivo(frontera)
        del_vivo = or_(Imputation.date >= frontera, *(
            and_(Imputation.date >= m, Imputation.date < mes_siguiente(m), *self._de(pids, Imputation.project_id))
            for m, pids in en_vivo.items()), *([Imputation.project_id.in_(self.en_divisa)] if self.en_divisa else []))
        filas = self.en_vivo(del_vivo)
        cerrados = sorted(set(self.ids) - set(self.en_divisa))
        q = self.db.query(R).filter(R.project_id.in_(cerrados), R.mes < frontera, R.imputaciones > 0)
        if en_vivo:
            q = q.filter(not_(or_(*(and_(R.mes == m, *self._de(pids, R.project_id)) for m, pids in en_vivo.items()))))
        tramo = self._tramo(R.project_id, R.mes, por_meses)
        cerradas = self._del_periodo(q, R.mes).with_entities(
            R.project_id, R.user_id, func.min(R.mes), func.sum(R.horas), func.sum(R.horas_facturables),
            func.sum(R.coste), *tramo).group_by(R.project_id, R.user_id, *tramo).all()
        filas += self._repartir(cerradas)
        if self.desde is None:
            # Sin periodo, la tabla de tipos de cambio carga desde la primera fecha que de verdad se convierte.
            de_fuera = set(self.en_divisa)
            _acotar_tipos(self.db, min((f.fecha for f in filas if f.project_id in de_fuera), default=frontera))
        return filas, personas(self.db, {f.user_id for f in filas})

    @staticmethod
    def _repartir(cerradas: list) -> list[Fila]:
        """Lo facturable y lo que no, en filas aparte; el coste va entero en la primera."""
        filas = []
        for pid, uid, fecha, horas, facturables, coste, *_ in cerradas:
            resto = round(horas - facturables, 6)
            if facturables:
                filas.append(Fila(pid, uid, True, fecha, facturables, coste))
            if resto or not facturables:
                filas.append(Fila(pid, uid, False, fecha, resto, 0.0 if facturables else coste))
        return filas
