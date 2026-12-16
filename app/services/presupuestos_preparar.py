"""Presupuestos: preparar a fondo (revisión 2026-11).

El presupuesto es la base de las áreas y de los proyectos. Aquí vive lo que
hace falta para prepararlo bien; `budgets_service` lo usa al guardar partidas,
enviar y enseñar la ficha.

**Cómo se calcula una partida** (por meses dentro de su periodo, y si tiene
`mes_desde`/`mes_hasta`, sólo entre ellos), según los campos que traiga:

1. **Conductor**: `unidades × precio_unitario` con su `recurrencia`
   (única: el primer mes; mensual; trimestral: cada tres meses desde el primero;
   anual: cada doce).
2. **Persona por coste cargado**: `user_id` + `dedicacion_pct` (sin horas):
   cada mes, el coste anual de la estructura de costes **vigente ese mes**
   (`user_cost_profiles`, así las subidas con fecha entran solas) / 12 × % de
   dedicación.
3. **Vacante**: `salario_anual` (+ `pais` y `fecha_alta`): desde el mes de alta,
   salario × (1 + cargas del país en `country_employer_costs`) / 12 × % de
   dedicación (100 % si no se da).
4. **Horas × coste/hora** (persona o perfil), repartido por igual.
5. **Importe**, repartido por igual o como se teclee mes a mes.

La **inflación** de los supuestos (`supuestos.inflacion_pct`) sube cada año del
periodo después del primero los modos 1, 3, 4 y 5 repartido por igual; el modo
2 no, porque la estructura de costes ya trae sus subidas.

**Ingresos**: una partida con `sentido = "ingreso"` y tipo de
`BUDGET_REVENUE_TYPES` se calcula igual (horas facturables × tarifa como
conductor, o importe) y da el margen previsto.

**CAPEX**: `naturaleza = "capex"` con `vida_meses`; el plan guarda el pago (el
mes en que se compra) y la ficha enseña además la amortización mensual.

**Jerarquía**: área > departamento > proyecto. `padre_id` es el origen del
presupuesto que consume; un área o un departamento puede tener `techo`, y la
suma de sus hijos no debe pasarlo (`BUDGET_CEILING_POLICY`: avisar o bloquear).
"""
from __future__ import annotations

import json
from datetime import date
from typing import Callable, Optional

from sqlalchemy.orm import Session

from app.core import timeutil
from app.models.mfa import Budget, BudgetCampaign, BudgetLine, BudgetTemplate
from app.core.codigos_de_error import error
from app.services.textos_de_salida import texto

NIVEL = {"area": 0, "departamento": 1, "proyecto": 2, "proyecto_previsto": 2}
RECURRENCIAS = ("unica", "mensual", "trimestral", "anual")
# Estados de la version de presupuesto (`Budget.estado`; ronda 2 auditoria
# 2026-11-22, §6: antes cadenas sueltas aqui y en `presupuestos_seguir`).
BORRADOR, ENVIADO, APROBADO, RECHAZADO = "borrador", "enviado", "aprobado", "rechazado"
ACTIVOS = (BORRADOR, ENVIADO, APROBADO)   # versiones que cuentan contra el techo del padre


def _aj(db: Session, clave: str, org) -> str:
    from app.services.settings_service import get_runtime_str
    return str(get_runtime_str(db, clave, org) or "")


def _csv(db: Session, clave: str, org) -> list[str]:
    return [x.strip() for x in _aj(db, clave, org).split(",") if x.strip()]


def tipos_de_ingreso(db: Session, org) -> list[str]:
    return _csv(db, "BUDGET_REVENUE_TYPES", org)


def supuestos(b: Budget) -> dict:
    try:
        return json.loads(b.supuestos or "{}") or {}
    except ValueError:
        return {}


# ── Meses ─────────────────────────────────────────────────────────────────────

