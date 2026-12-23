"""BI Smart Alerts endpoints.

Alert rule management and evaluation engine for BI dashboards.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.abac_enforce import enforce_abac
from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.user import User
from app.services import bi_smart_alerts_service as svc
from app.core.codigos_de_error import desde_valor, error_http
from app.core.topes_de_texto import TextoCodigo, TextoNombre
from app.core.constantes import MAX_LISTA_LARGA
from app.core.capacidades import capacidades_de
from app.services.analitica.catalogo.fichas import PREFIJO_SERIE, etiquetas_i18n
from app.services.bi_smart_alerts.catalogo import declarativas_de_alerta

router = APIRouter()


class AlertRuleIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    metric_key: str = Field(..., min_length=1, max_length=80)
    condition: str = Field(..., min_length=1, max_length=40)
    threshold: Optional[float] = None
    trend_periods: int = Field(3, ge=2, le=24)
    severity: TextoCodigo = Field("warning", pattern="^(info|warning|critical)$")
    cooldown_minutes: int = Field(60, ge=5, le=10080)
    enabled: bool = True
    correlated_metrics: list[TextoNombre] = Field(default_factory=list)
    notification_channels: list[TextoCodigo] = Field(default_factory=lambda: ["ui"])


class AlertRulePatchIn(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    threshold: Optional[float] = None
    trend_periods: Optional[int] = Field(None, ge=2, le=24)
    severity: Optional[TextoCodigo] = Field(None, pattern="^(info|warning|critical)$")
    cooldown_minutes: Optional[int] = Field(None, ge=5, le=10080)
    enabled: Optional[bool] = None
    correlated_metrics: Optional[list[TextoNombre]] = None
    notification_channels: Optional[list[TextoCodigo]] = None


class CustomMetricIn(BaseModel):
    label: str = Field(..., min_length=2, max_length=100)
    description: str = Field("", max_length=255)
    operand_a: str = Field(..., min_length=1, max_length=80)
    operator: TextoCodigo = Field("+", pattern=r"^[+\-*/]$")
    operand_b_type: TextoCodigo = Field("constant", pattern="^(metric|constant)$")
    operand_b: str = Field("0", max_length=80)
    scale: float = Field(1.0)


@router.get("/bi/alerts/supported-metrics", summary="Métricas soportadas por el motor de alertas")
def get_supported_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    customs = svc.list_custom_metrics(db, organization_id=org_id)
    # import tardío: los tests sustituyen `simbolo_de_moneda`
    from app.services.formato_regional import con_moneda, simbolo_de_moneda
    # F5: las métricas de alerta son las de serie del catálogo único (`serie_<clave>`): se ocultan las
    # retiradas por la empresa y las que exigen una capacidad que la persona no tiene.
    # import tardío: los tests sustituyen `retiradas`
    from app.services.bi_smart_alerts.catalogo import retiradas, visible_para
    fuera = retiradas(db, org_id)
    caps = None if getattr(current_user, "is_superadmin", False) else set(capacidades_de(db, current_user))
    builtin = con_moneda([{"key": k, "label": v, "is_custom": False, "catalogo": f"{PREFIJO_SERIE}{k}",
                           "etiqueta_i18n": etiquetas_i18n(f"{PREFIJO_SERIE}{k}")}
                          for k, v in svc.SUPPORTED_METRICS.items() if k not in fuera and visible_para(k, caps)],
                         simbolo_de_moneda(db, org_id))
    custom_items = [{"key": c["key"], "label": c["label"], "is_custom": True} for c in customs]
    # 24-11-2026: métricas declarativas certificadas del catálogo (las evalúa la identidad de sistema).
    declarativas = [{"key": k, "label": (v["etiqueta_i18n"] or {}).get("es") or k, "is_custom": False,
                     "catalogo": k, "etiqueta_i18n": v["etiqueta_i18n"], "declarativa": True}
                    for k, v in declarativas_de_alerta(db, org_id).items()]
    return APIResponse.ok(data={
        "metrics": builtin + declarativas + custom_items,
        "conditions": svc.SUPPORTED_CONDITIONS,
    })


@router.get("/bi/alerts/custom-metrics", summary="Listar métricas personalizadas")
def list_custom_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    items = svc.list_custom_metrics(db, organization_id=org_id)
    return APIResponse.ok(data={"items": items, "count": len(items)})


@router.post("/bi/alerts/custom-metrics", summary="Crear métrica personalizada", status_code=201)
def create_custom_metric(
    body: CustomMetricIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    org_id = getattr(current_user, "organization_id", None)
    try:
        metric = svc.create_custom_metric(db, organization_id=org_id, payload=body.model_dump(), current_user=current_user)
    # intentional: chained re-raise preserves context
    except ValueError as exc:
        raise desde_valor(422, exc) from exc
    return APIResponse.ok(data=metric)


@router.patch("/bi/alerts/custom-metrics/{key}", summary="Corregir métrica personalizada")
def update_custom_metric(
    key: str,
    body: CustomMetricIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.usar")),
):
    enforce_abac(db, current_user, "bi_custom_metric", key, action="update")
    try:
        metric = svc.update_custom_metric(db, organization_id=getattr(current_user, "organization_id", None), key=key,
                                          payload=body.model_dump(), current_user=current_user)
    # intentional: chained re-raise preserves context
    except ValueError as exc:
        raise desde_valor(422, exc) from exc
    if metric is None:
        raise error_http(404, "no_encontrado", que="metrica")
    return APIResponse.ok(data=metric)


@router.delete("/bi/alerts/custom-metrics/{key}", summary="Eliminar métrica personalizada", status_code=204)
def delete_custom_metric(
    key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    enforce_abac(db, current_user, "bi_custom_metric", key, action="delete")
    org_id = getattr(current_user, "organization_id", None)
    deleted = svc.delete_custom_metric(db, organization_id=org_id, key=key)
    if not deleted:
        raise error_http(404, "no_encontrado", que="metrica")


@router.get("/bi/alerts/rules", summary="Listar reglas de alertas BI")
def list_alert_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    rules = svc.list_alert_rules(db, organization_id=org_id)
    return APIResponse.ok(data={"items": rules, "count": len(rules)})


@router.post("/bi/alerts/rules", summary="Crear nueva regla de alerta BI", status_code=201)
def create_alert_rule(
    body: AlertRuleIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    org_id = getattr(current_user, "organization_id", None)
    try:
        rule = svc.create_alert_rule(
            db,
            organization_id=org_id,
            payload=body.model_dump(),
            current_user=current_user,
        )
    # intentional: chained re-raise preserves context
    except ValueError as exc:
        raise desde_valor(422, exc) from exc
    return APIResponse.ok(data=rule)


@router.patch("/bi/alerts/rules/{rule_id}", summary="Actualizar regla de alerta BI")
def update_alert_rule(
    rule_id: str,
    body: AlertRulePatchIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    org_id = getattr(current_user, "organization_id", None)
    try:
        rule = svc.update_alert_rule(
            db,
            organization_id=org_id,
            rule_id=rule_id,
            payload=body.model_dump(exclude_none=True),
        )
    # intentional: chained re-raise preserves context
    except ValueError as exc:
        code = 404 if str(exc) == "rule_not_found" else 422
        raise desde_valor(code, exc) from exc
    return APIResponse.ok(data=rule)


@router.delete("/bi/alerts/rules/{rule_id}", summary="Eliminar regla de alerta BI", status_code=204)
def delete_alert_rule(
    rule_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    enforce_abac(db, current_user, "bi_alert_rule", rule_id, action="delete")
    org_id = getattr(current_user, "organization_id", None)
    deleted = svc.delete_alert_rule(db, organization_id=org_id, rule_id=rule_id)
    if not deleted:
        raise error_http(404, "no_encontrado", que="regla")


@router.post("/bi/alerts/evaluate", summary="Evaluar todas las reglas de alerta activas")
def evaluate_alerts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=svc.evaluate_alerts(db, organization_id=org_id))


@router.get("/bi/alerts/history", summary="Historial de alertas BI disparadas")
def get_alert_history(
    limit: int = Query(100, ge=1, le=MAX_LISTA_LARGA),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    log = svc.get_alert_log(db, organization_id=org_id, limit=limit)
    return APIResponse.ok(data={"items": log, "count": len(log)})


@router.post("/bi/alerts/history/{alert_id}/acknowledge", summary="Marcar alerta como reconocida")
def acknowledge_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    org_id = getattr(current_user, "organization_id", None)
    try:
        entry = svc.acknowledge_alert(
            db,
            organization_id=org_id,
            alert_id=alert_id,
            current_user=current_user,
        )
    except ValueError as exc:
        raise desde_valor(404, exc) from exc
    return APIResponse.ok(data=entry)


@router.post("/bi/alerts/seed-defaults", summary="Inicializar reglas de alerta por defecto")
def seed_default_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    org_id = getattr(current_user, "organization_id", None)
    svc.seed_default_rules_if_empty(db, organization_id=org_id)
    return APIResponse.ok(data={"ok": True})
