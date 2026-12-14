"""Saldos: de qué descuenta cada tipo, en qué unidad, por periodo, con arrastre y caducidad.

Rev. 180. Un tipo que `descuenta_saldo` descuenta de:

- `vacaciones`: el saldo compartido por todos los tipos con ese saldo. Lo
  gobierna (unidad, periodo, arrastre, caducidad, prorrateo, tabla) el primer
  tipo activo de vacaciones por orden.
- `propio`: su propio cupo por periodo (`cupo_anual`, en la unidad del tipo).
- `bolsa`: una bolsa de horas que se alimenta del exceso imputado según las
  reglas del tipo (`ausencias/bolsa.py`) y de los ajustes de RRHH.

Cada saldo vive en un PERIODO (`periodo_saldo`: anual, semestral, trimestral,
mensual o sin periodo, empezando en `inicio_periodo_mes`) y se mide en DÍAS o
en HORAS (la unidad del tipo que lo gobierna). Lo forman lotes:

- el DERECHO del periodo: la ficha de vacaciones de la persona
  (`user_vacation_balances`), o una tabla de referencia por país/convenio
  (`derecho_tabla_id`: país y ciudad de su sede; categoría = clave del tipo o
  su tipo de contrato), o el cupo del tipo, o `DEFAULT_VACATION_DAYS_PER_YEAR`;
  prorrateado por fecha de alta si `prorratear_alta`; en horas, × su jornada
  media (la conversión días↔horas de ESA persona, de su horario efectivo);
- el ARRASTRE: lo que sobró del periodo anterior, hasta `arrastre_max`, que
  caduca a los `arrastre_caduca_meses` (o al final del periodo);
- los MOVIMIENTOS (`movimientos_de_saldo`): ajustes y horas de bolsa, cada uno
  con su caducidad (`caduca_meses` del tipo).

Las ausencias (aprobadas = «usado»; pendientes o en espera = «pedido»)
consumen los lotes por orden de caducidad (primero lo que antes caduca). Lo que
no cubre ningún lote deja el saldo en negativo (las políticas deciden si se
permite: resultado `saldo_negativo`). Una ausencia descuenta en días sus días
equivalentes (`working_days`: unas horas de un día de 8 h son su parte) y en
horas las horas de su horario que cubre (`scheduled_hours`).

Solo lee: vale para la vista previa, el simulador y la pantalla de saldos.
"""
from __future__ import annotations

import calendar
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable, Optional

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core import timeutil
from app.models.ausencias import TipoDeAusencia
from app.models.resources import Absence, AbsenceStatus

SALDOS = ("vacaciones", "propio", "bolsa")
PERIODOS = ("anual", "semestral", "trimestral", "mensual", "sin_periodo")
MESES_DE_PERIODO = {"anual": 12, "semestral": 6, "trimestral": 3, "mensual": 1}
PEDIDAS = (AbsenceStatus.pending, AbsenceStatus.waitlisted)
CUENTAN = (AbsenceStatus.approved, AbsenceStatus.pending, AbsenceStatus.waitlisted)
INICIO_SIN_PERIODO = date(2000, 1, 1)


# ── Fechas y periodos ────────────────────────────────────────────────────────

def sumar_meses(d: date, meses: int) -> date:
    m = d.month - 1 + meses
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def periodo(tipo, fecha: date) -> tuple[date, date, str]:
    """(desde, hasta, etiqueta) del periodo de saldo que contiene `fecha`."""
    clase = getattr(tipo, "periodo_saldo", None) or "anual"
    if clase == "sin_periodo":
        return INICIO_SIN_PERIODO, date(9999, 12, 31), "—"
    meses = MESES_DE_PERIODO.get(clase, 12)
    mes0 = int(getattr(tipo, "inicio_periodo_mes", None) or 1)
    ancla = date(fecha.year if fecha.month >= mes0 else fecha.year - 1, mes0, 1)
    while sumar_meses(ancla, meses) <= fecha:
        ancla = sumar_meses(ancla, meses)
    fin = sumar_meses(ancla, meses) - timedelta(days=1)
    if clase == "anual":
        etiqueta = str(ancla.year) if mes0 == 1 else f"{ancla.year}/{fin.year}"
    elif clase == "mensual":
        etiqueta = ancla.strftime("%Y-%m")
    else:
        etiqueta = f"{ancla.isoformat()}…{fin.isoformat()}"
    return ancla, fin, etiqueta


