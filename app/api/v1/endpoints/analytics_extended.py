

from fastapi import status, Body, APIRouter, Depends, HTTPException, Query
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional, Dict
import logging
from app.core.errores import ErrorDeDominio
# Auditoría 2026-08 (hallazgo 22). Antes era `v238_service`, un módulo nombrado
# por número de versión con seis dominios dentro. La analítica ad-hoc tiene ahora
# su propio módulo.
from app.services import adhoc_analytics_service, analytics_service
from app.api.descargas import respuesta_de_descarga
from app.db.lectura import sesion_de_lectura
from app.services.analitica.salida.exportar import respuesta_tabular
from app.core.deps import get_current_user, get_db, requiere_capacidad
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from pydantic import BaseModel
from app.core.periodo import CON_HORA, SIN_HORA, Periodo, periodo
from app.models.user import UserRole
from app.services.textos_de_salida import texto



# Unificar todos los endpoints bajo un solo router
from app.api.v1.ruta_rgpd import RutaConRgpd
router = APIRouter(prefix="/analytics", tags=["analytics"], route_class=RutaConRgpd)  # PENDIENTE 7b: sin las personas fuera de la analítica
logger = logging.getLogger(__name__)

# ENDPOINTS BI/Analytics: Adhoc, Drilldown, Cross-filter
@router.post("/adhoc", summary="Adhoc analytics query", status_code=status.HTTP_200_OK)
def adhoc_analytics(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    # Auditoría 22-11-2026 (A2): antes cualquier empleado veía la facturación y las
    # horas de cada persona de toda la empresa. Ahora la capacidad de analítica, y la
    # métrica de facturación además la de finanzas.
    _rol: User = Depends(requiere_capacidad("analitica.ver")),
):
    # Auditoría 2026-08 (P1-9). Aquí había un
    # `if hasattr(v238_service, "run_analytics_adhoc")` — y esa función NO
    # EXISTE: la implementación real se llama `run_adhoc_query`. El hasattr daba
    # False siempre, así que este endpoint devolvía SIEMPRE
    # {"results": [], "total_rows": 0} con un 200, sin error ni log. Los tests
    # pasaban porque sólo comprobaban que las claves existieran, no que hubiera
    # datos. La llamada además tenía el orden de argumentos equivocado y omitía
    # `limit`, así que tampoco habría funcionado si el nombre hubiese acertado.
    #
    # Se llama directo, sin hasattr: si algún día se renombra, queremos un
    # ImportError al arrancar y no un endpoint que miente en silencio.
    from app.core import capacidades as _capacidades
    if payload.get("metric") == "revenue" and not getattr(current_user, "is_superadmin", False)             and not _capacidades.tiene(db, current_user, "finanzas.ver"):
        from app.core.codigos_de_error import error_http
        raise error_http(403, "capacidad_requerida", capacidad="finanzas.ver")
    try:
        metric = payload.get("metric")
        dimensions = payload.get("dimensions", [])
        result = adhoc_analytics_service.run_adhoc_query(
            metric=metric,
            dimensions=dimensions,
            filters=payload.get("filters", {}) or {},
            date_from=payload.get("date_from"),
            date_to=payload.get("date_to"),
            limit=payload.get("limit", 100),
            db=db,
        )
        return APIResponse.ok(data=result)
    except (HTTPException, ErrorDeDominio):
        raise
    except ValueError as e:
        return JSONResponse(status_code=400, content={"detail": texto("analitica.consulta_datos_no_validos", motivo=str(e)[:300]),
                                                      "code": "consulta_no_valida"})
    except Exception as e:
        logger.error("Error inesperado en analytics_adhoc: %s", e, exc_info=True)
        return JSONResponse(status_code=500, content={"detail": texto("analitica.consulta_error_interno"), "code": "error_interno"})

