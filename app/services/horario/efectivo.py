"""El horario efectivo de una persona en un día: la ÚNICA fuente de verdad.

Qué horas trabaja cada persona cada día, en este orden:

1. **Cambio del cuadrante** (`asignaciones_de_turno`): el turno (o libre) de
   ese día. Manda sobre todo.
2. **Rotación** (`patrones_de_turnos`): el turno que le toca en su ciclo (o
   libre).
3. **Jornada asignada** (`asignaciones_de_jornada`): la de mayor prioridad que
   le aplique ese día (persona, grupo, equipo, departamento, sede o empresa;
   permanente, con fechas o cada año —verano—).
4. **Empresa**: los días de `PLANNING_WORKDAYS`, desde `DEFAULT_WORKDAY_START`,
   con su jornada semanal (`weekly_capacity_hours`) repartida entre esos días
   (o `DEFAULT_WORKING_HOURS_PER_DAY`).

Sobre ese horario teórico se quitan:

- los **festivos** de la empresa (sin sede ni `applies_to`), de su **sede**
  (`holidays.office_id`) o de su país/ciudad (`applies_to`), salvo en un turno
  que `trabaja_festivos`;
- los días **fuera de contrato** de un externo (`externos.disponibilidad`);
- sus **ausencias** (por defecto las aprobadas): un día entero, medio día (la
  segunda mitad el primer día y la primera el último) o por horas (la franja
  `start_time`–`end_time` dentro de su horario; sin franja, las horas por el
  final).

Un turno que cruza la medianoche cuenta en el día en que empieza.

Lo usan el planificador (CPM, carga, nivelación), las reservas, la capacidad,
la previsión, la rejilla persona×día, las ausencias (días que cuentan, horas
de una petición) y los saldos (conversión días↔horas por persona). Solo lee.
"""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cache, lru_cache
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.services.horario import tramos as tr
from app.services.horario.tramos import Tramo
from app.core.memo_de_lectura import ambito, memo
from app.models.advanced_config import Office
from app.models.billing_reports import ApprovalGroup
from app.models.horario import AsignacionDeJornada, JornadaLaboral
from app.models.resources import Absence
from app.models.settings import Holiday
from app.models.user import User
from app.services.externos.disponibilidad import ventanas
from sqlalchemy import event, inspect
from sqlalchemy.orm import lazyload

ESPECIFICIDAD = {"persona": 6, "grupo": 5, "equipo": 4, "departamento": 3, "sede": 2, "empresa": 1}
AMBITOS = tuple(ESPECIFICIDAD)
MAX_DIAS = 1100


def _json(v, defecto):
    try:
        return json.loads(v) if v else defecto
    except (TypeError, ValueError):
        return defecto


def dias(desde: date, hasta: date) -> list[date]:
    return [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]


@dataclass
class AusenciaEnDia:
    id: str
    tipo_id: Optional[str]
    tipo: str
    estado: str
    tramos: tuple[Tramo, ...]
    completa: bool
    modo: str

    def a_dict(self) -> dict:
        return {"id": self.id, "tipo_id": self.tipo_id, "tipo": self.tipo, "estado": self.estado,
                "tramos": tr.a_lista(self.tramos), "horas": tr.total_horas(self.tramos), "completa": self.completa,
                "modo": self.modo}


@lru_cache(maxsize=8192)
def _horas_netas(del_dia: tuple[Tramo, ...], pausa_minutos: int, tramos: tuple[Tramo, ...]) -> float:
    """Horas de `tramos` descontando su parte de la pausa del día. Función pura: la plantilla repite unas pocas
    combinaciones y las pantallas la piden varias veces por persona y día (PENDIENTE 89)."""
    bruto = tr.total_horas(del_dia)
    if bruto <= 0:
        return 0.0
    parte = tr.total_horas(tramos)
    return round(max(0.0, parte - (pausa_minutos / 60) * (parte / bruto)), 4)


