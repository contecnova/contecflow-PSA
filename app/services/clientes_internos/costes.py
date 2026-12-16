"""Coste de una unidad interna en un periodo, por fuente (docs/CLIENTES_INTERNOS.md §4).

Fuentes: `horas`, `precio_cerrado`, `catalogo`, `licencias`, `activos`,
`software`, `reparto`. Cada línea: `{source, description, project_id,
project_name, quantity, unit_amount, amount, source_ref}` en la moneda de la
empresa. Nada se guarda aquí: el cargo (`cargos.py`) congela las líneas.
"""
from __future__ import annotations
import logging

import calendar
import json
from collections import defaultdict
from datetime import date, datetime, time, timezone
from functools import cached_property
from typing import Optional

from sqlalchemy import Float, case, func, or_
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.clientes_internos import CRITERIOS_REPARTO, InternalSharedCost
from app.services.clientes_internos import unidades as U

FUENTES = ("horas", "precio_cerrado", "catalogo", "licencias", "activos", "software", "reparto")


def _r(x) -> float:
    return round(float(x or 0), 2)


def periodo(texto: str) -> tuple[date, date]:
    """'AAAA-MM' -> (primer día, último día)."""
    try:
        y, m = (int(p) for p in str(texto).split("-")[:2])
        return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    except Exception:
        raise error(422, "interno_periodo_no_valido")


def _linea(source, description, amount, *, project=None, quantity=None, unit_amount=None, ref=None) -> dict:
    return {"source": source, "description": description[:500], "project_id": getattr(project, "id", None),
            "project_name": getattr(project, "name", None), "quantity": None if quantity is None else round(quantity, 2),
            "unit_amount": None if unit_amount is None else round(unit_amount, 4), "amount": _r(amount),
            "source_ref": ref}


def proyectos_de(db: Session, unidad) -> list:
    return proyectos_por_unidad(db, [unidad])[unidad.id]


def proyectos_por_unidad(db: Session, unidades: list) -> dict[str, list]:
    """{unidad: sus proyectos activos}, en una consulta para todas."""
    from app.models.project import Project
    salida: dict = {u.id: [] for u in unidades}
    for p in db.query(Project).filter(Project.client_id.in_(list(salida)), Project.is_active.is_(True)):
        salida[p.client_id].append(p)
    return salida


def _es_precio_cerrado(p) -> bool:
    return (p.billing_type or "") == "fixed_price" and (p.contract_amount or 0) > 0


def _meses_entre(a: date, b: date) -> int:
    return max(1, (b.year - a.year) * 12 + b.month - a.month + 1)


def _linea_de_precio_cerrado(p, hitos: list, desde: date, hasta: date) -> Optional[dict]:
    """Lo que toca al periodo de un proyecto a precio cerrado: sus hitos aprobados o, sin hitos, por meses."""
    if hitos:
        ini = datetime.combine(desde, time.min, tzinfo=timezone.utc)
        fin = datetime.combine(hasta, time.max, tzinfo=timezone.utc)
        del_periodo = [h for h in hitos if h.approved_at is not None and ini <= _utc(h.approved_at) <= fin]
        if not del_periodo:
            return None
        # M11: cada hito por su peso (importe o % del contrato); solo si
        # ninguno lo dice, a partes iguales (antes siempre por número).
        parte = sum(_peso_de_hito(h, p, len(hitos)) for h in del_periodo)
        return _linea("precio_cerrado", f"{p.code} {p.name}", parte, project=p, quantity=len(del_periodo),
                      unit_amount=parte / len(del_periodo), ref=p.id)
    inicio = p.start_date or desde
    final = p.end_date_planned or p.end_date_real or inicio
    if final < desde or inicio > hasta:
        return None
    meses_total = _meses_entre(inicio, final)
    meses = _meses_entre(max(inicio, desde), min(final, hasta))
    return _linea("precio_cerrado", f"{p.code} {p.name}", float(p.contract_amount) * meses / meses_total,
                  project=p, quantity=meses, unit_amount=float(p.contract_amount) / meses_total, ref=p.id)