# ── Lotes y consumo (puro) ───────────────────────────────────────────────────

@dataclass
class Lote:
    fecha: date
    cantidad: float
    caduca: Optional[date]
    origen: str
    resto: float = field(default=0.0)

    def __post_init__(self):
        self.resto = float(self.cantidad)

    def vale_en(self, d: date) -> bool:
        return self.fecha <= d and (self.caduca is None or self.caduca >= d)


@dataclass
class Consumo:
    fecha: date
    cantidad: float


def repartir(lotes: list[Lote], consumos: Iterable[Consumo]) -> float:
    """Gasta cada consumo (por fecha) de los lotes válidos ese día, primero el
    que antes caduca. Devuelve lo que ningún lote cubrió (el descubierto)."""
    orden = sorted(lotes, key=lambda l: (l.caduca or date.max, l.fecha))
    descubierto = 0.0
    for c in sorted(consumos, key=lambda c: c.fecha):
        falta = float(c.cantidad)
        if falta <= 0:
            continue
        for lote in orden:
            if falta <= 1e-9:
                break
            if lote.resto <= 0 or not lote.vale_en(c.fecha):
                continue
            usa = min(lote.resto, falta)
            lote.resto -= usa
            falta -= usa
        descubierto += max(0.0, falta)
    return descubierto


def restante_en(lotes: list[Lote], descubierto: float, ref: date) -> tuple[float, float]:
    """(lo que queda válido en `ref` menos el descubierto, lo que ya caducó)."""
    vivo = sum(l.resto for l in lotes if l.caduca is None or l.caduca >= ref)
    caducado = sum(l.resto for l in lotes if l.caduca is not None and l.caduca < ref)
    return round(vivo - descubierto, 4), round(caducado, 4)


# ── Configuración del saldo ──────────────────────────────────────────────────

def _json(v, defecto):
    try:
        return json.loads(v) if v else defecto
    except (TypeError, ValueError):
        return defecto


def gobernante(db: Session, tipo: TipoDeAusencia, cache: Optional[dict] = None) -> TipoDeAusencia:
    """El tipo cuya configuración manda en el saldo (vacaciones: el primero por orden).

    PENDIENTE 55: con `cache` (el de un cálculo de saldos) se lee una vez, no una por persona y saldo."""
    if tipo.saldo != "vacaciones":
        return tipo
    if cache is not None and "_gobernante_vacaciones" in cache:
        return cache["_gobernante_vacaciones"] or tipo
    from sqlalchemy.orm import lazyload
    otro = db.query(TipoDeAusencia).options(lazyload(TipoDeAusencia.requisitos)).filter(
                                           TipoDeAusencia.saldo == "vacaciones",
                                           TipoDeAusencia.descuenta_saldo.is_(True),
                                           TipoDeAusencia.activo.is_(True)) \
        .order_by(TipoDeAusencia.orden, TipoDeAusencia.nombre).first()
    if cache is not None:
        cache["_gobernante_vacaciones"] = otro
    return otro or tipo


def clave_de(tipo: TipoDeAusencia) -> str:
    return "vacaciones" if tipo.saldo == "vacaciones" else tipo.id


def unidad_de(cfg: TipoDeAusencia) -> str:
    if cfg.saldo == "bolsa":
        return "horas"
    return "horas" if cfg.unidad == "horas" else "dias"