def meses_del_periodo(desde: date, hasta: date) -> list[str]:
    salida, y, m = [], desde.year, desde.month
    while (y, m) <= (hasta.year, hasta.month):
        salida.append(f"{y}-{m:02d}")
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return salida


def repartir_por_igual(importe: float, meses: list[str]) -> dict[str, float]:
    """Partes iguales en céntimos; el redondeo va al último mes para que sumen exacto."""
    if not meses:
        return {}
    cada = round(importe / len(meses), 2)
    salida = {m: cada for m in meses}
    salida[meses[-1]] = round(importe - cada * (len(meses) - 1), 2)
    return salida


def meses_de(b: Budget) -> list[str]:
    return meses_del_periodo(b.periodo_desde, b.periodo_hasta) if b.periodo_desde and b.periodo_hasta else []


def rango_de_la_partida(b: Budget, l: BudgetLine) -> list[str]:
    meses = meses_de(b)
    if l.mes_desde:
        meses = [m for m in meses if m >= l.mes_desde]
    if l.mes_hasta:
        meses = [m for m in meses if m <= l.mes_hasta]
    return meses


def _factor_inflacion(b: Budget, mes: str) -> float:
    pct = float(supuestos(b).get("inflacion_pct") or 0)
    anios = int(mes[:4]) - b.periodo_desde.year
    return (1 + pct / 100) ** max(anios, 0)


def _repartir(importe: float, meses: list[str]) -> dict[str, float]:
    return repartir_por_igual(importe, meses)


# ── Coste de personas ─────────────────────────────────────────────────────────

def coste_mensual_de_persona(db: Session, user_id: str, mes: str) -> Optional[float]:
    """Coste anual cargado / 12 del perfil de costes vigente el primer día del mes."""
    from sqlalchemy import or_

    from app.models.user_cost import UserCostProfile
    dia = date(int(mes[:4]), int(mes[5:7]), 1)
    p = (db.query(UserCostProfile)
         .filter(UserCostProfile.user_id == user_id, UserCostProfile.is_active.isnot(False),
                 UserCostProfile.valid_from <= dia,
                 or_(UserCostProfile.valid_to.is_(None), UserCostProfile.valid_to >= dia))
         .order_by(UserCostProfile.valid_from.desc()).first())
    return round(float(p.total_annual_cost) / 12, 2) if p else None


def cargas_del_pais(db: Session, org, pais: Optional[str]) -> float:
    from sqlalchemy import or_

    from app.models.user_cost import CountryEmployerCost
    if not pais:
        raise error(400, "vacante_sin_pais")
    fila = (db.query(CountryEmployerCost)
            .filter(CountryEmployerCost.country_code == pais.upper(), CountryEmployerCost.is_active.isnot(False),
                    or_(CountryEmployerCost.organization_id == org, CountryEmployerCost.organization_id.is_(None)))
            .order_by(CountryEmployerCost.organization_id.is_(None)).first())
    if fila is None:
        raise error(400, "sin_cargas_sociales", pais=pais.upper())
    return float(fila.employer_cost_pct)


# ── Cálculo de una partida ────────────────────────────────────────────────────

def _tipo_del_mes(db: Session, b: Budget, l: BudgetLine, mes: str, cache: dict) -> float:
    """PENDIENTE 77: el precio en otra moneda (`l.moneda`) se convierte con el tipo del primer día de su mes."""
    moneda = (b.currency or "").upper()
    de = (l.moneda or moneda).upper()
    if not moneda or de == moneda:
        return 1.0
    from app.services.profitability_service import get_fx_rate
    return get_fx_rate(db, de, moneda, date.fromisoformat(f"{mes}-01"), _cache=cache)