@dataclass
class DiaEfectivo:
    fecha: date
    tramos: tuple[Tramo, ...] = ()
    pausa_minutos: int = 0
    origen: str = "empresa"                 # cambio | rotacion | jornada | empresa
    turno_id: Optional[str] = None
    jornada_id: Optional[str] = None
    festivo: Optional[str] = None
    trabaja_festivo: bool = False
    fuera_de_contrato: bool = False
    ausencias: list[AusenciaEnDia] = field(default_factory=list)

    # ── Horas ────────────────────────────────────────────────────────────────
    def _neto(self, tramos: Iterable[Tramo]) -> float:
        """Horas de unos tramos del día descontando la parte proporcional de la pausa."""
        return _horas_netas(tuple(self.tramos), self.pausa_minutos, tuple(tramos))

    @property
    def horas_teoricas(self) -> float:
        """Las del turno o la jornada, antes de festivos, contrato y ausencias."""
        return self._neto(self.tramos)

    @property
    def es_festivo_no_trabajado(self) -> bool:
        return bool(self.festivo) and not self.trabaja_festivo

    @property
    def libres(self) -> tuple[Tramo, ...]:
        """Los tramos en que de verdad trabaja (sin festivo, contrato ni ausencias)."""
        if self.fuera_de_contrato or self.es_festivo_no_trabajado:
            return ()
        quitar: list[Tramo] = []
        for a in self.ausencias:
            quitar.extend(a.tramos)
        return tr.restar(self.tramos, quitar)

    @property
    def horas(self) -> float:
        return self._neto(self.libres)

    def horas_sin(self, estados: tuple = ("pending", "waitlisted")) -> float:
        """Horas disponibles sin contar las ausencias en esos estados (las pendientes aún no quitan nada)."""
        if self.fuera_de_contrato or self.es_festivo_no_trabajado:
            return 0.0
        quitar = [t for a in self.ausencias if a.estado not in estados for t in a.tramos]
        return self._neto(tr.restar(self.tramos, quitar))

    @property
    def laborable(self) -> bool:
        """Le toca trabajar ese día (horario y no festivo ni fuera de contrato), aunque esté ausente."""
        return self.horas_teoricas > 0 and not self.fuera_de_contrato and not self.es_festivo_no_trabajado

    @property
    def disponible(self) -> bool:
        return self.horas > 0

    def desglose(self) -> dict:
        """Horas teóricas, de festivo, fuera de contrato, de ausencia y disponibles (suman)."""
        teo = self.horas_teoricas
        fuera = teo if self.fuera_de_contrato else 0.0
        fest = teo if (not self.fuera_de_contrato and self.es_festivo_no_trabajado) else 0.0
        aus = 0.0 if (fuera or fest) else round(teo - self.horas, 4)
        return {"teoricas": teo, "festivo": fest, "fuera_de_contrato": fuera, "ausencia": aus, "disponibles": self.horas}

    def a_dict(self) -> dict:
        return {"fecha": self.fecha.isoformat(), "origen": self.origen, "turno_id": self.turno_id,
                "jornada_id": self.jornada_id, "tramos": tr.a_lista(self.tramos), "pausa_minutos": self.pausa_minutos,
                "festivo": self.festivo, "trabaja_festivo": self.trabaja_festivo,
                "fuera_de_contrato": self.fuera_de_contrato, "laborable": self.laborable,
                "horas_teoricas": round(self.horas_teoricas, 2), "horas": round(self.horas, 2),
                "libres": tr.a_lista(self.libres), "ausencias": [a.a_dict() for a in self.ausencias]}


# ── Datos de la empresa (una vez por cálculo) ────────────────────────────────

@dataclass
class _Empresa:
    org: Optional[str]
    dias_laborables: frozenset
    horas_por_dia: float
    inicio: int
    turnos: dict
    jornadas: dict
    asignaciones: list
    oficinas: dict
    grupos: dict            # user_id -> [grupo_id]
    tramos_de_jornadas: dict = field(default_factory=dict)  # (jornada_id, día de la semana) -> tramos
    selectores: dict = field(default_factory=dict)  # ids de asignaciones -> la que manda cada día