def consumo_de(a: Absence, unidad: str, media: float) -> float:
    """Lo que una ausencia descuenta del saldo, en su unidad."""
    if unidad == "horas":
        if a.scheduled_hours is not None:
            return float(a.scheduled_hours)
        if a.hours:
            return float(a.hours)
        if (a.unit or "") == "horas" and a.amount:
            return float(a.amount)
        return float(a.working_days or 0) * media
    return float(a.working_days or 0)


def _filtro_del_saldo(tipo: TipoDeAusencia):
    if tipo.saldo == "vacaciones":
        # Las ausencias de antes de la 167 sin tipo enlazado cuentan por su clave.
        return or_(TipoDeAusencia.saldo == "vacaciones",
                   and_(Absence.absence_type_id.is_(None), Absence.type == "vacation"))
    return Absence.absence_type_id == tipo.id


def _en_lote(cache: Optional[dict], clave: tuple, user_id: str, cargar) -> list:
    """PENDIENTE 55 (rendimiento): las filas de una persona. Si el cálculo es de varias personas
    (`cache["_personas"]`), la primera vez se cargan las de todas con una consulta y se agrupan por persona;
    sin eso, una consulta solo de la persona (como antes). `cargar(ids)` devuelve filas con `user_id`."""
    personas = (cache or {}).get("_personas")
    if not personas or user_id not in personas:
        return cargar([user_id])
    if clave not in cache:
        grupos: dict = {}
        for fila in cargar(personas):
            grupos.setdefault(fila.user_id, []).append(fila)
        cache[clave] = grupos
    return cache[clave].get(user_id, [])


def _del_saldo(a: Absence, tipo: TipoDeAusencia) -> bool:
    """`_filtro_del_saldo` en Python (para las filas ya precargadas de una persona)."""
    if tipo.saldo == "vacaciones":
        t = a.absence_type
        return (t is not None and t.saldo == "vacaciones") or (a.absence_type_id is None and a.type == "vacation")
    return a.absence_type_id == tipo.id


def _precargadas(cache: Optional[dict], user_id: str, clave: str, rango: Optional[tuple] = None) -> Optional[list]:
    """PENDIENTE 79: las filas de `clave` precargadas para esta persona por `todos` o, para varias, por
    `precargar_personas` (None si no las hay o si no cubren `rango`, el (desde, hasta) que se va a filtrar)."""
    p = (cache or {}).get("_precarga")
    if p and p["user_id"] == user_id:
        return p[clave]
    varias = (cache or {}).get("_precarga_de_personas")
    if varias and user_id in varias["personas"]:
        cubre = varias.get("rangos", {}).get(clave)
        if cubre is not None and (rango is None or rango[0] < cubre[0] or rango[1] > cubre[1]):
            return None
        return varias[clave].get(user_id, [])
    return None


def precargar_personas(db: Session, user_ids, cache: dict, anios=(), ausencias: Optional[list] = None,
                       rango_de_ausencias: Optional[tuple] = None) -> None:
    """PENDIENTE 79 (la bandeja): lo que `_precarga` lee de una persona, de varias en dos consultas, y el cálculo
    de saldos en modo «varias personas» (`_personas`: las fichas de vacaciones de todas en una consulta) pero con
    la media diaria de cada una por separado (`_media_de_una_persona`: en lote calculaba el horario de un año de
    todas para cada periodo; medido, 300 ms más). `anios`: los de las fichas de vacaciones que se leerán (todas
    en una consulta, no una por año). `ausencias`: las que cuentan de esas personas si quien llama ya las leyó;
    con `rango_de_ausencias` (desde, hasta), solo las que empiezan en él (un saldo de otro periodo las lee aparte)."""
    from sqlalchemy.orm import defaultload
    from app.models.advanced_config import UserVacationBalance
    from app.models.horario import MovimientoDeSaldo
    ids = sorted({u for u in user_ids if u})
    if not ids:
        return
    por_persona: dict = {}
    if ausencias is None:
        ausencias = db.query(Absence).options(defaultload(Absence.absence_type).lazyload(
            TipoDeAusencia.requisitos)).filter(Absence.user_id.in_(ids), Absence.is_active.is_(True),
                                               Absence.status.in_(CUENTAN)).all()
    for a in ausencias:
        por_persona.setdefault(a.user_id, []).append(a)
    movimientos: dict = {}
    for m in db.query(MovimientoDeSaldo).filter(MovimientoDeSaldo.user_id.in_(ids)).all():
        movimientos.setdefault(m.user_id, []).append(m)
    cache["_precarga_de_personas"] = {"personas": set(ids), "ausencias": por_persona, "movimientos": movimientos,
                                      "rangos": {"ausencias": rango_de_ausencias} if rango_de_ausencias else {}}
    anios = sorted(set(anios))
    if anios:  # con el formato de `_en_lote` (clave `("_fichas", año)`): `derecho` ya no consulta
        fichas: dict = {("_fichas", y): {} for y in anios}
        for f in db.query(UserVacationBalance).filter(UserVacationBalance.user_id.in_(ids),
                                                      UserVacationBalance.year.in_(anios)).all():
            fichas[("_fichas", f.year)].setdefault(f.user_id, []).append(f)
        cache.update(fichas)
    cache["_personas"] = ids
    cache["_media_de_una_persona"] = True