@router.get("/drilldown", summary="Analytics drilldown", status_code=status.HTTP_200_OK)
def analytics_drilldown(
    metric: str,
    dimension: str,
    value: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=MAX_TAMANO_DE_PAGINA),
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.ver")),   # A2 (22-11-2026)
):
    # Auditoría 2026-08 (hallazgo 22). Aquí había un
    # `if hasattr(v238_service, "run_analytics_drilldown")`. Es el mismo patrón
    # que dejó muerto el endpoint /analytics/adhoc (P1-9): si la función se
    # renombra o se mueve, el hasattr da False y el endpoint responde 200 con
    # filas vacías, sin error ni registro. Se llama directo para que un renombrado
    # falle en voz alta.
    try:
        result = adhoc_analytics_service.run_analytics_drilldown(
            metric, dimension, value, date_from, date_to, page, page_size, db
        )
        if result:
            return APIResponse.ok(data=result)
        return APIResponse.ok(data={"metric": metric, "dimension": dimension, "value": value, "rows": [], "page": page, "page_size": page_size})
    except ValueError as e:
        return JSONResponse(status_code=400, content={"detail": texto("analitica.consulta_datos_no_validos", motivo=str(e)[:300]),
                                                      "code": "consulta_no_valida"})
    except Exception as e:
        logger.error("Error inesperado en analytics_drilldown: %s", e, exc_info=True)
        # PENDIENTE 55 [A3]: sin el texto de la excepción hacia fuera y en el idioma de quien pide.
        return JSONResponse(status_code=500, content={"detail": texto("analitica.consulta_error_interno"), "code": "error_interno"})

@router.post("/cross-filter", summary="Analytics cross-filter", status_code=status.HTTP_200_OK)
def analytics_cross_filter(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("analitica.ver")),   # A2 (22-11-2026)
):
    # Mismo caso que el drilldown: fuera el `hasattr`, llamada directa.
    try:
        result = adhoc_analytics_service.run_analytics_cross_filter(payload, db)
        if result:
            return APIResponse.ok(data=result)
        return APIResponse.ok(data={"active_filters": payload.get("active_filters", {}), "results": {}})
    except ValueError as e:
        return JSONResponse(status_code=400, content={"detail": texto("analitica.consulta_datos_no_validos", motivo=str(e)[:300]),
                                                      "code": "consulta_no_valida"})
    except Exception as e:
        logger.error("Error inesperado en analytics_cross_filter: %s", e, exc_info=True)
        # PENDIENTE 55 [A3]: sin el texto de la excepción hacia fuera y en el idioma de quien pide.
        return JSONResponse(status_code=500, content={"detail": texto("analitica.consulta_error_interno"), "code": "error_interno"})


# ── Response Models ───────────────────────────────────────────────────────

class DailySummary(BaseModel):
    """Daily imputation summary."""
    date: date
    total_hours: float
    billable_hours: float
    approved_hours: float
    num_entries: int


class WeeklySummary(BaseModel):
    """Weekly imputation summary."""
    week_iso: str
    total_hours: float
    billable_hours: float
    approved_hours: float
    num_entries: int


class MonthlySummary(BaseModel):
    """Monthly imputation summary."""
    year_month: str
    total_hours: float
    billable_hours: float
    approved_hours: float
    num_entries: int


class ImputationStats(BaseModel):
    """Overall imputation statistics."""
    period: str
    avg_hours_per_day: float
    avg_billable_pct: float
    total_cost: float
    daily: List[DailySummary]
    weekly: List[WeeklySummary]
    monthly: List[MonthlySummary]
    # Periodo libre (16-11-2026): serie con la granularidad pedida y el periodo calculado.
    serie: List[dict] = []
    periodo: Optional[dict] = None


class DocumentStats(BaseModel):
    """Document statistics."""
    total_documents: int
    by_category: Dict[str, int]
    by_status: Dict[str, int]
    avg_versions_per_document: float
    total_storage_mb: float
    periodo: Optional[dict] = None


