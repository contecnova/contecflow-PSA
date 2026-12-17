"""Coste de licencias y hardware por titular y día (licencias y hardware, fase 3 — 16-11-2026).

Cada licencia y cada activo tienen un coste diario; ese coste se reparte entre
quien los tiene cada día (`ALMAsignacion`) y se imputa a un proyecto, un
centro de coste y un cliente. Lo que nadie tiene es **coste ocioso** (asientos
comprados sin asignar, equipos en el almacén): se imputa al proyecto o centro
de la propia licencia o activo, y se ve aparte.

**Coste diario de una licencia** (un año = 365 días):

- cuota: ``annual_cost / 365`` entre su inicio (compra, o inicio del contrato)
  y su vencimiento (o el fin del contrato);
- si no tiene cuota propia y su contrato tiene ``annual_value``, el contrato se
  reparte entre sus licencias sin cuota, por asientos; lo que el contrato
  cueste por encima de la suma de cuotas de sus licencias es una línea del
  propio contrato (``kind = contract``). Así nunca cuentan dos veces la
  licencia y el contrato;
- una perpetua con precio de compra se amortiza en ``amortization_months``
  (o `ALM_PERPETUAL_AMORTIZATION_MONTHS`) desde la compra.

**Reparto.** Con un total de asientos (nominal, dispositivo, volumen), cada
asiento cuesta ``coste / total``; una asignación paga ``quantity`` asientos y
el resto es ocioso. Sin total (sitio) o concurrente, el coste se reparte entre
lo asignado. Una bolsa paga sus asientos y los reparte con sus hijas; lo no
repartido queda en el titular de la bolsa.

**Activos**: (precio − residual) / (años de amortización × 365) desde la
compra, hasta la baja; o la cuota de renting (``lease_monthly_cost × 12 /
365``) hasta ``lease_expiry``.

**Imputación** de una línea (`cargo_de`): lo explícito de la asignación
(``charge_*``), si no el titular (proyecto, cliente) o la bolsa de la que
cuelga; el centro de coste del recurso o, si no, el del departamento del
titular. El cliente de un proyecto es el del proyecto. ``rebillable``: el de
la asignación, o el del recurso.

Consumidores: `costes_de_proyecto.costes_externos` (rentabilidad y EVM),
`presupuestos_seguir.comprometido_mensual` y `GET /alm/costs`.
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Iterable, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app.core import timeutil
from sqlalchemy.orm import object_session
from app.services.settings_service import por_empresa as _pe
from app.models.alm import ALMAsignacion, ALMAsset, ALMContract, ALMLicense, LicenseMetric

DIAS_DEL_ANO = 365.0
UN_DIA = timedelta(days=1)
ORIGEN = date(2000, 1, 1)


@dataclass
class Linea:
    kind: str                       # license | asset | contract | idle
    resource_type: str              # license | asset | contract
    resource_id: str
    resource_name: str
    amount: float
    days: int
    currency: str
    assignment_id: Optional[str] = None
    holder_type: Optional[str] = None
    holder_id: Optional[str] = None
    project_id: Optional[str] = None
    cost_center_id: Optional[str] = None
    client_id: Optional[str] = None
    rebillable: bool = False
    license_id: Optional[str] = None
    contract_id: Optional[str] = None
    extra: dict = field(default_factory=dict)


# ── Cargo ─────────────────────────────────────────────────────────────────────

class _Cache:
    """Lo que `cargo_de` busca aparte (cliente, departamento y centro de coste), una vez por petición.

    PENDIENTE 79 (13-12-2026): con ``solo_importes`` (quien solo suma importes por proyecto, como el margen del
    panel) no se busca nada de eso: eran 4 consultas por petición que no cambiaban ninguna cifra."""

    def __init__(self, db: Session, solo_importes: bool = False):
        self.db = db
        self.solo_importes = solo_importes
        self.proyectos: Optional[dict] = None
        self.centros_por_dep: Optional[dict] = None
        self.usuarios: Optional[dict] = None

    def cliente_de_proyecto(self, pid):
        if not pid or self.solo_importes:
            return None
        if self.proyectos is None:
            from app.models.project import Project
            self.proyectos = dict(self.db.query(Project.id, Project.client_id).filter(Project.client_id.isnot(None)).all())
        return self.proyectos.get(pid)

    def centro_de_departamento(self, dep_id):
        if self.solo_importes:
            return None
        if self.centros_por_dep is None:
            from app.models.alm import ALMCostCenter
            self.centros_por_dep = {d: c for c, d in self.db.query(ALMCostCenter.id, ALMCostCenter.department_id)
                                    .filter(ALMCostCenter.department_id.isnot(None), ALMCostCenter.is_active.isnot(False))}
        return self.centros_por_dep.get(dep_id)

    def departamento_de_usuario(self, uid):
        if self.solo_importes:
            return None
        if self.usuarios is None:   # de una vez: eran 204 consultas en el coste de una unidad (16-12-2026)
            from app.models.settings import Department
            from app.models.user import User
            por_nombre = {n: i for i, n in self.db.query(Department.id, Department.name)}
            self.usuarios = {u: por_nombre.get(d) for u, d in
                             self.db.query(User.id, User.department).filter(User.department.isnot(None))}
        return self.usuarios.get(uid)


def cargo_de(cache: _Cache, a: ALMAsignacion, recurso) -> dict:
    padre = a.parent
    proyecto = (a.charge_project_id or a.holder_project_id
                or (padre.charge_project_id or padre.holder_project_id if padre is not None else None))
    cliente = (a.charge_client_id or a.holder_client_id
               or (padre.charge_client_id or padre.holder_client_id if padre is not None else None)
               or cache.cliente_de_proyecto(proyecto))
    departamento = a.holder_department_id or (padre.holder_department_id if padre is not None else None)
    if departamento is None and a.holder_user_id:
        departamento = cache.departamento_de_usuario(a.holder_user_id)
    centro = (a.charge_cost_center_id or (padre.charge_cost_center_id if padre is not None else None)
              or getattr(recurso, "cost_center_id", None) or cache.centro_de_departamento(departamento))
    refact = a.rebillable if a.rebillable is not None else (
        padre.rebillable if padre is not None and padre.rebillable is not None else bool(getattr(recurso, "rebillable", False)))
    return {"project_id": proyecto, "client_id": cliente, "cost_center_id": centro, "rebillable": bool(refact and cliente)}


# ── Tramos ────────────────────────────────────────────────────────────────────

def _tramos(desde: date, hasta: date, puntos: Iterable[Optional[date]]):
    """Intervalos [a, b) en los que nada cambia, dentro de [desde, hasta]."""
    cortes = {desde, hasta + UN_DIA}
    for p in puntos:
        if p is not None and desde < p <= hasta:
            cortes.add(p)
    orden = sorted(cortes)
    return list(zip(orden, orden[1:], strict=False))


@dataclass(slots=True)
class _Asignacion:
    """Lo que el reparto mira de una asignación que cuenta, leído una vez (`_que_cuentan`).

    PENDIENTE 86 (16-12-2026): el reparto por meses preguntaba cientos de miles de veces a los objetos del ORM y
    volvía a resolver el cargo de la misma asignación en cada mes."""
    id: str
    parent_id: Optional[str]
    quantity: int
    mode: Optional[str]
    desde: date
    fin: Optional[date]              # último día que cuenta (None: abierta)
    holder_type: Optional[str]
    holder_id: Optional[str]
    cargo: dict

    def vigente(self, dia: date) -> bool:
        return self.desde <= dia and (self.fin is None or dia <= self.fin)


def _que_cuentan(cache: _Cache, recurso) -> list[_Asignacion]:
    """Las asignaciones activas o terminadas con fecha de una licencia o un activo, en su orden."""
    return [_Asignacion(id=a.id, parent_id=a.parent_id, quantity=a.quantity or 0, mode=a.mode, desde=a.valid_from,
                        fin=a.ended_on if a.status == "ended" else None, holder_type=a.holder_type,
                        holder_id=a.holder_id, cargo=cargo_de(cache, a, recurso))
            for a in (recurso.assignments or ())
            if a.status == "active" or (a.status == "ended" and a.ended_on is not None)]


# ── Licencias ─────────────────────────────────────────────────────────────────

def _moneda(lic: ALMLicense) -> str:
    # 18-11-2026: sin contrato con moneda, la de la empresa de la licencia (no la global).
    if lic.contract is not None and lic.contract.currency:
        return lic.contract.currency
    return _pe.moneda_de_empresa(object_session(lic), registro=lic)


def _ventana_licencia(lic: ALMLicense) -> tuple[date, Optional[date]]:
    inicio = lic.purchase_date or (lic.contract.start_date if lic.contract is not None else None)
    if inicio is None and lic.created_at is not None:
        inicio = lic.created_at.date()
    fin = lic.expiry_date or (lic.contract.end_date if lic.contract is not None else None)
    return inicio or ORIGEN, fin


def _cuota_anual(db: Session, lic: ALMLicense, reparto_contrato: dict) -> float:
    if lic.annual_cost:
        return float(lic.annual_cost)
    return reparto_contrato.get(lic.id, 0.0)


def _reparto_de_contratos(contratos: Iterable[ALMContract]) -> tuple[dict, dict]:
    """({license_id: cuota del contrato que le toca}, {contract_id: cuota que no absorbe ninguna licencia})."""
    por_licencia: dict = {}
    sobrante: dict = {}
    for c in contratos:
        if not c.annual_value:
            continue
        lics = [lic for lic in (c.licenses or []) if lic.is_active]
        propias = sum(float(lic.annual_cost or 0) for lic in lics)
        sin_cuota = [lic for lic in lics if not lic.annual_cost]
        resto = max(0.0, float(c.annual_value) - propias)
        if sin_cuota and resto > 0:
            pesos = [max(1, lic.total_seats or 1) for lic in sin_cuota]
            total = float(sum(pesos))
            for lic, peso in zip(sin_cuota, pesos, strict=False):
                por_licencia[lic.id] = resto * peso / total
        elif resto > 0:
            sobrante[c.id] = resto
    return por_licencia, sobrante


def _amortizacion_de_licencia(db: Session, lic: ALMLicense, sin_amortizacion: bool) -> tuple[float, Optional[date]]:
    """``(coste diario, último día)`` de amortizar una licencia perpetua, OEM o por
    volumen con precio y fecha de compra; ``(0.0, None)`` si no se amortiza."""
    meses = lic.amortization_months
    if not meses:
        from app.services.alm_ajustes import ajuste_int
        meses = ajuste_int(db, "ALM_PERPETUAL_AMORTIZATION_MONTHS", lic.organization_id) or 36
    tipo = getattr(lic.type, "value", lic.type)
    if not (lic.purchase_price and lic.purchase_date and tipo in ("perpetual", "oem", "volume")) or sin_amortizacion:
        return 0.0, None
    dias_amort = max(1, round(meses * DIAS_DEL_ANO / 12))
    return float(lic.purchase_price) / dias_amort, lic.purchase_date + timedelta(days=dias_amort - 1)


def _puntos_de_asignaciones(asignaciones: list[_Asignacion]) -> list:
    """Días en que empieza o deja de contar cada asignación (cortes de tramo)."""
    puntos: list = []
    for a in asignaciones:
        puntos += [a.desde, (a.fin + UN_DIA) if a.fin else None]
    return puntos


def _sumar(acumulado: dict, clave, importe: float, dias: int) -> None:
    """Acumula importe y días en la celda ``[importe, días]`` de la clave."""
    celda = acumulado[clave]
    celda[0] += importe
    celda[1] += dias


def _repartir_bolsa(bolsa: _Asignacion, hijas: list[_Asignacion], t0: date, parte: float, dias: int,
                    acumulado: dict) -> float:
    """Reparte la parte de una bolsa entre sus hijas vigentes, por asientos y hasta
    agotarlos; devuelve lo no repartido, que paga el titular de la bolsa."""
    usados_bolsa = 0
    for h in hijas:
        if h.vigente(t0):
            q = min(h.quantity, max(0, bolsa.quantity - usados_bolsa))
            usados_bolsa += q
            if q and bolsa.quantity:
                _sumar(acumulado, ("a", h.id), parte * q / bolsa.quantity, dias)
    return parte * max(0, bolsa.quantity - usados_bolsa) / (bolsa.quantity or 1)


def _repartir_tramo_de_licencia(lic: ALMLicense, por_padre: dict, t0: date, dias: int, coste: float,
                                con_total, acumulado: dict) -> None:
    """El coste de un tramo: por asientos a las asignaciones de primer nivel (y de las
    bolsas a sus hijas); lo no asignado, ocioso de la licencia."""
    primeras = [a for a in por_padre.get(None, ()) if a.vigente(t0)]
    usados = sum(a.quantity for a in primeras)
    asientos = float(lic.total_seats) if con_total else float(max(usados, 1))
    for a in primeras:
        parte = coste * a.quantity / asientos
        if a.mode == "pool":
            parte = _repartir_bolsa(a, por_padre.get(a.id, ()), t0, parte, dias, acumulado)
        _sumar(acumulado, ("a", a.id), parte, dias)
    if con_total and usados < asientos:
        _sumar(acumulado, ("idle", lic.id), coste * (asientos - usados) / asientos, dias)
    elif not con_total and not primeras:
        # Revisión 16-11-2026: sin asientos contados y sin nadie asignado, la cuota
        # se paga igual: va entera como «sin usar» a la licencia (su proyecto o centro
        # de coste). Antes desaparecía: `asientos` era 1 pero no había a quién repartir.
        _sumar(acumulado, ("idle", lic.id), coste, dias)


def _emitir_lineas_de_licencia(cache: _Cache, lic: ALMLicense, asignaciones: list[_Asignacion], acumulado: dict,
                               moneda: str, salida: list) -> None:
    """Una línea por asignación con importe y una de ocioso, si lo hay."""
    por_id = {a.id: a for a in asignaciones}
    for (clase, ident), (importe, dias) in acumulado.items():
        if importe <= 0:
            continue
        if clase == "idle":
            salida.append(Linea(kind="idle", resource_type="license", resource_id=lic.id, resource_name=lic.name,
                                amount=importe, days=dias, currency=moneda, project_id=lic.project_id,
                                cost_center_id=lic.cost_center_id, client_id=cache.cliente_de_proyecto(lic.project_id),
                                license_id=lic.id, contract_id=lic.contract_id))
            continue
        a = por_id[ident]
        salida.append(Linea(kind="license", resource_type="license", resource_id=lic.id, resource_name=lic.name,
                            amount=importe, days=dias, currency=moneda, assignment_id=a.id,
                            holder_type=a.holder_type, holder_id=a.holder_id, license_id=lic.id,
                            contract_id=lic.contract_id, **a.cargo))


def _lineas_de_licencia(db: Session, cache: _Cache, lic: ALMLicense, asignaciones: list[_Asignacion],
                        desde: date, hasta: date, cuota_anual: float, salida: list, sin_amortizacion: bool = False) -> None:
    inicio, fin = _ventana_licencia(lic)
    amort_diaria, amort_fin = _amortizacion_de_licencia(db, lic, sin_amortizacion)
    if not cuota_anual and not amort_diaria:
        return
    a0 = max(desde, inicio)
    a1 = min(hasta, fin) if fin else hasta
    if a1 < a0:
        return
    por_padre: dict = defaultdict(list)
    for a in asignaciones:
        por_padre[a.parent_id].append(a)
    puntos = [inicio, (fin + UN_DIA) if fin else None, (amort_fin + UN_DIA) if amort_fin else None]
    puntos += _puntos_de_asignaciones(asignaciones)
    metrica = lic.metric or LicenseMetric.named_user.value
    con_total = lic.total_seats and metrica not in (LicenseMetric.concurrent.value, LicenseMetric.site.value)
    moneda = _moneda(lic)
    acumulado: dict = defaultdict(lambda: [0.0, 0])
    for t0, t1 in _tramos(a0, a1, puntos):
        dias = (t1 - t0).days
        diaria = cuota_anual / DIAS_DEL_ANO + (amort_diaria if amort_fin and t0 <= amort_fin else 0.0)
        if diaria <= 0:
            continue
        _repartir_tramo_de_licencia(lic, por_padre, t0, dias, diaria * dias, con_total, acumulado)
    _emitir_lineas_de_licencia(cache, lic, asignaciones, acumulado, moneda, salida)


def _lineas_de_contrato(cache: _Cache, c: ALMContract, cuota: float, desde: date, hasta: date, salida: list) -> None:
    inicio = c.start_date or ORIGEN
    fin = c.end_date
    # Revisión 16-11-2026: un contrato cancelado no es coste (antes de la fase 3 el
    # comprometido ya lo excluía). Sin esto, uno cancelado sin fecha de fin sumaba
    # su cuota todos los días desde el origen (medido: 9.999 al año en un presupuesto).
    if getattr(c.status, "value", c.status) in ("draft", "pending", "cancelled"):
        return
    a0, a1 = max(desde, inicio), (min(hasta, fin) if fin else hasta)
    if a1 < a0:
        return
    dias = (a1 - a0).days + 1
    salida.append(Linea(kind="contract", resource_type="contract", resource_id=c.id, resource_name=c.title,
                        amount=cuota / DIAS_DEL_ANO * dias, days=dias,
                        currency=c.currency or _pe.moneda_de_empresa(cache.db, registro=c), project_id=c.project_id,
                        cost_center_id=c.cost_center_id, client_id=cache.cliente_de_proyecto(c.project_id),
                        contract_id=c.id))


# ── Activos ───────────────────────────────────────────────────────────────────

def _tasas_de_activo(activo: ALMAsset, sin_amortizacion: bool) -> list:
    """``[(inicio, fin, coste diario)]``: la amortización (hasta la baja) y el renting."""
    tasas = []
    if activo.purchase_price and activo.purchase_date and activo.depreciation_years and not sin_amortizacion:
        dias_amort = max(1, round(activo.depreciation_years * DIAS_DEL_ANO))
        base = max(0.0, float(activo.purchase_price) - float(activo.residual_value or 0))
        fin = activo.purchase_date + timedelta(days=dias_amort - 1)
        if activo.disposal_date and activo.disposal_date < fin:
            fin = activo.disposal_date
        tasas.append((activo.purchase_date, fin, base / dias_amort))
    if activo.lease_monthly_cost:
        inicio = activo.purchase_date or (activo.created_at.date() if activo.created_at else ORIGEN)
        tasas.append((inicio, activo.lease_expiry, float(activo.lease_monthly_cost) * 12 / DIAS_DEL_ANO))
    return tasas


def _emitir_lineas_de_activo(cache: _Cache, activo: ALMAsset, asignaciones: list[_Asignacion], acumulado: dict,
                             salida: list) -> None:
    """Una línea por titular con importe; lo que no tuvo nadie, ocioso del activo."""
    por_id = {a.id: a for a in asignaciones}
    moneda = activo.currency or _pe.moneda_de_empresa(cache.db, registro=activo)
    for ident, (importe, dias) in acumulado.items():
        if importe <= 0:
            continue
        if ident is None:
            salida.append(Linea(kind="idle", resource_type="asset", resource_id=activo.id, resource_name=activo.name,
                                amount=importe, days=dias, currency=moneda, project_id=None,
                                cost_center_id=activo.cost_center_id, client_id=None))
            continue
        a = por_id[ident]
        salida.append(Linea(kind="asset", resource_type="asset", resource_id=activo.id, resource_name=activo.name,
                            amount=importe, days=dias, currency=moneda, assignment_id=a.id,
                            holder_type=a.holder_type, holder_id=a.holder_id, **a.cargo))


def _lineas_de_activo(cache: _Cache, activo: ALMAsset, asignaciones: list[_Asignacion], desde: date, hasta: date,
                      salida: list, sin_amortizacion: bool = False) -> None:
    tasas = _tasas_de_activo(activo, sin_amortizacion)   # (inicio, fin, diaria)
    if not tasas:
        return
    puntos = []
    for i, f, _ in tasas:
        puntos += [i, (f + UN_DIA) if f else None]
    puntos += _puntos_de_asignaciones(asignaciones)
    acumulado: dict = defaultdict(lambda: [0.0, 0])
    for t0, t1 in _tramos(desde, hasta, puntos):
        diaria = sum(d for i, f, d in tasas if i <= t0 and (f is None or t0 <= f))
        if diaria <= 0:
            continue
        dias = (t1 - t0).days
        titular = next((a for a in asignaciones if a.vigente(t0)), None)
        _sumar(acumulado, titular.id if titular else None, diaria * dias, dias)
    _emitir_lineas_de_activo(cache, activo, asignaciones, acumulado, salida)


# ── Entrada ───────────────────────────────────────────────────────────────────

class Recursos:
    """Las licencias, activos y contratos que pueden costar algo, leídos UNA vez para calcular varios periodos.

    15-12-2026: quien reparte por meses (evolución del margen, presupuestos) llamaba a `lineas` en bucle y releía lo
    mismo en cada mes (178 consultas y 3,2 s en la pantalla de rentabilidad). La poda y las opciones son las de
    `lineas`."""

    def __init__(self, db: Session, *, project_ids: Optional[Iterable[str]] = None, solo_importes: bool = False,
                 solo_cuotas: bool = False):
        """`solo_cuotas`: para pedir siempre `lineas(sin_amortizacion=True)`; no lee los equipos sin renting."""
        self.db = db
        self.ids = set(project_ids or ())
        self.cache = _Cache(db, solo_importes)
        lics, activos, contratos = self._consultas()
        self.contratos = contratos.all()
        self.licencias = lics.all()
        if solo_cuotas:
            activos = activos.filter(ALMAsset.lease_monthly_cost > 0)
        self.activos = activos.all()
        self._asignaciones: dict[str, list[_Asignacion]] = {}
        self.reparto, self.sobrante = _reparto_de_contratos(self.contratos)

    def _consultas(self) -> tuple:
        db, ids = self.db, self.ids
        # PENDIENTE 78 (13-12-2026): las asignaciones (y su padre) y las licencias de cada contrato se cargan de una
        # vez para todos (`selectinload`); antes, una consulta por licencia, activo y contrato al recorrerlos.
        asignaciones = selectinload(ALMLicense.assignments)
        lics = db.query(ALMLicense).options(asignaciones, asignaciones.selectinload(ALMAsignacion.parent)).filter(
            ALMLicense.is_active.is_(True))
        de_activo = selectinload(ALMAsset.assignments)
        activos = db.query(ALMAsset).options(de_activo, de_activo.selectinload(ALMAsignacion.parent))
        contratos = db.query(ALMContract).options(selectinload(ALMContract.licenses)).filter(
            ALMContract.is_active.isnot(False))
        if not ids:
            return lics, activos, contratos
        # Auditoría 22-11-2026 (§7.2): la misma poda para uno o muchos proyectos, sin una pasada por proyecto.
        ids_asig = db.query(ALMAsignacion.id).filter(or_(
            ALMAsignacion.holder_project_id.in_(ids), ALMAsignacion.charge_project_id.in_(ids)))
        de_proyecto = or_(ALMAsignacion.id.in_(ids_asig), ALMAsignacion.parent_id.in_(ids_asig))
        lics = lics.filter(or_(ALMLicense.project_id.in_(ids), ALMLicense.id.in_(
            db.query(ALMAsignacion.license_id).filter(de_proyecto))))
        activos = activos.filter(or_(ALMAsset.project_id.in_(ids), ALMAsset.id.in_(
            db.query(ALMAsignacion.asset_id).filter(de_proyecto))))
        contratos = contratos.filter(or_(ALMContract.project_id.in_(ids), ALMContract.id.in_(
            db.query(ALMLicense.contract_id).filter(ALMLicense.id.in_(lics.with_entities(ALMLicense.id))))))
        return lics, activos, contratos

    def _de(self, recurso) -> list[_Asignacion]:
        if recurso.id not in self._asignaciones:
            self._asignaciones[recurso.id] = _que_cuentan(self.cache, recurso)
        return self._asignaciones[recurso.id]

    def lineas(self, desde: date, hasta: date, *, incluir_ociosos: bool = True,
               sin_amortizacion: bool = False) -> list[Linea]:
        """Las líneas de coste de [desde, hasta], ambos incluidos, sin volver a leer los recursos."""
        salida: list[Linea] = []
        if hasta < desde:
            return salida
        for lic in self.licencias:
            _lineas_de_licencia(self.db, self.cache, lic, self._de(lic), desde, hasta,
                                _cuota_anual(self.db, lic, self.reparto), salida, sin_amortizacion)
        for a in self.activos:
            _lineas_de_activo(self.cache, a, self._de(a), desde, hasta, salida, sin_amortizacion)
        for c in self.contratos:
            if c.id in self.sobrante:
                _lineas_de_contrato(self.cache, c, self.sobrante[c.id], desde, hasta, salida)
        return [li for li in salida if (not self.ids or li.project_id in self.ids)
                and (incluir_ociosos or li.kind != "idle")]


def lineas(db: Session, desde: date, hasta: date, *, project_id: Optional[str] = None,
           incluir_ociosos: bool = True, sin_amortizacion: bool = False,
           project_ids: Optional[Iterable[str]] = None, solo_importes: bool = False) -> list[Linea]:
    """Todas las líneas de coste del periodo [desde, hasta], ambos incluidos.

    Con ``project_id`` solo se cargan los recursos que pueden imputarle algo
    (y se devuelven solo sus líneas). ``sin_amortizacion``: solo cuotas
    (suscripciones, contratos, renting), lo que se paga; para presupuestos. ``solo_importes``: sin cliente,
    departamento ni centro de coste de cada línea (`_Cache`), para quien solo suma importes por proyecto.
    Para varios periodos, `Recursos` una vez y sus `lineas` por periodo."""
    if hasta < desde:
        return []
    ids = ({project_id} if project_id else set()) | set(project_ids or ())
    return Recursos(db, project_ids=ids, solo_importes=solo_importes).lineas(
        desde, hasta, incluir_ociosos=incluir_ociosos, sin_amortizacion=sin_amortizacion)


def _convertir(db: Session, importe: float, de: str, a: str, fecha: date, cache: dict) -> float:
    if (de or a).upper() == a.upper():
        return importe
    from app.services.profitability_service import get_fx_rate
    return importe * get_fx_rate(db, de.upper(), a.upper(), fecha, _cache=cache)


def en_moneda_de_empresa(db: Session, importe, de: Optional[str], fecha: Optional[date] = None,
                         moneda: Optional[str] = None) -> float:
    """Un importe de ALM en la moneda de la empresa, con el tipo de `fecha` (hoy).

    D-21 (DUPLICADOS.md, 30-11-2026): la conversión común del coste anual de
    ALM (panel y aprobaciones). Un tipo que falte se cuenta 1:1 y queda en el
    `TiposQueFaltan` de quien llama (`tipo_o_aviso`)."""
    from app.services.currency_rates_service import tipo_o_aviso
    moneda = (moneda or _pe.moneda_de_empresa(db)).upper()
    de = (de or moneda).upper()
    importe = float(importe or 0)
    if de == moneda:
        return importe
    return importe * tipo_o_aviso(db, de, moneda, fecha or timeutil.today())


def coste_anual_estimado(db: Session, lic: Optional[ALMLicense], activo: Optional[ALMAsset],
                         cantidad: int = 1) -> float:
    """Coste anual de lo que se asigna, en la moneda de la empresa (el `amount` de la aprobación).

    D-21 (DUPLICADOS.md, 30-11-2026). Antes `alm_asignaciones` lo calculaba por
    su cuenta (`annual_cost / total_seats`, sin convertir moneda), así que el
    umbral de importe del flujo de aprobación se evaluaba en otra moneda y con
    otra regla que el coste. Ahora usa la regla de este módulo:

    - licencia: su cuota anual, o la parte del contrato que le toca si no tiene
      cuota (`_reparto_de_contratos`), más la amortización anual si es perpetua;
      con total de asientos (nominal, dispositivo, volumen) se paga
      ``coste / total × cantidad``; concurrente o de sitio, la licencia entera;
    - activo: amortización anual ((precio − residual) / años) más el renting
      (``cuota mensual × 12``). Sin años de amortización ni renting, el precio
      de compra (el desembolso del año, como antes);
    - y todo convertido a la moneda de la empresa con el tipo de hoy.
    """
    if lic is not None:
        reparto = {}
        if not lic.annual_cost and lic.contract is not None:
            reparto, _ = _reparto_de_contratos([lic.contract])
        coste = _cuota_anual(db, lic, reparto)
        tipo = getattr(lic.type, "value", lic.type)
        if lic.purchase_price and tipo in ("perpetual", "oem", "volume"):
            meses = lic.amortization_months
            if not meses:
                from app.services.alm_ajustes import ajuste_int
                meses = ajuste_int(db, "ALM_PERPETUAL_AMORTIZATION_MONTHS", lic.organization_id) or 36
            coste += float(lic.purchase_price) * 12 / max(1, meses)
        metrica = lic.metric or LicenseMetric.named_user.value
        if lic.total_seats and metrica not in (LicenseMetric.concurrent.value, LicenseMetric.site.value):
            coste = coste / lic.total_seats * max(1, cantidad or 1)
        return round(en_moneda_de_empresa(db, coste, _moneda(lic)), 2)
    if activo is not None:
        coste = 0.0
        if activo.purchase_price and activo.depreciation_years:
            coste += max(0.0, float(activo.purchase_price) - float(activo.residual_value or 0)) / float(activo.depreciation_years)
        if activo.lease_monthly_cost:
            coste += float(activo.lease_monthly_cost) * 12
        if not coste:
            coste = float(activo.purchase_price or 0)
        moneda = activo.currency or _pe.moneda_de_empresa(db, registro=activo)
        return round(en_moneda_de_empresa(db, coste, moneda), 2)
    return 0.0


def coste_de_proyecto(db: Session, project_id: str, moneda: str, desde=None, hasta=None) -> float:
    """Coste de licencias y equipos imputado al proyecto en el periodo (para la rentabilidad)."""
    hasta = hasta or timeutil.today()
    desde = desde or ORIGEN
    fx: dict = {}
    return round(sum(_convertir(db, li.amount, li.currency, moneda, hasta, fx)
                     for li in lineas(db, desde, hasta, project_id=project_id)), 2)


AGRUPACIONES = ("holder", "project", "cost_center", "client", "resource", "kind")


def resumen(db: Session, desde: date, hasta: date, agrupar: str = "holder", moneda: Optional[str] = None,
            project_id: Optional[str] = None) -> dict:
    """Totales del periodo agrupados (``holder``, ``project``, ``cost_center``, ``client``,
    ``resource`` o ``kind``) y las líneas, en ``moneda``."""
    if agrupar not in AGRUPACIONES:
        agrupar = "holder"
    moneda = (moneda or _pe.moneda_de_empresa(db)).upper()
    fx: dict = {}
    filas = lineas(db, desde, hasta, project_id=project_id)
    grupos: dict = {}
    nombres = _Nombres(db, filas)
    total = ocioso = refacturable = 0.0
    detalle = []
    for li in filas:
        importe = _convertir(db, li.amount, li.currency, moneda, hasta, fx)
        total += importe
        if li.kind == "idle":
            ocioso += importe
        if li.rebillable:
            refacturable += importe
        clave, nombre = nombres.grupo(agrupar, li)
        g = grupos.setdefault(clave, {"key": clave, "name": nombre, "amount": 0.0, "idle": 0.0, "lines": 0})
        g["amount"] += importe
        g["idle"] += importe if li.kind == "idle" else 0.0
        g["lines"] += 1
        d = asdict(li)
        d.pop("extra", None)
        d["amount"] = round(importe, 2)
        d["currency"] = moneda
        d["holder_name"] = nombres.titular(li)
        d["project_name"] = nombres.proyecto(li.project_id)
        d["client_name"] = nombres.cliente(li.client_id)
        d["cost_center_name"] = nombres.centro(li.cost_center_id)
        detalle.append(d)
    for g in grupos.values():
        g["amount"] = round(g["amount"], 2)
        g["idle"] = round(g["idle"], 2)
    return {"from": desde.isoformat(), "to": hasta.isoformat(), "currency": moneda, "group_by": agrupar,
            "total": round(total, 2), "idle": round(ocioso, 2), "rebillable": round(refacturable, 2),
            "groups": sorted(grupos.values(), key=lambda g: -g["amount"]),
            "lines": sorted(detalle, key=lambda d: -d["amount"])}


class _Nombres:
    """Los nombres de todo lo que citan las líneas, leídos de una vez (PENDIENTE 89: eran una consulta por línea)."""

    def __init__(self, db: Session, lineas_: list[Linea]):
        from app.models.alm import ALMCostCenter
        from app.models.clients import Client
        from app.models.project import Project
        from app.services.alm_asignaciones import nombres_de_titulares
        self._titulares = nombres_de_titulares(db, {(li.holder_type, li.holder_id) for li in lineas_})

        def leer(modelo, ids: set) -> dict:
            ids.discard(None)
            return dict(db.query(modelo.id, modelo.name).filter(modelo.id.in_(ids)).all()) if ids else {}
        self._proyectos = leer(Project, {li.project_id for li in lineas_})
        self._clientes = leer(Client, {li.client_id for li in lineas_})
        self._centros = leer(ALMCostCenter, {li.cost_center_id for li in lineas_})

    def titular(self, li: Linea) -> Optional[str]:
        return self._titulares.get((li.holder_type, li.holder_id))

    def proyecto(self, i):
        return self._proyectos.get(i)

    def cliente(self, i):
        return self._clientes.get(i)

    def centro(self, i):
        return self._centros.get(i)

    def grupo(self, agrupar: str, li: Linea) -> tuple[str, Optional[str]]:
        if agrupar == "holder":
            if li.kind == "idle":
                return ("idle", None)
            return (f"{li.holder_type}:{li.holder_id}", self.titular(li))
        if agrupar == "project":
            return (li.project_id or "none", self.proyecto(li.project_id))
        if agrupar == "cost_center":
            return (li.cost_center_id or "none", self.centro(li.cost_center_id))
        if agrupar == "client":
            return (li.client_id or "none", self.cliente(li.client_id))
        if agrupar == "kind":
            return (li.kind, None)
        return (f"{li.resource_type}:{li.resource_id}", li.resource_name)


def refacturable(db: Session, desde: date, hasta: date, moneda: Optional[str] = None) -> dict:
    """Coste refacturable por cliente, con el margen `ALM_REBILL_MARKUP_PCT`."""
    from app.services.alm_ajustes import ajuste_float
    org = (getattr(db, "info", None) or {}).get("organization_id")
    margen = ajuste_float(db, "ALM_REBILL_MARKUP_PCT", org)
    r = resumen(db, desde, hasta, agrupar="client", moneda=moneda)
    lineas_ = [li for li in r["lines"] if li["rebillable"]]
    por_cliente: dict = {}
    for li in lineas_:
        g = por_cliente.setdefault(li["client_id"], {"client_id": li["client_id"], "client_name": li["client_name"],
                                                     "cost": 0.0, "lines": []})
        g["cost"] += li["amount"]
        g["lines"].append(li)
    for g in por_cliente.values():
        g["cost"] = round(g["cost"], 2)
        g["amount_to_bill"] = round(g["cost"] * (1 + margen / 100.0), 2)
    return {"from": r["from"], "to": r["to"], "currency": r["currency"], "markup_pct": margen,
            "clients": sorted(por_cliente.values(), key=lambda g: -g["cost"]),
            "total_cost": round(sum(g["cost"] for g in por_cliente.values()), 2),
            "total_to_bill": round(sum(g["amount_to_bill"] for g in por_cliente.values()), 2)}


# ── Presupuestos ──────────────────────────────────────────────────────────────

def _limites_de_mes(mes: str) -> tuple[date, date]:
    y, m = int(mes[:4]), int(mes[5:7])
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def meses_facturados(db: Session) -> dict:
    """{(contract_id|license_id): {mes}} cubiertos por una factura de proveedor ya pagada con un gasto.

    Ese mes ya es real (el gasto) y no puede contar también como comprometido."""
    from app.models.alm import ALMFacturaProveedor
    salida: dict = defaultdict(set)
    for f in db.query(ALMFacturaProveedor).filter(ALMFacturaProveedor.is_active.isnot(False),
                                                  ALMFacturaProveedor.expense_id.isnot(None)):
        desde = f.period_from or f.issue_date
        hasta = f.period_to or f.issue_date
        d = date(desde.year, desde.month, 1)
        while d <= hasta:
            for k in (f.contract_id, f.license_id):
                if k:
                    salida[k].add(f"{d.year:04d}-{d.month:02d}")
            d = date(d.year + (d.month // 12), d.month % 12 + 1, 1)
    return salida


def _partidas_de_licencias(db: Session, ids: set) -> dict:
    """{license_id: partida} de las licencias que dicen a qué partida cuentan (PENDIENTE 77)."""
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {i: p for i, p in db.query(ALMLicense.id, ALMLicense.partida_presupuesto)
            .filter(ALMLicense.id.in_(ids), ALMLicense.partida_presupuesto.isnot(None)).all() if p}


class PorMesYPartida:
    """Lo que se paga por licencias, contratos y renting (sin amortizaciones), por mes, ámbito y partida.

    PENDIENTE 86 (16-12-2026): los recursos, las facturas y las líneas de cada mes se leen y calculan UNA vez para
    todos los ámbitos que se pregunten (`de`); la lista de presupuestos lo repetía entero por cada uno.

    - Sin los meses ya facturados con un gasto: ese mes ya es real por el gasto.
    - PENDIENTE 77: cada licencia cuenta en su `partida_presupuesto` (una suscripción de IA por asiento, en `ia`);
      el resto, en `partida_por_defecto` (`BUDGET_ALM_LINE_TYPE`)."""

    def __init__(self, db: Session, project_ids: Optional[Iterable[str]] = None):
        """Con `project_ids` solo se leen los recursos que pueden imputarles algo (y no vale para centros de coste)."""
        self.db = db
        self._recursos = Recursos(db, project_ids=project_ids, solo_cuotas=True)
        self._facturados = meses_facturados(db)
        self._partidas = _partidas_de_licencias(db, {lic.id for lic in self._recursos.licencias})
        self._meses: dict[str, tuple[dict, dict]] = {}

    def _del_mes(self, mes: str) -> tuple[dict, dict]:
        """({proyecto: [líneas]}, {centro de coste: [líneas]}) de un mes, sin lo ya facturado."""
        if mes not in self._meses:
            por_proyecto: dict = defaultdict(list)
            por_centro: dict = defaultdict(list)
            for li in self._recursos.lineas(*_limites_de_mes(mes), sin_amortizacion=True):
                if any(mes in self._facturados.get(k or "", ()) for k in (li.contract_id, li.license_id)):
                    continue
                if li.project_id:
                    por_proyecto[li.project_id].append(li)
                if li.cost_center_id:
                    por_centro[li.cost_center_id].append(li)
            self._meses[mes] = (por_proyecto, por_centro)
        return self._meses[mes]

    def de(self, meses: list[str], *, project_id: Optional[str] = None, cost_center_ids: Optional[list[str]] = None,
           moneda: Optional[str] = None, partida_por_defecto: str = "herramientas") -> dict[str, dict[str, float]]:
        """{mes: {partida: importe}} de un proyecto o de unos centros de coste, en `moneda`."""
        if not project_id and not cost_center_ids:
            return {}
        moneda = (moneda or _pe.moneda_de_empresa(self.db)).upper()
        fx: dict = {}
        salida: dict[str, dict[str, float]] = {}
        for mes in meses:
            por_proyecto, por_centro = self._del_mes(mes)
            lineas_ = por_proyecto.get(project_id, ()) if project_id else [
                li for c in dict.fromkeys(cost_center_ids or ()) for li in por_centro.get(c, ())]
            fila: dict[str, float] = defaultdict(float)
            for li in lineas_:
                fila[self._partidas.get(li.license_id or "", partida_por_defecto)] += _convertir(
                    self.db, li.amount, li.currency, moneda, _limites_de_mes(mes)[0], fx)
            if fila:
                salida[mes] = {t: round(v, 2) for t, v in fila.items() if v}
        return salida