def rango_de_lectura(db: Session, tipo: Optional[TipoDeAusencia], fecha: date, cache: dict) -> Optional[tuple]:
    """(desde, hasta) del horario que `saldo` leerá para `tipo` en `fecha`: su periodo (la media diaria) y los
    anteriores de los que puede arrastrar. Para declarar el ámbito de lectura (`memo_de_lectura`); si se queda
    corto, lo de fuera se lee como siempre."""
    from app.services.settings_service import get_runtime_int
    if tipo is None or not tipo.descuenta_saldo or tipo.saldo not in SALDOS:
        return None
    cfg = gobernante(db, tipo, cache)
    desde, hasta, _ = periodo(cfg, fecha)
    if (cfg.periodo_saldo or "anual") == "sin_periodo":
        d0 = max(desde, timeutil.today() - timedelta(days=366))
        return d0, min(hasta, d0 + timedelta(days=365))
    tope = int(get_runtime_int(db, "ABSENCE_BALANCE_CARRY_PERIODS", (db.info or {}).get("organization_id")) or 0) \
        if (cfg.arrastre_max or 0) > 0 else 0
    for _ in range(tope):
        desde, _h, _e = periodo(cfg, desde - timedelta(days=1))
    return desde, hasta


def _ausencias(db: Session, user_id: str, tipo: TipoDeAusencia, desde: date, hasta: date,
               excluir: Optional[str], cache: Optional[dict] = None) -> list[Absence]:
    todas = _precargadas(cache, user_id, "ausencias", (desde, hasta))
    if todas is not None:
        return [a for a in todas if desde <= a.start_date <= hasta and a.id != excluir and _del_saldo(a, tipo)]
    def cargar(ids):
        q = db.query(Absence).outerjoin(TipoDeAusencia, TipoDeAusencia.id == Absence.absence_type_id).filter(
            Absence.user_id.in_(ids), Absence.is_active.is_(True), Absence.status.in_(CUENTAN),
            Absence.start_date >= desde, Absence.start_date <= hasta, _filtro_del_saldo(tipo))
        if excluir:
            q = q.filter(Absence.id != excluir)
        return q.all()
    return _en_lote(cache, ("_ausencias", tipo.id, desde, hasta, excluir), user_id, cargar)


# ── Derecho ──────────────────────────────────────────────────────────────────

