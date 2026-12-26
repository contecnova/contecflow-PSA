"""Resumen mensual de imputaciones: construir, convertir y leer (PENDIENTE 79, pieza 2; migración 371).

Docs: docs/RENDIMIENTO.md («Resumen mensual de imputaciones») y docs/propuestas/ESCALA_20_ANIOS.md §3.3.

**Para qué.** El panel (KPIs y salud de proyectos) y la lista de proyectos sumaban TODA la historia de imputaciones
de cada proyecto en cada petición (1,25 M de filas con la demo ×10). Ahora los meses cerrados salen del resumen
(`resumen_imputaciones_mes`: una fila por proyecto, persona, tarea y mes) y solo el mes en curso (y lo futuro) se
suma en vivo. Las cifras son las mismas: mismo coste bruto, mismas reglas.

**Frontera.** `resumen_imputaciones_estado.hasta` (por empresa) = primer mes que NO está resumido. La lectura usa
el resumen para `mes < hasta` y las imputaciones para `date >= hasta`. Sin fila (instalación recién migrada, empresa
nueva), todo en vivo, como antes: el resumen nunca da una cifra a medias.

**Mantenimiento.**
- Al escribir: `app/db/resumen_de_imputaciones.py` rehace por SQL la clave tocada de un mes ya resumido.
- `actualizar` (tarea de beat `resumen-imputaciones`, a `RESUMEN_IMPUTACIONES_MINUTO` de cada hora; y
  `python -m app.services.resumen_de_imputaciones actualizar`): por empresa, construye lo que falte (todo si no hay
  estado o si no cuadra con las imputaciones; los meses entre `hasta` y el mes en curso al cambiar
  de mes).
- `reconstruir`: borra y rehace el resumen entero (tras restaurar una copia o cargar datos por SQL). Idempotente.

**Moneda.** El coste está en la de la empresa: así lo guarda la imputación (`cost_service.cost_amount`, con el tipo de
su fecha). No se convierte aquí ni al leerlo (PENDIENTE 172, 25-12-2026: se convertía dos veces).
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import date
from typing import Iterable, Optional

from sqlalchemy import func, literal, select, union_all
from sqlalchemy.orm import Session

from app.db import resumen_de_imputaciones as motor

logger = logging.getLogger(__name__)


def activo() -> bool:
    from app.core.config import settings
    return bool(settings.RESUMEN_IMPUTACIONES_ACTIVO)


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


def coste_y_personas(db: Session, ids: list, org: str) -> list:
    """Filas `(pid, uid, coste, imputaciones activas)`: el acumulado del resumen más lo vivo desde la frontera."""
    from app.models.imputation import Imputation as I
    from app.models.resumen_de_imputaciones import ResumenImputacionTotal as T
    cerrado = select(T.project_id.label("pid"), T.user_id.label("uid"), T.coste.label("coste"),
                     T.imputaciones.label("n")).where(T.project_id.in_(ids))
    vivo = select(I.project_id, I.user_id, motor.coste_bruto_sql(), literal(1)).where(
        I.project_id.in_(ids), I.is_active.is_(True), I.date >= frontera(db, org))
    u = union_all(cerrado, vivo).subquery()
    return db.query(u.c.pid, u.c.uid, func.sum(u.c.coste), func.sum(u.c.n)).group_by(u.c.pid, u.c.uid).all()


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


# ── Construcción ──────────────────────────────────────────────────────────────

def actualizar_empresa(db: Session, org: str, *, reconstruir: bool = False) -> dict:
    """Construye lo que falte del resumen de la empresa y avanza su `hasta` al mes en curso."""
    from app.models.resumen_de_imputaciones import ResumenImputacionEstado as E
    from app.db.rls import sincronizar
    t0 = time.perf_counter()
    tope = motor.mes_actual()
    sincronizar(db)   # `app.tenant` de la empresa antes del SQL directo sobre la conexión (RLS)
    conexion = db.connection()
    hasta = motor.leer_hasta(conexion, [org], bloquear=True).get(org)
    filas = 0
    motivo = motor.descuadre(conexion, organization_id=org, hasta=hasta) if hasta is not None and not reconstruir else None
    if motivo:
        logger.warning("resumen de imputaciones: no cuadra en la empresa %s (%s); se rehace entero", org, motivo)
        reconstruir = True
    if reconstruir or hasta is None:
        filas = motor.rehacer(conexion, organization_id=org, hasta=tope)
    elif hasta < tope:
        filas = motor.rehacer(conexion, organization_id=org, desde=hasta, hasta=tope)
    if filas or hasta != tope:
        motor.rehacer_totales(conexion, organization_id=org, hasta=tope)
    estado = db.get(E, org)
    if estado is None:
        db.add(E(organization_id=org, hasta=tope))
    elif estado.hasta != tope:
        estado.hasta = tope
    db.flush()
    db.info.pop(_MEMORIA, None)
    return {"filas": filas, "hasta": tope.isoformat(), "s": round(time.perf_counter() - t0, 2)}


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