def _empresa(db: Session, org: Optional[str]) -> _Empresa:
    """Lo de la empresa que necesita el horario, UNA vez por sesión y empresa.

    M25 (auditoría 22-11-2026): las reglas de horas extra, la bandeja y la
    medición del día llamaban aquí por cada persona y día y recargaban seis
    tablas cada vez. Ahora se guarda en `db.info` (vive lo que la sesión: una
    petición o una pasada del worker) y se descarta al confirmar o deshacer.
    """
    memo = db.info.setdefault("_horario_empresa", {})
    if org not in memo:
        memo[org] = _cargar_empresa(db, org)
        _limpiar_al_confirmar(db)
    return memo[org]


def _limpiar_al_confirmar(db: Session) -> None:
    if db.info.get("_horario_empresa_escucha"):
        return
    db.info["_horario_empresa_escucha"] = True

    def _limpiar(sesion, *_a):
        sesion.info.pop("_horario_empresa", None)

    event.listen(db, "after_commit", _limpiar)
    event.listen(db, "after_rollback", _limpiar)


def _cargar_empresa(db: Session, org: Optional[str]) -> _Empresa:
    # import tardío: ciclo con app.services.ausencias.turnos
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.planificador.calendario import interpretar_dias_laborables
    from app.services.ausencias import turnos as turnos_srv  # import tardío: ídem
    # import tardío: los tests sustituyen `get_runtime_float`
    from app.services.settings_service import get_runtime_float, get_runtime_str
    try:
        laborables = interpretar_dias_laborables(get_runtime_str(db, "PLANNING_WORKDAYS", org))
    except ValueError:
        laborables = frozenset({1, 2, 3, 4, 5})
    horas = float(get_runtime_float(db, "DEFAULT_WORKING_HOURS_PER_DAY", org) or 8.0)
    try:
        inicio = tr.minutos(get_runtime_str(db, "DEFAULT_WORKDAY_START", org) or "09:00")
    except (ValueError, TypeError):
        inicio = 9 * 60
    # Auditoría 22-11-2026 (A30): de la empresa `org` (antes, bajo
    # `sin_filtro_de_tenant`, se mezclaban las jornadas de todas y entraban en un
    # informe firmado).
    def _de_la_empresa(q, modelo):
        return q.filter(modelo.organization_id == org) if org and hasattr(modelo, "organization_id") else q

    # PENDIENTE 79: las asignaciones de las jornadas activas y sus jornadas en UNA consulta (antes, tres: jornadas,
    # su `asignaciones` en `selectin` y las asignaciones). Solo se usan las jornadas que tienen asignación.
    q = db.query(AsignacionDeJornada, JornadaLaboral) \
        .join(JornadaLaboral, JornadaLaboral.id == AsignacionDeJornada.jornada_id) \
        .options(lazyload(JornadaLaboral.asignaciones)).filter(JornadaLaboral.activo.is_(True))
    filas = _de_la_empresa(_de_la_empresa(q, AsignacionDeJornada), JornadaLaboral).all()
    asignaciones = [a for a, _j in filas]
    jornadas = {j.id: j for _a, j in filas}
    # Los grupos solo sirven para las asignaciones de ámbito «grupo» (`_aplica`): sin ellas no se leen.
    grupos: dict = defaultdict(list)
    for g in (_de_la_empresa(db.query(ApprovalGroup), ApprovalGroup).all()
              if any(a.ambito == "grupo" for a in asignaciones) else ()):
        for uid in _json(getattr(g, "member_ids", None), []) or []:
            grupos[uid].append(g.id)
    return _Empresa(org=org, dias_laborables=laborables, horas_por_dia=horas, inicio=inicio,
                    turnos={t.id: t for t in turnos_srv.turnos(db, incluir_inactivos=True)},
                    jornadas=jornadas, asignaciones=asignaciones,
                    oficinas={o.id: o for o in _de_la_empresa(db.query(Office), Office).all()}, grupos=dict(grupos))