def _de_tabla(db: Session, tabla_id: str, usuario, categorias: list[str], fecha: date) -> Optional[float]:
    """El valor de una tabla de referencia para la sede (país, ciudad) y la
    categoría más concreta de la persona, vigente en `fecha`."""
    from app.models.advanced_config import Office
    from app.services.politicas.condiciones import cargar_tablas
    tablas = cargar_tablas(db, [tabla_id])
    if tabla_id not in tablas:
        return None
    _tipo, filas = tablas[tabla_id]
    sede = db.query(Office).filter(Office.id == usuario.office_id).first() if getattr(usuario, "office_id", None) else None
    pais = ((sede.country or "") if sede else "").strip().upper()[:2]
    ciudad = ((sede.city or "") if sede else "").strip().lower()
    cats = [c for c in categorias if c]
    mejor, puntos_mejor = None, -1
    for f in filas:
        if f["pais"] and f["pais"].upper() != pais:
            continue
        if f["ciudad"] and (not f["pais"] or f["ciudad"].strip().lower() != ciudad):
            continue
        if f["categoria"] and f["categoria"] not in cats:
            continue
        if (f["vigente_desde"] and f["vigente_desde"] > fecha) or (f["vigente_hasta"] and f["vigente_hasta"] < fecha):
            continue
        puntos = (4 if f["pais"] else 0) + (2 if f["ciudad"] else 0) + (1 if f["categoria"] else 0)
        if puntos > puntos_mejor:
            mejor, puntos_mejor = f, puntos
    return float(mejor["valor"]) if mejor is not None and mejor["valor"] is not None else None


def derecho(db: Session, usuario, cfg: TipoDeAusencia, desde: date, hasta: date, unidad: str,
            media: float, cache: Optional[dict] = None) -> tuple[float, str, Optional[float]]:
    """(derecho del periodo en la unidad del saldo, de dónde sale, arrastre fijado a mano o None)."""
    from app.services.settings_service import get_runtime_int
    clase = cfg.periodo_saldo or "anual"
    fraccion = MESES_DE_PERIODO.get(clase, 12) / 12
    valor, origen, en_dias, arrastre_fijo = 0.0, "ninguno", True, None
    ficha = None
    if cfg.saldo == "vacaciones" and clase == "anual":
        from app.models.advanced_config import UserVacationBalance
        fichas = _en_lote(cache, ("_fichas", desde.year), usuario.id, lambda ids: db.query(UserVacationBalance).filter(
            UserVacationBalance.user_id.in_(ids), UserVacationBalance.year == desde.year).all())
        ficha = fichas[0] if fichas else None
    if ficha is not None:
        valor, origen = float(ficha.days_entitled or 0), "ficha"
        arrastre_fijo = float(ficha.days_carried_over) if ficha.days_carried_over else None
    elif cfg.derecho_tabla_id and (v := _de_tabla(db, cfg.derecho_tabla_id, usuario,
                                                    [cfg.clave, getattr(usuario, "employment_type", None)],
                                                    desde)) is not None:
        valor, origen, en_dias = v * fraccion if clase != "sin_periodo" else v, "tabla", unidad == "dias"
    elif cfg.saldo == "propio" and cfg.cupo_anual:
        valor, origen = float(cfg.cupo_anual), "tipo"
        en_dias = unidad == "dias"
        if cfg.unidad == "medios_dias":
            valor = valor / 2
    elif cfg.saldo == "vacaciones":
        valor = float(get_runtime_int(db, "DEFAULT_VACATION_DAYS_PER_YEAR", usuario.organization_id) or 0) * fraccion
        origen = "empresa"
    if en_dias and unidad == "horas":
        valor = valor * media
    alta = getattr(usuario, "hire_date", None)
    if cfg.prorratear_alta and alta and desde < alta <= hasta and clase != "sin_periodo":
        valor = valor * ((hasta - alta).days + 1) / ((hasta - desde).days + 1)
        origen += "+prorrateo"
    return round(valor, 4), origen, arrastre_fijo


# ── El saldo ─────────────────────────────────────────────────────────────────