class ResourceForecast(BaseModel):
    """Advanced resource forecast."""
    user_id: str
    user_name: str
    forecast_weeks: int
    avg_load_pct: float
    peak_load_week: str
    peak_load_pct: float
    risk_level: str  # low | medium | high


# ── Imputation Analytics ───────────────────────────────────────────────────

#: Granularidad del periodo → valor histórico del campo `period` de la respuesta.
_PERIODO_LEGADO = {"day": "daily", "week": "weekly", "month": "monthly"}

@router.get("/imputations", response_model=APIResponse[ImputationStats], summary="Get imputation statistics")
def get_imputation_analytics(
    user_id: Optional[str] = None,
    # Periodo libre (16-11-2026): `days_back` y `period=daily|weekly|monthly`
    # siguen valiendo. Las imputaciones son por día de calendario: sin hora.
    p: Periodo = Depends(periodo(dias_por_defecto=90, granularidades=SIN_HORA,
                                 alias_dias=("days_back",), alias_granularidad="period")),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get imputation analytics for user or team."""
    # Permission: employees see only their own, managers see their projects, admins see all
    query_user_id = user_id if user_id and current_user.role in [UserRole.admin, UserRole.pm] else current_user.id
    period = _PERIODO_LEGADO.get(p.granularidad, "monthly")

    imputations = analytics_service.get_imputations_for_analytics(
        db, query_user_id, p.fecha_desde, p.fecha_hasta)

    vacio = {"total_hours": 0, "billable_hours": 0, "approved_hours": 0, "num_entries": 0}
    tramos: dict = {}
    for imp in imputations:
        k = p.clave(imp.date)
        if k is None:
            continue
        t = tramos.setdefault(k, dict(vacio))
        t["total_hours"] += imp.hours or 0
        t["billable_hours"] += (imp.hours or 0) if imp.is_billable else 0
        t["approved_hours"] += (imp.hours or 0) if imp.is_approved else 0
        t["num_entries"] += 1
    serie = p.rellenar(tramos, vacio=vacio)

    if not imputations:
        return APIResponse.ok(data=ImputationStats(
            period=period,
            serie=serie,
            periodo=p.a_dict(),
            avg_hours_per_day=0,
            avg_billable_pct=0,
            total_cost=0,
            daily=[],
            weekly=[],
            monthly=[],
        ))

    # Daily summaries
    daily_dict = {}
    for imp in imputations:
        key = str(imp.date)
        if key not in daily_dict:
            daily_dict[key] = {"date": imp.date, "hours": 0, "billable": 0, "approved": 0, "count": 0}
        daily_dict[key]["hours"] += imp.hours
        daily_dict[key]["billable"] += imp.hours if imp.is_billable else 0
        daily_dict[key]["approved"] += imp.hours if imp.is_approved else 0
        daily_dict[key]["count"] += 1

    daily = [
        DailySummary(
            date=v["date"],
            total_hours=v["hours"],
            billable_hours=v["billable"],
            approved_hours=v["approved"],
            num_entries=v["count"],
        )
        for v in sorted(daily_dict.values(), key=lambda x: x["date"])
    ]

    # Weekly summaries
    weekly_dict = {}
    for imp in imputations:
        iso = imp.date.isocalendar()
        key = f"{iso[0]}-W{iso[1]:02d}"
        if key not in weekly_dict:
            weekly_dict[key] = {"week": key, "hours": 0, "billable": 0, "approved": 0, "count": 0}
        weekly_dict[key]["hours"] += imp.hours
        weekly_dict[key]["billable"] += imp.hours if imp.is_billable else 0
        weekly_dict[key]["approved"] += imp.hours if imp.is_approved else 0
        weekly_dict[key]["count"] += 1

    weekly = [
        WeeklySummary(
            week_iso=v["week"],
            total_hours=v["hours"],
            billable_hours=v["billable"],
            approved_hours=v["approved"],
            num_entries=v["count"],
        )
        for v in sorted(weekly_dict.values(), key=lambda x: x["week"])
    ]

    # Monthly summaries
    monthly_dict = {}
    for imp in imputations:
        key = imp.date.strftime("%Y-%m")
        if key not in monthly_dict:
            monthly_dict[key] = {"month": key, "hours": 0, "billable": 0, "approved": 0, "count": 0}
        monthly_dict[key]["hours"] += imp.hours
        monthly_dict[key]["billable"] += imp.hours if imp.is_billable else 0
        monthly_dict[key]["approved"] += imp.hours if imp.is_approved else 0
        monthly_dict[key]["count"] += 1

    monthly = [
        MonthlySummary(
            year_month=v["month"],
            total_hours=v["hours"],
            billable_hours=v["billable"],
            approved_hours=v["approved"],
            num_entries=v["count"],
        )
        for v in sorted(monthly_dict.values(), key=lambda x: x["month"])
    ]

    total_hours = sum(i.hours for i in imputations)
    avg_hours_per_day = total_hours / max(1, len(daily))
    avg_billable_pct = (sum(i.hours for i in imputations if i.is_billable) / total_hours * 100) if total_hours > 0 else 0
    total_cost = sum(i.cost_amount or 0 for i in imputations)

    return APIResponse.ok(data=ImputationStats(
        period=period,
        serie=serie,
        periodo=p.a_dict(),
        avg_hours_per_day=round(avg_hours_per_day, 2),
        avg_billable_pct=round(avg_billable_pct, 1),
        total_cost=round(total_cost, 2),
        daily=daily,
        weekly=weekly,
        monthly=monthly,
    ))


# ── Document Analytics ─────────────────────────────────────────────────────

@router.get("/documents", response_model=APIResponse[DocumentStats], summary="Get document statistics")
def get_document_analytics(
    # Periodo libre (16-11-2026): `days_back` sigue valiendo. Sin serie (totales).
    p: Periodo = Depends(periodo(dias_por_defecto=90, granularidades=CON_HORA, serie=False,
                                 alias_dias=("days_back",))),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.responsables")),
):
    """Get document management statistics."""
    docs = analytics_service.get_documents_for_analytics(db, p.desde, p.hasta)

    # By category (F5, docs/DOCUMENTOS.md §27.6: la clave del tipo documental)
    from app.services.documentos.tipos import categoria_de
    category_counts = {}
    for doc in docs:
        cat = categoria_de(doc).value
        category_counts[cat] = category_counts.get(cat, 0) + 1

    # By status
    status_counts = {}
    for doc in docs:
        # Sin estado: el documento no pide aprobación.
        status = doc.approval_status.value if doc.approval_status else "not_required"
        status_counts[status] = status_counts.get(status, 0) + 1

    # Versions per document
    total_versions = sum(len(doc.versions) for doc in docs)
    avg_versions = total_versions / len(docs) if docs else 0

    # Storage estimate (sum of all version sizes)
    total_size_mb = sum(
        sum(v.file_size or 0 for v in doc.versions) / 1024 / 1024
        for doc in docs
    )

    return APIResponse.ok(data=DocumentStats(
        total_documents=len(docs),
        by_category=category_counts,
        by_status=status_counts,
        avg_versions_per_document=round(avg_versions, 2),
        total_storage_mb=round(total_size_mb, 2),
        periodo=p.a_dict(),
    ))


# ── Advanced Resource Forecast ─────────────────────────────────────────────

@router.get("/resources/forecast-advanced", response_model=APIListResponse[ResourceForecast], summary="Advanced resource forecast")
def get_advanced_forecast(
    weeks_ahead: int = Query(12, ge=1, le=52),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.responsables")),
):
    """Get advanced forecast with risk assessment."""
    users = analytics_service.get_active_users(db)
    forecasts = []

    for user in users:
        # Get snapshots for next N weeks
        snapshots = analytics_service.get_resource_snapshots_for_user(db, user.id, weeks_ahead)

        if not snapshots:
            continue

        loads = [s.utilization_pct or 0 for s in snapshots]
        avg_load = sum(loads) / len(loads) if loads else 0
        peak_load = max(loads) if loads else 0
        peak_week = snapshots[loads.index(peak_load)].week_iso if loads else ""

        # Risk assessment
        if avg_load > 100:
            risk = "high"
        elif avg_load > 80:
            risk = "medium"
        else:
            risk = "low"

        forecasts.append(
            ResourceForecast(
                user_id=user.id,
                user_name=user.full_name,
                forecast_weeks=len(snapshots),
                avg_load_pct=round(avg_load, 1),
                peak_load_week=peak_week,
                peak_load_pct=round(peak_load, 1),
                risk_level=risk,
            )
        )

    items = sorted(forecasts, key=lambda x: x.avg_load_pct, reverse=True)
    return APIListResponse.ok(items=items, total=len(items))


# ── Export Endpoints ───────────────────────────────────────────────────────

@router.get("/exports/imputations-csv", summary="Export imputations (CSV o XLSX)")
def export_imputations_csv(
    user_id: Optional[str] = None,
    # Periodo libre (16-11-2026): `date_from`/`date_to` (inclusivos) siguen
    # valiendo. Sin periodo se exporta todo, como antes.
    p: Periodo = Depends(periodo(dias_por_defecto=30, granularidades=SIN_HORA, serie=False,
                                 alias_desde=("date_from",), alias_hasta=("date_to",))),
    include_costs: bool = False,
    formato: str = "csv",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Exporta imputaciones en CSV o XLSX.

    Auditoria 2026-09: la pantalla de exportaciones tenia un selector CSV/XLSX
    desde siempre y el servidor **solo servia CSV**. La auditoria de agosto lo
    dejo anotado y, mientras tanto, hizo que la extension del fichero saliera
    del formato real y no del boton pulsado. Esta es la contrapartida.

    La ruta conserva el sufijo `-csv` a proposito: renombrarla romperia al
    cliente otra vez, y el formato lo decide el parametro, no el nombre.
    """
    # Revisión 2026-11: admin y hr exportan las de todos (o las de `user_id`);
    # el resto, las suyas. Antes la pantalla no mandaba `user_id` y todos
    # exportaban sólo las propias. Las columnas de coste son opcionales y sólo
    # para admin y hr, como la estructura de costes.
    ve_todo = getattr(current_user.role, "value", current_user.role) in ("admin", "hr")
    query_user_id = (user_id or None) if ve_todo else current_user.id
    con_costes = include_costs and ve_todo

    if p.origen == "defecto":
        date_from = date_to = None
    else:
        date_from, date_to = p.fecha_desde, p.fecha_hasta
    # PENDIENTE 79 (pieza 8): la lectura y las filas, en la réplica si la hay (app/db/lectura.py).
    with sesion_de_lectura(db, "exports.imputations") as lectura:
        filas_leidas = _filas_de_imputaciones(
            analytics_service.get_imputations_for_export(lectura, query_user_id, date_from, date_to), con_costes)

    # 01-12-2026 (barrido de cabeceras técnicas): cabecera y «Yes/No» en inglés fijo; ahora en el
    # idioma de quien descarga.
    from app.services.textos_de_salida import texto
    cabecera = [texto(f"export.col.{c}") for c in ("fecha", "persona", "proyecto", "tarea", "horas", "facturable",
                                                    "aprobada")]
    if con_costes:
        cabecera += [texto("export.col.tarifa"), texto("export.col.coste")]
    cabecera += [texto("export.col.descripcion")]
    return respuesta_de_descarga(respuesta_tabular(
        formato, nombre="imputations", cabecera=cabecera, filas=filas_leidas))


def _filas_de_imputaciones(imputations, con_costes: bool) -> list:
    from app.services.textos_de_salida import texto
    si, no = texto("export.si"), texto("export.no")
    filas = []
    for imp in imputations:
        fila = [
            imp.date,
            imp.user.full_name if getattr(imp, "user", None) else "",
            imp.project.name if imp.project else "",
            # Auditoria 2026-08: aqui habia `imp.task.name`, y `Task` no tiene
            # esa columna — se llama `title`. Reventaba con `AttributeError`,
            # asi que **el export de imputaciones a CSV fallaba** en cuanto una
            # imputacion tenia tarea asociada (que es el caso normal).
            #
            # Este no lo encuentra `audit_instance_attrs.py`: `imp` viene de una
            # llamada a un servicio, y ahi el detector no infiere el tipo. Es
            # exactamente el limite que su cabecera declara, y salio al mirar
            # este endpoint por otra razon.
            imp.task.title if imp.task else "",
            imp.hours,
            si if imp.is_billable else no,
            si if imp.is_approved else no,
        ]
        if con_costes:
            fila += [imp.hourly_rate_snapshot or "", imp.cost_amount or ""]
        filas.append(fila + [imp.description or ""])
    return filas


@router.get("/exports/projects-csv", summary="Export projects to CSV")
def export_projects_csv(
    include_costs: bool = False,
    formato: str = "csv",
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.responsables")),
):
    """Auditoria 2026-08 (hallazgo 37): este export **no existia**.

    `ExportsPage` tiene un boton «descargar proyectos» que llamaba a
    `POST /integrations/export/projects`, una ruta que no esta en ningun router.
    El export de *recursos* que si existe no sirve: exporta instantaneas de
    utilizacion por persona y semana, no proyectos.

    El ambito sale de `scope_projects_query`, el mismo que usa el listado de
    proyectos, asi que aqui no se inventa una consulta: un gestor exporta lo que
    ya puede ver en pantalla. La consulta vive en
    `project_service.proyectos_para_exportar` y no aqui, porque la primera
    version la escribio en linea y **el guardian del hallazgo 22 la cazó**.

    `include_costs` sale del formulario de esa pantalla. Los importes son datos
    sensibles, asi que **es opcional y por defecto no van**.
    """
    # PENDIENTE 79 (pieza 8): los proyectos y sus filas, en la réplica si la hay (app/db/lectura.py); las máscaras
    # (que leen la configuración) y la auditoría de la descarga, por `db` (la principal).
    with sesion_de_lectura(db, "exports.projects") as lectura:
        filas, excluidos, include_costs = _filas_de_proyectos(lectura, current_user, include_costs)
    org = getattr(current_user, "organization_id", None)

    # 01-12-2026 (barrido de cabeceras técnicas): cabecera en el idioma de quien descarga.
    from app.services.textos_de_salida import texto
    cabecera = [texto(f"export.col.{c}") for c in ("codigo", "nombre", "cliente", "tipo", "estado", "inicio",
                                                    "fin_previsto", "responsable", "clasificacion")]
    if include_costs:
        cabecera += [texto("export.col.presupuesto"), texto("export.col.importe_contrato"), texto("export.col.moneda")]

    # 01-12-2026: las máscaras RGPD del conjunto `projects` (Gobierno del dato → Máscaras). Las
    # aplicaba solo el constructor de entidades retirado (`/reports/*`); desde entonces se guardaban
    # y ninguna exportación las respetaba. Cada columna se nombra con su campo del modelo.
    from app.services.bi_gdpr_service import aplicar_mascaras
    campos = ["code", "name", "client_name", "project_type", "status", "start_date", "end_date_planned",
              "project_manager", "clasificacion"]
    if include_costs:
        campos += ["budget_amount", "contract_amount", "currency"]
    con_mascara = aplicar_mascaras(db, org, "projects", [dict(zip(campos, f, strict=False)) for f in filas])
    filas = [[d[c] for c in campos] for d in con_mascara]
    from app.services.audit import auditar_y_confirmar
    auditar_y_confirmar(db, current_user, "EXPORT", "projects", None, "projects-csv",
                        new_values={"filas": len(filas), "excluidas_por_clasificacion": excluidos,
                                    "formato": formato}, organization_id=org)

    return respuesta_de_descarga(respuesta_tabular(
        formato, nombre="projects", cabecera=cabecera, filas=filas))


def _filas_de_proyectos(db: Session, current_user: User, include_costs: bool) -> tuple:
    """(filas, cuántos excluidos por clasificación, `include_costs` efectivo) de la exportación de proyectos. Solo lee.

    El ámbito sale de `proyectos_para_exportar` (`scope_projects_query`, el del listado de proyectos)."""
    from app.services.project_service import proyectos_para_exportar
    from app.services.textos_de_salida import rotulo

    proyectos = proyectos_para_exportar(db, current_user)
    # PENDIENTE 54 (docs/seguridad/clasificacion_de_la_informacion.md): no salen los proyectos de un nivel no
    # exportable o por encima de CLASIFICACION_MAX_EXPORTACION; cada fila lleva su marca y la exclusión se audita.
    from app.services import clasificacion as _clasificacion
    org = getattr(current_user, "organization_id", None)
    excluidos = [p for p in proyectos if not _clasificacion.exportable(db, org, p.clasificacion)]
    proyectos = [p for p in proyectos if p not in excluidos]
    # Revisión 2026-11: los importes, sólo para admin (antes sólo lo frenaba la pantalla).
    include_costs = include_costs and getattr(current_user.role, "value", current_user.role) == "admin"

    filas = []
    for p in proyectos:
        fila = [
            p.code,
            p.name,
            p.client_name or "",
            rotulo("metricas.tipo_proyecto", getattr(p.project_type, "value", p.project_type)) if p.project_type else "",
            rotulo("metricas.proyecto", getattr(p.status, "value", p.status)) if p.status else "",
            p.start_date or "",
            p.end_date_planned or "",
            p.project_manager.full_name if p.project_manager else "",
            _clasificacion.nombre_de(db, org, p.clasificacion),
        ]
        if include_costs:
            fila += [
                p.budget_amount if p.budget_amount is not None else "",
                p.contract_amount if p.contract_amount is not None else "",
                p.currency or "",
            ]
        filas.append(fila)
    return filas, len(excluidos), include_costs


@router.get("/exports/resources-csv", summary="Export resource data to CSV")
def export_resources_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.responsables")),
):
    """Export resource utilization data to CSV."""
    from app.services import rgpd_tratamiento as rt
    # PENDIENTE 79 (pieza 8): las instantáneas, en la réplica si la hay; el filtro RGPD (que puede auditar), por `db`.
    with sesion_de_lectura(db, "exports.resources") as lectura:
        snapshots = analytics_service.get_all_resource_snapshots(lectura)
        # PENDIENTE 7b: sin las personas fuera de la analítica (limitación o consentimiento retirado).
        snapshots = rt.quitar_personas(db, current_user.organization_id, rt.ANALITICA, snapshots,
                                       "exports/resources-csv", current_user, id_de=lambda s: s.user_id, unidad="filas")
        filas = [[s.user.full_name if s.user else "", s.week_iso, s.planned_hours, s.actual_hours, s.billable_hours,
                  s.utilization_pct or "", s.billable_pct or ""] for s in snapshots]
    # F5 del motor analítico (29-11-2026): por el exportador único (antes un `csv.writer` propio).
    # 01-12-2026 (barrido de cabeceras técnicas): en el idioma de quien descarga (antes, inglés fijo).
    from app.services.textos_de_salida import texto
    cabecera = [texto(f"export.col.{c}") for c in ("persona", "semana", "horas_previstas", "horas_reales",
                                                    "horas_facturables", "ocupacion", "facturable_pct")]
    return respuesta_de_descarga(respuesta_tabular("csv", nombre="resources", cabecera=cabecera, filas=filas))


# ── BI Storytelling / Ask-the-Data / OLAP ───────────────────────────────────
# NOTE: /narrative, /ask and /olap/* live in analytics.py (canonical). They were
# duplicated here historically; removed to avoid duplicate route registration.
