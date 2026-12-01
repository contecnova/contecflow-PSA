"""
Analytics engine – flexible data extraction for the reports builder.
Every query returns rows + metadata so the frontend can render any chart type.
"""
from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session
from typing import Optional
import logging
from pydantic import BaseModel, Field

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.periodo import SIN_HORA, Periodo, periodo
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
# Legacy metrics fully migrated to MODULAR_METRICS_REGISTRY — see #109/#104.
# New modular metrics system
from app.services.metrics import METRICS_REGISTRY as MODULAR_METRICS_REGISTRY
from app.services import analytics_service as _svc
from app.core.codigos_de_error import error_http
from app.services.formato_regional import IDIOMA_DE_RESPALDO

router = APIRouter()

logger = logging.getLogger(__name__)

# Cache/helpers delegated to analytics_service
_get_metric_cache_ttl = _svc.get_metric_cache_ttl
_cache_get   = _svc.cache_get
_cache_set   = _svc.cache_set
_analytics_cache_key = _svc.build_cache_key


def _cache_get(key: str) -> Optional[dict]:
    return _svc.cache_get(key)


def _cache_set(key: str, value: dict, ttl_seconds: int = None) -> None:
    _svc.cache_set(key, value, ttl_seconds)


def _analytics_cache_key(namespace: str, current_user: User, payload: dict) -> str:
    return _svc.build_cache_key(namespace, current_user, payload)


# ── Available dimensions & metrics catalogue ──────────────────────────────────

# F5 del motor analítico (29-11-2026): la ficha de cada métrica ya no vive aquí. Sale del catálogo
# único (`app/data/analitica/metricas_registro.yaml` y `metricas.yaml`, con textos es/en/zh), el mismo
# que siembra `analitica_metricas` en cada empresa. Misma forma y mismas claves que antes.
from app.services.analitica.catalogo.fichas import catalogo_de_informes as _catalogo_de_informes  # noqa: E402
from app.services.textos_de_salida import texto

CATALOGUE = _catalogo_de_informes()


def _simbolo(db, current_user) -> str:
    """Las etiquetas del catálogo llevan `¤`; se sirve el símbolo de la moneda de la organización."""
    from app.services.formato_regional import simbolo_de_moneda
    return simbolo_de_moneda(db, getattr(current_user, "organization_id", None))