def _media(db: Session, user_id: str, desde: date, hasta: date, cache: dict) -> float:
    """Horas medias de un día de la persona en el periodo. PENDIENTE 55: si el cálculo es de varias personas
    (`cache["_personas"]`, lo pone `saldos_de_personas`), se calculan todas de una vez para ese periodo (antes, un
    horario efectivo con sus cinco consultas por persona)."""
    clave = (user_id, desde, hasta)
    if clave not in cache:
        from app.services.horario import efectivo as hor
        d0 = max(desde, timeutil.today() - timedelta(days=366)) if desde == INICIO_SIN_PERIODO else desde
        d1 = min(hasta, d0 + timedelta(days=365))
        personas = [user_id] if cache.get("_media_de_una_persona") else (cache.get("_personas") or [user_id])
        if user_id not in personas:
            personas = [*personas, user_id]
        for uid, media in hor.medias_diarias_de(db, personas, d0, d1).items():
            cache.setdefault((uid, desde, hasta), media)
    return cache[clave]


def _sumar_movimientos(db: Session, user_id: str, clave: str, rango: tuple[date, date], unidad: str, media: float,
                      lotes: list[Lote], consumos: list[Consumo], cache: Optional[dict] = None) -> float:
    """Los movimientos (ajustes, bolsa) del periodo en la unidad del saldo: los positivos
    son lotes y los negativos consumos. Devuelve su neto."""
    from app.models.horario import MovimientoDeSaldo
    desde, hasta = rango
    precargados = _precargadas(cache, user_id, "movimientos")
    if precargados is not None:
        movs = [m for m in precargados if m.saldo_clave == clave and desde <= m.fecha <= hasta]
    else:
        movs = _en_lote(cache, ("_movimientos", clave, desde, hasta), user_id, lambda ids: db.query(
            MovimientoDeSaldo).filter(MovimientoDeSaldo.user_id.in_(ids), MovimientoDeSaldo.saldo_clave == clave,
                                      MovimientoDeSaldo.fecha >= desde, MovimientoDeSaldo.fecha <= hasta).all())
    neto = 0.0
    for m in movs:
        cant = float(m.cantidad or 0)
        if (m.unidad or unidad) != unidad:
            cant = cant * media if unidad == "horas" else (cant / media if media else 0.0)
        neto += cant
        if cant >= 0:
            lotes.append(Lote(m.fecha, cant, m.caduca, m.origen or "manual"))
        else:
            consumos.append(Consumo(m.fecha, -cant))
    return neto


def _sumar_ausencias(db: Session, user_id: str, tipo: TipoDeAusencia, rango: tuple[date, date],
                     excluir: Optional[str], unidad: str, media: float, consumos: list[Consumo],
                     cache: Optional[dict] = None) -> tuple[float, float]:
    """Añade a `consumos` lo que gastan las ausencias del periodo. Devuelve (usado, pedido)."""
    usado = pedido = 0.0
    for a in _ausencias(db, user_id, tipo, rango[0], rango[1], excluir, cache):
        c = consumo_de(a, unidad, media)
        consumos.append(Consumo(a.start_date, c))
        if a.status == AbsenceStatus.approved:
            usado += c
        else:
            pedido += c
    return usado, pedido


def _proximas_caducidades(lotes: list[Lote], ref: date) -> list[dict]:
    """Las cinco próximas caducidades con resto, desde `ref`."""
    return sorted(({"fecha": l.caduca.isoformat(), "cantidad": round(l.resto, 2), "origen": l.origen}
                   for l in lotes if l.caduca and l.resto > 1e-9 and l.caduca >= ref and l.caduca < date(9999, 1, 1)),
                  key=lambda x: x["fecha"])[:5]


