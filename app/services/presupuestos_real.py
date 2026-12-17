"""El real de los presupuestos, calculado para muchos a la vez (PENDIENTE 86, 16-12-2026).

Docs: docs/PRESUPUESTOS_Y_DIVISAS.md y docs/RENDIMIENTO.md.

Antes cada presupuesto leía por su cuenta personas, imputaciones, gastos, subcontrata, uso de IA, licencias, pedidos,
cierres y tipos de cambio: con la demo de 10 años, la lista de un ejercicio hacía de 7.283 a 30.748 consultas.
`RealEnLote` lee cada cosa UNA vez para todos los presupuestos que se le dan (y solo la que se pide) y después
reparte en memoria. Es el único cálculo: la ficha de un presupuesto es un lote de uno.

El real de un presupuesto (`real`), por mes y tipo de partida:

- **personal**: el coste de las imputaciones activas del ámbito (lo que guardó la imputación; si no, horas × la
  tarifa de entonces; si no, la de la persona), en la moneda de la persona;
- **gastos** aprobados o reembolsados, en el tipo de su categoría (`BUDGET_EXPENSE_TYPE_MAP`); en un proyecto, su
  parte del reparto; y, en un proyecto, la subcontrata;
- **IA** (`BUDGET_AI_LINE_TYPE`): el uso del ámbito, de dólares a la moneda del presupuesto con el tipo de su día. En
  un proyecto, además, el uso sin proyecto de su gente en proporción a sus horas (`BUDGET_AI_UNATTRIBUTED_RULE`);
- **herramientas**: licencias y contratos de ALM de los meses ya pasados;
- los **pedidos facturados**, en el mes de su factura; y un **mes cerrado** vale lo que se congeló.

Se acumula sin redondear y se redondea una vez al final.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, time, timezone
from functools import cached_property
from typing import Iterable, Optional

from sqlalchemy import Date, Float, String, and_, case, false, func, literal, or_, select, union_all
from sqlalchemy.orm import Session

from app.models.mfa import Budget, BudgetClose, BudgetCommitment, BudgetTransfer, BudgetVarianceNote
from app.services.presupuestos_preparar import meses_de

DE_PROYECTO = ("proyecto", "proyecto_previsto")
NINGUNO = ("",)   # un `IN ()` vacío: no casa con nada


def primer_dia_tras(fin: date) -> date:
    """El día 1 del mes siguiente al de ``fin`` (límite exclusivo del periodo)."""
    return date(fin.year + (fin.month == 12), 1 if fin.month == 12 else fin.month + 1, 1)


def _origen(b: Budget) -> str:
    return b.origen_id or b.id


def _mes(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


def _dia(valor) -> Optional[date]:
    """Una fecha agrupada por la base: `date` en PostgreSQL, texto en SQLite."""
    return date.fromisoformat(valor[:10]) if isinstance(valor, str) else valor


def _instante(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def _agrupar(filas: Iterable, clave: str, anio=None) -> dict:
    """{valor de `clave`: [filas]}, sin las que no lo tienen. Con `anio` (fila → año), {(valor, año): [filas]}: un
    presupuesto recorre solo sus ejercicios y no los diez años de su gente."""
    salida: dict = defaultdict(list)
    for f in filas:
        k = getattr(f, clave)
        if k:
            salida[(k, anio(f)) if anio else k].append(f)
    return salida


class RealEnLote:
    """Lo que hace falta para el real y el seguimiento de `presupuestos`, leído una vez para todos."""

    def __init__(self, db: Session, presupuestos: Iterable[Budget]):
        from app.services.currency_rates_service import TablaDeTipos
        self.db = db
        self.presupuestos = list(presupuestos)
        con_periodo = [b for b in self.presupuestos if b.periodo_desde and b.periodo_hasta]
        self.desde = min((b.periodo_desde for b in con_periodo), default=None)
        self.hasta = max((primer_dia_tras(b.periodo_hasta) for b in con_periodo), default=None)
        self.proyectos = sorted({b.project_id for b in con_periodo if b.ambito in DE_PROYECTO and b.project_id})
        self.origenes = sorted({_origen(b) for b in self.presupuestos if _origen(b)})
        self.tipos_de_cambio = TablaDeTipos(db, self.desde and self.desde.replace(day=1))   # ALM convierte al día 1
        self._con_tipos = False
        self._fx: dict = {}
        self._sin_proyecto: dict[str, dict] = {}

    # ── Ajustes ───────────────────────────────────────────────────────────────

    def _ajuste(self, clave: str, org) -> str:
        from app.services.settings_service import get_runtime_str
        return str(get_runtime_str(self.db, clave, org) or "").strip()

    def tipos_validos(self, org) -> set:
        return {x.strip() for x in self._ajuste("BUDGET_LINE_TYPES", org).split(",") if x.strip()}

    def moneda(self, b: Budget) -> str:
        from app.services.settings_service.por_empresa import moneda_de_empresa
        return (b.currency or moneda_de_empresa(self.db, registro=b)).upper()

    def convertir(self, importe, de: Optional[str], a: str, fecha: Optional[date]) -> float:
        from app.services.profitability_service import get_fx_rate
        de = (de or a).upper()
        return float(importe) if de == a else float(importe) * get_fx_rate(self.db, de, a, fecha, _cache=self._fx)

    # ── Ámbito ────────────────────────────────────────────────────────────────

    @staticmethod
    def proyecto(b: Budget) -> Optional[str]:
        return b.project_id if b.ambito in DE_PROYECTO else None

    @cached_property
    def _departamentos(self) -> list:
        from app.models.settings import Department
        return self.db.query(Department.id, Department.name, Department.area_id, Department.organization_id).all()

    def departamentos(self, b: Budget) -> list[str]:
        """Los nombres de los departamentos del presupuesto, siempre de su empresa."""
        if b.ambito == "departamento":
            return [b.department] if b.department else []
        if b.ambito != "area":
            return []
        if b.area_id:
            return [d.name for d in self._departamentos
                    if d.area_id == b.area_id and d.organization_id == b.organization_id]
        # presupuestos de área anteriores a las áreas de verdad
        return [d.strip() for d in (b.area or "").split(",") if d.strip()]

    @cached_property
    def _personas_por_departamento(self) -> dict:
        from app.models.user import User
        nombres = {(b.organization_id, n) for b in self.presupuestos for n in self.departamentos(b)}
        salida: dict = defaultdict(list)
        if nombres:
            for uid, dep, org in self.db.query(User.id, User.department, User.organization_id).filter(
                    User.department.in_({n for _, n in nombres})).all():
                salida[(org, dep)].append(uid)
        return salida

    def usuarios(self, b: Budget) -> Optional[list[str]]:
        """Las personas del departamento o área; None en un presupuesto de proyecto."""
        if b.ambito in DE_PROYECTO:
            return None
        return [u for n in self.departamentos(b) for u in self._personas_por_departamento.get((b.organization_id, n), ())]

    @cached_property
    def _todas_las_personas(self) -> list[str]:
        return sorted({u for b in self.presupuestos for u in self.usuarios(b) or ()})

    @cached_property
    def _centros_por_departamento(self) -> dict:
        from app.models.alm import ALMCostCenter
        salida: dict = defaultdict(list)
        for cid, dep, org in self.db.query(ALMCostCenter.id, ALMCostCenter.department_id, ALMCostCenter.organization_id
                                           ).filter(ALMCostCenter.department_id.isnot(None)).all():
            salida[(org, dep)].append(cid)
        return salida

    def centros_de_coste(self, b: Budget) -> list[str]:
        """Los centros de coste de los departamentos del presupuesto (en un proyecto, ninguno)."""
        if b.ambito == "area" and not b.area_id:
            return []
        nombres = set(self.departamentos(b))
        if not nombres:
            return []
        return [c for d in self._departamentos if d.name in nombres and d.organization_id == b.organization_id
                for c in self._centros_por_departamento.get((b.organization_id, d.id), ())]

    # ── Lecturas, una por tabla ───────────────────────────────────────────────

    def _del_ambito(self, proyecto, persona):
        """Condición «de alguno de los proyectos o de alguna de las personas del lote»."""
        return or_(proyecto.in_(self.proyectos or NINGUNO), persona.in_(self._todas_las_personas or NINGUNO))

    @staticmethod
    def _en_mes_partido(dia, presupuestos: Iterable[Budget]):
        """Condición «el día cae en un mes que algún presupuesto empieza a medias»: ahí no basta con el total del mes."""
        primeros = {b.periodo_desde.replace(day=1) for b in presupuestos
                    if b.periodo_desde and b.periodo_hasta and b.periodo_desde.day != 1}
        return or_(false(), *(and_(dia >= d, dia < primer_dia_tras(d)) for d in sorted(primeros)))

    @staticmethod
    def _tabla(nombre: str, columnas: dict, filas: Iterable[tuple]):
        """Las `filas` como tabla para unirse a ella, en cualquier base."""
        return union_all(*(select(*(literal(v, t).label(c) for v, (c, t) in zip(fila, columnas.items(), strict=True)))
                           for fila in sorted(filas))).cte(nombre)

    def _horas_y_coste(self, claves: tuple, dia_aparte, divisa):
        """Consulta de horas y coste de las imputaciones del periodo por `claves`, persona, mes y, solo donde hace
        falta (`dia_aparte`, o la persona no cobra en `divisa` y cuenta el tipo del día), por día. `divisa`: la de
        los presupuestos, o None si tienen varias."""
        from app.models.imputation import Imputation as I
        from app.models.user import User
        tarifa = func.coalesce(func.nullif(I.hourly_rate_snapshot, 0), User.hourly_rate, 0)
        propia = func.upper(func.coalesce(func.nullif(User.currency, ""), divisa)) == divisa
        dia = I.date if divisa is None else case((propia & ~dia_aparte, None), else_=I.date)
        grupo = (*claves, I.user_id, User.currency, func.extract("year", I.date), func.extract("month", I.date), dia)
        return self.db.query(
            *claves, I.user_id.label("persona"), User.currency.label("moneda"), grupo[-3].label("anio"),
            grupo[-2].label("mes"), dia.label("dia"), func.sum(I.hours).label("horas"),
            # `Float`: con el tipo de la columna (`Money`) cada suma parcial llegaría redondeada al céntimo.
            func.sum(func.coalesce(I.cost_amount, func.coalesce(I.hours, 0) * tarifa), type_=Float).label("coste")
        ).select_from(I).outerjoin(User, User.id == I.user_id).filter(
            I.date >= self.desde, I.date < self.hasta, I.is_active.is_(True)).group_by(*grupo)

    @cached_property
    def _imputaciones_de_proyecto(self) -> dict:
        """{(proyecto, desde, moneda): horas y coste por persona y mes}, desde el día en que empieza el presupuesto."""
        from app.models.imputation import Imputation as I
        periodos: dict = {}      # {(proyecto, desde, moneda): el fin más tardío}
        for b in self.presupuestos:
            if b.ambito in DE_PROYECTO and b.project_id and b.periodo_desde and b.periodo_hasta:
                clave = (b.project_id, b.periodo_desde, self.moneda(b))
                periodos[clave] = max(primer_dia_tras(b.periodo_hasta), periodos.get(clave, date.min))
        if not periodos:
            return {}
        t = self._tabla("inicios", {"clave": String, "desde": Date, "divisa": String, "hasta": Date},
                        ((*clave, hasta) for clave, hasta in periodos.items()))
        salida: dict = defaultdict(list)
        for f in self._horas_y_coste((t.c.clave, t.c.desde, t.c.divisa), false(), t.c.divisa).join(
                t, (t.c.clave == I.project_id) & (I.date >= t.c.desde) & (I.date < t.c.hasta)).all():
            salida[(f.clave, f.desde, f.divisa)].append(f)
        return salida

    @cached_property
    def _imputaciones_de_persona(self) -> dict:
        from app.models.imputation import Imputation as I
        if not self._todas_las_personas:
            return {}
        de_personas = [b for b in self.presupuestos if b.ambito not in DE_PROYECTO]
        monedas = {self.moneda(b) for b in de_personas}
        divisa = monedas.pop() if len(monedas) == 1 else None
        return _agrupar(self._horas_y_coste((), self._en_mes_partido(I.date, de_personas), divisa).filter(
            I.user_id.in_(self._todas_las_personas)).all(), "persona", lambda f: int(f.anio))

    @cached_property
    def _gastos(self) -> tuple[dict, dict]:
        """({proyecto: [(gasto, su parte)]}, {(persona, año): [(gasto, importe)]}) de los gastos con coste."""
        from app.models.expenses import Expense, ExpenseAllocation
        from app.services.gastos_avanzados import COSTE, importe_por_proyectos
        por_reparto = self.db.query(ExpenseAllocation.expense_id).filter(
            ExpenseAllocation.project_id.in_(self.proyectos or NINGUNO))
        gastos = self.db.query(Expense.id, Expense.project_id, Expense.user_id, Expense.category, Expense.amount,
                               Expense.currency, Expense.expense_date).filter(
            Expense.status.in_(COSTE), Expense.expense_date >= self.desde, Expense.expense_date < self.hasta,
            or_(self._del_ambito(Expense.project_id, Expense.user_id), Expense.id.in_(por_reparto))).all()
        de_proyecto: dict = defaultdict(list)
        if self.proyectos:
            for pid, g, importe in importe_por_proyectos(self.db, gastos, self.proyectos):
                de_proyecto[pid].append((g, importe))
        de_persona: dict = defaultdict(list)
        for g in gastos:
            de_persona[(g.user_id, g.expense_date.year)].append((g, float(g.amount)))
        return de_proyecto, de_persona

    @cached_property
    def _subcontrata(self) -> dict:
        from app.models.enterprise import Subcontractor, SubcontractorTimeLog as T
        if not self.proyectos:
            return {}
        return _agrupar(self.db.query(
            T.project_id.label("proyecto"), T.log_date.label("dia"), Subcontractor.currency.label("moneda"),
            func.sum(T.cost_amount, type_=Float).label("coste")).join(Subcontractor, Subcontractor.id == T.subcontractor_id).filter(
            T.project_id.in_(self.proyectos), T.is_active.isnot(False), T.cost_amount.isnot(None),
            T.log_date >= self.desde, T.log_date < self.hasta).group_by(
            T.project_id, T.log_date, Subcontractor.currency).all(), "proyecto")

    @cached_property
    def _usos_de_ia(self) -> tuple[dict, dict, dict]:
        """(por proyecto, por persona y año, sin proyecto por persona): coste en dólares por día."""
        from app.models.ai_providers import AIUsageLog as A
        dia = func.date(A.created_at)
        ambito = self._del_ambito(A.project_id, A.user_id)
        if self.proyectos:
            ambito = or_(ambito, A.project_id.is_(None))
        filas = self.db.query(A.project_id.label("proyecto"), A.user_id.label("persona"), dia.label("dia"),
                              func.sum(A.cost_usd, type_=Float).label("coste")).filter(
            A.created_at >= _instante(self.desde), A.created_at < _instante(self.hasta), A.cost_usd != 0,
            ambito).group_by(A.project_id, A.user_id, dia).all()
        return (_agrupar(filas, "proyecto"), _agrupar(filas, "persona", lambda f: _dia(f.dia).year),
                _agrupar((f for f in filas if not f.proyecto), "persona"))

    def usos_sin_proyecto(self, moneda: str) -> dict:
        """{(persona, mes): [(día, importe en `moneda`)]} del uso de IA que no indicó proyecto."""
        if moneda not in self._sin_proyecto:
            salida: dict = defaultdict(list)
            for persona, usos in self._usos_de_ia[2].items():
                for f in usos:
                    dia = _dia(f.dia)
                    salida[(persona, _mes(dia))].append((dia, self.convertir(f.coste, "USD", moneda, dia)))
            self._sin_proyecto[moneda] = salida
        return self._sin_proyecto[moneda]

    @cached_property
    def _horas_de_persona(self) -> dict:
        """{(persona, desde): horas del mes de `desde` a partir de ese día}, de quien usó la IA sin indicar proyecto:
        los meses enteros (`desde` es día 1) y los que algún presupuesto de proyecto empieza a medias."""
        from app.models.imputation import Imputation as I
        gente = I.user_id.in_(list(self._usos_de_ia[2]) or NINGUNO)
        anio, mes = func.extract("year", I.date), func.extract("month", I.date)
        salida = {(uid, date(int(a), int(m), 1)): float(h or 0) for uid, a, m, h in self.db.query(
            I.user_id, anio, mes, func.sum(I.hours)).filter(
            gente, I.date >= self.desde, I.date < self.hasta, I.is_active.is_(True)).group_by(I.user_id, anio, mes).all()}
        partidos = {(desde, primer_dia_tras(desde)) for _, desde, _ in self._imputaciones_de_proyecto if desde.day != 1}
        if partidos:
            t = self._tabla("meses_partidos", {"desde": Date, "hasta": Date}, partidos)
            salida.update({(uid, _dia(d)): float(h or 0) for uid, d, h in self.db.query(
                I.user_id, t.c.desde, func.sum(I.hours)).join(
                t, (I.date >= t.c.desde) & (I.date < t.c.hasta)).filter(
                gente, I.is_active.is_(True)).group_by(I.user_id, t.c.desde).all()})
        return salida

    def _precargar_tipos(self) -> None:
        """Los tipos de cambio de las monedas que salen en lo leído, en una consulta y no en una por moneda."""
        if self._con_tipos:
            return
        self._con_tipos = True
        filas = [f for grupo in (self._imputaciones_de_proyecto, self._imputaciones_de_persona, self._subcontrata)
                 for fs in grupo.values() for f in fs]
        gastos = [g for grupo in self._gastos for gs in grupo.values() for g, _ in gs]
        self.tipos_de_cambio.precargar({*(self.moneda(b) for b in self.presupuestos), *(f.moneda for f in filas),
                                        *(g.currency for g in gastos), *(["USD"] if any(self._usos_de_ia) else [])})

    @cached_property
    def _facturas(self) -> dict:
        from app.models.billing_reports import Invoice, InvoiceStatus
        if not self.proyectos:
            return {}
        return _agrupar(self.db.query(Invoice.project_id.label("proyecto"), Invoice.issue_date.label("dia"),
                                      Invoice.subtotal.label("importe")).filter(
            Invoice.project_id.in_(self.proyectos),
            Invoice.status.in_([InvoiceStatus.sent, InvoiceStatus.paid, InvoiceStatus.overdue]),
            Invoice.issue_date >= self.desde, Invoice.issue_date < self.hasta).all(), "proyecto")

    @cached_property
    def alm(self):
        """Licencias, contratos y renting por mes (`alm_costes.PorMesYPartida`): todos, o solo los de los proyectos."""
        from app.services.alm_costes import PorMesYPartida
        solo_proyectos = all(b.ambito in DE_PROYECTO for b in self.presupuestos)
        return PorMesYPartida(self.db, self.proyectos if solo_proyectos else None)

    def _por_origen(self, modelo, *condiciones) -> dict:
        if not self.origenes:
            return {}
        return _agrupar(self.db.query(modelo).filter(modelo.origen_id.in_(self.origenes), *condiciones).all(), "origen_id")

    @cached_property
    def _pedidos(self) -> dict:
        return self._por_origen(BudgetCommitment)

    @cached_property
    def _cierres(self) -> dict:
        return self._por_origen(BudgetClose)

    @cached_property
    def _notas(self) -> dict:
        return self._por_origen(BudgetVarianceNote)

    @cached_property
    def _traspasos(self) -> dict:
        ids = [b.id for b in self.presupuestos if b.id]
        return dict(self.db.query(BudgetTransfer.budget_id, func.count(BudgetTransfer.id)).filter(
            BudgetTransfer.budget_id.in_(ids or NINGUNO), BudgetTransfer.estado == "pendiente"
        ).group_by(BudgetTransfer.budget_id).all())

    # ── Lo de cada presupuesto ────────────────────────────────────────────────

    def pedidos(self, b: Budget, estado: str) -> list:
        return [c for c in self._pedidos.get(_origen(b), ()) if c.estado == estado]

    def cierres(self, b: Budget) -> dict[str, dict[str, float]]:
        """{mes cerrado: {tipo: importe congelado}}."""
        return {c.mes: json.loads(c.real or "{}") for c in self._cierres.get(_origen(b), ())}

    def notas(self, b: Budget, mes: str) -> dict:
        """{tipo: explicación de su desviación} de un mes."""
        return {n.tipo: n for n in self._notas.get(_origen(b), ()) if n.mes == mes}

    def traspasos_pendientes(self, b: Budget) -> int:
        return self._traspasos.get(b.id, 0)

    def tipo_de_gasto(self, org, categoria: str) -> str:
        """El tipo de partida en el que cuenta una categoría de gasto (`BUDGET_EXPENSE_TYPE_MAP`)."""
        validos = self.tipos_validos(org)
        mapa = {k.strip(): v.strip() for k, v in (par.split(":", 1) for par in
                self._ajuste("BUDGET_EXPENSE_TYPE_MAP", org).split(",") if ":" in par)}
        t = mapa.get(categoria)
        return t if t in validos else ("otros" if "otros" in validos else categoria)

    def real(self, b: Budget) -> dict[str, dict[str, float]]:
        """{mes: {tipo: importe}}: ver la cabecera del módulo."""
        if not (b.periodo_desde and b.periodo_hasta) or (b.ambito in DE_PROYECTO and not b.project_id):
            return {}       # un proyecto previsto sin vincular no tiene real todavía
        with self.tipos_de_cambio:
            self._precargar_tipos()
            suma = _Suma(self, b)
            suma.personal()
            suma.gastos()
            suma.subcontrata()
            suma.ia()
            suma.herramientas()
            suma.pedidos_facturados()
        real = {mes: {t: round(v, 2) for t, v in por_tipo.items()} for mes, por_tipo in suma.real.items()}
        real.update(self.cierres(b))
        return real

    def ingresos(self, b: Budget) -> dict[str, float]:
        """{mes: ingreso} de las facturas emitidas del proyecto (base imponible, sin anuladas ni borradores)."""
        if b.ambito not in DE_PROYECTO or not b.project_id or not b.periodo_desde:
            return {}
        hasta = primer_dia_tras(b.periodo_hasta)
        salida: dict[str, float] = {}
        for f in self._facturas.get(b.project_id, ()):
            if b.periodo_desde <= f.dia < hasta:
                salida[_mes(f.dia)] = round(salida.get(_mes(f.dia), 0.0) + float(f.importe or 0), 2)
        return salida


class _Suma:
    """El acumulador del real de UN presupuesto sobre las lecturas del lote."""

    def __init__(self, lote: RealEnLote, b: Budget):
        self.lote, self.b = lote, b
        self.proyecto = lote.proyecto(b)
        self.personas = lote.usuarios(b) or []
        self.desde, self.hasta = b.periodo_desde, primer_dia_tras(b.periodo_hasta)
        self.moneda = lote.moneda(b)
        self.validos = lote.tipos_validos(b.organization_id)
        self.real: dict[str, dict[str, float]] = {}

    def _sumar(self, mes: str, tipo: str, importe) -> None:
        fila = self.real.setdefault(mes, {})
        fila[tipo] = fila.get(tipo, 0.0) + float(importe)

    def _convertir(self, importe, de: Optional[str], fecha: Optional[date]) -> float:
        return self.lote.convertir(importe, de, self.moneda, fecha)

    def _mias(self, de_proyecto: dict, de_persona: dict) -> list:
        """Las filas del proyecto o, en un departamento o área, las de sus personas en los años del presupuesto."""
        if self.proyecto:
            return de_proyecto.get(self.proyecto, [])
        anios = range(self.desde.year, self.hasta.year + 1)
        return [f for u in self.personas for a in anios for f in de_persona.get((u, a), ())]

    def _dentro(self, dia: date) -> bool:
        return self.desde <= dia < self.hasta

    @cached_property
    def _imputaciones(self) -> list[tuple]:
        """[(fila, día o None, mes)] de las imputaciones del ámbito dentro del periodo."""
        if self.proyecto:
            filas = self.lote._imputaciones_de_proyecto.get((self.proyecto, self.desde, self.moneda), ())
        else:
            filas = self._mias({}, self.lote._imputaciones_de_persona)
        salida = []
        for f in filas:
            dia, anio, mes = _dia(f.dia), int(f.anio), int(f.mes)
            if (dia or date(anio, mes, 1)) < self.hasta and (
                    dia >= self.desde if dia else (anio, mes) >= (self.desde.year, self.desde.month)):
                salida.append((f, dia, f"{anio}-{mes:02d}"))
        return salida

    def personal(self) -> None:
        if "personal" in self.validos:
            for f, dia, mes in self._imputaciones:
                self._sumar(mes, "personal", self._convertir(f.coste or 0, f.moneda, dia))

    def gastos(self) -> None:
        tipos: dict = {}
        for g, importe in self._mias(*self.lote._gastos):
            if self._dentro(g.expense_date):
                cat = str(getattr(g.category, "value", g.category))
                if cat not in tipos:
                    tipos[cat] = self.lote.tipo_de_gasto(self.b.organization_id, cat)
                self._sumar(_mes(g.expense_date), tipos[cat], self._convertir(importe, g.currency, g.expense_date))

    def subcontrata(self) -> None:
        if not self.proyecto:
            return
        tipo = self.lote.tipo_de_gasto(self.b.organization_id, "subcontract")
        for f in self.lote._subcontrata.get(self.proyecto, ()):
            if self._dentro(f.dia):
                self._sumar(_mes(f.dia), tipo, self._convertir(f.coste, f.moneda, f.dia))

    def ia(self) -> None:
        org = self.b.organization_id
        tipo = self.lote._ajuste("BUDGET_AI_LINE_TYPE", org)
        if tipo not in self.validos:
            return
        de_proyecto, de_persona, sin_proyecto = self.lote._usos_de_ia
        for f in self._mias(de_proyecto, de_persona):
            dia = _dia(f.dia)
            if self._dentro(dia):
                self._sumar(_mes(dia), tipo, self._convertir(f.coste, "USD", dia))
        if self.proyecto and sin_proyecto and self.lote._ajuste("BUDGET_AI_UNATTRIBUTED_RULE", org) == "horas":
            self._ia_sin_proyecto(tipo)

    def _ia_sin_proyecto(self, tipo: str) -> None:
        """El uso sin proyecto de la gente del proyecto, en proporción a las horas del mes que le dedicó."""
        usos = self.lote.usos_sin_proyecto(self.moneda)
        mias: dict = defaultdict(float)     # {(persona, mes): horas en el proyecto}
        for f, _, mes in self._imputaciones:
            if (f.persona, mes) in usos:
                mias[(f.persona, mes)] += float(f.horas or 0)
        for (persona, mes), horas in mias.items():
            desde = max(date(int(mes[:4]), int(mes[5:]), 1), self.desde)
            todas = self.lote._horas_de_persona.get((persona, desde))
            if horas and todas:
                self._sumar(mes, tipo, horas / todas * sum(v for d, v in usos[(persona, mes)] if d >= desde))

    def herramientas(self) -> None:
        """PENDIENTE 77: lo pagado por licencias y contratos de ALM del ámbito en los meses ya pasados."""
        from app.services.budgets_service import _mes_actual
        pasados = [m for m in meses_de(self.b) if m < _mes_actual()]
        defecto = self.lote._ajuste("BUDGET_ALM_LINE_TYPE", self.b.organization_id)
        defecto = defecto if defecto in self.validos else "otros"
        centros = [] if self.proyecto else self.lote.centros_de_coste(self.b)
        if not pasados or not (self.proyecto or centros):
            return
        for mes, por_tipo in self.lote.alm.de(pasados, project_id=self.proyecto, cost_center_ids=centros,
                                              moneda=self.b.currency, partida_por_defecto=defecto).items():
            for tipo, importe in por_tipo.items():
                self._sumar(mes, tipo if tipo in self.validos else defecto, importe)

    def pedidos_facturados(self) -> None:
        for c in self.lote.pedidos(self.b, "facturado"):
            if c.fecha_factura:
                self._sumar(_mes(c.fecha_factura), c.tipo,
                            c.importe_facturado if c.importe_facturado is not None else c.importe)


def por_lotes(db: Session, presupuestos: Iterable[Budget]) -> Iterable[tuple[Budget, RealEnLote]]:
    """Cada presupuesto con su lote, uno por empresa: las lecturas no crecen con los presupuestos ni con los años."""
    grupos: dict = defaultdict(list)
    for b in presupuestos:
        grupos[b.organization_id].append(b)
    for grupo in grupos.values():
        lote = RealEnLote(db, grupo)
        for b in grupo:
            yield b, lote
