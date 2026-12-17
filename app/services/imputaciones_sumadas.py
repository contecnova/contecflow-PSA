"""Horas y coste de las imputaciones de una lista de proyectos, sumados en la base para el margen (PENDIENTE 89).

Docs: docs/RENDIMIENTO.md. Lo usa `margen_de_proyectos.cifras_por_tramo`.

Tarifa, cambio e ingreso son proporcionales a las horas del día, así que se suma por proyecto, persona, facturable y
**mes**; se baja a **día** solo donde el valor depende de él: lo que hay que convertir de moneda (con el tipo de su
fecha) y los meses partidos (una tarifa empieza o acaba a mitad).

Con el resumen mensual (`resumen_de_imputaciones`), los meses cerrados salen de él y solo se suman en vivo:

- desde la frontera del resumen, los meses partidos y los que el periodo corta a medias;
- las parejas proyecto y persona cuyo coste no está convertido con sus monedas de hoy, enteras;
- las horas no facturables: el resumen no las separa (PENDIENTE 87: con esa columna sobraría esta consulta).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import NamedTuple, Optional

from sqlalchemy import and_, case, extract, func, literal, not_, or_
from sqlalchemy.orm import Session

from app.db.resumen_de_imputaciones import coste_bruto_sql, mes_de, mes_siguiente
from app.models.imputation import Imputation
from app.models.user import User

#: Con más cambios de tarifa que estos, el resumen se lee por mes y no por tramo sin cambios.
_MAX_CORTES = 40


class Fila(NamedTuple):
    """Una suma; `fecha` es una suya (la primera) y `convertido`, si el coste ya está en la moneda de la empresa."""
    project_id: str
    user_id: str
    facturable: bool
    fecha: date
    horas: float
    coste: float
    convertido: bool = False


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
        self.db, self.proyectos, self.moneda, self.desde, self.hasta = db, proyectos, moneda, desde, hasta
        self.ids = [pr.id for pr in proyectos]
        self._de_proyecto = {pr.id: pr.currency for pr in proyectos}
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
        de_moneda: dict = defaultdict(list)
        for pid in self.ids:
            de_moneda[self.moneda[pid]].append(pid)
        # Cada condición se evalúa en todas las imputaciones: solo las que hacen falta (una empresa, una moneda).
        en_divisa = [pr.id for pr in self.proyectos if (pr.currency or self.moneda[pr.id]) != self.moneda[pr.id]]
        convierte = [Imputation.project_id.in_(en_divisa)] if en_divisa else []
        convierte += [and_(User.currency.isnot(None), User.currency != mon,
                           *([Imputation.project_id.in_(pids)] if len(de_moneda) > 1 else []))
                      for mon, pids in de_moneda.items()]
        return or_(*convierte, *[and_(anio == m.year, mes == m.month, *self._de(pids, Imputation.project_id))
                                for m, pids in sorted(self.partidos.items())])

    def en_vivo(self, *condiciones) -> list[Fila]:
        anio, mes, dia = (extract(parte, Imputation.date) for parte in ("year", "month", "day"))
        q = self.db.query(
            Imputation.project_id, Imputation.user_id, Imputation.is_billable, func.min(Imputation.date),
            func.sum(Imputation.hours), func.sum(coste_bruto_sql())).outerjoin(
            User, User.id == Imputation.user_id).filter(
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
        en_vivo = self._en_vivo(frontera)
        del_vivo = or_(Imputation.date >= frontera, *(
            and_(Imputation.date >= m, Imputation.date < mes_siguiente(m), *self._de(pids, Imputation.project_id))
            for m, pids in en_vivo.items()))
        filas = self.en_vivo(del_vivo)
        q = self.db.query(R).filter(R.project_id.in_(self.ids), R.mes < frontera, R.imputaciones > 0)
        if en_vivo:
            q = q.filter(not_(or_(*(and_(R.mes == m, *self._de(pids, R.project_id)) for m, pids in en_vivo.items()))))
        tramo = self._tramo(R.project_id, R.mes, por_meses)
        cerradas = self._del_periodo(q, R.mes).with_entities(
            R.project_id, R.user_id, R.moneda_origen, R.moneda_destino, R.convertido, func.min(R.mes),
            func.sum(R.horas), func.sum(R.coste), func.sum(R.coste_convertido), *tramo).group_by(
            R.project_id, R.user_id, R.moneda_origen, R.moneda_destino, R.convertido, *tramo).all()
        autores = personas(self.db, {f.user_id for f in filas} | {f[1] for f in cerradas})
        sin_convertir = self._sin_convertir(cerradas, autores)
        filas += self._repartir(cerradas, self._no_facturables(not_(del_vivo), por_meses), sin_convertir, autores)
        if sin_convertir:
            pids, uids = ({p[i] for p in sin_convertir} for i in (0, 1))
            filas += [f for f in self.en_vivo(not_(del_vivo), Imputation.project_id.in_(pids),
                                              Imputation.user_id.in_(uids)) if f[:2] in sin_convertir]
        self._acotar_tipos(filas, autores, frontera)
        return filas, autores

    def _acotar_tipos(self, filas: list[Fila], autores: dict, frontera: date) -> None:
        """Sin periodo, la tabla de tipos de cambio carga desde la primera fecha que de verdad se convierte."""
        from app.services.margen_de_proyectos import _acotar_tipos
        if self.desde is None:
            _acotar_tipos(self.db, min((f.fecha for f in filas if not f.convertido and self._origen(
                f.project_id, f.user_id, autores) != self.moneda[f.project_id]), default=frontera))

    def _origen(self, pid: str, uid: str, autores: dict) -> str:
        from app.services.resumen_de_imputaciones import moneda_de_origen
        persona = autores.get(uid)
        return moneda_de_origen(self.moneda[pid], persona.currency if persona else None, self._de_proyecto[pid])

    def _sin_convertir(self, cerradas: list, autores: dict) -> set:
        """Las parejas (proyecto, persona) cuyo coste resumido no está en la moneda de hoy."""
        salida = set()
        for pid, uid, origen, destino, convertido, *_ in cerradas:
            de = self._origen(pid, uid, autores)
            if de != self.moneda[pid] and not (convertido and (origen, destino) == (de, self.moneda[pid])):
                salida.add((pid, uid))
        return salida

    def _no_facturables(self, cerrado, por_meses: bool) -> dict[tuple, float]:
        """``{(proyecto, persona, *tramo): horas}`` no facturables de los meses que salen del resumen."""
        tramo = self._tramo(Imputation.project_id, Imputation.date, por_meses)
        q = self.db.query(Imputation.project_id, Imputation.user_id, *tramo, func.sum(Imputation.hours)).filter(
            Imputation.project_id.in_(self.ids), Imputation.is_active.is_(True),
            Imputation.is_billable.isnot(True), cerrado)
        return {tuple(f[:-1]): float(f[-1] or 0) for f in self._del_periodo(q, Imputation.date).group_by(
            Imputation.project_id, Imputation.user_id, *tramo).all()}

    def _repartir(self, cerradas: list, no_facturables: dict, sin_convertir: set, autores: dict) -> list[Fila]:
        filas = []
        for pid, uid, _, _, _, fecha, horas, bruto, convertido, *tramo in cerradas:
            if (pid, uid) in sin_convertir:
                continue
            coste = bruto if self._origen(pid, uid, autores) == self.moneda[pid] else convertido
            # Una pareja puede venir en dos filas del mismo tramo (cambió de moneda): lo no facturable se gasta una vez.
            clave = (pid, uid, *tramo)
            resto = min(no_facturables.get(clave, 0.0), horas)
            no_facturables[clave] = no_facturables.get(clave, 0.0) - resto
            facturables = round(horas - resto, 6)
            if facturables:
                filas.append(Fila(pid, uid, True, fecha, facturables, coste, True))
            if resto or not facturables:
                filas.append(Fila(pid, uid, False, fecha, resto, 0.0 if facturables else coste, True))
        return filas