def _peso_de_hito(h, p, n: int) -> float:
    contrato = float(p.contract_amount or 0)
    if h.billing_amount:
        return float(h.billing_amount)
    if h.billing_pct:
        pct = float(h.billing_pct)
        return contrato * (pct / 100.0 if pct > 1 else pct)
    return contrato / n if n else 0.0


def _utc(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ── Tickets ──────────────────────────────────────────────────────────────────

def _tickets_del_periodo(db: Session, unidades: list, desde: date, hasta: date, resueltos: bool = False):
    from app.models.service_desk.tickets import Ticket
    ini = datetime.combine(desde, time.min, tzinfo=timezone.utc)
    fin = datetime.combine(hasta, time.max, tzinfo=timezone.utc)
    fecha = Ticket.resolved_at if resueltos else Ticket.created_at
    return db.query(Ticket).filter(Ticket.client_id.in_([u.id for u in unidades]), fecha >= ini, fecha <= fin)


# ── Reparto de servicios compartidos ─────────────────────────────────────────

def conductores(db: Session, criterio: str, unidades: list, desde: date, hasta: date,
                miembros: Optional[dict] = None) -> dict[str, float]:
    """``{unidad: valor del criterio de reparto en el periodo}``, en bloque para todas las unidades.

    `miembros`: los de cada unidad, si quien llama ya los ha leído."""
    ids = [u.id for u in unidades]
    cuenta: dict = {}
    if criterio == "usuarios":
        miembros = miembros or U.miembros_ids_por_unidad(db, unidades)
        cuenta = {uid: len(miembros[uid]) for uid in ids}
    elif criterio == "tickets":
        from app.models.service_desk.tickets import Ticket
        cuenta = dict(_tickets_del_periodo(db, unidades, desde, hasta)
                      .with_entities(Ticket.client_id, func.count(Ticket.id)).group_by(Ticket.client_id).all())
    elif criterio == "licencias":
        from app.models.alm import ALMAsignacion
        miembros = miembros or U.miembros_ids_por_unidad(db, unidades)
        titulares = db.query(ALMAsignacion.holder_client_id, ALMAsignacion.holder_user_id).filter(
            ALMAsignacion.status == "active", ALMAsignacion.license_id.isnot(None)).all()
        cuenta = {uid: sum(1 for c, p in titulares if c == uid or p in miembros[uid]) for uid in ids}
    elif criterio == "software":
        from app.models.cmdb_software import SoftwareInstance
        cuenta = dict(db.query(SoftwareInstance.client_id, func.count(SoftwareInstance.id)).filter(
            SoftwareInstance.client_id.in_(ids), SoftwareInstance.is_active.is_(True))
            .group_by(SoftwareInstance.client_id).all())
    return {uid: float(cuenta.get(uid, 0)) for uid in ids}


def _cuotas_fijas(servicio) -> dict:
    try:
        d = json.loads(servicio.fixed_shares or "{}")
        return {str(k): float(v) for k, v in d.items()} if isinstance(d, dict) else {}
    except Exception:
        logging.getLogger(__name__).debug("_cuotas_fijas: excepcion ignorada", exc_info=True)
        return {}


class _Reparto:
    """Unidades activas y valores de cada criterio en un periodo, una vez para todos los servicios que los usan."""

    def __init__(self, db: Session, desde: date, hasta: date, usuario=None):
        self.db, self.desde, self.hasta = db, desde, hasta
        self.unidades = U.unidades(db, usuario)
        self.miembros: Optional[dict] = None
        self._valores: dict = {}

    def valores(self, criterio: str) -> dict[str, float]:
        if criterio not in self._valores:
            self._valores[criterio] = conductores(self.db, criterio, self.unidades, self.desde, self.hasta,
                                                  self.miembros)
        return self._valores[criterio]


def reparto(db: Session, servicio, desde: date, hasta: date, usuario=None, contexto: Optional[_Reparto] = None) -> dict:
    """Reparto del coste del servicio en el periodo entre todas las unidades activas.

    `contexto`: el de un cálculo con varios servicios, para no releer las unidades por cada uno."""
    contexto = contexto or _Reparto(db, desde, hasta, usuario)
    meses = _meses_entre(desde, hasta)
    total = float(servicio.monthly_amount or 0) * meses
    unidades = contexto.unidades
    if servicio.criterion == "fijo":
        cuotas = _cuotas_fijas(servicio)
        filas = [(u, cuotas.get(u.id, 0.0)) for u in unidades]
        suma = sum(v for _, v in filas) or 0.0
        pcts = [(u, v, (v / 100.0) if suma else 0.0) for u, v in filas]
    else:
        valores = contexto.valores(servicio.criterion)
        filas = [(u, valores[u.id]) for u in unidades]
        suma = sum(v for _, v in filas)
        pcts = [(u, v, (v / suma) if suma else 0.0) for u, v in filas]
    shares = [{"client_id": u.id, "client_name": u.name, "driver": round(v, 2), "pct": round(p * 100, 2),
               "amount": _r(total * p)} for u, v, p in pcts if p]
    # M11: el resto del redondeo a la cuota mayor: la suma de cuotas es el total
    # repartido (antes sobraban o faltaban céntimos).
    if shares and abs(sum(p for _, _, p in pcts) - 1.0) < 1e-9:
        mayor = max(shares, key=lambda x: x["amount"])
        mayor["amount"] = _r(mayor["amount"] + _r(total) - _r(sum(x["amount"] for x in shares)))
    return {"id": servicio.id, "name": servicio.name, "criterion": servicio.criterion,
            "period_from": str(desde), "period_to": str(hasta), "total": _r(total), "currency": servicio.currency,
            "shares": shares}


# ── Coste total ──────────────────────────────────────────────────────────────

class CostesEnLote:
    """El coste de varias unidades en [desde, hasta], leyendo cada tabla UNA vez para todas.

    PENDIENTE 86 (16-12-2026): el cuadro de las unidades repetía por cada una proyectos, imputaciones, licencias,
    software y reparto (286 consultas con la demo de 10 años). `coste` de una unidad es un lote de una."""

    def __init__(self, db: Session, unidades: list, desde: date, hasta: date):
        self.db, self.unidades, self.desde, self.hasta = db, unidades, desde, hasta
        self.ids = [u.id for u in unidades]

    # ── Lecturas ──────────────────────────────────────────────────────────────

    @cached_property
    def proyectos(self) -> dict[str, list]:
        return proyectos_por_unidad(self.db, self.unidades)

    @cached_property
    def miembros(self) -> dict[str, set]:
        """{unidad: personas} de las del lote y, si hay servicios que repartir, de todas: se leen a la vez."""
        contexto = self._contexto
        todas = {u.id: u for u in [*self.unidades, *(contexto.unidades if contexto else ())]}
        miembros = U.miembros_ids_por_unidad(self.db, list(todas.values()))
        if contexto:
            contexto.miembros = miembros
        return miembros

    @cached_property
    def _servicios(self) -> list:
        return self.db.query(InternalSharedCost).filter(InternalSharedCost.is_active.is_(True)).all()

    @cached_property
    def _contexto(self) -> Optional[_Reparto]:
        return _Reparto(self.db, self.desde, self.hasta) if self._servicios else None

    @cached_property
    def _tarifas(self) -> dict[str, dict]:
        """{tabla interna: {perfil en minúsculas: tarifa}} de las unidades que repercuten a tarifa interna.

        M11 (auditoría 22-11-2026): sin «tarifa por defecto». Quien no tiene perfil en la tabla se repercute a su
        coste real (estándar de showback: coste conocido antes que una tarifa arbitraria)."""
        from app.models.advanced_config import RateEntry
        tablas = {u.internal_rate_table_id for u in self.unidades if u.cost_method == "tarifa_interna"} - {None}
        salida: dict = defaultdict(dict)
        if tablas:
            for e in self.db.query(RateEntry).filter(RateEntry.table_id.in_(tablas), RateEntry.is_active.isnot(False)):
                if e.billing_rate:
                    salida[e.table_id][(e.label or "").strip().lower()] = float(e.billing_rate)
        return salida

    @cached_property
    def _imputaciones(self) -> dict[str, list]:
        """{proyecto: horas y coste por persona}; las horas sin coste guardado, aparte y por día (`dia`)."""
        from app.models.imputation import Imputation as I
        pids = [p.id for lista in self.proyectos.values() for p in lista if not _es_precio_cerrado(p)]
        salida: dict = defaultdict(list)
        if pids:
            dia = case((I.cost_amount.is_(None), I.date), else_=None)
            for f in self.db.query(I.project_id, I.user_id, dia.label("dia"), func.sum(I.hours).label("horas"),
                                   func.sum(I.cost_amount, type_=Float).label("coste")).filter(
                    I.project_id.in_(pids), I.is_active.is_(True), I.date >= self.desde, I.date <= self.hasta,
                    I.hours > 0).group_by(I.project_id, I.user_id, dia):
                salida[f.project_id].append(f)
        return salida

    @cached_property
    def _personas(self) -> dict:
        from app.models.user import User
        ids = {f.user_id for filas in self._imputaciones.values() for f in filas}
        return {u.id: u for u in self.db.query(User).filter(User.id.in_(ids))} if ids else {}

    @cached_property
    def _hitos(self) -> dict[str, list]:
        from app.models.financial import ProjectMilestone
        pids = [p.id for lista in self.proyectos.values() for p in lista if _es_precio_cerrado(p)]
        salida: dict = defaultdict(list)
        if pids:
            for h in self.db.query(ProjectMilestone).filter(ProjectMilestone.project_id.in_(pids),
                                                            ProjectMilestone.is_active.is_(True)):
                salida[h.project_id].append(h)
        return salida

    @cached_property
    def _servicios_del_catalogo(self) -> dict[str, list]:
        """{unidad: [(servicio, nombre, precio interno, tickets resueltos)]} del periodo."""
        from app.models.service_desk.catalog import ServiceItem
        from app.models.service_desk.tickets import Ticket
        columnas = (Ticket.client_id, ServiceItem.id, ServiceItem.name, ServiceItem.internal_price)
        salida: dict = defaultdict(list)
        for cid, *fila in (_tickets_del_periodo(self.db, self.unidades, self.desde, self.hasta, resueltos=True)
                           .join(ServiceItem, ServiceItem.id == Ticket.service_item_id)
                           .filter(ServiceItem.internal_price.isnot(None))
                           .with_entities(*columnas, func.count(Ticket.id))
                           .group_by(*columnas).order_by(ServiceItem.name)):
            salida[cid].append(fila)
        return salida

    @cached_property
    def _lineas_de_alm(self) -> list:
        # A63 (auditoría 22-11-2026): un fallo del coste de ALM se propaga; el cargo no se emite incompleto.
        from app.services import alm_costes
        return alm_costes.lineas(self.db, self.desde, self.hasta)

    @cached_property
    def _alm_por(self) -> tuple[dict, dict, dict, dict]:
        """Posiciones de las líneas de ALM por cliente, centro de coste, persona titular y licencia."""
        cliente, centro, persona, licencia = (defaultdict(list) for _ in range(4))
        for i, li in enumerate(self._lineas_de_alm):
            cliente[li.client_id].append(i)
            centro[li.cost_center_id].append(i)
            licencia[li.license_id].append(i)
            if li.holder_type == "user":
                persona[li.holder_id].append(i)
        return cliente, centro, persona, licencia

    @cached_property
    def _aplicaciones(self) -> dict[str, list]:
        """{unidad: sus aplicaciones}: las de sus miembros y las que tienen instancias en ella."""
        from app.models.cmdb_software import SoftwareInstance, SoftwareProduct
        instaladas: dict = defaultdict(set)
        for cid, pid in self.db.query(SoftwareInstance.client_id, SoftwareInstance.product_id).filter(
                SoftwareInstance.client_id.in_(self.ids), SoftwareInstance.is_active.is_(True)).distinct():
            instaladas[cid].add(pid)
        productos = self.db.query(SoftwareProduct).filter(SoftwareProduct.is_active.is_(True), or_(
            SoftwareProduct.owner_user_id.in_(set().union(*(self.miembros[uid] for uid in self.ids))),
            SoftwareProduct.id.in_(set().union(*instaladas.values())))).all()
        salida = {}
        for uid in self.ids:
            propios = [p for p in productos if p.owner_user_id in self.miembros[uid]]
            salida[uid] = propios + [p for p in productos
                                     if p.id in instaladas[uid] and p.owner_user_id not in self.miembros[uid]]
        return salida

    @cached_property
    def _de_los_productos(self) -> tuple[dict, dict, dict]:
        """({producto: licencias enlazadas}, {producto: instancias activas}, {proyecto: coste de sus horas})."""
        from app.models.cmdb_software import SoftwareInstance, SoftwareProductLicense
        from app.models.imputation import Imputation
        productos = {p.id: p for lista in self._aplicaciones.values() for p in lista}
        licencias: dict = defaultdict(set)
        if not productos:
            return licencias, {}, {}
        for pid, lid in self.db.query(SoftwareProductLicense.product_id, SoftwareProductLicense.license_id).filter(
                SoftwareProductLicense.product_id.in_(productos)):
            licencias[pid].add(lid)
        instancias = dict(self.db.query(SoftwareInstance.product_id, func.count(SoftwareInstance.id)).filter(
            SoftwareInstance.product_id.in_(productos), SoftwareInstance.is_active.is_(True))
            .group_by(SoftwareInstance.product_id).all())
        pids = {p.project_id for p in productos.values()} - {None}
        horas = dict(self.db.query(Imputation.project_id, func.sum(Imputation.cost_amount)).filter(
            Imputation.project_id.in_(pids), Imputation.is_active.is_(True), Imputation.date >= self.desde,
            Imputation.date <= self.hasta).group_by(Imputation.project_id).all()) if pids else {}
        return licencias, instancias, horas

    @cached_property
    def _repartos(self) -> list[tuple]:
        """[(servicio, {unidad: su cuota})] de los servicios compartidos activos."""
        return [(s, {x["client_id"]: x for x in reparto(self.db, s, self.desde, self.hasta,
                                                        contexto=self._contexto)["shares"]}) for s in self._servicios]

    # ── Lo de cada unidad ─────────────────────────────────────────────────────

    def _moneda(self, unidad) -> str:
        from app.services.settings_service import por_empresa
        return por_empresa.moneda_de_empresa(self.db, unidad.organization_id)

    def _horas(self, unidad) -> list[dict]:
        from app.services import cost_service
        tarifas = self._tarifas.get(unidad.internal_rate_table_id, {}) if unidad.cost_method == "tarifa_interna" else {}
        salida = []
        for p in self.proyectos[unidad.id]:
            horas = importe = 0.0
            for f in self._imputaciones.get(p.id, ()):
                u, n = self._personas.get(f.user_id), float(f.horas)
                tarifa = tarifas.get(((u.job_title if u else "") or "").strip().lower())
                horas += n
                if tarifa:
                    importe += n * tarifa
                elif f.dia is None:
                    importe += float(f.coste)
                elif u:
                    dia = date.fromisoformat(f.dia) if isinstance(f.dia, str) else f.dia   # texto en SQLite
                    importe += n * float(cost_service.cost_per_hour(self.db, u, dia, p.id) or 0)
            if horas:
                salida.append(_linea("horas", f"{p.code} {p.name}", importe, project=p, quantity=horas,
                                     unit_amount=importe / horas, ref=p.id))
        return salida

    def _precio_cerrado(self, unidad) -> list[dict]:
        lineas = (_linea_de_precio_cerrado(p, self._hitos.get(p.id, []), self.desde, self.hasta)
                  for p in self.proyectos[unidad.id] if _es_precio_cerrado(p))
        return [li for li in lineas if li is not None]

    def _catalogo(self, unidad) -> list[dict]:
        return [_linea("catalogo", nombre, n * float(precio), quantity=n, unit_amount=float(precio), ref=sid)
                for sid, nombre, precio, n in self._servicios_del_catalogo.get(unidad.id, ()) if precio]

    def _alm(self, unidad) -> tuple[list[dict], set]:
        """Líneas de ALM de la unidad y los ids de licencia ya contados."""
        from app.services import alm_costes
        cliente, centro, persona, _ = self._alm_por
        suyas = set(cliente.get(unidad.id, ()))
        if unidad.cost_center_id:
            suyas.update(centro.get(unidad.cost_center_id, ()))
        for uid in self.miembros[unidad.id]:
            suyas.update(persona.get(uid, ()))
        moneda, fx, agregado, licencias = self._moneda(unidad), {}, {}, set()
        for li in (self._lineas_de_alm[i] for i in sorted(suyas)):
            fuente = "activos" if li.resource_type == "asset" else "licencias"
            a = agregado.setdefault((fuente, li.resource_id), [li.resource_name, 0.0, 0])
            a[1] += alm_costes._convertir(self.db, li.amount, li.currency, moneda, self.hasta, fx)
            a[2] = max(a[2], li.days)
            if li.license_id:
                licencias.add(li.license_id)
        return [_linea(f, nombre, imp, quantity=dias, ref=rid)
                for (f, rid), (nombre, imp, dias) in agregado.items()], licencias

    def tco(self, unidad, excluir_licencias: Optional[set] = None) -> list[tuple]:
        """[(producto, {licencias enlazadas, horas de su proyecto y total del periodo})] de sus aplicaciones."""
        from app.services import alm_costes
        enlazadas, instancias, horas = self._de_los_productos
        moneda, fx, salida = self._moneda(unidad), {}, []
        for p in self._aplicaciones[unidad.id]:
            de_horas = float(horas.get(p.project_id) or 0)
            # A63: sin tragar el error (antes, licencias = 0 en silencio).
            posiciones = sorted(i for lid in enlazadas.get(p.id, set()) - (excluir_licencias or set())
                                for i in self._alm_por[3].get(lid, ()))
            licencias = sum(alm_costes._convertir(self.db, li.amount, li.currency, moneda, self.hasta, fx)
                            for li in (self._lineas_de_alm[i] for i in posiciones))
            salida.append((p, {"product_id": p.id, "name": p.name, "instances": instancias.get(p.id, 0),
                               "licenses": _r(licencias), "hours": _r(de_horas), "total": _r(licencias + de_horas)}))
        return salida

    def _software(self, unidad, ya_contadas: set) -> list[dict]:
        suyos = {p.id for p in self.proyectos[unidad.id]}
        # Las horas de un proyecto de la propia unidad ya están en «horas».
        importes = ((p, t["licenses"] + (0 if p.project_id in suyos else t["hours"]))
                    for p, t in self.tco(unidad, ya_contadas))
        return [_linea("software", p.name, importe, ref=p.id) for p, importe in importes if importe]

    def _reparto(self, unidad) -> list[dict]:
        salida = []
        for s, cuotas in self._repartos:
            if s.organization_id and unidad.organization_id and s.organization_id != unidad.organization_id:
                continue
            mia = cuotas.get(unidad.id)
            if mia and mia["amount"]:
                salida.append(_linea("reparto", f"{s.name} ({mia['pct']} %)", mia["amount"], quantity=mia["driver"],
                                     ref=s.id))
        return salida

    def coste(self, unidad) -> dict:
        """Líneas y totales por fuente de la unidad, con los tipos de cambio que le faltaron."""
        from app.services.currency_rates_service import TiposQueFaltan
        with TiposQueFaltan() as faltan:
            alm, contadas = self._alm(unidad)
            lineas = (self._horas(unidad) + self._precio_cerrado(unidad) + self._catalogo(unidad) + alm
                      + self._software(unidad, contadas) + self._reparto(unidad))
        por_fuente = {f: 0.0 for f in FUENTES}
        for li in lineas:
            por_fuente[li["source"]] = _r(por_fuente[li["source"]] + li["amount"])
        return {"from": str(self.desde), "to": str(self.hasta), "currency": self._moneda(unidad),
                "total": _r(sum(por_fuente.values())), "by_source": por_fuente, "lines": lineas,
                "fx_warnings": sorted(faltan)}


def coste(db: Session, unidad, desde: date, hasta: date) -> dict:
    """Líneas y totales por fuente de la unidad en [desde, hasta]."""
    return CostesEnLote(db, [unidad], desde, hasta).coste(unidad)


def tco(db: Session, unidad, year: int) -> dict:
    from app.core import timeutil
    lote = CostesEnLote(db, [unidad], date(year, 1, 1), min(date(year, 12, 31), timeutil.today()))
    items = [t for _, t in lote.tco(unidad)]
    return {"year": year, "currency": lote._moneda(unidad), "items": sorted(items, key=lambda x: -x["total"])}


# ── Servicios compartidos (CRUD) ─────────────────────────────────────────────

def servicio_dict(s) -> dict:
    return {"id": s.id, "name": s.name, "description": s.description, "monthly_amount": _r(s.monthly_amount),
            "currency": s.currency, "criterion": s.criterion, "fixed_shares": _cuotas_fijas(s),
            "is_active": bool(s.is_active)}


def listar_servicios(db: Session) -> list[dict]:
    return [servicio_dict(s) for s in db.query(InternalSharedCost).order_by(InternalSharedCost.name)]


def _servicio_o_404(db: Session, sid: str):
    s = db.get(InternalSharedCost, sid)
    if s is None:
        raise error(404, "no_encontrado", detail="Servicio compartido no encontrado", que="servicio_compartido")
    return s


def guardar_servicio(db: Session, actor, datos: dict, sid: Optional[str] = None) -> dict:
    from app.services.audit import audit_log
    from app.services.settings_service import por_empresa
    s = _servicio_o_404(db, sid) if sid else InternalSharedCost(
        organization_id=actor.organization_id, created_by=actor.id,
        currency=por_empresa.moneda_de_empresa(db, actor.organization_id))
    antes = servicio_dict(s) if sid else None
    criterio = datos.get("criterion", s.criterion or "usuarios")
    if criterio not in CRITERIOS_REPARTO:
        raise error(422, "interno_criterio_no_valido", valor=criterio)
    for campo in ("name", "description", "monthly_amount", "currency", "criterion", "is_active"):
        if campo in datos and datos[campo] is not None:
            setattr(s, campo, datos[campo])
    if "fixed_shares" in datos:
        s.fixed_shares = json.dumps({str(k): float(v) for k, v in (datos["fixed_shares"] or {}).items()})
    if s.criterion == "fijo":
        suma = round(sum(_cuotas_fijas(s).values()), 2)
        if abs(suma - 100) > 0.01:
            raise error(422, "interno_reparto_fijo_no_suma", suma=suma)
    db.add(s)
    db.flush()
    audit_log(db, actor, "UPDATE" if sid else "CREATE", "internal_shared_cost", s.id, s.name,
              old_values=antes, new_values=servicio_dict(s))
    db.commit()
    return servicio_dict(s)


def borrar_servicio(db: Session, actor, sid: str) -> None:
    from app.services.audit import audit_log
    s = _servicio_o_404(db, sid)
    audit_log(db, actor, "DELETE", "internal_shared_cost", s.id, s.name, old_values=servicio_dict(s))
    db.delete(s)
    db.commit()


def reparto_de_servicio(db: Session, actor, sid: str, texto_periodo: str) -> dict:
    desde, hasta = periodo(texto_periodo)
    r = reparto(db, _servicio_o_404(db, sid), desde, hasta, actor)
    r["period"] = texto_periodo
    return r