def _meses_por_unidades(db: Session, b: Budget, l: BudgetLine, rango: list[str]) -> dict[str, float]:
    """Unidades × precio (en su moneda, al tipo de cada mes), una vez o cada mes, trimestre o año desde el
    primer mes, con inflación."""
    paso = {"unica": None, "mensual": 1, "trimestral": 3, "anual": 12}[l.recurrencia or "unica"]
    cuando = [rango[0]] if paso is None else rango[::paso]
    if l.moneda and not (len(str(l.moneda)) == 3 and str(l.moneda).isalpha()):
        raise error(400, "valor_no_valido", detail=f"Moneda no válida: {l.moneda}", valor=l.moneda)
    l.moneda = str(l.moneda).upper() if l.moneda else None
    cache: dict = {}
    return {m: round(float(l.unidades) * float(l.precio_unitario) * _factor_inflacion(b, m)
                     * _tipo_del_mes(db, b, l, m, cache), 2) for m in cuando}


def _meses_por_persona(db: Session, l: BudgetLine, rango: list[str], ded: float) -> dict[str, float]:
    """Coste mensual de la persona (su perfil de costes de cada mes) × dedicación."""
    meses: dict[str, float] = {}
    for m in rango:
        coste = coste_mensual_de_persona(db, l.user_id, m)
        if coste is None:
            raise error(400, "persona_sin_estructura_de_coste", fecha=m)
        meses[m] = round(coste * ded, 2)
    return meses


def _meses_por_salario(db: Session, b: Budget, l: BudgetLine, rango: list[str], ded: float) -> dict[str, float]:
    """Vacante: salario anual con las cargas de su país / 12 × dedicación, desde su alta, con inflación."""
    cargas = cargas_del_pais(db, b.organization_id, l.pais)
    alta = f"{l.fecha_alta.year}-{l.fecha_alta.month:02d}" if l.fecha_alta else rango[0]
    mensual = float(l.salario_anual) * (1 + cargas) / 12 * ded
    return {m: round(mensual * _factor_inflacion(b, m), 2) for m in rango if m >= alta}


def _meses_por_horas(b: Budget, l: BudgetLine, rango: list[str]) -> dict[str, float]:
    """Horas × coste/hora repartido por igual, con inflación."""
    if l.coste_hora is None:
        raise error(400, "horas_sin_coste")
    base = _repartir(round(float(l.horas) * float(l.coste_hora), 2), rango)
    return {m: round(v * _factor_inflacion(b, m), 2) for m, v in base.items()}


def _meses_tecleados(rango: list[str], meses_tecleados: dict) -> dict[str, float]:
    """El reparto tecleado mes a mes (todos dentro del rango; sin los ceros)."""
    fuera = set(meses_tecleados) - set(rango)
    if fuera:
        raise error(400, "meses_fuera_de_periodo", meses=', '.join(sorted(fuera)))
    return {k: round(float(v), 2) for k, v in meses_tecleados.items() if float(v)}


def _meses_por_importe(b: Budget, l: BudgetLine, rango: list[str]) -> dict[str, float]:
    """Importe (cero o positivo) repartido por igual, con inflación."""
    if l.importe is None or float(l.importe) < 0:
        raise error(400, "importe_negativo", detail="El importe tiene que ser cero o positivo")
    base = _repartir(float(l.importe), rango)
    return {m: round(v * _factor_inflacion(b, m), 2) for m, v in base.items()}


def _meses_segun_modo(db: Session, b: Budget, l: BudgetLine, rango: list[str], ded: float,
                      meses_tecleados: Optional[dict]) -> dict[str, float]:
    """El reparto mensual según el modo de la partida (el primero que aplique, ver cabecera)."""
    if l.unidades is not None and l.precio_unitario is not None:
        return _meses_por_unidades(db, b, l, rango)
    if l.user_id and l.dedicacion_pct is not None and l.horas is None:
        return _meses_por_persona(db, l, rango, ded)
    if l.salario_anual is not None:
        return _meses_por_salario(db, b, l, rango, ded)
    if l.horas is not None:
        return _meses_por_horas(b, l, rango)
    if meses_tecleados:
        return _meses_tecleados(rango, meses_tecleados)
    return _meses_por_importe(b, l, rango)