def _vigente(a, d: date) -> bool:
    if a.recurrente_anual and a.desde and a.hasta:
        md, ini, fin = (d.month, d.day), (a.desde.month, a.desde.day), (a.hasta.month, a.hasta.day)
        return ini <= md <= fin if ini <= fin else (md >= ini or md <= fin)
    return not ((a.desde and d < a.desde) or (a.hasta and d > a.hasta))


def _aplica(a, u, grupos: list) -> bool:
    v = (a.valor or "").strip()
    if a.ambito == "empresa":
        return True
    if a.ambito == "persona":
        return v == u.id
    if a.ambito == "sede":
        return bool(u.office_id) and v == u.office_id
    if a.ambito == "grupo":
        return v in grupos
    if a.ambito == "departamento":
        return bool(u.department) and v.lower() == (u.department or "").lower()
    if a.ambito == "equipo":
        return bool(u.team) and v.lower() == (u.team or "").lower()
    return False


def jornada_que_aplica(asignaciones: list, u, grupos: list, d: date):
    """La asignación que manda ese día: prioridad, concreción, temporal, más reciente."""
    candidatas = [a for a in asignaciones if _aplica(a, u, grupos) and _vigente(a, d)]
    if not candidatas:
        return None
    return max(candidatas, key=_orden_de_jornada)


def _orden_de_jornada(a) -> tuple:
    """Prioridad, concreción, temporal, más reciente (el id desempata: nunca hay dos iguales)."""
    return (a.prioridad or 0, ESPECIFICIDAD.get(a.ambito, 0), 1 if (a.desde or a.hasta) else 0, a.desde or date.min,
            str(a.id))


def _siempre_vigente(a) -> bool:
    return not (a.recurrente_anual and a.desde and a.hasta) and not a.desde and not a.hasta


def _selector_de_jornada(propias: list):
    """`jornada_que_aplica` para una persona cuyas asignaciones (`propias`) ya se sabe que le aplican: la mejor de
    las que valen siempre se calcula una vez y cada día solo se miran las que tienen fechas (PENDIENTE 79; mismo
    resultado: el orden no tiene empates)."""
    fijas = [a for a in propias if _siempre_vigente(a)]
    con_fechas = [a for a in propias if not _siempre_vigente(a)]
    mejor_fija = max(fijas, key=_orden_de_jornada) if fijas else None
    claves = {id(a): _orden_de_jornada(a) for a in propias}

    def elegir(d: date):
        mejor = mejor_fija
        for a in con_fechas:
            if _vigente(a, d) and (mejor is None or claves[id(a)] > claves[id(mejor)]):
                mejor = a
        return mejor
    return elegir


def tramos_de_jornada(j, d: date) -> tuple[Tramo, ...]:
    semana = _json(j.semana, {}) or {}
    try:
        return tr.de_lista(semana.get(str(d.isoweekday())) or [])
    except ValueError:
        return ()


def _festivo(festivos_del_dia: list, oficina) -> Optional[str]:
    """El nombre del festivo que le toca (empresa, su sede o su país/ciudad), o None."""
    for h in festivos_del_dia:
        if getattr(h, "office_id", None):
            if oficina is not None and h.office_id == oficina.id:
                return h.name
            continue
        destino = (h.applies_to or "").strip().lower()
        if not destino:
            return h.name
        if oficina is not None and destino in {(oficina.country or "").strip().lower(), (oficina.name or "").strip().lower(),
                                               (oficina.city or "").strip().lower(), oficina.id.lower()}:
            return h.name
    return None


def _org_de(db: Session, usuarios: list) -> Optional[str]:
    org = (db.info or {}).get("organization_id")
    if org:
        return org
    return next((u.organization_id for u in usuarios if getattr(u, "organization_id", None)), None)