def saldo(db: Session, user_id: str, tipo: TipoDeAusencia, fecha: Optional[date] = None,
          excluir: Optional[str] = None, *, _profundidad: int = 0, _cache: Optional[dict] = None) -> Optional[dict]:
    """El saldo del que descuenta `tipo` para la persona en el periodo de
    `fecha` (hoy por defecto), medido en `fecha`. None si el tipo no descuenta."""
    from app.models.user import User
    from app.services.settings_service import get_runtime_int
    if not tipo.descuenta_saldo or tipo.saldo not in SALDOS:
        return None
    cache = _cache if _cache is not None else {}
    ref = fecha or timeutil.today()
    cfg = gobernante(db, tipo, cache)
    clave, unidad = clave_de(tipo), unidad_de(cfg)
    desde, hasta, etiqueta = periodo(cfg, ref)
    # PENDIENTE 55: del mapa de identidad si ya está en la sesión (la lista de saldos ya cargó a cada persona).
    usuario = db.get(User, user_id)
    if usuario is None:
        return None
    media = _media(db, user_id, desde, hasta, cache)
    valor, origen, arrastre_fijo = derecho(db, usuario, cfg, desde, hasta, unidad, media, cache) \
        if cfg.saldo != "bolsa" else (0.0, "bolsa", None)
    lotes: list[Lote] = []
    if valor:
        lotes.append(Lote(desde, valor, hasta if cfg.periodo_saldo != "sin_periodo" else None, "derecho"))

    # Arrastre del periodo anterior.
    arrastre, arrastre_caduca = 0.0, None
    tope_periodos = int(get_runtime_int(db, "ABSENCE_BALANCE_CARRY_PERIODS", usuario.organization_id) or 0)
    if cfg.periodo_saldo != "sin_periodo":
        if arrastre_fijo is not None:
            arrastre = arrastre_fijo * (media if unidad == "horas" else 1)
        elif cfg.arrastre_max is not None and cfg.arrastre_max > 0 and _profundidad < tope_periodos:
            previo = saldo(db, user_id, tipo, desde - timedelta(days=1), excluir, _profundidad=_profundidad + 1,
                           _cache=cache)
            sobra = max(0.0, (previo or {}).get("restante_al_cierre", 0.0))
            arrastre = min(sobra, float(cfg.arrastre_max))
        if arrastre > 0:
            arrastre_caduca = (sumar_meses(desde, int(cfg.arrastre_caduca_meses)) - timedelta(days=1)
                               if cfg.arrastre_caduca_meses else hasta)
            lotes.append(Lote(desde, round(arrastre, 4), arrastre_caduca, "arrastre"))

    # Movimientos (ajustes, bolsa).
    consumos: list[Consumo] = []
    neto_movs = _sumar_movimientos(db, user_id, clave, (desde, hasta), unidad, media, lotes, consumos, cache)
    usado, pedido = _sumar_ausencias(db, user_id, tipo, (desde, hasta), excluir, unidad, media, consumos, cache)
    descubierto = repartir(lotes, consumos)
    restante, caducado = restante_en(lotes, descubierto, ref)
    al_cierre, _ = restante_en(lotes, descubierto, hasta) if cfg.periodo_saldo != "sin_periodo" else (restante, 0)
    proximas = _proximas_caducidades(lotes, ref)
    disponible = sum(l.cantidad for l in lotes)
    equivalente = round(restante / media, 2) if unidad == "horas" and media else round(restante * media, 2)
    return {
        "saldo": tipo.saldo, "clave": clave, "tipo_id": tipo.id if tipo.saldo != "vacaciones" else None,
        "gobierna": cfg.id, "unidad": unidad, "year": desde.year,
        "periodo": {"clase": cfg.periodo_saldo or "anual", "desde": desde.isoformat(), "hasta": hasta.isoformat(),
                    "etiqueta": etiqueta},
        "derecho": round(valor, 2), "derecho_origen": origen,
        "arrastre": round(arrastre, 2), "arrastre_caduca": arrastre_caduca.isoformat() if arrastre_caduca else None,
        "movimientos": round(neto_movs, 2), "disponible": round(disponible, 2),
        "usado": round(usado, 2), "pedido": round(pedido, 2), "caducado": round(caducado, 2),
        "restante": round(restante, 2), "restante_al_cierre": round(al_cierre, 4),
        "media_diaria_horas": round(media, 2),
        "equivalente": {"unidad": "dias" if unidad == "horas" else "horas", "restante": equivalente},
        "proximas_caducidades": proximas, "retribuido": bool(getattr(cfg, "retribuido", True)),
    }


