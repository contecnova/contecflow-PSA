"""Lista de proyectos en servidor: filtros, orden, cifras de cabecera y opciones de selector (PENDIENTE 138).

Antes el navegador pedía TODAS las páginas de `/projects` (`todasLasPaginas`, 200 en 200 con el enriquecimiento de
coste, avance y equipo de cada una) y calculaba en él el orden, el filtro de tipo, las cifras «en riesgo» y «sobre
presupuesto» y los totales de la cabecera. Ahora:

* ``filtrar`` aplica los filtros comunes (estado, tipo, responsable, búsqueda, archivo y la cifra pulsada);
* ``ordenar`` ordena en SQL con una lista cerrada de claves (``ORDENES``);
* ``resumen`` devuelve las cifras de cabecera con agregados SQL (``count`` agrupado por estado y riesgo y la suma de
  imputaciones por proyecto) sobre TODOS los proyectos filtrados, no sobre lo cargado;
* ``opciones`` es la lista ligera de los selectores (sin enriquecer): dos consultas, sin tocar imputaciones.

«Sobre presupuesto» usa el mismo cálculo que la lista (`compute_budget_used_pct`) y los umbrales de la empresa
(`app/core/umbrales.py`, métrica ``presupuesto``): la cifra de la cabecera, el filtro y el color de la fila no pueden
discrepar.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.core.dinero import a_float
from app.db.buscar_texto import contiene
from app.models.project import Project, ProjectRisk, ProjectStatus
from app.core.umbrales import cortes, tono_con
from app.models.imputation import Imputation
from app.models.user import User
from app.services.project_service import compute_budget_used_pct
from app.services.resumen_de_imputaciones import empresa_de_la_sesion, totales_de_proyectos
from sqlalchemy import select

#: Estados en los que un proyecto ya no cuenta como «en riesgo» ni «sobre presupuesto» (PENDIENTE 109).
TERMINADOS = (ProjectStatus.completed, ProjectStatus.closed, ProjectStatus.cancelled, ProjectStatus.archived)

#: Riesgos que cuentan como «en riesgo».
RIESGOS_ALTOS = (ProjectRisk.high, ProjectRisk.critical)

#: Cifras de la cabecera que también filtran la lista (`cifra=`).
CIFRAS = ("riesgo", "presupuesto")

_ORDEN_DE_RIESGO = case(
    {ProjectRisk.low: 1, ProjectRisk.medium: 2, ProjectRisk.high: 3, ProjectRisk.critical: 4},
    value=Project.risk_level, else_=0,
)


def _orden_pm():
    return select(User.full_name).where(User.id == Project.pm_id).correlate(Project).scalar_subquery()


#: Claves de orden que acepta `sort` (con «-» delante, descendente). Avance y consumo de presupuesto no están: salen
#: del enriquecimiento por página y ordenarlos obligaría a calcularlos para todos los proyectos.
ORDENES = {
    "name": lambda: Project.name,
    "code": lambda: Project.code,
    "project_type": lambda: Project.project_type,
    "status": lambda: Project.status,
    "risk_level": lambda: _ORDEN_DE_RIESGO,
    "pm_name": _orden_pm,
    "start_date": lambda: Project.start_date,
    "end_date_planned": lambda: Project.end_date_planned,
}

#: Patrón de validación del parámetro `sort` en los endpoints.
PATRON_DE_ORDEN = "^-?(" + "|".join(ORDENES) + ")$"


def ordenar(q, sort: Optional[str]):
    """Orden estable: la clave pedida y, de desempate, el id (sin él, una página podía repetir filas de otra)."""
    clave = (sort or "name").lstrip("-")
    expresion = ORDENES.get(clave, ORDENES["name"])()
    expresion = expresion.desc().nullslast() if (sort or "").startswith("-") else expresion.asc().nullslast()
    return q.order_by(None).order_by(expresion, Project.id)


def filtrar(q, *, status=None, project_type: Optional[str] = None, pm_id: Optional[str] = None,
            search: Optional[str] = None):
    """Los filtros de la lista que son columnas (el de archivo y el ámbito los pone quien llama)."""
    if status:
        q = q.filter(Project.status == status)
    if project_type:
        q = q.filter(Project.project_type == project_type)
    if pm_id:
        q = q.filter(Project.pm_id == pm_id)
    if search:
        q = q.filter(contiene(Project.name, search) | contiene(Project.code, search)
                     | contiene(Project.client_name, search))
    return q


def _en_marcha():
    return Project.status.notin_(TERMINADOS)


def _consumo_por_proyecto(db: Session, ids: list) -> dict:
    """``{id: (horas, coste)}`` imputados, con el mismo origen que la lista (resumen mensual si está al día)."""
    if not ids:
        return {}
    org = empresa_de_la_sesion(db)
    if org is not None:
        filas = totales_de_proyectos(db, ids, org)
    else:
        filas = db.query(Imputation.project_id, func.sum(Imputation.hours).label("total_hours"),
                         func.sum(Imputation.cost_amount).label("total_cost")
                         ).filter(Imputation.project_id.in_(ids)).group_by(Imputation.project_id).all()
    return {f.project_id: (a_float(f.total_hours or 0, None), a_float(f.total_cost or 0)) for f in filas}


def ids_sobre_presupuesto(db: Session, q) -> list:
    """Ids de los proyectos en marcha de `q` cuyo consumo está en «danger» con los umbrales de la empresa.

    Dos consultas: los proyectos con presupuesto (columnas sueltas) y la suma de imputaciones agrupada por proyecto.
    """
    con_presupuesto = (q.order_by(None).filter(_en_marcha())
                       .filter((Project.budget_amount > 0) | (Project.budget_hours > 0))
                       .with_entities(Project.id, Project.budget_amount, Project.budget_hours).all())
    if not con_presupuesto:
        return []
    consumo = _consumo_por_proyecto(db, [p.id for p in con_presupuesto])
    aviso, critico = cortes("presupuesto", db, db.info.get("organization_id"))
    salida = []
    for p in con_presupuesto:
        horas, coste = consumo.get(p.id, (0.0, 0.0))
        pct = compute_budget_used_pct(p, {"_total_cost": coste, "_total_hours": horas})
        if tono_con("presupuesto", pct, aviso, critico) == "danger":
            salida.append(p.id)
    return salida


def filtrar_cifra(db: Session, q, cifra: Optional[str]):
    """La cifra pulsada en la cabecera como filtro de servidor (antes se filtraba lo cargado en el navegador)."""
    if cifra == "riesgo":
        return q.filter(_en_marcha(), Project.risk_level.in_(RIESGOS_ALTOS))
    if cifra == "presupuesto":
        return q.filter(Project.id.in_(ids_sobre_presupuesto(db, q) or [""]))
    return q


def resumen(db: Session, q) -> dict:
    """Cifras de cabecera de los proyectos de `q` (ya acotada y filtrada): total, por estado, en riesgo y sobre
    presupuesto. Tres consultas (recuento por estado y riesgo; proyectos con presupuesto; imputaciones agrupadas)."""
    base = q.order_by(None)
    filas = (base.with_entities(Project.status, Project.risk_level, func.count(Project.id))
             .group_by(Project.status, Project.risk_level).all())
    por_estado: dict = {}
    en_riesgo = 0
    for estado, riesgo, n in filas:
        clave = str(getattr(estado, "value", estado))
        por_estado[clave] = por_estado.get(clave, 0) + int(n)
        if estado not in TERMINADOS and riesgo in RIESGOS_ALTOS:
            en_riesgo += int(n)
    return {
        "total": sum(por_estado.values()),
        "activos": por_estado.get(ProjectStatus.active.value, 0),
        "en_riesgo": en_riesgo,
        "sobre_presupuesto": len(ids_sobre_presupuesto(db, base)),
        "por_estado": por_estado,
    }


def opcion(p) -> dict:
    """Fila de selector: lo que pinta un desplegable de proyectos (código, nombre, estado y datos de columna)."""
    return {
        "id": p.id, "code": p.code, "name": p.name,
        "status": str(getattr(p.status, "value", p.status)),
        "project_type": p.project_type,
        "risk_level": str(getattr(p.risk_level, "value", p.risk_level)) if p.risk_level else None,
        "client_name": p.client_name, "is_billable": p.is_billable, "department": p.department,
        "budget_amount": a_float(p.budget_amount) if p.budget_amount is not None else None,
        "pm_name": p.project_manager.full_name if p.project_manager else None,
        "start_date": p.start_date.isoformat() if p.start_date else None,
        "end_date_planned": p.end_date_planned.isoformat() if p.end_date_planned else None,
    }
