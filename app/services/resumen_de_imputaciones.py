"""Resumen mensual de imputaciones: construir, convertir y leer (PENDIENTE 79, pieza 2; migración 371).

Docs: docs/RENDIMIENTO.md («Resumen mensual de imputaciones») y docs/propuestas/ESCALA_20_ANIOS.md §3.3.

**Para qué.** El panel (KPIs y salud de proyectos) y la lista de proyectos sumaban TODA la historia de imputaciones
de cada proyecto en cada petición (1,25 M de filas con la demo ×10). Ahora los meses cerrados salen del resumen
(`resumen_imputaciones_mes`: una fila por proyecto, persona, tarea y mes) y solo el mes en curso (y lo futuro) se
suma en vivo. Las cifras son las mismas: mismo coste bruto, misma conversión día a día y mismas reglas.

**Frontera.** `resumen_imputaciones_estado.hasta` (por empresa) = primer mes que NO está resumido. La lectura usa
el resumen para `mes < hasta` y las imputaciones para `date >= hasta`. Sin fila (instalación recién migrada, empresa
nueva), todo en vivo, como antes: el resumen nunca da una cifra a medias.

**Mantenimiento.**
- Al escribir: `app/db/resumen_de_imputaciones.py` rehace por SQL la clave tocada de un mes ya resumido y marca para
  reconvertir lo que un tipo de cambio con fecha pasada afecta.
- `actualizar` (tarea de beat `resumen-imputaciones`, a `RESUMEN_IMPUTACIONES_MINUTO` de cada hora; y
  `python -m app.services.resumen_de_imputaciones actualizar`): por empresa, construye lo que falte (todo si no hay
  estado o si no cuadra con las imputaciones; los meses entre `hasta` y el mes en curso al cambiar de mes), convierte lo pendiente y concilia monedas (si
  cambió la de una persona, un proyecto o la empresa, se reconvierte esa pareja).
- `reconstruir`: borra y rehace el resumen entero (tras restaurar una copia o cargar datos por SQL). Idempotente.

**Conversión.** `coste_convertido` = Σ por día del coste bruto × tipo de ese día (`coste_de_imputacion_en_moneda`,
la regla de siempre), en la moneda de la empresa. La lectura lo usa solo si la pareja guardada (origen → destino)
es la de ahora y `convertido` es verdadero; si no, calcula esa persona y ese proyecto en vivo, día a día.
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from collections import defaultdict
from datetime import date
from typing import Iterable, Optional

from sqlalchemy import bindparam, func, literal, null, select, union_all, update
from sqlalchemy.orm import Session

from app.db import resumen_de_imputaciones as motor

logger = logging.getLogger(__name__)


def activo() -> bool:
    from app.core.config import settings
    return bool(settings.RESUMEN_IMPUTACIONES_ACTIVO)


def moneda_de_origen(moneda_org: str, moneda_persona: Optional[str], moneda_proyecto: Optional[str]) -> str:
    """La moneda de la que se convierte el coste de una imputación (la de `coste_de_imputacion_en_moneda`)."""
    de_persona = moneda_persona or moneda_org
    return de_persona if de_persona != moneda_org else (moneda_proyecto or moneda_org)


# ── Lectura ────────────────────────────────────────────────────────────────────
#
# Invariante: una empresa tiene filas en `resumen_imputaciones_total` solo si tiene estado (las escriben juntos
# `actualizar_empresa` y el enganche, que no actúa sin estado). Así cada lectura es UNA consulta: el acumulado más lo
# vivo desde la frontera (`hasta`, o el principio de los tiempos sin estado: el acumulado está vacío y todo es vivo).

#: Antes de cualquier imputación: la frontera de una empresa sin resumen (todo en vivo).
PRINCIPIO = date(1, 1, 1)


def empresa_con_resumen(db: Session, organizaciones: Iterable[str]) -> Optional[str]:
    """La empresa si es UNA y el resumen está activo (las lecturas por resumen son de una empresa); si no, None."""
    orgs = {o for o in organizaciones if o}
    return next(iter(orgs)) if len(orgs) == 1 and activo() else None


def empresa_de_la_sesion(db: Session) -> Optional[str]:
    """`empresa_con_resumen` de la empresa de la sesión (una sesión libre o sin empresa ve todo en vivo)."""
    from app.db import contexto_de_tenant as ctx
    if ctx.estado(db.info) != ctx.EMPRESA:
        return None
    return empresa_con_resumen(db, [db.info.get("organization_id")])


def frontera(db: Session, org: str) -> date:
    """La frontera de la empresa: su `hasta`, o `PRINCIPIO` si no tiene resumen (todo en vivo).

    Una consulta por sesión y empresa (el panel la pide para la eficiencia y para el coste). Va como valor y no
    como subconsulta dentro del SQL: con una subconsulta PostgreSQL no puede estimar `date >= …` y recorre el
    índice entero (medido con ×10: 375 ms en vez de 20)."""
    from app.models.resumen_de_imputaciones import ResumenImputacionEstado as E
    memoria = db.info.setdefault(_MEMORIA, {})
    if org not in memoria:
        memoria[org] = db.query(E.hasta).filter(E.organization_id == org).scalar() or PRINCIPIO
    return memoria[org]


#: Clave de `db.info` con las fronteras ya leídas en la sesión (se vacía al actualizar el resumen).
_MEMORIA = "resumen_imputaciones_frontera"


def coste_y_personas(db: Session, ids: list, org: str):
    """Filas `(pid, uid, origen, destino, convertido, día, coste bruto, coste convertido, imputaciones activas,
    moneda de la persona, frontera)`, en una consulta.

    Lo resumido (el acumulado), por pareja de monedas guardada y con `día` NULL; lo vivo (desde la frontera), por
    día y con `convertido` NULL. La moneda de la persona va en la misma consulta (la que vea la sesión, como antes)."""
    from app.models.imputation import Imputation as I
    from app.models.resumen_de_imputaciones import ResumenImputacionTotal as T
    from app.models.user import User
    f = frontera(db, org)
    cerrado = select(T.project_id.label("pid"), T.user_id.label("uid"), T.moneda_origen.label("origen"),
                     T.moneda_destino.label("destino"), T.convertido.label("conv"), null().label("dia"),
                     T.coste.label("bruto"), T.coste_convertido.label("convertido"),
                     T.imputaciones.label("n")).where(T.project_id.in_(ids))
    vivo = select(I.project_id, I.user_id, null(), null(), null(), I.date, motor.coste_bruto_sql(), null(),
                  literal(1)).where(I.project_id.in_(ids), I.is_active.is_(True), I.date >= f)
    u = union_all(cerrado, vivo).subquery()
    moneda = select(User.currency).where(User.id == u.c.uid).scalar_subquery()
    return db.query(u.c.pid, u.c.uid, u.c.origen, u.c.destino, u.c.conv, u.c.dia, func.sum(u.c.bruto),
                    func.sum(u.c.convertido), func.sum(u.c.n), moneda, literal(f)).group_by(
        u.c.pid, u.c.uid, u.c.origen, u.c.destino, u.c.conv, u.c.dia).all()


def totales_de_proyectos(db: Session, ids: list, org: str) -> list:
    """`(pid, horas, importe, personas distintas)` con TODAS las imputaciones (también las borradas), como la
    lista de proyectos: lo resumido del acumulado y lo vivo de las imputaciones, en una consulta."""
    from app.models.imputation import Imputation as I
    from app.models.resumen_de_imputaciones import ResumenImputacionTotal as T
    cerrado = select(T.project_id.label("pid"), T.user_id.label("uid"), T.horas_todas.label("h"),
                     T.importe_todas.label("c")).where(T.project_id.in_(ids), T.imputaciones_todas > 0)
    vivo = select(I.project_id, I.user_id, I.hours, I.cost_amount).where(
        I.project_id.in_(ids), I.date >= frontera(db, org))
    u = union_all(cerrado, vivo).subquery()
    return db.query(u.c.pid.label("project_id"), func.sum(u.c.h).label("total_hours"),
                    func.sum(u.c.c).label("total_cost"),
                    func.count(func.distinct(u.c.uid)).label("imp_team")).group_by(u.c.pid).all()


def eficiencia_sql(db: Session, proyectos_activos, org: str):
    """Subconsulta de una fila `(real_hours, estimated_hours)`: horas de las imputaciones activas de tareas hechas
    con estimación y la estimación de cada una (KPI de eficiencia del panel). Lo resumido del acumulado
    (estimada × nº de imputaciones) y lo vivo desde la frontera."""
    from app.models.imputation import Imputation as I
    from app.models.resumen_de_imputaciones import ResumenImputacionTotal as T
    from app.models.task import Task, TaskStatus
    tareas = (Task.status == TaskStatus.done, Task.estimated_hours > 0, Task.project_id.in_(proyectos_activos))
    # El acumulado se agrupa por tarea ANTES de unirlo a las tareas: así la base hace un hash join de unos pocos
    # miles de filas, no 14 000 búsquedas por índice (con la demo ×10, de 57 ms a pocos ms).
    por_tarea = select(T.task_id, func.sum(T.horas).label("h"), func.sum(T.imputaciones).label("n")).where(
        T.organization_id == org, T.imputaciones > 0, T.task_id != "").group_by(T.task_id).subquery()
    cerrado = select(por_tarea.c.h, (Task.estimated_hours * por_tarea.c.n).label("e")).join(
        Task, Task.id == por_tarea.c.task_id).where(*tareas)
    vivo = select(I.hours, Task.estimated_hours).join(Task, Task.id == I.task_id).where(
        I.date >= frontera(db, org), I.is_active.is_(True), *tareas)
    u = union_all(cerrado, vivo).subquery()
    return select(func.sum(u.c.h).label("real_hours"), func.sum(u.c.e).label("estimated_hours")).subquery()


# ── Construcción y conversión ─────────────────────────────────────────────────

def _monedas_actuales(db: Session, org: str, parejas: set) -> dict:
    """`{(pid, uid): (origen, destino)}` con las monedas de hoy (persona, proyecto y empresa)."""
    from app.models.project import Project
    from app.models.user import User
    from app.services.settings_service.por_empresa import moneda_de_empresa
    destino = moneda_de_empresa(db, org)
    pids = sorted({p for p, _ in parejas})
    uids = sorted({u for _, u in parejas})
    de_proyecto = dict(db.query(Project.id, Project.currency).filter(Project.id.in_(pids)).all()) if pids else {}
    de_persona = dict(db.query(User.id, User.currency).filter(User.id.in_(uids)).all()) if uids else {}
    return {(p, u): (moneda_de_origen(destino, de_persona.get(u), de_proyecto.get(p)), destino)
            for p, u in parejas}


def _convertir_parejas(db: Session, org: str, hasta: date, pendientes: dict, monedas: dict) -> int:
    """Convierte día a día las parejas `{(pid, uid): {meses}}` que cambian de moneda y deja su fila al día."""
    from app.models.imputation import Imputation as I
    from app.models.resumen_de_imputaciones import ResumenImputacionMes as R
    from app.services.currency_rates_service import TablaDeTipos, tipos_de_la_empresa
    from app.services.profitability_service import coste_de_imputacion_en_moneda
    from app.models.project import Project
    from app.models.user import User
    if not pendientes:
        return 0
    pids = sorted({p for p, _ in pendientes})
    uids = sorted({u for _, u in pendientes})
    de_proyecto = dict(db.query(Project.id, Project.currency).filter(Project.id.in_(pids)).all())
    de_persona = dict(db.query(User.id, User.currency).filter(User.id.in_(uids)).all())
    desde = min(min(m) for m in pendientes.values())
    tarea = func.coalesce(I.task_id, "")
    filas = db.query(I.project_id, I.user_id, tarea, I.date, func.sum(motor.coste_bruto_sql())).filter(
        I.organization_id == org, I.project_id.in_(pids), I.user_id.in_(uids), I.is_active.is_(True),
        I.date >= desde, I.date < hasta).group_by(I.project_id, I.user_id, tarea, I.date).all()
    importes: dict = defaultdict(float)
    fx: dict = {}
    with tipos_de_la_empresa(org), TablaDeTipos(db):
        for pid, uid, task, dia, suma in filas:
            mes = motor.mes_de(dia)
            if mes not in pendientes.get((pid, uid), ()):
                continue
            destino = monedas[(pid, uid)][1]
            importes[(pid, uid, task, mes)] += coste_de_imputacion_en_moneda(
                db, suma, de_persona.get(uid), de_proyecto.get(pid) or destino, destino, dia, fx)
    # Primero toda la pareja a 0 con sus monedas (también las filas solo con imputaciones borradas), luego lo calculado.
    for (pid, uid), meses in pendientes.items():
        origen, destino = monedas[(pid, uid)]
        db.execute(update(R).where(R.organization_id == org, R.project_id == pid, R.user_id == uid,
                                   R.mes.in_(sorted(meses))).values(
            moneda_origen=origen, moneda_destino=destino, coste_convertido=0.0, convertido=True),
            execution_options={"synchronize_session": False})
    if importes:
        db.connection().execute(update(R.__table__).where(
            R.__table__.c.organization_id == org, R.__table__.c.project_id == bindparam("p"),
            R.__table__.c.user_id == bindparam("u"), R.__table__.c.task_id == bindparam("t"),
            R.__table__.c.mes == bindparam("m")).values(coste_convertido=bindparam("c")),
            [{"p": p, "u": u, "t": t, "m": m, "c": c} for (p, u, t, m), c in importes.items()])
    return len(pendientes)


def convertir(db: Session, org: str, hasta: date) -> dict:
    """Deja al día `coste_convertido` de la empresa: lo pendiente y lo que cambió de moneda."""
    from app.models.resumen_de_imputaciones import ResumenImputacionMes as R
    base = (R.organization_id == org, R.mes < hasta)
    pendientes: dict = defaultdict(set)
    for pid, uid, mes in db.query(R.project_id, R.user_id, R.mes).filter(*base, R.convertido.is_(False)).distinct():
        pendientes[(pid, uid)].add(mes)
    guardadas = db.query(R.project_id, R.user_id, R.moneda_origen, R.moneda_destino).filter(
        *base, R.convertido.is_(True)).distinct().all()
    monedas = _monedas_actuales(db, org, set(pendientes) | {(p, u) for p, u, _, _ in guardadas})
    for pid, uid, origen, destino in guardadas:
        if (origen, destino) != monedas[(pid, uid)]:   # cambió la moneda de la persona, del proyecto o de la empresa
            pareja = (*base, R.project_id == pid, R.user_id == uid)
            db.execute(update(R).where(*pareja).values(convertido=False),
                       execution_options={"synchronize_session": False})
            pendientes[(pid, uid)] |= {m for (m,) in db.query(R.mes).filter(*pareja).distinct()}
    a_convertir = {k: v for k, v in pendientes.items() if monedas[k][0] != monedas[k][1]}
    convertidas = _convertir_parejas(db, org, hasta, a_convertir, monedas)
    # Lo que no cambia de moneda: el convertido es el bruto (una sentencia para toda la empresa).
    iguales = 0
    if len(a_convertir) < len(pendientes):
        destino = next(iter(monedas.values()))[1]
        r = db.execute(update(R).where(*base, R.convertido.is_(False)).values(
            moneda_origen=destino, moneda_destino=destino, coste_convertido=R.coste, convertido=True),
            execution_options={"synchronize_session": False})
        iguales = int(r.rowcount or 0)
    return {"parejas_convertidas": convertidas, "filas_sin_conversion": iguales}


def actualizar_empresa(db: Session, org: str, *, reconstruir: bool = False) -> dict:
    """Construye lo que falte del resumen de la empresa, convierte y avanza su `hasta` al mes en curso."""
    from app.models.resumen_de_imputaciones import ResumenImputacionEstado as E
    from app.db.rls import sincronizar
    t0 = time.perf_counter()
    tope = motor.mes_actual()
    sincronizar(db)   # `app.tenant` de la empresa antes del SQL directo sobre la conexión (RLS)
    conexion = db.connection()
    hasta = motor.leer_hasta(conexion, [org], bloquear=True).get(org)
    filas = 0
    from app.services.settings_service.por_empresa import moneda_de_empresa
    moneda = moneda_de_empresa(db, org)
    motivo = motor.descuadre(conexion, organization_id=org, hasta=hasta) if hasta is not None and not reconstruir else None
    if motivo:
        logger.warning("resumen de imputaciones: no cuadra en la empresa %s (%s); se rehace entero", org, motivo)
        reconstruir = True
    if reconstruir or hasta is None:
        filas = motor.rehacer(conexion, organization_id=org, hasta=tope, moneda_empresa=moneda)
    elif hasta < tope:
        filas = motor.rehacer(conexion, organization_id=org, desde=hasta, hasta=tope, moneda_empresa=moneda)
    conversion = convertir(db, org, tope)
    if filas or hasta != tope or any(conversion.values()):
        motor.rehacer_totales(conexion, organization_id=org, hasta=tope)
    estado = db.get(E, org)
    if estado is None:
        db.add(E(organization_id=org, hasta=tope))
    elif estado.hasta != tope:
        estado.hasta = tope
    db.flush()
    db.info.pop(_MEMORIA, None)
    return {"filas": filas, "hasta": tope.isoformat(), **conversion, "s": round(time.perf_counter() - t0, 2)}


def actualizar(organizaciones: Optional[Iterable[str]] = None, *, reconstruir: bool = False) -> dict:
    """`actualizar_empresa` en cada empresa activa (o en las indicadas), cada una en su transacción."""
    from app.services.trabajos_de_fondo import en_cada_organizacion
    if not activo():
        return {"omitido": "RESUMEN_IMPUTACIONES_ACTIVO=0"}
    resultado = en_cada_organizacion("resumen_imputaciones",
                                     lambda db, org: actualizar_empresa(db, org, reconstruir=reconstruir),
                                     organizaciones=organizaciones)
    # PENDIENTE 79, pieza 7: tras rehacer muchos meses (primera vez, `reconstruir`), estadísticas al momento.
    from app.db.estadisticas import analizar_tablas
    filas = sum(int((r or {}).get("filas") or 0) for r in (resultado.get("por_organizacion") or {}).values()
                if isinstance(r, dict))
    analizar_tablas(["resumen_imputaciones_mes", "resumen_imputaciones_total"], filas)
    return resultado


def main(argv=None) -> int:
    """`python -m app.services.resumen_de_imputaciones actualizar|reconstruir [--empresa ID ...]`."""
    p = argparse.ArgumentParser(description="Resumen mensual de imputaciones (docs/RENDIMIENTO.md)")
    p.add_argument("orden", choices=("actualizar", "reconstruir"),
                   help="actualizar: solo lo que falta (sin coste si está al día); reconstruir: todo de nuevo")
    p.add_argument("--empresa", action="append", help="id de empresa (por defecto, todas las activas)")
    args = p.parse_args(argv)
    from app.db.contexto_de_tenant import trabajo_de_sistema
    import app.models  # noqa: F401
    t0 = time.perf_counter()
    with trabajo_de_sistema("resumen_imputaciones:" + args.orden):
        resultado = actualizar(args.empresa, reconstruir=args.orden == "reconstruir")
    por_org = resultado.get("por_organizacion", {})
    filas = sum(int(r.get("filas") or 0) for r in por_org.values())
    print(f"[OK] resumen de imputaciones ({args.orden}): {len(por_org)} empresa(s), {filas} filas rehechas, "
          f"{time.perf_counter() - t0:.1f} s" if por_org or "omitido" not in resultado
          else f"[OK] resumen de imputaciones: {resultado['omitido']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