def calcular(db: Session, b: Budget, l: BudgetLine, meses_tecleados: Optional[dict] = None) -> None:
    """Rellena `l.meses` e `l.importe` según el modo de la partida (ver cabecera)."""
    rango = rango_de_la_partida(b, l)
    if not rango:
        raise error(400, "partida_fuera_de_periodo")
    if l.recurrencia and l.recurrencia not in RECURRENCIAS:
        raise error(400, "valor_no_valido", detail=f"Recurrencia no válida: {l.recurrencia}", valor=l.recurrencia)
    ded = (float(l.dedicacion_pct) / 100) if l.dedicacion_pct is not None else 1.0
    if l.dedicacion_pct is not None and not 0 < float(l.dedicacion_pct) <= 100:
        raise error(400, "dedicacion_fuera_de_rango")
    meses = _meses_segun_modo(db, b, l, rango, ded, meses_tecleados)
    l.meses = json.dumps({k: v for k, v in meses.items() if v})
    l.importe = round(sum(meses.values()), 2)


def amortizacion(b: Budget) -> dict[str, float]:
    """Cuota mensual de las partidas CAPEX dentro del periodo: cada pago, entre su vida."""
    salida: dict[str, float] = {}
    periodo = meses_de(b)
    for l in b.lines:
        if l.naturaleza != "capex" or l.sentido != "gasto" or not l.vida_meses:
            continue
        for mes_pago, importe in json.loads(l.meses or "{}").items():
            cuota = float(importe) / int(l.vida_meses)
            i = periodo.index(mes_pago) if mes_pago in periodo else None
            if i is None:
                continue
            for m in periodo[i:i + int(l.vida_meses)]:
                salida[m] = round(salida.get(m, 0.0) + cuota, 2)
    return salida


# ── Jerarquía y techo ─────────────────────────────────────────────────────────

def _ultima(db: Session, origen: str) -> Optional[Budget]:
    return (db.query(Budget).filter((Budget.origen_id == origen) | (Budget.id == origen))
            .order_by(Budget.version.desc()).first())


def ultimas(db: Session, origenes: list) -> dict:
    """{origen: (id, nombre, ámbito) de su última versión}, en una consulta."""
    origenes = {o for o in origenes if o}
    if not origenes:
        return {}
    salida: dict = {}
    for f in db.query(Budget.id, Budget.origen_id, Budget.name, Budget.ambito, Budget.version).filter(
            Budget.origen_id.in_(origenes) | Budget.id.in_(origenes)).order_by(Budget.version).all():
        for clave in {f.origen_id, f.id} & origenes:
            salida[clave] = f
    return salida


def total_de_gasto(b: Budget) -> float:
    return round(sum(l.importe for l in b.lines if l.sentido != "ingreso"), 2)


def total_de_ingreso(b: Budget) -> float:
    return round(sum(l.importe for l in b.lines if l.sentido == "ingreso"), 2)


def hijos(db: Session, b: Budget) -> list[Budget]:
    """La última versión de cada presupuesto que consume de éste (activos)."""
    origen = b.origen_id or b.id
    salida = {}
    for h in db.query(Budget).filter(Budget.padre_id == origen).all():
        clave = h.origen_id or h.id
        if clave not in salida or h.version > salida[clave].version:
            salida[clave] = h
    return [h for h in salida.values() if h.estado in ACTIVOS]


def estado_del_techo(db: Session, b: Budget) -> Optional[dict]:
    if b.techo is None:
        return None
    consumido = round(sum(total_de_gasto(h) for h in hijos(db, b)), 2)
    return {"techo": b.techo, "consumido_por_hijos": consumido, "disponible": round(b.techo - consumido, 2),
            "excedido": consumido > b.techo + 0.005}