# ── El cálculo ───────────────────────────────────────────────────────────────

def _festivos_de_la_empresa(db: Session, org: Optional[str], desde: date, hasta: date) -> dict:
    """{fecha: [festivos]} del rango (de la empresa `org` si la hay)."""

    def cargar(d0: date, d1: date):
        fest_q = db.query(Holiday).filter(Holiday.date >= d0, Holiday.date <= d1)
        if org:
            fest_q = fest_q.filter(Holiday.organization_id == org)
        return fest_q.all()
    amb = ambito(db, None, desde, hasta)
    if amb is not None:  # PENDIENTE 79: los del ámbito una vez; cada rango los filtra
        filas = [h for h in memo(db, ("festivos_de_la_empresa", org, amb), lambda: cargar(amb.desde, amb.hasta))
                 if desde <= h.date <= hasta]
    else:
        filas = memo(db, ("festivos_de_la_empresa", org, desde, hasta), lambda: cargar(desde, hasta))
    festivos: dict = defaultdict(list)
    for h in filas:
        festivos[h.date].append(h)
    return festivos


def _horas_por_dia(u, emp: _Empresa) -> float:
    """Su capacidad semanal repartida entre los días laborables, o la de la empresa."""
    n_lab = len(emp.dias_laborables) or 5
    semana_h = float(u.weekly_capacity_hours) if u.weekly_capacity_hours else None
    return (semana_h / n_lab) if semana_h else emp.horas_por_dia


def _poner_turno(dia: DiaEfectivo, tid: Optional[str], origen: str, emp: _Empresa, sede):
    """El día sale del cuadrante (rotación o cambio). Devuelve la oficina que manda
    para los festivos: la de la persona o, si no tiene, la del turno."""
    # import tardío: ciclo con app.services.ausencias.turnos
    from app.services.ausencias import turnos as turnos_srv
    dia.origen = origen
    t = emp.turnos.get(tid) if tid else None
    if t is None:
        return sede
    dia.turno_id = t.id
    dia.tramos = turnos_srv.tramos_de_turno(t)
    dia.pausa_minutos = int(t.pausa_minutos or 0)
    dia.trabaja_festivo = bool(t.trabaja_festivos)
    if sede is None and t.office_id:
        return emp.oficinas.get(t.office_id)
    return sede


def _poner_jornada(dia: DiaEfectivo, u, grupos: list, emp: _Empresa, horas_dia: float, elegir=None) -> None:
    """Sin cuadrante: la jornada asignada que aplica o, si no hay, la de la empresa. `elegir`: la asignación del día
    para esta persona (`_selector_de_jornada`, PENDIENTE 79); sin él, `jornada_que_aplica` con todas."""
    d = dia.fecha
    a = elegir(d) if elegir is not None else jornada_que_aplica(emp.asignaciones, u, grupos, d)
    if a is not None:
        j = emp.jornadas[a.jornada_id]
        dia.origen, dia.jornada_id = "jornada", j.id
        clave = (j.id, d.isoweekday())  # PENDIENTE 79: el JSON de la semana se interpreta una vez por día de semana
        if clave not in emp.tramos_de_jornadas:
            emp.tramos_de_jornadas[clave] = tramos_de_jornada(j, d)
        dia.tramos = emp.tramos_de_jornadas[clave]
        dia.pausa_minutos = int(j.pausa_minutos or 0) if dia.tramos else 0
    elif d.isoweekday() in emp.dias_laborables and horas_dia > 0:
        fin = min(emp.inicio + int(round(horas_dia * 60)), emp.inicio + tr.DIA)
        dia.tramos = (Tramo(emp.inicio, fin),) if fin > emp.inicio else ()