def de_tipo(db: Session, user_id: str, ref, tipo: Optional[TipoDeAusencia], excluir: Optional[str] = None,
            *, _cache: Optional[dict] = None) -> Optional[dict]:
    """El saldo de un tipo; `ref` es una fecha (o un año, compatibilidad: su 1 de enero o hoy). `_cache`: el de un
    cálculo de varias personas (la bandeja, PENDIENTE 79), como en `todos`."""
    if tipo is None or not tipo.descuenta_saldo:
        return None
    if isinstance(ref, int):
        hoy = timeutil.today()
        ref = hoy if hoy.year == ref else date(ref, 1, 1)
    return saldo(db, user_id, tipo, ref, excluir, _cache=_cache)


def vacaciones(db: Session, user_id: str, year: int, excluir: Optional[str] = None) -> dict:
    """El saldo de vacaciones de un año (formato de siempre más lo nuevo)."""
    from app.services.ausencias import catalogo
    tipo = next((t for t in catalogo.tipos(db) if t.descuenta_saldo and t.saldo == "vacaciones"), None)
    if tipo is None:
        return {"saldo": "vacaciones", "unidad": "dias", "year": year, "disponible": 0.0, "derecho": 0.0,
                "arrastre": 0.0, "usado": 0.0, "pedido": 0.0, "restante": 0.0}
    return de_tipo(db, user_id, year, tipo, excluir)


def _precarga(db: Session, user_id: str) -> dict:
    """PENDIENTE 79 (rendimiento): las ausencias que cuentan y los movimientos de saldo de UNA persona, de una vez;
    cada saldo (y su arrastre del periodo anterior) filtra lo suyo en memoria. Antes, dos consultas por saldo y
    periodo (43 en «Mis saldos»)."""
    from app.models.horario import MovimientoDeSaldo
    return {"user_id": user_id,
            "ausencias": db.query(Absence).filter(Absence.user_id == user_id, Absence.is_active.is_(True),
                                                  Absence.status.in_(CUENTAN)).all(),
            "movimientos": db.query(MovimientoDeSaldo).filter(MovimientoDeSaldo.user_id == user_id).all()}


def todos(db: Session, user_id: str, ref=None, *, _cache: Optional[dict] = None) -> list[dict]:
    """Todos los saldos de una persona: el de vacaciones y uno por tipo con saldo propio o bolsa.

    PENDIENTE 55: `_cache` lo comparte `saldos_de_personas` entre personas (tipos, tipo que manda y medias)."""
    from app.services.ausencias import catalogo
    fecha = ref if isinstance(ref, date) else (date(ref, 1, 1) if isinstance(ref, int) and ref != timeutil.today().year
                                               else timeutil.today())
    cache: dict = _cache if _cache is not None else {}
    if "_tipos" not in cache:
        cache["_tipos"] = catalogo.tipos(db)
    if "_gobernante_vacaciones" not in cache:  # la misma consulta que `gobernante`: los tipos activos por orden
        cache["_gobernante_vacaciones"] = next(
            (t for t in cache["_tipos"] if t.saldo == "vacaciones" and t.descuenta_saldo), None)
    if not cache.get("_personas") and "_precarga" not in cache:
        cache["_precarga"] = _precarga(db, user_id)
    tipos = cache["_tipos"]
    salida = []
    vac = [t for t in tipos if t.descuenta_saldo and t.saldo == "vacaciones"]
    if vac:
        v = saldo(db, user_id, vac[0], fecha, _cache=cache)
        if v is not None:
            v["tipos"] = [t.id for t in vac]
            salida.append(v)
    for t in tipos:
        if t.descuenta_saldo and t.saldo in ("propio", "bolsa"):
            p = saldo(db, user_id, t, fecha, _cache=cache)
            if p is not None:
                p["tipos"] = [t.id]
                salida.append(p)
    return salida