def consolidado(db: Session, b: Budget, _visto: Optional[set] = None) -> float:
    """Plan de gasto propio más el de todos sus hijos (y los hijos de éstos)."""
    visto = _visto if _visto is not None else set()
    if b.id in visto:
        return 0.0
    visto.add(b.id)
    return round(total_de_gasto(b) + sum(consolidado(db, h, visto) for h in hijos(db, b)), 2)


def padre_por_defecto(db: Session, d: dict) -> Optional[str]:
    """Departamento → el de su área; proyecto → el de su departamento (o el de su área)."""
    from app.models.project import Project
    from app.models.settings import Department
    year = d["periodo_desde"].year

    def vigente(ambito, **filtro):
        q = db.query(Budget).filter(Budget.ambito == ambito, Budget.year == year, Budget.escenario == "base",
                                    Budget.estado.in_(ACTIVOS))
        for k, v in filtro.items():
            q = q.filter(getattr(Budget, k) == v)
        b = q.order_by(Budget.version.desc()).first()
        return (b.origen_id or b.id) if b else None

    if d["ambito"] == "departamento" and d.get("department"):
        dep = db.query(Department).filter(Department.name == d["department"]).first()
        return vigente("area", area_id=dep.area_id) if dep and dep.area_id else None
    if d["ambito"] in ("proyecto", "proyecto_previsto"):
        nombre_dep = d.get("department")
        if not nombre_dep and d.get("project_id"):
            nombre_dep = db.query(Project.department).filter(Project.id == d["project_id"]).scalar()
        if not nombre_dep:
            return None
        padre = vigente("departamento", department=nombre_dep)
        if padre:
            return padre
        dep = db.query(Department).filter(Department.name == nombre_dep).first()
        return vigente("area", area_id=dep.area_id) if dep and dep.area_id else None
    return None


def validar_padre(db: Session, ambito: str, padre_id: Optional[str]) -> None:
    if not padre_id:
        return
    padre = _ultima(db, padre_id)
    if padre is None:
        raise error(400, "no_encontrado", detail="El presupuesto padre no existe", que="presupuesto")
    if NIVEL[padre.ambito] >= NIVEL[ambito]:
        raise error(400, "presupuesto_padre_nivel")


def comprobar_techo_del_padre(db: Session, b: Budget) -> Optional[str]:
    """Aviso (o 409 con BUDGET_CEILING_POLICY = bloquear) si el padre se pasa de su techo."""
    if not b.padre_id:
        return None
    padre = _ultima(db, b.padre_id)
    estado = estado_del_techo(db, padre) if padre else None
    if not estado or not estado["excedido"]:
        return None
    aviso = texto("presupuesto.supera_techo", padre=padre.name, consumido=estado["consumido_por_hijos"], techo=estado["techo"])
    if _aj(db, "BUDGET_CEILING_POLICY", b.organization_id).strip().lower() == "bloquear":
        raise error(409, "presupuesto_supera_techo", detail=aviso, padre=padre.name,
                    consumido=estado["consumido_por_hijos"], techo=estado["techo"])
    return aviso


# ── Justificación ─────────────────────────────────────────────────────────────

def exigir_justificaciones(db: Session, b: Budget) -> None:
    minimo = float(_aj(db, "BUDGET_JUSTIFICATION_MIN_AMOUNT", b.organization_id) or 0)
    if minimo <= 0:
        return
    faltan = [l.descripcion for l in b.lines if l.importe >= minimo and not (l.justificacion or "").strip()]
    if faltan:
        raise error(400, "partidas_sin_justificacion", umbral=minimo, partidas=', '.join(faltan[:5]))


# ── Copiar, plantillas y escenarios ───────────────────────────────────────────

_CAMPOS_DE_PARTIDA = ("tipo", "descripcion", "sentido", "naturaleza", "vida_meses", "user_id", "perfil", "horas",
                      "coste_hora", "unidades", "precio_unitario", "recurrencia", "dedicacion_pct", "pais",
                      "salario_anual", "justificacion", "moneda")