def _semana_fija(u, grupos: list, emp: _Empresa, horas_dia: float, propias: list, elegir, desde: date) -> Optional[dict]:
    """{día de la semana: (tramos, pausa, origen, jornada)} si ninguna asignación de la persona depende de la fecha:
    todas sus semanas son iguales y se calculan una vez (PENDIENTE 89). Si alguna tiene fechas, None."""
    if not all(_siempre_vigente(a) for a in propias):
        return None
    semana = {}
    for d in dias(desde, desde + timedelta(days=6)):
        dia = DiaEfectivo(fecha=d)
        _poner_jornada(dia, u, grupos, emp, horas_dia, elegir)
        semana[d.weekday()] = (dia.tramos, dia.pausa_minutos, dia.origen, dia.jornada_id)
    return semana


def _horario_de_persona(u, emp: _Empresa, plan: dict, festivos: dict, contrato, desde: date,
                        hasta: date) -> dict[date, DiaEfectivo]:
    """{fecha: DiaEfectivo} de una persona, sin ausencias."""
    grupos = emp.grupos.get(u.id, [])
    horas_dia = _horas_por_dia(u, emp)
    sede = emp.oficinas.get(u.office_id) if u.office_id else None
    # PENDIENTE 79: qué asignaciones de jornada le aplican no depende del día (`_aplica`); antes se miraban todas
    # las de la empresa cada día (110 000 llamadas en la bandeja de ausencias).
    propias = [a for a in emp.asignaciones if _aplica(a, u, grupos)]
    quien = tuple(a.id for a in propias)  # PENDIENTE 88: la plantilla comparte pocas combinaciones de asignaciones
    elegir = emp.selectores.get(quien) or emp.selectores.setdefault(quien, cache(_selector_de_jornada(propias)))
    semana = _semana_fija(u, grupos, emp, horas_dia, propias, elegir, desde)
    por_dia: dict[date, DiaEfectivo] = {}
    for d in dias(desde, hasta):
        tid, origen = plan.get((u.id, d), (None, None))
        oficina = sede
        if origen:
            dia = DiaEfectivo(fecha=d)
            oficina = _poner_turno(dia, tid, origen, emp, sede)
        elif semana is not None:
            tramos, pausa, de, jornada_id = semana[d.weekday()]
            dia = DiaEfectivo(d, tramos, pausa, de, None, jornada_id)
        else:
            dia = DiaEfectivo(fecha=d)
            _poner_jornada(dia, u, grupos, emp, horas_dia, elegir)
        del_dia = festivos.get(d)
        dia.festivo = _festivo(del_dia, oficina) if del_dia else None
        dia.fuera_de_contrato = contrato is not None and not contrato.contiene(d)
        por_dia[d] = dia
    return por_dia


def personas(db: Session, ids: list) -> dict:
    """{id: User} de esas personas. PENDIENTE 79: dentro de un ámbito de lectura que las cubre, las del ámbito se
    leen una vez (la bandeja pedía las mismas personas en cada horario)."""

    def cargar(ids_) -> dict:
        return {u.id: u for u in db.query(User).filter(User.id.in_(ids_)).all()} if ids_ else {}
    amb = ambito(db, ids)
    if amb is None:
        return cargar(ids)
    todas = memo(db, ("personas", amb), lambda: _del_mapa_o_cargar(db, sorted(amb.personas), cargar))
    return {i: todas[i] for i in ids if i in todas}


def _del_mapa_o_cargar(db: Session, ids: list, cargar) -> dict:
    """Las personas que ya están en la sesión (sin caducar: p. ej., las que trajo la bandeja con sus ausencias) y
    las demás en una consulta."""
    # import tardío: sqlalchemy.orm.util no se carga al arrancar
    from sqlalchemy.orm.util import identity_key
    hallados = {}
    for i in ids:
        u = db.identity_map.get(identity_key(User, i))
        if u is not None and not inspect(u).expired_attributes:
            hallados[i] = u
    faltan = [i for i in ids if i not in hallados]
    return {**hallados, **cargar(faltan)} if faltan else hallados


