"""Horas y coste de las imputaciones del ámbito de unos presupuestos, por persona y mes (PENDIENTE 87, 17-12-2026).

Docs: docs/RENDIMIENTO.md y docs/PRESUPUESTOS_Y_DIVISAS.md. Lo usa `presupuestos_real.RealEnLote`.

El coste de una imputación es el que guardó; si no, horas × la tarifa de entonces; si no, × la de la persona. Los meses
cerrados salen del resumen mensual (`resumen_de_imputaciones`) y solo se suman en vivo:

- desde la frontera del resumen (el mes en curso), y todo si la empresa no lo tiene;
- los meses que un presupuesto empieza a medias, por día;
- quien no cobra en la moneda del presupuesto, por día: cuenta el tipo de cambio de cada fecha.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, NamedTuple, Optional

from sqlalchemy import Float, and_, case, extract, false, func, not_, null, or_
from sqlalchemy.orm import Session

from app.db.resumen_de_imputaciones import coste_bruto_sql, mes_siguiente, sin_tarifa_sql
from app.models.imputation import Imputation
from app.models.resumen_de_imputaciones import ResumenImputacionMes
from app.models.user import User


class Horas(NamedTuple):
    """Una suma. `dia` solo donde hace falta; sin él, es el mes entero."""
    ambito: str
    persona: str
    moneda: Optional[str]
    dia: Optional[date]
    mes: str
    horas: float
    coste: float

    @property
    def anio(self) -> int:
        return int(self.mes[:4])


@dataclass
class Ambito:
    """Proyectos o personas de los presupuestos de una moneda. `partidos`: {día 1 de un mes: quiénes lo empiezan a medias}."""
    ids: set = field(default_factory=set)
    partidos: dict = field(default_factory=dict)

    def anotar(self, ids: Iterable[str], desde: date) -> None:
        self.ids.update(ids)
        if desde.day != 1:
            self.partidos.setdefault(desde.replace(day=1), set()).update(ids)


def frontera(db: Session, org: Optional[str]) -> date:
    """El primer mes que no está en el resumen de la empresa; el principio de los tiempos si no tiene."""
    from app.services import resumen_de_imputaciones as resumen
    empresa = resumen.empresa_con_resumen(db, [org])
    return resumen.frontera(db, empresa) if empresa else resumen.PRINCIPIO


def _dia(valor) -> Optional[date]:
    """Un `CASE` con fechas: `date` en PostgreSQL, texto en SQLite."""
    return date.fromisoformat(valor[:10]) if isinstance(valor, str) else valor


def por_persona_y_mes(db: Session, columna: str, ambito: Ambito, divisa: str, desde: date, hasta: date,
                      org: Optional[str]) -> list[Horas]:
    """Las sumas de [`desde`, `hasta`) por `columna` (`project_id` o `user_id`), persona y mes, en la moneda de la persona."""
    if not ambito.ids:
        return []
    cierre = frontera(db, org)
    lectura = _Lectura(db, columna, ambito, divisa, desde, hasta)
    return lectura.en_vivo(cierre) + (lectura.del_resumen(cierre) if cierre > desde else [])


class _Lectura:
    def __init__(self, db: Session, columna: str, ambito: Ambito, divisa: str, desde: date, hasta: date):
        self.db, self.columna, self.ids, self.desde, self.hasta = db, columna, sorted(ambito.ids), desde, hasta
        self.partidos = [(mes, sorted(ids)) for mes, ids in sorted(ambito.partidos.items())]
        self.personas = {u.id: u for u in db.query(User.id, User.currency, User.hourly_rate)}
        self.en_otra_moneda = sorted(u.id for u in self.personas.values() if (u.currency or divisa).upper() != divisa)

    def _de_otra_moneda(self, persona):
        return persona.in_(self.en_otra_moneda) if self.en_otra_moneda else false()

    def _horas(self, ambito: str, uid: str, dia: Optional[date], mes: str, horas, coste, sin_tarifa) -> Horas:
        """La suma, con lo que no llevaba tarifa valorado a la de la persona."""
        persona = self.personas.get(uid)
        tarifa = float(persona.hourly_rate or 0) if persona else 0.0
        return Horas(ambito, uid, persona.currency if persona else None, dia, mes, float(horas or 0),
                     float(coste or 0) + float(sin_tarifa or 0) * tarifa)

    def en_vivo(self, cierre: date) -> list[Horas]:
        I = Imputation
        de = getattr(I, self.columna)
        por_dia = or_(self._de_otra_moneda(I.user_id), *(
            and_(I.date >= mes, I.date < mes_siguiente(mes), de.in_(ids)) for mes, ids in self.partidos))
        grupo = (de, I.user_id, case((por_dia, I.date), else_=null()), extract("year", I.date), extract("month", I.date))
        # `Float`: con el tipo de la columna (`Money`) cada suma parcial llegaría redondeada al céntimo.
        filas = self.db.query(*grupo, func.sum(I.hours), func.sum(coste_bruto_sql(), type_=Float),
                              func.sum(case((sin_tarifa_sql(), I.hours), else_=0.0))).filter(
            de.in_(self.ids), I.is_active.is_(True), I.date >= self.desde, I.date < self.hasta,
            or_(I.date >= cierre, por_dia)).group_by(*grupo)
        return [self._horas(a, uid, _dia(dia), f"{int(anio)}-{int(mes):02d}", *sumas)
                for a, uid, dia, anio, mes, *sumas in filas]

    def del_resumen(self, cierre: date) -> list[Horas]:
        R = ResumenImputacionMes
        de = getattr(R, self.columna)
        filas = self.db.query(de, R.user_id, R.mes, func.sum(R.horas), func.sum(R.coste, type_=Float),
                              func.sum(R.horas_sin_tarifa)).filter(
            de.in_(self.ids), R.imputaciones > 0, R.mes >= self.desde.replace(day=1), R.mes < min(cierre, self.hasta),
            not_(or_(self._de_otra_moneda(R.user_id), *(and_(R.mes == mes, de.in_(ids)) for mes, ids in self.partidos))),
        ).group_by(de, R.user_id, R.mes)
        return [self._horas(a, uid, None, f"{mes.year}-{mes.month:02d}", *sumas) for a, uid, mes, *sumas in filas]


def horas_por_mes(db: Session, personas: list[str], desde: date, hasta: date, org: Optional[str]) -> dict:
    """{(persona, día 1 del mes): todas sus horas activas del mes} en [`desde`, `hasta`)."""
    if not personas:
        return {}
    I, R, cierre = Imputation, ResumenImputacionMes, frontera(db, org)
    anio, mes = extract("year", I.date), extract("month", I.date)
    salida = {(u, date(int(a), int(m), 1)): float(h or 0) for u, a, m, h in db.query(
        I.user_id, anio, mes, func.sum(I.hours)).filter(
        I.user_id.in_(personas), I.is_active.is_(True), I.date >= max(desde, cierre), I.date < hasta).group_by(
        I.user_id, anio, mes)}
    if cierre > desde:
        salida.update({(u, m): float(h or 0) for u, m, h in db.query(R.user_id, R.mes, func.sum(R.horas)).filter(
            R.user_id.in_(personas), R.imputaciones > 0, R.mes >= desde.replace(day=1), R.mes < min(cierre, hasta)).group_by(
            R.user_id, R.mes)})
    return salida


def horas_por_dia(db: Session, inicios: dict) -> dict:
    """{persona: [(día, horas)]} de los meses en que cae cada inicio. `inicios`: {día: personas}."""
    por_mes: dict = defaultdict(set)
    for dia, personas in inicios.items():
        por_mes[dia.replace(day=1)] |= personas
    meses = [and_(Imputation.date >= m, Imputation.date < mes_siguiente(m), Imputation.user_id.in_(sorted(personas)))
             for m, personas in sorted(por_mes.items()) if personas]
    salida: dict = defaultdict(list)
    if meses:
        for uid, dia, horas in db.query(Imputation.user_id, Imputation.date, func.sum(Imputation.hours)).filter(
                Imputation.is_active.is_(True), or_(*meses)).group_by(Imputation.user_id, Imputation.date):
            salida[uid].append((dia, float(horas or 0)))
    return salida