def partida_como_dict(l: BudgetLine) -> dict:
    d = {k: getattr(l, k) for k in _CAMPOS_DE_PARTIDA}
    d["importe"] = l.importe
    d["fecha_alta"] = l.fecha_alta.isoformat() if l.fecha_alta else None
    return d


def nueva_partida(db: Session, b: Budget, datos: dict, meses: Optional[dict] = None) -> BudgetLine:
    l = BudgetLine(organization_id=b.organization_id, budget_id=b.id, tipo=datos.get("tipo"),
                   descripcion=datos.get("descripcion") or "", importe=datos.get("importe") or 0)
    for k in _CAMPOS_DE_PARTIDA:
        if k in datos and datos[k] not in ("", None):
            setattr(l, k, datos[k])
    if datos.get("fecha_alta"):
        l.fecha_alta = date.fromisoformat(str(datos["fecha_alta"])[:10])
    b.lines.append(l)
    calcular(db, b, l, meses)
    return l


def _es_tecleada(l: BudgetLine) -> bool:
    """La partida se tecleó mes a mes (no tiene unidades, salario, horas ni persona con dedicación)."""
    return (l.unidades is None and l.salario_anual is None and l.horas is None
            and not (l.user_id and l.dedicacion_pct))


def _copiar_plan(db: Session, destino: Budget, origen: Budget, factor: float, periodo: set) -> None:
    """Las partidas del origen ajustadas un %: las calculadas se recalculan; las tecleadas
    mes a mes pasan al mismo mes del año del destino (las que caen fuera, no)."""
    for l in origen.lines:
        d = partida_como_dict(l)
        for k in ("importe", "precio_unitario", "salario_anual", "coste_hora"):
            if d.get(k) is not None:
                d[k] = round(float(d[k]) * factor, 2)
        if _es_tecleada(l):
            _copiar_tecleada(db, destino, origen, l, d, factor, periodo)
        else:
            nueva_partida(db, destino, d)


def _copiar_tecleada(db: Session, destino: Budget, origen: Budget, l: BudgetLine, d: dict, factor: float,
                     periodo: set) -> None:
    """Sus meses, ajustados, al mismo mes del año del destino (los que caen fuera, no)."""
    desplaza = destino.periodo_desde.year - origen.periodo_desde.year
    meses = {f"{int(m[:4]) + desplaza}-{m[5:]}": round(float(v) * factor, 2)
             for m, v in json.loads(l.meses or "{}").items()}
    meses = {m: v for m, v in meses.items() if m in periodo}
    if meses:
        d["importe"] = round(sum(meses.values()), 2)
        nueva_partida(db, destino, d, meses)


def _copiar_real(db: Session, destino: Budget, origen: Budget, factor: float, periodo: set,
                 real_mensual: Callable[[Session, Budget], dict[str, dict[str, float]]]) -> None:
    """Una partida por tipo con lo gastado de verdad en el origen, en el mismo mes del
    año del destino y ajustado un %."""
    desplaza = destino.periodo_desde.year - origen.periodo_desde.year
    por_tipo: dict[str, dict[str, float]] = {}
    for mes, tipos in real_mensual(db, origen).items():
        nuevo = f"{int(mes[:4]) + desplaza}-{mes[5:]}"
        if nuevo not in periodo:
            continue
        for t, v in tipos.items():
            por_tipo.setdefault(t, {})[nuevo] = round(float(v) * factor, 2)
    for t, meses in por_tipo.items():
        if sum(meses.values()):
            nueva_partida(db, destino, {"tipo": t, "descripcion": f"{t} (real de {origen.year})",
                                        "importe": round(sum(meses.values()), 2)}, meses)