def horarios(db: Session, user_ids: Iterable[str], desde: date, hasta: date, *,
             estados_ausencia: Optional[tuple] = ("approved",), excluir_ausencia: Optional[str] = None,
             org: Optional[str] = None) -> dict[str, dict[date, DiaEfectivo]]:
    """{user_id: {fecha: DiaEfectivo}} de [desde, hasta]. `estados_ausencia=None`: sin ausencias."""
    # import tardío: ciclo con app.services.ausencias.turnos
    from app.services.ausencias import turnos as turnos_srv

    ids = sorted({u for u in user_ids if u})
    if not ids or hasta < desde:
        return {}
    if (hasta - desde).days + 1 > MAX_DIAS:
        hasta = desde + timedelta(days=MAX_DIAS - 1)
    usuarios = personas(db, ids)
    emp = _empresa(db, org or _org_de(db, list(usuarios.values())))
    plan = turnos_srv.plan_crudo(db, desde, hasta, ids)
    festivos = _festivos_de_la_empresa(db, emp.org, desde, hasta)
    contratos = ventanas(db, ids)
    salida: dict[str, dict[date, DiaEfectivo]] = {}
    for uid in ids:
        u = usuarios.get(uid)
        if u is not None:
            salida[uid] = _horario_de_persona(u, emp, plan, festivos, contratos.get(uid), desde, hasta)
    if estados_ausencia:
        _aplicar_ausencias(db, salida, ids, desde, hasta, estados_ausencia, excluir_ausencia)
    return salida


def _aplicar_ausencias(db: Session, salida: dict, ids: list, desde: date, hasta: date, estados: tuple,
                       excluir: Optional[str]) -> None:
    q = db.query(Absence).filter(Absence.user_id.in_(ids), Absence.is_active.is_(True),
                                 Absence.start_date <= hasta, Absence.end_date >= desde)
    q = q.filter(Absence.status.in_(list(estados)))
    if excluir:
        q = q.filter(Absence.id != excluir)
    for a in q.all():
        dias_persona = salida.get(a.user_id) or {}
        for d, tramos in tramos_de_ausencia(a, dias_persona).items():
            dia = dias_persona.get(d)
            if dia is None:
                continue
            dia.ausencias.append(AusenciaEnDia(
                id=a.id, tipo_id=a.absence_type_id, tipo=a.type, estado=str(getattr(a.status, "value", a.status)),
                tramos=tramos, completa=tr.total_horas(tramos) >= tr.total_horas(dia.tramos) - 1e-9,
                modo=a.modo or ("horas" if a.start_time else "dias")))


def tramos_de_ausencia(a, dias_persona: dict) -> dict[date, tuple[Tramo, ...]]:
    """Los tramos que una ausencia quita cada día de su horario (los días del
    rango que estén en `dias_persona`). Sirve igual para una ausencia guardada
    que para una petición sin guardar."""
    salida: dict[date, tuple[Tramo, ...]] = {}
    rango = [d for d in dias(a.start_date, a.end_date) if d in dias_persona]
    if a.start_time is not None and a.end_time is not None:
        for d in rango:
            salida[d] = tr.franja_en_dia(a.start_time, a.end_time, dias_persona[d].tramos)
        return salida
    if (a.modo == "horas" or (getattr(a, "unit", None) == "horas" and not a.half_day_start and not a.half_day_end)) \
            and a.hours:
        # M29 (auditoría 22-11-2026): las horas se reparten solo entre los días que
        # se trabajan (no festivos ni fuera de contrato); antes también entre festivos.
        con_horario = [d for d in rango if dias_persona[d].tramos
                       and not dias_persona[d].es_festivo_no_trabajado and not dias_persona[d].fuera_de_contrato]
        if not con_horario:
            return {d: () for d in rango}
        por_dia = float(a.hours) / len(con_horario)
        for d in rango:
            t = dias_persona[d].tramos
            salida[d] = tr.restar(t, tr.recortar_horas(t, por_dia)) if (t and d in con_horario) else ()
        return salida
    for d in rango:
        t = dias_persona[d].tramos
        if a.start_date == a.end_date and (a.half_day_start or a.half_day_end):
            salida[d] = tr.mitad(t, "segunda" if a.half_day_start else "primera")
        elif d == a.start_date and a.half_day_start:
            salida[d] = tr.mitad(t, "segunda")
        elif d == a.end_date and a.half_day_end:
            salida[d] = tr.mitad(t, "primera")
        else:
            salida[d] = tuple(t)
    return salida


