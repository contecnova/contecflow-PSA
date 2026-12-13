"""Presupuestos: partidas por meses, real calculado, versiones y aprobación (revisión 2026-11).

Un presupuesto es de un **proyecto**, de un **proyecto previsto** (todavía no
existe: se vincula cuando se crea), de un **departamento** o de un **área**
(varios departamentos). Su plan son sus **partidas** —personal (persona o
perfil × horas × coste/hora), licencias, subcontratación… (`BUDGET_LINE_TYPES`)—
repartidas por meses dentro de su periodo.

El **real se calcula**, no se teclea:
- personal: el coste de las imputaciones del ámbito en el mes (lo que guardó
  la imputación; si no, horas × la tarifa de entonces; si no, la de la persona);
- el resto: los gastos aprobados o reembolsados del ámbito, cada uno en el
  tipo de partida de su categoría (`BUDGET_EXPENSE_TYPE_MAP`); en un proyecto
  cuenta la parte del reparto entre proyectos.

**Versiones**: una reprevisión copia el presupuesto con `version` + 1; al
aprobarse, la versión aprobada anterior queda `sustituido`.

**Aprobación**: enviar abre una solicitud en la bandeja si hay flujo para
`budget`; la decisión se aplica aquí. Sin flujo, aprueban los roles de
`BUDGET_APPROVER_ROLES` desde la propia pantalla.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Optional

from app.core import timeutil
from sqlalchemy.orm import Session, joinedload

from app.models.mfa import Budget, BudgetLine
from app.services import presupuestos_preparar as prep
from app.services.presupuestos_preparar import meses_del_periodo, repartir_por_igual  # noqa: F401  (viven alli: rompe el ciclo)
from app.services.audit import audit_log
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error

AMBITOS = ("proyecto", "proyecto_previsto", "departamento", "area")
EDITABLE = ("borrador", "rechazado")


# ── Ajustes ───────────────────────────────────────────────────────────────────

def _aj(db: Session, clave: str, org) -> str:
    from app.services.settings_service import get_runtime_str
    return str(get_runtime_str(db, clave, org) or "")


def _csv(db: Session, clave: str, org) -> list[str]:
    return [x.strip() for x in _aj(db, clave, org).split(",") if x.strip()]


def tipos(db: Session, org) -> list[str]:
    return _csv(db, "BUDGET_LINE_TYPES", org)


def _rol(u) -> str:
    return str(getattr(u.role, "value", u.role))


def puede_gestionar(db: Session, u) -> bool:
    return _rol(u) in _csv(db, "BUDGET_MANAGER_ROLES", u.organization_id)


def puede_aprobar(db: Session, u) -> bool:
    return _rol(u) in _csv(db, "BUDGET_APPROVER_ROLES", u.organization_id)


def _exigir_gestor(db: Session, u) -> None:
    if not puede_gestionar(db, u):
        raise error(403, "presupuestos_rol_no_gestiona", detail="Tu rol no gestiona presupuestos (lo decide BUDGET_MANAGER_ROLES en Admin)")


# ── Meses ─────────────────────────────────────────────────────────────────────

def _primero(d) -> date:
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return date(d.year, d.month, 1)


def _mes_actual() -> str:
    hoy = timeutil.today()
    return f"{hoy.year}-{hoy.month:02d}"


# ── Lectura ───────────────────────────────────────────────────────────────────

def _cargar(db: Session, budget_id: str) -> Budget:
    b = db.query(Budget).options(joinedload(Budget.lines)).filter(Budget.id == budget_id).first()
    if b is None:
        raise error(404, "no_encontrado", detail="Presupuesto no encontrado", que="presupuesto")
    return b


def _linea_dict(l: BudgetLine) -> dict:
    return {**prep.partida_como_dict(l), "id": l.id, "user_name": l.user.full_name if l.user else None,
            "mes_desde": l.mes_desde, "mes_hasta": l.mes_hasta, "meses": json.loads(l.meses or "{}")}


def _plan_mensual(b: Budget, sentido: str = "gasto") -> dict[str, dict[str, float]]:
    plan: dict[str, dict[str, float]] = {}
    for l in b.lines:
        if (l.sentido or "gasto") != sentido:
            continue
        for mes, imp in json.loads(l.meses or "{}").items():
            plan.setdefault(mes, {})
            plan[mes][l.tipo] = round(plan[mes].get(l.tipo, 0.0) + float(imp), 2)
    return plan


def _usuarios_del_ambito(db: Session, b: Budget) -> Optional[list[str]]:
    from app.models.user import User
    if b.ambito == "departamento":
        departamentos = [b.department] if b.department else []
    elif b.ambito == "area":
        from app.models.settings import Department
        if b.area_id:
            departamentos = [n for (n,) in db.query(Department.name).filter(Department.area_id == b.area_id).all()]
        else:   # presupuestos de área anteriores a las áreas de verdad
            departamentos = [d.strip() for d in (b.area or "").split(",") if d.strip()]
    else:
        return None
    if not departamentos:
        return []
    return [uid for (uid,) in db.query(User.id).filter(User.department.in_(departamentos)).all()]


def _primer_dia_tras(fin: date) -> date:
    """El día 1 del mes siguiente al de ``fin`` (límite exclusivo del periodo)."""
    return date(fin.year + (fin.month == 12), 1 if fin.month == 12 else fin.month + 1, 1)


def _imputaciones_del_ambito(db: Session, desde: date, hasta: date, proyecto: Optional[str],
                            usuarios: Optional[list]) -> tuple[list, dict, dict]:
    """``(imputaciones, {uid: tarifa}, {uid: moneda})`` del periodo: las del proyecto o
    las de las personas del ámbito.

    M1 (auditoría 22-11-2026): solo imputaciones activas; tarifa y moneda de
    las personas que imputaron, en UNA consulta (antes la tabla de personas
    entera, dos veces); y sin el `hasattr(User, "currency")` que, si la columna
    cambiaba de nombre, dejaba de convertir en silencio."""
    from app.models.imputation import Imputation
    from app.models.user import User
    q = db.query(Imputation).filter(Imputation.date >= desde, Imputation.date < hasta,
                                    Imputation.is_active.is_(True))
    q = q.filter(Imputation.project_id == proyecto) if proyecto else q.filter(Imputation.user_id.in_(usuarios or [""]))
    imputaciones = q.all()
    uids = {i.user_id for i in imputaciones if i.user_id}
    personas = ({uid: (tarifa, cur) for uid, tarifa, cur in db.query(User.id, User.hourly_rate, User.currency)
                 .filter(User.id.in_(uids)).all()} if uids else {})
    return imputaciones, {uid: v[0] for uid, v in personas.items()}, {uid: v[1] for uid, v in personas.items()}


def _sumar_personal(imputaciones: list, tarifas: dict, moneda_de: dict, tipo: str, sumar, convertir) -> None:
    """Coste de cada imputación (el suyo o horas × tarifa) en el tipo de personal."""
    for i in imputaciones:
        coste = (float(i.cost_amount) if i.cost_amount is not None
                 else float(i.hours or 0) * float(i.hourly_rate_snapshot or tarifas.get(i.user_id) or 0))
        sumar(i.date, tipo, convertir(coste, moneda_de.get(i.user_id), i.date))


def _mapa_de_categorias(db: Session, organization_id) -> dict:
    """``BUDGET_EXPENSE_TYPE_MAP``: ``{categoría de gasto: tipo de partida}``."""
    mapa = {}
    for par in _csv(db, "BUDGET_EXPENSE_TYPE_MAP", organization_id):
        if ":" in par:
            k, v = par.split(":", 1)
            mapa[k.strip()] = v.strip()
    return mapa


def _gastos_del_ambito(db: Session, desde: date, hasta: date, proyecto: Optional[str],
                       usuarios: Optional[list]) -> list:
    """``[(gasto, importe)]`` con coste del periodo: los del proyecto (con su parte de los
    repartidos) o los de las personas del ámbito."""
    from app.models.expenses import Expense
    from app.services.gastos_avanzados import COSTE, importe_por_proyecto
    gq = db.query(Expense).filter(Expense.status.in_(COSTE), Expense.expense_date >= desde, Expense.expense_date < hasta)
    if not proyecto:
        return [(g, float(g.amount)) for g in gq.filter(Expense.user_id.in_(usuarios or [""])).all()]
    from sqlalchemy import or_

    from app.models.expenses import ExpenseAllocation
    por_reparto = db.query(ExpenseAllocation.expense_id).filter(ExpenseAllocation.project_id == proyecto)
    return importe_por_proyecto(db, gq.filter(or_(Expense.project_id == proyecto,
                                                  Expense.id.in_(por_reparto))).all(), proyecto)


def _sumar_subcontrata(db: Session, b: Budget, proyecto: str, desde: date, hasta: date, sumar, convertir) -> None:
    """El coste de las horas de subcontrata en el proyecto, en el tipo de la categoría «subcontract»."""
    from app.models.enterprise import Subcontractor, SubcontractorTimeLog
    from app.services.presupuestos_seguir import tipo_de_gasto
    tipo_sub = tipo_de_gasto(db, b.organization_id, "subcontract")
    for log, cur in db.query(SubcontractorTimeLog, Subcontractor.currency).join(
            Subcontractor, Subcontractor.id == SubcontractorTimeLog.subcontractor_id).filter(
            SubcontractorTimeLog.project_id == proyecto, SubcontractorTimeLog.is_active.isnot(False),
            SubcontractorTimeLog.cost_amount.isnot(None),
            SubcontractorTimeLog.log_date >= desde, SubcontractorTimeLog.log_date < hasta).all():
        sumar(log.log_date, tipo_sub, convertir(log.cost_amount, cur, log.log_date))


def _sumar_ia_y_herramientas(db: Session, b: Budget, proyecto, usuarios, desde: date, hasta: date, real: dict,
                             sumar, convertir, tipos_validos: set) -> None:
    """PENDIENTE 77: el uso de IA del ámbito y lo pagado por ALM en los meses pasados (`presupuestos_ia`)."""
    from app.services import presupuestos_ia as ia
    from app.services.presupuestos_seguir import _centros_de_coste

    def sumar_mes(mes, tipo, importe):
        real.setdefault(mes, {})
        real[mes][tipo] = real[mes].get(tipo, 0.0) + float(importe)

    ia.sumar_real(db, b, proyecto, usuarios, desde, hasta, sumar, convertir, tipos_validos)
    centros = [] if proyecto else _centros_de_coste(db, b)
    ia.sumar_alm_pasado(db, b, proyecto, centros, meses_del_periodo(b.periodo_desde, b.periodo_hasta),
                        sumar_mes, tipos_validos)


def _real_mensual(db: Session, b: Budget) -> dict[str, dict[str, float]]:
    """{mes: {tipo: importe}} calculado de imputaciones y gastos del ámbito."""
    if not (b.periodo_desde and b.periodo_hasta):
        return {}
    proyecto = b.project_id if b.ambito in ("proyecto", "proyecto_previsto") else None
    usuarios = _usuarios_del_ambito(db, b)
    if b.ambito in ("proyecto", "proyecto_previsto") and not proyecto:
        return {}       # un proyecto previsto sin vincular no tiene real todavía
    desde = b.periodo_desde
    hasta = _primer_dia_tras(b.periodo_hasta)
    real: dict[str, dict[str, float]] = {}

    # Revisión 2026-11: cada importe en la moneda del presupuesto, con el tipo de su fecha
    # (la del usuario para las horas, la del gasto, la de la subcontrata), como la rentabilidad.
    from app.services.profitability_service import get_fx_rate
    from app.services.settings_service.por_empresa import moneda_de_empresa
    moneda = (b.currency or moneda_de_empresa(db, registro=b)).upper()
    cache: dict = {}

    def convertir(importe, de, fecha) -> float:
        de = (de or moneda).upper()
        return float(importe) * (get_fx_rate(db, de, moneda, fecha, _cache=cache) if de != moneda else 1.0)

    def sumar(fecha, tipo, importe):
        mes = f"{fecha.year}-{fecha.month:02d}"
        real.setdefault(mes, {})
        # M1: se acumula sin redondear y se redondea una vez al final (antes,
        # un redondeo por partida que se iba sumando).
        real[mes][tipo] = real[mes].get(tipo, 0.0) + float(importe)

    # Personal: imputaciones.
    imputaciones, tarifas, moneda_de = _imputaciones_del_ambito(db, desde, hasta, proyecto, usuarios)
    tipos_validos = set(tipos(db, b.organization_id))
    if "personal" in tipos_validos:
        _sumar_personal(imputaciones, tarifas, moneda_de, "personal", sumar, convertir)
    # El resto: gastos por su categoría.
    mapa = _mapa_de_categorias(db, b.organization_id)
    for g, importe in _gastos_del_ambito(db, desde, hasta, proyecto, usuarios):
        cat = str(getattr(g.category, "value", g.category))
        tipo = mapa.get(cat) if mapa.get(cat) in tipos_validos else ("otros" if "otros" in tipos_validos else cat)
        sumar(g.expense_date, tipo, convertir(importe, g.currency, g.expense_date))
    if proyecto:
        _sumar_subcontrata(db, b, proyecto, desde, hasta, sumar, convertir)
    _sumar_ia_y_herramientas(db, b, proyecto, usuarios, desde, hasta, real, sumar, convertir, tipos_validos)
    # Pedidos facturados: real en el mes de su factura. Y un mes cerrado vale lo que se congeló.
    from app.services.presupuestos_seguir import cierres, real_de_pedidos
    for mes, por_tipo in real_de_pedidos(db, b).items():
        for tipo, importe in por_tipo.items():
            real.setdefault(mes, {})
            real[mes][tipo] = round(real[mes].get(tipo, 0.0) + importe, 2)
    real = {mes: {t: round(v, 2) for t, v in por_tipo.items()} for mes, por_tipo in real.items()}
    real.update(cierres(db, b))
    return real


def _real_ingresos(db: Session, b: Budget) -> dict[str, float]:
    """{mes: ingreso} de las facturas emitidas del proyecto (base imponible, sin anuladas ni borradores)."""
    from app.models.billing_reports import Invoice, InvoiceStatus
    if b.ambito not in ("proyecto", "proyecto_previsto") or not b.project_id or not b.periodo_desde:
        return {}
    hasta = _primer_dia_tras(b.periodo_hasta)
    salida: dict[str, float] = {}
    for f in db.query(Invoice).filter(Invoice.project_id == b.project_id,
                                      Invoice.status.in_([InvoiceStatus.sent, InvoiceStatus.paid, InvoiceStatus.overdue]),
                                      Invoice.issue_date >= b.periodo_desde, Invoice.issue_date < hasta).all():
        mes = f"{f.issue_date.year}-{f.issue_date.month:02d}"
        salida[mes] = round(salida.get(mes, 0.0) + float(f.subtotal or 0), 2)
    return salida


def _por_tipo(db: Session, b: Budget, plan: dict, real: dict, prev: dict) -> list[dict]:
    """Plan, real, desviación, previsión al cierre y semáforo (consumido sobre el plan, umbral
    `presupuesto`) de cada tipo de partida (PENDIENTE 77: el semáforo y la previsión por tipo)."""
    from app.core.umbrales import cortes, tono_con
    aviso, critico = cortes("presupuesto", db, b.organization_id)
    salida = []
    for t in sorted({t for d in list(plan.values()) + list(real.values()) for t in d}):
        p = round(sum(d.get(t, 0) for d in plan.values()), 2)
        r = round(sum(d.get(t, 0) for d in real.values()), 2)
        f = round(sum(d.get(t, 0) for d in prev.values()), 2)
        consumo = round(r / p * 100, 1) if p else None
        tono = tono_con("presupuesto", consumo, aviso, critico) if p else ("danger" if r else None)
        if p and f > p and tono == "success":
            tono = "warning"        # aún dentro, pero la previsión al cierre pasa del plan
        salida.append({"tipo": t, "plan": p, "real": r, "desviacion": round(r - p, 2),
                       "desviacion_pct": round((r - p) / p * 100, 1) if p else None,
                       "prevision": f, "consumo_pct": consumo, "semaforo": tono})
    return salida


def informe(db: Session, b: Budget, con_desglose: bool = False) -> dict:
    """Plan contra real por mes y por tipo, desviación y previsión al cierre; ingresos y margen.
    `con_desglose`: además, el detalle de IA y herramientas (solo la ficha)."""
    plan, real = _plan_mensual(b), _real_mensual(db, b)
    plan_ing = {m: round(sum(t.values()), 2) for m, t in _plan_mensual(b, "ingreso").items()}
    real_ing = _real_ingresos(db, b)
    amort = prep.amortizacion(b)
    meses = meses_del_periodo(b.periodo_desde, b.periodo_hasta) if b.periodo_desde and b.periodo_hasta else []
    actual = _mes_actual()
    # Una sola previsión al cierre, la del seguimiento: real de lo pasado o cerrado, el mes en
    # curso por lo menos lo previsto, y el resto según el método de reprevisión de cada tipo.
    from app.models.mfa import BudgetClose
    from app.services.presupuestos_seguir import metodos_por_defecto, origen, prevision_por_mes
    cerrados = {c for (c,) in db.query(BudgetClose.mes).filter(BudgetClose.origen_id == origen(b)).all()} if b.id else set()
    prev = prevision_por_mes(b, meses, plan, real, cerrados, metodos_por_defecto(db, b.organization_id))
    prevision = sum(sum(v.values()) for v in prev.values())
    filas = []
    for m in meses:
        p, r = round(sum(plan.get(m, {}).values()), 2), round(sum(real.get(m, {}).values()), 2)
        cerrado = m < actual
        filas.append({"mes": m, "plan": p, "real": r, "desviacion": round(r - p, 2), "cerrado": cerrado,
                      "en_curso": m == actual, "ingreso_plan": plan_ing.get(m, 0.0),
                      "ingreso_real": real_ing.get(m, 0.0), "amortizacion": amort.get(m, 0.0)})
    por_tipo = _por_tipo(db, b, plan, real, prev)
    total_plan = round(sum(f["plan"] for f in filas), 2)
    total_real = round(sum(f["real"] for f in filas), 2)
    plan_a_hoy = round(sum(f["plan"] for f in filas if f["mes"] <= actual), 2)
    salida = {"meses": filas, "por_tipo": por_tipo, "total_plan": total_plan, "total_real": total_real,
            "plan_hasta_hoy": plan_a_hoy, "desviacion_hasta_hoy": round(total_real - plan_a_hoy, 2),
            "prevision_cierre": round(prevision, 2),
            "ingreso_plan": round(sum(plan_ing.values()), 2), "ingreso_real": round(sum(real_ing.values()), 2),
            "margen_plan": round(sum(plan_ing.values()) - total_plan, 2),
            "margen_real": round(sum(real_ing.values()) - total_real, 2),
            "opex_plan": round(sum(l.importe for l in b.lines if l.sentido != "ingreso" and l.naturaleza != "capex"), 2),
            "capex_plan": round(sum(l.importe for l in b.lines if l.sentido != "ingreso" and l.naturaleza == "capex"), 2),
            "amortizacion_total": round(sum(amort.values()), 2),
            "sin_real": b.ambito == "proyecto_previsto" and not b.project_id}
    if con_desglose:
        from app.services.presupuestos_ia import desglose
        salida["ia_y_herramientas"] = desglose(db, b, meses, plan, real)
    return salida


def _nombres(b: Budget) -> dict:
    """Los nombres que enseña la pantalla: área, presupuesto padre, responsable y campaña."""
    from sqlalchemy.orm import object_session

    from app.models.mfa import BudgetCampaign
    from app.models.settings import Area
    from app.models.user import User
    db = object_session(b)
    if db is None:
        return {}
    padre = prep._ultima(db, b.padre_id) if b.padre_id else None
    return {
        "area_name": db.query(Area.name).filter(Area.id == b.area_id).scalar() if b.area_id else None,
        "padre_name": padre.name if padre else None, "padre_ambito": padre.ambito if padre else None,
        "padre_ficha_id": padre.id if padre else None,
        "responsable_name": db.query(User.full_name).filter(User.id == b.responsable_id).scalar() if b.responsable_id else None,
        "campana_name": db.query(BudgetCampaign.nombre).filter(BudgetCampaign.id == b.campana_id).scalar() if b.campana_id else None,
    }


def _cabecera(b: Budget) -> dict:
    return {"id": b.id, "name": b.name, "year": b.year, "ambito": b.ambito, "department": b.department,
            "area": b.area, "project_id": b.project_id, "project_name": b.project.name if b.project else None,
            "cliente_id": b.cliente_id, "tipo_proyecto": b.tipo_proyecto,
            "periodo_desde": b.periodo_desde.isoformat() if b.periodo_desde else None,
            "periodo_hasta": b.periodo_hasta.isoformat() if b.periodo_hasta else None,
            "currency": b.currency, "notes": b.notes, "version": b.version, "origen_id": b.origen_id or b.id,
            "estado": b.estado, "motivo_rechazo": b.motivo_rechazo,
            "approved_at": b.approved_at.isoformat() if b.approved_at else None,
            "area_id": b.area_id, "padre_id": b.padre_id, "techo": b.techo, "responsable_id": b.responsable_id,
            "campana_id": b.campana_id, "escenario": b.escenario, "supuestos": prep.supuestos(b),
            "total_plan": prep.total_de_gasto(b), "total_ingreso": prep.total_de_ingreso(b), **_nombres(b)}


def detalle(db: Session, u, budget_id: str) -> dict:
    from app.services.approval_engine import fuentes
    b = _cargar(db, budget_id)
    versiones = (db.query(Budget).filter(Budget.origen_id == (b.origen_id or b.id))
                 .order_by(Budget.version).all())
    hijos = prep.hijos(db, b)
    return {**_cabecera(b), "lineas": [_linea_dict(l) for l in b.lines], "informe": informe(db, b, con_desglose=True),
            "versiones": [{"id": v.id, "version": v.version, "estado": v.estado,
                           "total_plan": prep.total_de_gasto(v)} for v in versiones],
            "hijos": [{"id": h.id, "name": h.name, "ambito": h.ambito, "estado": h.estado, "version": h.version,
                       "total_plan": prep.total_de_gasto(h)} for h in hijos],
            "techo_estado": prep.estado_del_techo(db, b),
            "consolidado_plan": prep.consolidado(db, b) if hijos else None,
            "aviso_techo_del_padre": _aviso_del_padre(db, b),
            "tipos_ingreso": prep.tipos_de_ingreso(db, b.organization_id),
            "aprobacion_en_bandeja": fuentes.estado(db, "budget", b.id),
            "puedo_editar": puede_gestionar(db, u) and b.estado in EDITABLE,
            "puedo_aprobar": puede_aprobar(db, u) and b.estado == "enviado",
            "tipos": tipos(db, b.organization_id),
            **_seguir(db, u, b)}


def _seguir(db: Session, u, b: Budget) -> dict:
    """Lo del seguimiento a fondo, sólo en un presupuesto aprobado."""
    from app.services import presupuestos_seguir as seg
    if b.estado != "aprobado":
        return {"seguir": None, "pedidos": [], "traspasos": []}
    return {"seguir": seg.seguimiento(db, b), "pedidos": seg.listar_pedidos(db, b),
            "traspasos": seg.listar_traspasos(db, b), "mes_actual": seg.mes_actual(),
            "puedo_gestionar": puede_gestionar(db, u), "puedo_decidir_traspasos": puede_aprobar(db, u)}


def _vigentes(db: Session, year=None, ambito=None, *, aprobada_primero: bool = False) -> list[Budget]:
    """Una versión por presupuesto: la última, o —para los totales— la aprobada si la hay."""
    q = db.query(Budget).options(joinedload(Budget.lines))
    if year:
        q = q.filter(Budget.year == year)
    if ambito:
        q = q.filter(Budget.ambito == ambito)
    elegidos: dict[str, Budget] = {}
    for b in q.all():
        clave = b.origen_id or b.id
        actual = elegidos.get(clave)
        if actual is None:
            elegidos[clave] = b
        elif aprobada_primero and (b.estado == "aprobado") != (actual.estado == "aprobado"):
            if b.estado == "aprobado":
                elegidos[clave] = b
        elif b.version > actual.version:
            elegidos[clave] = b
    return list(elegidos.values())


def listar(db: Session, u, *, year: Optional[int] = None, ambito: Optional[str] = None,
           estado: Optional[str] = None, aprobada_primero: bool = False) -> list[dict]:
    """La última versión de cada presupuesto, con su plan, su real y la desviación."""
    ultimos = {b.id: b for b in _vigentes(db, year, ambito, aprobada_primero=aprobada_primero)}
    salida = []
    for b in sorted(ultimos.values(), key=lambda x: (-(x.year or 0), x.name)):
        if estado and b.estado != estado:
            continue
        inf = informe(db, b)
        salida.append({**_cabecera(b), "total_real": inf["total_real"], "plan_hasta_hoy": inf["plan_hasta_hoy"],
                       "desviacion_hasta_hoy": inf["desviacion_hasta_hoy"], "prevision_cierre": inf["prevision_cierre"]})
    return salida


def resumen(db: Session, u, year: Optional[int] = None) -> dict:
    """Totales del ejercicio sobre la última versión aprobada (o la vigente si ninguna lo está)."""
    yr = year or timeutil.today().year
    lista = listar(db, u, year=yr, aprobada_primero=True)
    por_mes: dict[str, dict] = {}
    for item in lista:
        for f in informe(db, _cargar(db, item["id"]))["meses"]:
            if not f["mes"].startswith(str(yr)):
                continue
            d = por_mes.setdefault(f["mes"], {"mes": f["mes"], "plan": 0.0, "real": 0.0})
            d["plan"] = round(d["plan"] + f["plan"], 2)
            d["real"] = round(d["real"] + f["real"], 2)
    return {"year": yr, "presupuestos": len(lista),
            "aprobados": sum(1 for x in lista if x["estado"] == "aprobado"),
            "total_plan": round(sum(x["total_plan"] for x in lista), 2),
            "total_real": round(sum(x["total_real"] for x in lista), 2),
            "plan_hasta_hoy": round(sum(x["plan_hasta_hoy"] for x in lista), 2),
            "prevision_cierre": round(sum(x["prevision_cierre"] for x in lista), 2),
            "por_mes": [por_mes[m] for m in sorted(por_mes)]}


# ── Alta y cabecera ───────────────────────────────────────────────────────────

_CABECERA = ("name", "ambito", "department", "area", "project_id", "cliente_id", "tipo_proyecto",
             "periodo_desde", "periodo_hasta", "currency", "notes", "area_id", "padre_id", "techo",
             "responsable_id", "campana_id", "escenario", "supuestos")


def _aviso_del_padre(db: Session, b: Budget) -> Optional[str]:
    try:
        return prep.comprobar_techo_del_padre(db, b)
    except ErrorDeDominio as e:      # con «bloquear» también se avisa en la ficha
        return str(e.detail)


def _validar_cabecera(db: Session, u, d: dict) -> None:
    from app.services.project_service import get_project_scoped_or_404
    if d.get("ambito") not in AMBITOS:
        raise error(400, "valor_no_valido", detail=f"Ámbito no válido: {d.get('ambito')}", valor=d.get('ambito'))
    if d["ambito"] == "proyecto":
        if not d.get("project_id"):
            raise error(400, "elige_proyecto")
        get_project_scoped_or_404(db, d["project_id"], u)
    if d["ambito"] == "departamento" and not d.get("department"):
        raise error(400, "elige_departamento")
    if d["ambito"] == "area" and not d.get("area_id"):
        raise error(400, "elige_area")
    if d.get("techo") is not None and d["ambito"] not in ("area", "departamento"):
        raise error(400, "presupuesto_techo_solo_area_o_departamento")
    if d.get("techo") is not None and float(d["techo"]) < 0:
        raise error(400, "presupuesto_techo_negativo")
    prep.validar_padre(db, d["ambito"], d.get("padre_id"))
    if not (d.get("periodo_desde") and d.get("periodo_hasta")):
        raise error(400, "indica_periodo")
    if _primero(d["periodo_hasta"]) < _primero(d["periodo_desde"]):
        raise error(400, "fecha_fin_anterior_a_inicio", detail="El periodo acaba antes de empezar")


def crear(db: Session, u, datos: dict) -> dict:
    """Alta de un presupuesto. Puede empezar vacío, de una plantilla (`plantilla_id`)
    o de otro presupuesto (`copiar_de`, con `base` plan|real y `ajuste_pct`)."""
    from app.models.mfa import BudgetTemplate
    _exigir_gestor(db, u)
    d = {k: datos.get(k) for k in _CABECERA if datos.get(k) not in (None, "")}
    if isinstance(d.get("supuestos"), dict):
        d["supuestos"] = json.dumps(d["supuestos"])
    _validar_cabecera(db, u, d)
    d["periodo_desde"], d["periodo_hasta"] = _primero(d["periodo_desde"]), _primero(d["periodo_hasta"])
    if not d.get("name"):
        raise error(400, "nombre_obligatorio")
    if "padre_id" not in d:
        d["padre_id"] = prep.padre_por_defecto(db, d)
    d.setdefault("responsable_id", u.id)
    b = Budget(organization_id=u.organization_id, created_by=u.id, year=d["periodo_desde"].year, total_amount=0,
               estado="borrador", version=1, **d)
    db.add(b)
    db.flush()
    b.origen_id = b.id
    if datos.get("plantilla_id"):
        plantilla = db.query(BudgetTemplate).filter(BudgetTemplate.id == datos["plantilla_id"]).first()
        if plantilla is None:
            raise error(404, "no_encontrado", detail="Plantilla no encontrada", que="plantilla")
        prep.aplicar_plantilla(db, b, plantilla)
    if datos.get("copiar_de"):
        prep.copiar_de_otro(db, b, _cargar(db, datos["copiar_de"]), datos.get("base") or "plan",
                            float(datos.get("ajuste_pct") or 0), _real_mensual)
    audit_log(db, u, "CREATE", "budgets", b.id, b.name,
              new_values={"ambito": b.ambito, "plantilla": datos.get("plantilla_id"), "copia_de": datos.get("copiar_de")})
    db.commit()
    return detalle(db, u, b.id)


def _editable(db: Session, u, b: Budget) -> None:
    _exigir_gestor(db, u)
    if b.estado not in EDITABLE:
        raise error(409, "presupuesto_solo_borrador_o_rechazado")


def editar(db: Session, u, budget_id: str, datos: dict) -> dict:
    b = _cargar(db, budget_id)
    _editable(db, u, b)
    d = {**{k: getattr(b, k) for k in _CABECERA}, **{k: v for k, v in datos.items() if k in _CABECERA}}
    _validar_cabecera(db, u, d)
    antes = {k: str(getattr(b, k)) for k in _CABECERA}
    for k in _CABECERA:
        if k in datos:
            v = datos[k]
            if k == "supuestos":
                v = json.dumps(v or {})
            setattr(b, k, _primero(v) if k.startswith("periodo_") and v else (v if v != "" else None))
    b.year = b.periodo_desde.year
    # Cambiar periodo o supuestos recalcula las partidas calculadas; las
    # tecleadas mes a mes se reparten de nuevo si algún mes queda fuera.
    validos = set(meses_del_periodo(b.periodo_desde, b.periodo_hasta))
    for l in b.lines:
        meses = json.loads(l.meses or "{}")
        calculada = (l.unidades is not None or l.salario_anual is not None or l.horas is not None
                     or (l.user_id and l.dedicacion_pct is not None))
        if calculada or set(meses) - validos:
            prep.calcular(db, b, l)
    audit_log(db, u, "UPDATE", "budgets", b.id, b.name, old_values=antes,
              new_values={k: str(getattr(b, k)) for k in _CABECERA})
    db.commit()
    return detalle(db, u, b.id)


# ── Partidas ──────────────────────────────────────────────────────────────────

_CAMPOS_DE_LINEA = ("tipo", "descripcion", "user_id", "perfil", "horas", "coste_hora", "importe", "sentido",
                    "naturaleza", "vida_meses", "unidades", "precio_unitario", "recurrencia", "mes_desde", "mes_hasta",
                    "dedicacion_pct", "pais", "salario_anual", "justificacion", "moneda")


def _validar_linea(db: Session, b: Budget, l: BudgetLine) -> None:
    """Gasto o ingreso, de un tipo de su sentido, opex o capex (capex con vida en
    meses) y con descripción."""
    if l.sentido not in ("gasto", "ingreso"):
        raise error(400, "partida_gasto_o_ingreso")
    validos = prep.tipos_de_ingreso(db, b.organization_id) if l.sentido == "ingreso" else tipos(db, b.organization_id)
    if l.tipo not in validos:
        clave = "BUDGET_REVENUE_TYPES" if l.sentido == "ingreso" else "BUDGET_LINE_TYPES"
        raise error(400, "partida_tipo_no_valido", tipo=l.tipo, opciones=clave)
    if l.naturaleza not in ("opex", "capex"):
        raise error(400, "partida_naturaleza_no_valida")
    if l.naturaleza == "capex" and not (l.vida_meses and int(l.vida_meses) > 0):
        raise error(400, "partida_capex_sin_vida")
    if not (l.descripcion or "").strip():
        raise error(400, "partida_sin_descripcion")


def _comprobar_reparto(l: BudgetLine, datos: dict, meses: Optional[dict]) -> None:
    """Un reparto mensual tecleado junto con el importe debe sumar ese importe (±0,01)."""
    if not meses:
        return
    suma = round(sum(float(v) for v in meses.values()), 2)
    if l.importe is not None and abs(suma - float(l.importe)) > 0.01 and "importe" in datos:
        raise error(400, "reparto_mensual_no_cuadra", suma=suma, importe=l.importe)


def _preparar_linea(db: Session, b: Budget, l: BudgetLine, datos: dict) -> None:
    from app.models.user import User
    for k in _CAMPOS_DE_LINEA:
        if k in datos:
            setattr(l, k, datos[k] if datos[k] != "" else None)
    if "fecha_alta" in datos:
        l.fecha_alta = date.fromisoformat(str(datos["fecha_alta"])[:10]) if datos["fecha_alta"] else None
    l.sentido = l.sentido or "gasto"
    l.naturaleza = l.naturaleza or "opex"
    _validar_linea(db, b, l)
    if l.horas is not None and l.coste_hora is None and l.user_id:
        l.coste_hora = db.query(User.hourly_rate).filter(User.id == l.user_id).scalar()
    meses = datos.get("meses")
    _comprobar_reparto(l, datos, meses)
    prep.calcular(db, b, l, meses or None)


def crear_linea(db: Session, u, budget_id: str, datos: dict) -> dict:
    b = _cargar(db, budget_id)
    _editable(db, u, b)
    l = BudgetLine(organization_id=b.organization_id, budget_id=b.id, tipo=datos.get("tipo"),
                   descripcion=datos.get("descripcion") or "", importe=datos.get("importe") or 0)
    _preparar_linea(db, b, l, datos)
    db.add(l)
    db.commit()
    return detalle(db, u, b.id)


def editar_linea(db: Session, u, budget_id: str, linea_id: str, datos: dict) -> dict:
    b = _cargar(db, budget_id)
    _editable(db, u, b)
    l = next((x for x in b.lines if x.id == linea_id), None)
    if l is None:
        raise error(404, "no_encontrado", detail="Partida no encontrada", que="partida")
    _preparar_linea(db, b, l, datos)
    db.commit()
    return detalle(db, u, b.id)


def borrar_linea(db: Session, u, budget_id: str, linea_id: str) -> dict:
    b = _cargar(db, budget_id)
    _editable(db, u, b)
    l = next((x for x in b.lines if x.id == linea_id), None)
    if l is None:
        raise error(404, "no_encontrado", detail="Partida no encontrada", que="partida")
    db.delete(l)
    db.commit()
    return detalle(db, u, b.id)


# ── Versiones, aprobación y vínculo ───────────────────────────────────────────

def enviar(db: Session, u, budget_id: str) -> dict:
    from app.services.approval_engine import fuentes
    b = _cargar(db, budget_id)
    _editable(db, u, b)
    if not b.lines:
        raise error(400, "presupuesto_sin_partidas")
    prep.exigir_justificaciones(db, b)
    prep.comprobar_techo_del_padre(db, b)     # con BUDGET_CEILING_POLICY = bloquear, 409
    b.estado, b.motivo_rechazo = "enviado", None
    audit_log(db, u, "SUBMIT", "budgets", b.id, b.name)
    db.commit()
    total = round(sum(l.importe for l in b.lines), 2)
    fuentes.abrir(db, "budget", b.id, f"Presupuesto {b.name} v{b.version} · {total} {b.currency}", u.id,
                  {"amount": total, "category": b.ambito, "project_id": b.project_id})
    return detalle(db, u, b.id)


def decidir(db: Session, u, budget_id: str, aprobado: bool, motivo: Optional[str] = None,
            desde_bandeja: bool = False) -> dict:
    from app.services.approval_engine import fuentes
    b = _cargar(db, budget_id)
    # M1: la decisión bloquea la fila (dos aprobadores a la vez no la deciden
    # dos veces ni sustituyen dos versiones).
    from app.db.session import is_postgres
    if is_postgres():
        db.refresh(b, with_for_update=True)
    if not desde_bandeja and not puede_aprobar(db, u):
        raise error(403, "presupuestos_rol_no_aprueba", detail="Aprobar presupuestos es de los roles de BUDGET_APPROVER_ROLES")
    if b.estado != "enviado":
        raise error(409, "presupuesto_solo_enviado_decidible")
    if not desde_bandeja:
        # Segunda auditoría 2026-11: quien crea el presupuesto no lo decide
        # (SoD). La bandeja ya lo impide con su propio registrador.
        from app.services.approval_engine._base import exigir_que_no_sea_suyo
        exigir_que_no_sea_suyo(db, b.created_by, u, "budget", b.id)
    if aprobado:
        for previa in db.query(Budget).filter(Budget.origen_id == (b.origen_id or b.id), Budget.id != b.id,
                                              Budget.estado == "aprobado").all():
            previa.estado = "sustituido"
        b.estado, b.is_approved = "aprobado", True
        b.approved_by, b.approved_at = u.id, datetime.now(timezone.utc)
    else:
        if not (motivo or "").strip():
            raise error(400, "motivo_de_rechazo_obligatorio")
        b.estado, b.motivo_rechazo = "rechazado", motivo
    if not desde_bandeja:
        fuentes.cerrar(db, "budget", b.id, "approved" if aprobado else "rejected", f"Decidido en Presupuestos por {u.full_name}")
    audit_log(db, u, "APPROVE" if aprobado else "REJECT", "budgets", b.id, b.name,
              new_values={"estado": b.estado, "motivo": motivo})
    db.commit()
    if aprobado:   # el presupuesto aprobado es la base del proyecto
        from app.services.presupuestos_seguir import sincronizar_proyecto
        sincronizar_proyecto(db, b)
    return detalle(db, u, b.id)


def nueva_version(db: Session, u, budget_id: str) -> dict:
    _exigir_gestor(db, u)
    b = _cargar(db, budget_id)
    origen = b.origen_id or b.id
    ultima = max(v for (v,) in db.query(Budget.version).filter(Budget.origen_id == origen).all())
    if db.query(Budget).filter(Budget.origen_id == origen, Budget.estado.in_(("borrador", "enviado"))).first():
        raise error(409, "presupuesto_version_en_curso")
    n = Budget(organization_id=b.organization_id, created_by=u.id, total_amount=0, estado="borrador",
               version=ultima + 1, origen_id=origen, year=b.year, name=b.name, ambito=b.ambito,
               department=b.department, area=b.area, project_id=b.project_id, cliente_id=b.cliente_id,
               tipo_proyecto=b.tipo_proyecto, periodo_desde=b.periodo_desde, periodo_hasta=b.periodo_hasta,
               currency=b.currency, notes=b.notes, area_id=b.area_id, padre_id=b.padre_id, techo=b.techo,
               responsable_id=b.responsable_id, campana_id=b.campana_id, escenario=b.escenario, supuestos=b.supuestos)
    db.add(n)
    db.flush()
    _copiar_partidas(b, n)
    audit_log(db, u, "CREATE", "budgets", n.id, n.name, new_values={"version": n.version, "desde": b.id})
    db.commit()
    return detalle(db, u, n.id)


def _copiar_partidas(desde: Budget, hacia: Budget) -> None:
    columnas = [c.name for c in BudgetLine.__table__.columns if c.name not in ("id", "budget_id", "created_at")]
    for l in desde.lines:
        hacia.lines.append(BudgetLine(**{c: getattr(l, c) for c in columnas}))


def crear_escenario(db: Session, u, budget_id: str, nombre: str, supuestos: Optional[dict] = None) -> dict:
    """Otro escenario (p. ej. optimista) del mismo presupuesto: cadena de versiones propia."""
    _exigir_gestor(db, u)
    b = _cargar(db, budget_id)
    nombre = (nombre or "").strip()
    if not nombre or nombre == b.escenario:
        raise error(400, "escenario_nombre_repetido")
    n = Budget(organization_id=b.organization_id, created_by=u.id, total_amount=0, estado="borrador", version=1,
               year=b.year, name=b.name, ambito=b.ambito, department=b.department, area=b.area,
               project_id=b.project_id, cliente_id=b.cliente_id, tipo_proyecto=b.tipo_proyecto,
               periodo_desde=b.periodo_desde, periodo_hasta=b.periodo_hasta, currency=b.currency, notes=b.notes,
               area_id=b.area_id, padre_id=b.padre_id, techo=b.techo, responsable_id=b.responsable_id,
               campana_id=b.campana_id, escenario=nombre,
               supuestos=json.dumps(supuestos) if supuestos is not None else b.supuestos)
    db.add(n)
    db.flush()
    n.origen_id = n.id
    _copiar_partidas(b, n)
    db.flush()
    if supuestos is not None:       # supuestos distintos: se recalculan las partidas calculadas
        for l in n.lines:
            prep.calcular(db, n, l, json.loads(l.meses or "{}") if l.unidades is None and l.salario_anual is None
                          and l.horas is None and not (l.user_id and l.dedicacion_pct is not None) else None)
    audit_log(db, u, "CREATE", "budgets", n.id, n.name, new_values={"escenario": nombre, "desde": b.id})
    db.commit()
    return detalle(db, u, n.id)


def vincular_proyecto(db: Session, u, budget_id: str, project_id: str) -> dict:
    """Un proyecto previsto ya existe: el presupuesto (todas sus versiones) pasa a ser suyo."""
    from app.services.project_service import get_project_scoped_or_404
    _exigir_gestor(db, u)
    b = _cargar(db, budget_id)
    if b.ambito != "proyecto_previsto":
        raise error(409, "presupuesto_solo_proyecto_previsto")
    get_project_scoped_or_404(db, project_id, u)
    for v in db.query(Budget).filter(Budget.origen_id == (b.origen_id or b.id)).all():
        v.project_id = project_id
    audit_log(db, u, "UPDATE", "budgets", b.id, b.name, new_values={"vinculado_a": project_id})
    db.commit()
    from app.services.presupuestos_seguir import sincronizar_proyecto
    for v in db.query(Budget).filter(Budget.origen_id == (b.origen_id or b.id), Budget.estado == "aprobado").all():
        sincronizar_proyecto(db, v)
    return detalle(db, u, b.id)


def aplicar_desde_bandeja(db: Session, actor, budget_id: str, aprobado: bool, nota: Optional[str]) -> None:
    decidir(db, actor, budget_id, aprobado, nota or "Rechazado en la bandeja de aprobaciones", desde_bandeja=True)


# ── Plantillas y campañas (revisión 2026-11) ──────────────────────────────────

def _plantilla_dict(t) -> dict:
    return {"id": t.id, "nombre": t.nombre, "ambito": t.ambito, "tipo_proyecto": t.tipo_proyecto,
            "partidas": json.loads(t.partidas or "[]")}


def listar_plantillas(db: Session, u) -> list[dict]:
    from app.models.mfa import BudgetTemplate
    return [_plantilla_dict(t) for t in db.query(BudgetTemplate).order_by(BudgetTemplate.nombre).all()]


def guardar_plantilla(db: Session, u, datos: dict, plantilla_id: Optional[str] = None) -> dict:
    """Plantilla nueva o editada; con `desde_presupuesto` copia sus partidas."""
    from app.models.mfa import BudgetTemplate
    _exigir_gestor(db, u)
    if plantilla_id:
        t = db.query(BudgetTemplate).filter(BudgetTemplate.id == plantilla_id).first()
        if t is None:
            raise error(404, "no_encontrado", detail="Plantilla no encontrada", que="plantilla")
    else:
        t = BudgetTemplate(organization_id=u.organization_id, created_by=u.id, nombre="")
        db.add(t)
    for k in ("nombre", "ambito", "tipo_proyecto"):
        if k in datos:
            setattr(t, k, datos[k] or None)
    _partidas_de_la_plantilla(db, u, t, datos)
    if not plantilla_id:
        t.partidas = json.dumps(_con_partidas_por_defecto(db, u.organization_id, json.loads(t.partidas or "[]")))
    if not (t.nombre or "").strip():
        raise error(400, "nombre_obligatorio", detail="Ponle un nombre a la plantilla")
    db.flush()
    audit_log(db, u, "UPDATE" if plantilla_id else "CREATE", "budget_templates", t.id, t.nombre,
              new_values={"partidas": len(json.loads(t.partidas or "[]"))})
    db.commit()
    return _plantilla_dict(t)


def _partidas_de_la_plantilla(db: Session, u, t, datos: dict) -> None:
    """Las partidas de la plantilla: las de un presupuesto (`desde_presupuesto`) o las enviadas, validadas."""
    if datos.get("desde_presupuesto"):
        b = _cargar(db, datos["desde_presupuesto"])
        t.partidas = json.dumps([prep.partida_como_dict(l) for l in b.lines])
    elif "partidas" in datos:
        validos = set(tipos(db, u.organization_id)) | set(prep.tipos_de_ingreso(db, u.organization_id))
        for p in datos["partidas"] or []:
            if p.get("tipo") not in validos or not (p.get("descripcion") or "").strip():
                raise error(400, "plantilla_partida_incompleta")
        t.partidas = json.dumps(datos["partidas"] or [])


def _con_partidas_por_defecto(db: Session, org, partidas: list) -> list:
    """PENDIENTE 77: una plantilla nueva trae siempre las partidas de `BUDGET_TEMPLATE_DEFAULT_TYPES`
    (de serie, IA y herramientas) que no tenga, a cero, con su nombre en el idioma de la empresa."""
    from app.services.formato_regional import idioma_de_salida
    from app.services.textos_de_salida import texto
    validos = set(tipos(db, org))
    presentes = {p.get("tipo") for p in partidas}
    idioma = idioma_de_salida(db, org_id=org)
    nuevas = [{"tipo": t, "descripcion": texto(f"presupuesto.partida_{t}", idioma) if t in ("ia", "herramientas") else t,
               "importe": 0, "sentido": "gasto", "naturaleza": "opex"}
              for t in _csv(db, "BUDGET_TEMPLATE_DEFAULT_TYPES", org) if t in validos and t not in presentes]
    return partidas + nuevas


def borrar_plantilla(db: Session, u, plantilla_id: str) -> dict:
    from app.models.mfa import BudgetTemplate
    _exigir_gestor(db, u)
    t = db.query(BudgetTemplate).filter(BudgetTemplate.id == plantilla_id).first()
    if t is None:
        raise error(404, "no_encontrado", detail="Plantilla no encontrada", que="plantilla")
    db.delete(t)
    db.commit()
    return {"ok": True}


def _campana_dict(db: Session, c) -> dict:
    ultimas: dict[str, Budget] = {}
    for b in db.query(Budget).filter(Budget.campana_id == c.id).all():
        clave = b.origen_id or b.id
        if clave not in ultimas or b.version > ultimas[clave].version:
            ultimas[clave] = b
    por_estado: dict[str, int] = {}
    for b in ultimas.values():
        por_estado[b.estado] = por_estado.get(b.estado, 0) + 1
    return {"id": c.id, "nombre": c.nombre, "year": c.year, "fecha_limite": c.fecha_limite.isoformat(),
            "abierta": c.abierta, "instrucciones": c.instrucciones,
            "dias_restantes": (c.fecha_limite - timeutil.today()).days,
            "presupuestos": len(ultimas), "por_estado": por_estado}


def listar_campanas(db: Session, u) -> list[dict]:
    from app.models.mfa import BudgetCampaign
    return [_campana_dict(db, c) for c in db.query(BudgetCampaign).order_by(BudgetCampaign.year.desc()).all()]


def guardar_campana(db: Session, u, datos: dict, campana_id: Optional[str] = None) -> dict:
    from app.models.mfa import BudgetCampaign
    if not puede_aprobar(db, u):
        raise error(403, "presupuestos_rol_no_aprueba", detail="Abrir y cerrar campañas es de los roles de BUDGET_APPROVER_ROLES")
    if campana_id:
        c = db.query(BudgetCampaign).filter(BudgetCampaign.id == campana_id).first()
        if c is None:
            raise error(404, "no_encontrado", detail="Campaña no encontrada", que="campana")
    else:
        c = BudgetCampaign(organization_id=u.organization_id, abierta=True)
        db.add(c)
    for k in ("nombre", "year", "instrucciones", "abierta"):
        if k in datos:
            setattr(c, k, datos[k])
    if "fecha_limite" in datos and datos["fecha_limite"]:
        c.fecha_limite = date.fromisoformat(str(datos["fecha_limite"])[:10])
    if not (c.nombre and c.year and c.fecha_limite):
        raise error(400, "campana_campos_obligatorios")
    db.commit()
    return _campana_dict(db, c)