@router.get("/catalogue", summary="Catálogo de métricas disponibles")
def get_catalogue(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.formato_regional import con_moneda
    from app.services.analitica.catalogo.fichas import ocultas_para
    # F5: el explorador lee el catálogo único; no enseña lo que la empresa retiró ni lo que exige una
    # capacidad (salarial o personal) que la persona no tiene.
    fuera = ocultas_para(db, current_user)
    result = {}
    for key, meta in CATALOGUE.items():
        if key in fuera:
            continue
        cat = meta["category"]
        if cat not in result:
            result[cat] = []
        result[cat].append({"id": key, **meta})
    return APIResponse.ok(data=con_moneda(result, _simbolo(db, current_user)))


def _date_range(date_from: Optional[str], date_to: Optional[str]):
    return _svc.parse_date_range(date_from, date_to)


def _month_label(d) -> str:
    return _svc.month_label(d)


def _week_label(d) -> str:
    return _svc.week_label(d)


def _filtered_project_ids(db, current_user, *, project_id, project_type, client_id):
    return _svc.get_filtered_project_ids(db, current_user,
                                          project_id=project_id, project_type=project_type, client_id=client_id)


_month_label = _svc.month_label
_week_label  = _svc.week_label


def _filtered_project_ids(db, current_user, *, project_id, project_type, client_id):
    return _svc.get_filtered_project_ids(db, current_user,
                                          project_id=project_id, project_type=project_type, client_id=client_id)


METRIC_REGISTRY = dict(MODULAR_METRICS_REGISTRY)


def _respuesta_de_metrica(metric_id: str, meta: dict, filtros: dict, rows: list) -> dict:
    """La forma de una respuesta analítica.

    Auditoría 2026-09 (hallazgo 18): este diccionario estaba escrito **tres
    veces, palabra por palabra** dentro de `run_query` —el caso vacío, el del
    registro de métricas y el final—, con los siete campos de `filters`
    repetidos en los tres. Tres copias de un contrato de API es una forma
    garantizada de que un día devuelvan cosas distintas.
    """
    return {
        "metric_id": metric_id,
        "meta": meta,
        "filters": filtros,
        "rows": rows,
        "total": len(rows),
        "summary": _compute_summary(rows, meta),
    }


def _ejecutar_metrica(metric_id: str, db, *, d_from, d_to, top_n, project_id,
                      department, project_ids, user_id, client_id, group_by,
                      organization_id, meta: dict):
    """Llama al manejador de la métrica. Devuelve `(filas, meta)`.

    Un manejador puede devolver sólo filas o una tupla `(filas, parche_de_meta)`
    —hay métricas que ajustan las columnas según los datos—, y aquí se
    normalizan las dos formas.

    Un fallo del manejador no tumba la respuesta (el catálogo se consulta desde
    paneles con varias métricas a la vez), pero ya no se disfraza de «sin
    datos»: va con `meta.error`, queda en el log y no se cachea (revisión 2026-11).
    """
    handler = METRIC_REGISTRY[metric_id]
    try:
        resultado = handler(
            db=db, d_from=d_from, d_to=d_to, top_n=top_n, project_id=project_id,
            department=department, project_ids=project_ids, user_id=user_id,
            client_id=client_id, group_by=group_by, organization_id=organization_id,
        )
    except Exception:
        logger.exception("La métrica %s falló", metric_id)
        db.rollback()
        return [], {**meta, "error": texto("analitica.metrica.no_calculada")}

    if isinstance(resultado, tuple):
        rows, parche = resultado
        return rows, ({**meta, **parche} if parche else meta)
    return resultado, meta


def _consulta_del_motor(clave: str, p: Periodo, project_id: Optional[str], top_n: int, db, current_user,
                        response: Optional[Response]) -> dict:
    """Una métrica del catálogo del motor pedida por la ruta antigua, con la forma de siempre.

    Mismo camino que `POST /analitica/metricas/{clave}/consultar` (canal `api`): capacidad
    `analitica.metricas`, alcance, auditoría y recibo. 404 de siempre si tampoco es del motor.
    """
    from app.core import capacidades as _capacidades
    from app.models.analitica import AnaliticaMetrica
    from app.services.analitica import servicio
    from app.services.analitica.metricas.modelo import MetricFilter, MetricQuery, TimeWindow
    existe = current_user.organization_id and db.query(AnaliticaMetrica.id).filter(
        AnaliticaMetrica.organization_id == current_user.organization_id, AnaliticaMetrica.clave == clave).first()
    if not existe:
        raise error_http(404, "metrica_no_encontrada", detail=f"Métrica '{clave}' no encontrada", metrica=clave)
    if not getattr(current_user, "is_superadmin", False) and not _capacidades.tiene(db, current_user,
                                                                                    "analitica.metricas"):
        raise error_http(403, "sin_permiso")
    consulta = MetricQuery(
        metric=clave, limit=top_n,
        time=None if p.origen == "defecto" else TimeWindow(start=str(p.fecha_desde), end=str(p.fecha_hasta)),
        filters=[MetricFilter(column="proyecto_id", op="eq", values=[project_id])] if project_id else [])
    from app.services.formato_regional import idioma_de_salida
    # §18.7: por la capa legible (sin ids; `column_labels` = cabecera de negocio en el idioma de la persona).
    r = servicio.consultar_metrica(db, current_user, clave, consulta, canal="api",
                                   pregunta=f"GET /analytics/query/{clave}",
                                   idioma=idioma_de_salida(db, user_id=current_user.id,
                                                           org_id=current_user.organization_id))
    if response is not None:
        response.headers["Deprecation"] = "true"
        response.headers["Link"] = f'</api/v1/analitica/metricas/{clave}/consultar>; rel="successor-version"'
    columnas = list(r.get("columnas") or [])
    # La forma del registro: `label` (primera columna, o la clave si solo hay valor) y `value` (la última).
    filas = [{**dict(zip(columnas, f)), "label": f[0] if len(f) > 1 else clave, "value": f[-1]}  # noqa: B905
             for f in (r.get("filas") or []) if f]
    meta = {"label": (r.get("etiquetas") or {}).get(clave) or clave, "columns": columnas,
            "column_labels": r.get("etiquetas") or {}, "source": "analitica", "metric": r.get("metrica"),
            "engine": r.get("motor"), "receipt": r.get("recibo")}
    filtros = {"date_from": str(p.fecha_desde), "date_to": str(p.fecha_hasta), "project_id": project_id}
    return {**_respuesta_de_metrica(clave, meta, filtros, filas), "periodo": p.a_dict(), "deprecated": True,
            "successor": f"/api/v1/analitica/metricas/{clave}/consultar"}


@router.get("/query/{metric_id}", summary="Ejecutar consulta analítica")
def run_query(
    metric_id: str,
    response: Response,
    # Periodo libre (16-11-2026): `date_from`/`date_to` (inclusivos) siguen
    # valiendo. Las métricas agrupan por día, semana o mes de calendario: sin
    # hora. Sin periodo, el de siempre (del día 1 del mes hace ~3 meses a hoy).
    p: Periodo = Depends(periodo(dias_por_defecto=90, granularidades=SIN_HORA, serie=False,
                                 alias_desde=("date_from",), alias_hasta=("date_to",))),
    project_id: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    project_type: Optional[str] = Query(None),
    client_id: Optional[str] = Query(None),
    group_by: Optional[str] = Query(None),  # agrupación secundaria
    top_n: int = Query(20, ge=1, le=100),
    no_cache: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if metric_id not in CATALOGUE:
        # F4 del motor analítico (29-11-2026): alias de `POST /analitica/metricas/{clave}/consultar`
        # para las métricas del catálogo del motor, DURANTE UNA VERSIÓN (docs/MOTOR_ANALITICO.md §13).
        return APIResponse.ok(data=_consulta_del_motor(metric_id, p, project_id, top_n, db, current_user, response))

    from app.services.analitica.catalogo.fichas import ocultas_para
    if metric_id in ocultas_para(db, current_user):
        # F5: catálogo único. Retirada por la empresa o con datos salariales/personales sin su capacidad.
        # Sin ids a la vista (30-11-2026): la métrica por su nombre, no por su clave técnica.
        raise error_http(403, "metrica_no_disponible", metrica=(CATALOGUE.get(metric_id) or {}).get("label") or "—")

    from app.services.formato_regional import con_moneda
    simbolo = _simbolo(db, current_user)
    meta = con_moneda(CATALOGUE[metric_id], simbolo)
    if p.origen == "defecto":
        d_from, d_to = _date_range(None, None)
    else:
        d_from, d_to = p.fecha_desde, p.fecha_hasta
    project_ids = _filtered_project_ids(
        db, current_user,
        project_id=project_id, project_type=project_type, client_id=client_id,
    )

    # Pedir un proyecto concreto y quedarse sin ninguno visible es un intento de
    # acceso ajeno, no un resultado vacío.
    if project_id and project_ids == []:
        raise error_http(403, "sin_acceso_proyecto_operador")

    filtros = {
        "date_from": str(d_from), "date_to": str(d_to),
        "project_id": project_id, "user_id": user_id, "department": department,
        "project_type": project_type, "client_id": client_id,
    }

    # Sin proyectos visibles bajo estos filtros no hay nada que calcular. **No
    # se cachea**: llenaría la caché de respuestas vacías para inquilinos raros.
    if project_ids == []:
        return APIResponse.ok(data={**_respuesta_de_metrica(metric_id, meta, filtros, []), "periodo": p.a_dict()})

    cache_key = _analytics_cache_key(
        "analytics.query", current_user,
        {**filtros, "metric_id": metric_id, "group_by": group_by, "top_n": top_n},
    )
    if not no_cache:
        cacheada = _cache_get(cache_key)
        if cacheada is not None:
            return APIResponse.ok(data={**cacheada, "periodo": p.a_dict()})

    rows: list = []
    if metric_id not in METRIC_REGISTRY:
        # En el catálogo sin cálculo: se dice, no se enseña vacío como si fuera un dato.
        meta = {**meta, "error": texto("analitica.metrica.sin_calculo")}
    else:
        rows, meta = _ejecutar_metrica(
            metric_id, db, d_from=d_from, d_to=d_to, top_n=top_n, project_id=project_id,
            department=department, project_ids=project_ids, user_id=user_id,
            client_id=client_id, group_by=group_by,
            organization_id=current_user.organization_id, meta=meta,
        )
        meta = con_moneda(meta, simbolo)  # el parche de la métrica también trae `¤`

    response = _respuesta_de_metrica(metric_id, meta, filtros, rows)
    if not no_cache and not meta.get("error"):
        _cache_set(cache_key, response, ttl_seconds=_get_metric_cache_ttl(metric_id))
    return APIResponse.ok(data={**response, "periodo": p.a_dict()})


def _compute_summary(rows, meta=None):
    return _svc.compute_summary(rows)


@router.get("/filters/options", summary="Opciones para los filtros")
def get_filter_options(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    no_cache: bool = Query(False),
):
    cache_key = _analytics_cache_key("analytics.filters.options", current_user, {})
    if not no_cache:
        cached = _cache_get(cache_key)
        if cached is not None:
            return APIResponse.ok(data=cached)
    response = _svc.get_filter_options_data(current_user, db)
    if not no_cache:
        _cache_set(cache_key, response, ttl_seconds=300)
    return APIResponse.ok(data=response)


@router.get("/hours_by_week", summary="Horas por semana")
def hours_by_week(
    weeks: int = Query(8, ge=1, le=52),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=_svc.get_hours_by_week(weeks, current_user, db))


@router.get("/utilization/advanced", summary="Utilización avanzada (actual + bookings + proyección)")
def advanced_utilization(
    weeks_ahead: int = Query(4, ge=1, le=12),
    project_id: Optional[str] = Query(None),
    project_type: Optional[str] = Query(None),
    client_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=_svc.get_advanced_utilization(weeks_ahead, project_id, project_type, client_id, current_user, db))


@router.get("/alerts/metric-breaches", summary="Alertas de métricas por umbral")
def metric_breaches(
    margin_threshold_pct: float = Query(10.0, ge=-100, le=100),
    top_n: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=_svc.get_metric_breaches(margin_threshold_pct, top_n, current_user, db))


# ── BI Storytelling / Ask-the-Data / OLAP ───────────────────────────────────

class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    # La conversación a la que sigue (memoria para «¿y en octubre?»); sin ella, una nueva. Las
    # conversaciones de antes se migraron al motor con el MISMO id (migración 215).
    conversation_id: Optional[str] = Field(None, max_length=36)


@router.get("/narrative", summary="Narrativa ejecutiva generada por IA")
def get_narrative(
    lang: Optional[str] = Query(None, description="Idioma: es | en | ca (por defecto, el del usuario / la organización)"),
    force_refresh: bool = Query(False, description="Ignorar caché y regenerar"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.gestionar")),
):
    from app.services.bi_storytelling import generate_narrative
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=generate_narrative(org_id=org_id, lang=lang, force_refresh=force_refresh,
                                                  user_id=current_user.id))


# ── Alias de compatibilidad (F4 del motor analítico, 29-11-2026) ──────────────
# Ask-the-Data (esquema fijo, `_fallback_sql`, OLAP compartido) se ha retirado: responde el
# motor analítico (`app/services/analitica/`, docs/MOTOR_ANALITICO.md §13). Este alias
# adapta la petición y la respuesta de siempre DURANTE UNA VERSIÓN y avisa con
# `Deprecation` y `Link` (sucesora: `POST /api/v1/analitica/preguntar`). Se borra en la
# versión siguiente. Las rutas de conversaciones y ejemplos de Ask-the-Data, el estado y la
# recarga del OLAP compartido no tienen alias: sus sustitutas son `/analitica/conversaciones`,
# `/analitica/preguntas/{id}/ejemplo` y `/analitica/almacen/{estado,cargar}`.

SUCESORA_DE_ASK = "/api/v1/analitica/preguntar"


def _avisar_retirada(response: Response, sucesora: str) -> None:
    response.headers["Deprecation"] = "true"
    response.headers["Link"] = f'<{sucesora}>; rel="successor-version"'


def respuesta_de_ask(question: str, r: dict) -> dict:
    """La respuesta del motor con la forma de Ask-the-Data (y los campos nuevos al lado)."""
    columnas = list(r.get("columnas") or [])
    filas = [dict(zip(columnas, f)) for f in (r.get("filas") or [])]  # noqa: B905
    aclaracion = r.get("tipo") == "aclaracion"
    return {
        "question": question, "sql": r.get("sql"), "columns": columnas, "rows": filas, "row_count": len(filas),
        "truncated": bool(r.get("truncado")), "error": None,
        "verification": {"checks": r.get("verificacion") or [], "confianza": r.get("confianza")},
        "conversation_id": r.get("conversacion_id"), "with_context": bool(r.get("conversacion_id")),
        # Lo nuevo del motor, para quien ya lo quiera leer:
        "tipo": r.get("tipo"), "text": r.get("texto"), "chart": r.get("grafico"), "metric": r.get("metrica"),
        "engine": r.get("motor"), "receipt": r.get("recibo"), "question_id": r.get("pregunta_id"),
        "clarification": r.get("aclaracion") if aclaracion else None,
        "deprecated": True, "successor": SUCESORA_DE_ASK,
    }


@router.post("/ask", summary="[Retirada, alias una versión] Pregunta en lenguaje natural → motor analítico")
def ask_the_data(
    payload: AskRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.preguntar")),
):
    from app.services.analitica import servicio
    idioma = (request.headers.get("x-idioma") or request.headers.get("accept-language") or IDIOMA_DE_RESPALDO)[:2].lower()
    r = servicio.preguntar(db, current_user, payload.question.strip(), canal="api",
                           idioma=idioma if idioma in ("es", "en", "zh") else IDIOMA_DE_RESPALDO,
                           conversacion_id=payload.conversation_id)
    _avisar_retirada(response, SUCESORA_DE_ASK)
    return APIResponse.ok(data=respuesta_de_ask(payload.question, r))


@router.get("/olap/kpis", summary="KPIs operativos (PostgreSQL; ruta heredada del OLAP retirado)")
def get_olap_kpis(
    db: Session = Depends(get_db),
    # Auditoría 22-11-2026 (03, OLAP): ingresos, márgenes y utilización; antes bastaba la
    # sesión. Misma audiencia que /executive y margin-evolution (`analitica.ver`).
    current_user: User = Depends(requiere_capacidad("analitica.ver")),
):
    from app.services.olap.query_engine import get_kpi_summary
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=get_kpi_summary(org_id))


@router.get("/olap/pipeline-funnel", summary="Embudo del pipeline (PostgreSQL)")
def get_olap_pipeline_funnel(
    db: Session = Depends(get_db),
    # Auditoría 22-11-2026 (03, OLAP): ingresos, márgenes y utilización; antes bastaba la
    # sesión. Misma audiencia que /executive y margin-evolution (`analitica.ver`).
    current_user: User = Depends(requiere_capacidad("analitica.ver")),
):
    from app.services.olap.query_engine import get_pipeline_funnel
    org_id = getattr(current_user, "organization_id", None)
    return APIListResponse.ok(items=get_pipeline_funnel(org_id))


@router.get("/olap/portfolio-health", summary="Salud del portfolio (PostgreSQL)")
def get_olap_portfolio_health(
    db: Session = Depends(get_db),
    # Auditoría 22-11-2026 (03, OLAP): ingresos, márgenes y utilización; antes bastaba la
    # sesión. Misma audiencia que /executive y margin-evolution (`analitica.ver`).
    current_user: User = Depends(requiere_capacidad("analitica.ver")),
):
    from app.services.olap.query_engine import get_portfolio_health
    org_id = getattr(current_user, "organization_id", None)
    return APIListResponse.ok(items=get_portfolio_health(org_id))


def _periodo_de_margen(p: Periodo, months: Optional[int], db: Session, org_id) -> Periodo:
    """Sin periodo, los últimos ``months`` (12) meses naturales por mes, como antes."""
    from app.core.periodo import AUTO, MES, SIN_HORA as _SIN_HORA, resolver_periodo, limites_de_periodo
    from app.services.olap.query_engine import periodo_de_meses
    if p.origen != "defecto":
        return p
    base = periodo_de_meses(months or 12, p.zona)
    if p.pedida != AUTO and p.pedida != MES:
        # Granularidad pedida explícitamente sobre la ventana por meses.
        base = resolver_periodo(desde=base.desde.isoformat(), hasta=base.hasta.isoformat(),
                                granularidad=p.pedida, admitidas=_SIN_HORA, zona=p.zona,
                                limites=limites_de_periodo(db, org_id))
    return base


@router.get("/olap/margin-evolution", summary="Evolución del margen: ingreso, coste y margen por mes, semana o día")
def get_olap_margin_evolution(
    months: Optional[int] = Query(None, ge=1, le=36, description="Compatibilidad: últimos N meses naturales, por mes (si no llegan `desde` ni `days`)."),
    proyecto_id: Optional[str] = Query(None, max_length=36, description="Solo este proyecto."),
    cliente_id: Optional[str] = Query(None, max_length=36, description="Solo los proyectos de este cliente."),
    p: Periodo = Depends(periodo(dias_por_defecto=365, granularidades=SIN_HORA)),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.gestionar")),
):
    """Periodo libre: ``desde``/``hasta``/``granularidad`` (día, semana o mes).
    Sin periodo, los últimos ``months`` (12) meses naturales por mes. Cada punto:
    ``t``, ``clave``, ``month``, ``granularidad``, ``revenue``, ``total_cost``,
    ``margin``, ``margin_pct`` (null sin ingreso), ``hours`` y
    ``active_projects``. 17-11-2026: con ingreso y margen, calculados con las
    reglas de la rentabilidad sobre la base transaccional
    (``app/services/evolucion_del_margen.py``); dato financiero: admin y PM."""
    from app.services import evolucion_del_margen as _em
    org_id = getattr(current_user, "organization_id", None)
    p = _periodo_de_margen(p, months, db, org_id)
    return APIListResponse.ok(items=_em.serie(db, org_id, p, proyecto_id=proyecto_id, cliente_id=cliente_id))


@router.get("/olap/margin-evolution/breakdown", summary="Evolución del margen: totales del periodo por proyecto o cliente")
def get_olap_margin_breakdown(
    por: str = Query("proyecto", pattern="^(proyecto|cliente)$"),
    limit: int = Query(50, ge=1, le=500),
    months: Optional[int] = Query(None, ge=1, le=36),
    proyecto_id: Optional[str] = Query(None, max_length=36),
    cliente_id: Optional[str] = Query(None, max_length=36),
    p: Periodo = Depends(periodo(dias_por_defecto=365, granularidades=SIN_HORA)),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.gestionar")),
):
    """Mismo periodo y filtros que la serie. Filas: ``id``, ``codigo``,
    ``nombre``, ``revenue``, ``total_cost``, ``margin``, ``margin_pct``,
    ``hours`` (y ``proyectos`` por cliente), de más a menos margen."""
    from app.services import evolucion_del_margen as _em
    org_id = getattr(current_user, "organization_id", None)
    p = _periodo_de_margen(p, months, db, org_id)
    return APIListResponse.ok(items=_em.desglose(db, org_id, p, por, limite=limit,
                                                 proyecto_id=proyecto_id, cliente_id=cliente_id))


@router.get("/olap/utilization", summary="Utilización por usuario (PostgreSQL)")
def get_olap_utilization(
    db: Session = Depends(get_db),
    # Auditoría 22-11-2026 (03, OLAP): ingresos, márgenes y utilización; antes bastaba la
    # sesión. Misma audiencia que /executive y margin-evolution (`analitica.ver`).
    current_user: User = Depends(requiere_capacidad("analitica.ver")),
):
    from app.services.olap.query_engine import get_utilization_by_user
    org_id = getattr(current_user, "organization_id", None)
    return APIListResponse.ok(items=get_utilization_by_user(org_id))