def copiar_de_otro(db: Session, destino: Budget, origen: Budget, base: str, ajuste_pct: float,
                   real_mensual: Callable[[Session, Budget], dict[str, dict[str, float]]]) -> None:
    """Partidas a partir de otro presupuesto (p. ej. el del año anterior).

    `base = "plan"`: sus partidas, con el mismo modo de cálculo, ajustado un %.
    `base = "real"`: una partida por tipo con lo gastado de verdad, mes a mes
    (el mismo mes del año siguiente), ajustado un %. `real_mensual` lo pasa
    `budgets_service` (su `_real_mensual`): importarlo de alli cerraba un ciclo.
    """
    factor = 1 + float(ajuste_pct or 0) / 100
    periodo = set(meses_de(destino))
    if base == "plan":
        _copiar_plan(db, destino, origen, factor, periodo)
    elif base == "real":
        _copiar_real(db, destino, origen, factor, periodo, real_mensual)
    else:
        raise error(400, "base_plan_o_real", detail="base es «plan» o «real»")


def aplicar_plantilla(db: Session, b: Budget, plantilla: BudgetTemplate) -> None:
    for d in json.loads(plantilla.partidas or "[]"):
        nueva_partida(db, b, d)


def comparar(db: Session, ids: list[str]) -> dict:
    """Plan de gasto, ingreso y margen de varios presupuestos (versiones o escenarios), por tipo y mes."""
    salida = []
    for bid in ids:
        b = db.query(Budget).filter(Budget.id == bid).first()
        if b is None:
            raise error(404, "no_encontrado", detail=f"Presupuesto {bid} no encontrado", que="presupuesto")
        por_tipo: dict[str, float] = {}
        por_mes: dict[str, float] = {}
        for l in b.lines:
            if l.sentido == "ingreso":
                continue
            por_tipo[l.tipo] = round(por_tipo.get(l.tipo, 0) + l.importe, 2)
            for m, v in json.loads(l.meses or "{}").items():
                por_mes[m] = round(por_mes.get(m, 0) + float(v), 2)
        gasto, ingreso = total_de_gasto(b), total_de_ingreso(b)
        salida.append({"id": b.id, "name": b.name, "version": b.version, "escenario": b.escenario, "estado": b.estado,
                       "gasto": gasto, "ingreso": ingreso, "margen": round(ingreso - gasto, 2),
                       "por_tipo": por_tipo, "por_mes": por_mes, "supuestos": supuestos(b)})
    return {"presupuestos": salida}


# ── Campaña ───────────────────────────────────────────────────────────────────

def recordar_campana(db: Session) -> int:
    """Avisa a los responsables de presupuestos sin enviar cuando la fecha límite se acerca."""
    from app.services.notifications import notify_user
    from app.services.textos_de_salida import aviso_de
    hoy = timeutil.today()
    avisos = 0
    for c in db.query(BudgetCampaign).filter(BudgetCampaign.abierta.is_(True)).all():
        dias = (c.fecha_limite - hoy).days
        margen = int(_aj(db, "BUDGET_CAMPAIGN_REMINDER_DAYS", c.organization_id) or 0)
        if dias < 0 or dias > margen:
            continue
        ultimas: dict[str, Budget] = {}
        for b in db.query(Budget).filter(Budget.campana_id == c.id).all():
            clave = b.origen_id or b.id
            if clave not in ultimas or b.version > ultimas[clave].version:
                ultimas[clave] = b
        for b in ultimas.values():
            if b.estado not in (BORRADOR, RECHAZADO):
                continue
            quien = b.responsable_id or b.created_by
            if quien and notify_user(db, quien, "budget_warning", resource="budgets", resource_id=b.id,
                                     action_url=f"/budgets?id={b.id}",
                                     **aviso_de(db, quien, "presupuestos.campana_sin_enviar.titulo",
                                                "presupuestos.campana_sin_enviar.cuerpo", nombre=b.name,
                                                campana=c.nombre, fecha=c.fecha_limite.isoformat(), dias=dias)):
                avisos += 1
    db.commit()
    return avisos