# ── Atajos ───────────────────────────────────────────────────────────────────

def horario(db: Session, user_id: str, desde: date, hasta: date, **kw) -> dict[date, DiaEfectivo]:
    return horarios(db, [user_id], desde, hasta, **kw).get(user_id, {})


def dia(db: Session, user_id: str, fecha: date, **kw) -> Optional[DiaEfectivo]:
    return horario(db, user_id, fecha, fecha, **kw).get(fecha)


def horas_por_persona(db: Session, user_ids: Iterable[str], desde: date, hasta: date, **kw) -> dict[str, float]:
    """{user_id: horas de trabajo en [desde, hasta]} según su horario efectivo.

    19-11-2026 (semana laboral): la capacidad de las métricas, los escenarios y
    los recordatorios contaba `weekday() < 5` × capacidad/5; ahora suma las
    horas de cada día de SU horario (turno, jornada —martes a sábado, p. ej.—,
    festivos de empresa y sede, contrato y, por defecto, ausencias aprobadas).
    Sin jornada especial el resultado es el de siempre: L-V, capacidad/5 al día.
    """
    return {uid: round(sum(x.horas for x in dias_persona.values()), 4)
            for uid, dias_persona in horarios(db, user_ids, desde, hasta, **kw).items()}


def media_diaria(dias_persona: dict, defecto: float = 8.0) -> float:
    """Horas medias de un día de trabajo (teóricas, sin festivos ni fuera de
    contrato): la conversión días↔horas de esa persona."""
    netas: dict = {}  # PENDIENTE 79: las horas de un día dependen solo de sus tramos y su pausa (se repiten)
    valores = []
    for x in dias_persona.values():
        clave = (x.tramos, x.pausa_minutos)
        h = netas.get(clave)
        if h is None:
            h = netas[clave] = x.horas_teoricas
        if h > 0 and not x.es_festivo_no_trabajado and not x.fuera_de_contrato:
            valores.append(h)
    return round(sum(valores) / len(valores), 4) if valores else defecto


def medias_diarias_de(db: Session, user_ids: Iterable[str], desde: date, hasta: date) -> dict[str, float]:
    """{user_id: media_diaria} de varias personas con un solo cálculo de horarios (PENDIENTE 55)."""
    # import tardío: los tests sustituyen `get_runtime_float`
    from app.services.settings_service import get_runtime_float
    defecto = float(get_runtime_float(db, "DEFAULT_WORKING_HOURS_PER_DAY", (db.info or {}).get("organization_id"))
                    or 8.0)
    ids = list(dict.fromkeys(u for u in user_ids if u))
    por_persona = horarios(db, ids, desde, hasta, estados_ausencia=None)
    return {uid: media_diaria(por_persona.get(uid, {}), defecto) for uid in ids}


def semana(db: Session, user_id: str, lunes: date) -> dict:
    """Desglose de horas de una semana (lunes a domingo) con las ausencias aprobadas."""
    total = {"teoricas": 0.0, "festivo": 0.0, "fuera_de_contrato": 0.0, "ausencia": 0.0, "disponibles": 0.0}
    dias_lab: list[date] = []
    for d, x in sorted(horario(db, user_id, lunes, lunes + timedelta(days=6)).items()):
        for k, v in x.desglose().items():
            total[k] += v
        if x.disponible:
            dias_lab.append(d)
    return {**{k: round(v, 2) for k, v in total.items()}, "dias_disponibles": dias_lab}
