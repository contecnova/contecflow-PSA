import json
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.models.project import Project
from app.models.alm import ALMAsset
from app.models.service_desk import ConfigurationItem
from app.models.user import User
from app.schemas.service_desk import CIIn
from app.services.service_desk.cmdb_relation_service import get_ci_impact_payload
from app.services.service_desk.scoping import scope_ci_query as _scope_ci_query
from app.services.sla_service import next_ci_number as _next_ci_number
import logging
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error

logger = logging.getLogger(__name__)


def list_cmdb_items(
    db: Session,
    current_user: User,
    page: int,
    page_size: int,
    *,
    q: Optional[str] = None,
    ci_type: Optional[str] = None,
    status: Optional[str] = None,
) -> list[ConfigurationItem]:
    """Los CIs activos (no borrados) que ve el usuario, con filtros."""
    consulta = db.query(ConfigurationItem).options(
        joinedload(ConfigurationItem.project),
        joinedload(ConfigurationItem.owner),
    ).filter(ConfigurationItem.is_active.is_(True))
    consulta = _scope_ci_query(consulta, db, current_user)
    if ci_type:
        consulta = consulta.filter(ConfigurationItem.ci_type == ci_type)
    if status:
        consulta = consulta.filter(ConfigurationItem.status == status)
    if q and q.strip():
        patron = f"%{q.strip()}%"
        consulta = consulta.filter(or_(
            ConfigurationItem.name.ilike(patron), ConfigurationItem.code.ilike(patron),
            ConfigurationItem.hostname.ilike(patron), ConfigurationItem.ip_address.ilike(patron),
        ))
    return (
        consulta.order_by(ConfigurationItem.name)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )


def _atributos(ci: ConfigurationItem) -> dict:
    try:
        datos = json.loads(ci.attributes) if ci.attributes else {}
    except (TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _valor(v):
    return getattr(v, "value", v)


def serialize_ci(ci: ConfigurationItem) -> dict:
    return {
        "id": ci.id,
        "code": ci.code,
        "name": ci.name,
        "ci_type": _valor(ci.ci_type),
        "ci_class": ci.ci_class,
        "status": _valor(ci.status),
        "criticality": ci.criticality,
        "environment": ci.environment,
        "version": ci.version,
        "description": ci.description,
        "location": ci.location,
        "vendor": ci.vendor,
        "ip_address": ci.ip_address,
        "hostname": ci.hostname,
        "attributes": _atributos(ci),
        "project_id": ci.project_id,
        "project_name": ci.project.name if ci.project else None,
        "owner_user_id": ci.owner_user_id,
        "owner_name": ci.owner.full_name if ci.owner else None,
        "sla_policy_id": ci.sla_policy_id,
        "is_discovered": bool(ci.is_discovered),
        "discovery_provider": ci.discovery_provider,
        "last_discovered_at": ci.last_discovered_at.isoformat() if ci.last_discovered_at else None,
        "drift_detected_at": ci.drift_detected_at.isoformat() if ci.drift_detected_at else None,
    }


def serialize_cmdb_items(items: list[ConfigurationItem]) -> list[dict]:
    return [serialize_ci(ci) for ci in items]


def enforce_ci_org_constraints(db: Session, current_user: User, payload: CIIn, *, is_update: bool) -> None:
    if current_user.is_superadmin or not current_user.organization_id:
        return

    if payload.project_id:
        project = db.query(Project).filter(
            Project.id == payload.project_id,
            Project.organization_id == current_user.organization_id,
        ).first()
        if not project:
            if is_update:
                raise error(403, "mover_fuera_de_empresa", detail="No puedes mover CIs fuera de tu organización")
            raise error(403, "proyecto_fuera_de_empresa", detail="No puedes crear CIs para proyectos fuera de tu organización")

    if payload.owner_user_id:
        owner = db.query(User).filter(User.id == payload.owner_user_id).first()
        if not owner or owner.organization_id != current_user.organization_id:
            raise error(403, "responsable_fuera_de_empresa", detail="No puedes asignar owner fuera de tu organización")


def _columnas(payload: CIIn) -> dict:
    datos = payload.model_dump()
    datos["attributes"] = json.dumps(datos["attributes"]) if datos.get("attributes") else None
    return datos


def _clase_propia(db: Session, payload: CIIn, org_id) -> None:
    """Clase propia de la empresa (mejoras de mercado 16-11-2026): fija la clase
    base (`ci_type`), que es la que entienden el descubrimiento y el impacto."""
    if not payload.ci_class:
        payload.ci_class = None
        return
    from app.models.service_desk import CIClass
    clase = db.query(CIClass).filter(CIClass.organization_id == org_id, CIClass.key == payload.ci_class,
                                     CIClass.is_active.is_(True)).first()
    if clase is None:
        raise error(422, "ci_clase_desconocida", clase=payload.ci_class)
    payload.ci_type = clase.base_type


def build_ci(db: Session, payload: CIIn, current_user: User) -> ConfigurationItem:
    """Nace en la organizacion de quien lo crea: sin ella, nadie mas lo veria."""
    _clase_propia(db, payload, current_user.organization_id)
    ci = ConfigurationItem(code=_next_ci_number(db), organization_id=current_user.organization_id,
                           **_columnas(payload))
    db.add(ci)
    db.flush()
    _historial(db, ci, current_user, "created", None, None, None, "historial.ci_creado", codigo=ci.code)
    return ci


def get_scoped_ci_by_id(
    db: Session,
    current_user: User,
    ci_id: str,
) -> Optional[ConfigurationItem]:
    return _scope_ci_query(db.query(ConfigurationItem), db, current_user).filter(ConfigurationItem.id == ci_id).first()


def get_scoped_ci_or_404(
    db: Session,
    current_user: User,
    ci_id: str,
) -> ConfigurationItem:
    ci = get_scoped_ci_by_id(db, current_user, ci_id)
    if not ci:
        raise ErrorDeDominio(404)
    return ci


def _historial(db: Session, ci: ConfigurationItem, user: Optional[User], accion: str,
               campo: Optional[str], antes, despues, clave: str, /, **params) -> None:
    """Migracion 256: el historial del CI va a la auditoria comun encadenada (resumen por clave).

    Los argumentos fijos van solo por posición: los datos del texto (`**params`) pueden llamarse
    igual (`campo=...` en «historial.ci_campo»)."""
    from app.services.service_desk.historial_del_ci import anotar
    anotar(db, ci, accion, campo, None if antes is None else _valor(antes),
           None if despues is None else _valor(despues), actor_id=user.id if user else None,
           clave=clave, params=params)


def apply_ci_update(db: Session, ci: ConfigurationItem, payload: CIIn, current_user: User) -> None:
    """Aplica el cambio y deja en el historial cada campo que cambia."""
    _clase_propia(db, payload, ci.organization_id)
    for k, v in _columnas(payload).items():
        antes = getattr(ci, k)
        if _valor(antes) == _valor(v):
            continue
        setattr(ci, k, v)
        _historial(db, ci, current_user, "updated", k, antes, v, "historial.ci_campo", campo=k)


def delete_ci(db: Session, ci: ConfigurationItem, current_user: User) -> None:
    """Borrado logico: los tickets, problemas y cambios que lo citan lo conservan."""
    ci.is_active = False
    _historial(db, ci, current_user, "deleted", None, None, None, "historial.ci_borrado", codigo=ci.code)


def ci_detail_payload(db: Session, current_user: User, ci_id: str) -> dict:
    """La ficha del CI: lo de la lista, su zona y sus últimos tickets, solo los que esta persona puede ver."""
    from app.models.cmdb_zonas import ZonaDeSeguridad
    from app.models.service_desk import Ticket
    from app.services.service_desk.scoping import scope_ticket_query
    ci = get_scoped_ci_or_404(db, current_user, ci_id)
    zona = db.get(ZonaDeSeguridad, ci.zona_id) if ci.zona_id else None
    tickets = scope_ticket_query(db.query(Ticket), db, current_user).filter(
        Ticket.ci_id == ci.id).order_by(Ticket.created_at.desc()).limit(50).all()
    return {
        **serialize_ci(ci),
        "zone": {"code": zona.code, "name": zona.name} if zona else None,
        "tickets": [{"id": t.id, "number": t.number, "title": t.title, "status": _valor(t.status)} for t in tickets],
    }


def ci_changelog(db: Session, ci: ConfigurationItem, limit: int = 100) -> list[dict]:
    """Migracion 256: leido de la auditoria comun encadenada, con la forma de siempre."""
    from app.services.service_desk.historial_del_ci import entradas, serializar
    return serializar(db, entradas(db, ci.id, limite=limit, organization_id=ci.organization_id))


def get_ci_deprecation_impact_payload(
    db: Session,
    current_user: User,
    ci_id: str,
    *,
    max_depth: int = 5,
    limit: int = 500,
    include_root_assets: bool = True,
) -> dict:
    """Estimate deprecation impact for one CI, including linked assets.

    Uses the CMDB dependency impact graph and maps impacted CIs to assets via
    ``Asset.ci_id``.
    """
    root_ci = get_scoped_ci_or_404(db, current_user, ci_id)
    impact = get_ci_impact_payload(db, current_user, ci_id, max_depth=max_depth, limit=limit)

    impacted_ci_ids = {item["ci_id"] for item in impact.get("impacted", [])}
    if include_root_assets:
        impacted_ci_ids.add(ci_id)

    # Solo los activos en vigor de ALM (auditoria 2026-11: un solo inventario).
    impacted_assets = (
        db.query(ALMAsset)
        .options(joinedload(ALMAsset.assigned_to), joinedload(ALMAsset.ci))
        .filter(ALMAsset.ci_id.in_(impacted_ci_ids), ALMAsset.is_active.is_(True),
                ALMAsset.status != "retired")
        .order_by(ALMAsset.name).all()
    )

    assets_by_status: dict[str, int] = {}
    assets_by_type: dict[str, int] = {}
    for a in impacted_assets:
        st, tp = str(_valor(a.status)), str(_valor(a.type))
        assets_by_status[st] = assets_by_status.get(st, 0) + 1
        assets_by_type[tp] = assets_by_type.get(tp, 0) + 1

    highest = impact.get("highest_criticality")
    if not highest:
        criticality_values = [
            str((i.get("criticality") or "medium")).lower()
            for i in impact.get("impacted", [])
        ]
        highest = (
            "critical" if "critical" in criticality_values
            else "high" if "high" in criticality_values
            else "medium" if criticality_values
            else "low"
        )

    risk_level = (
        "critical" if highest == "critical" or len(impacted_assets) >= 25
        else "high" if highest == "high" or len(impacted_assets) >= 10
        else "medium" if impact.get("impacted_count", 0) > 0 or len(impacted_assets) > 0
        else "low"
    )

    # 30-11-2026: recomendaciones del catálogo (`cmdb.retirar.*`) en el idioma de la petición.
    from app.services.textos_de_salida import texto
    recommendations = [texto("cmdb.retirar.reemplazo"), texto("cmdb.retirar.ventana")]
    if assets_by_status.get("in_use", 0) > 0:
        recommendations.append(texto("cmdb.retirar.comunicar"))
    if impact.get("impacted_count", 0) > 0:
        recommendations.append(texto("cmdb.retirar.regresion"))

    return {
        "ci": {
            "id": root_ci.id,
            "code": root_ci.code,
            "name": root_ci.name,
            "ci_type": str(root_ci.ci_type.value if hasattr(root_ci.ci_type, "value") else root_ci.ci_type),
            "status": str(root_ci.status.value if hasattr(root_ci.status, "value") else root_ci.status),
            "criticality": root_ci.criticality,
        },
        "summary": {
            "risk_level": risk_level,
            "impacted_ci_count": impact.get("impacted_count", 0),
            "impacted_asset_count": len(impacted_assets),
            "direct_impacted_ci_count": len([i for i in impact.get("impacted", []) if i.get("depth") == 1]),
            "max_depth": impact.get("max_depth", max_depth),
            "truncated": impact.get("truncated", False),
            "highest_criticality": highest,
            "assets_by_status": assets_by_status,
            "assets_by_type": assets_by_type,
        },
        "impacted_cis": impact.get("impacted", []),
        "impacted_assets": [
            {
                "id": a.id,
                "asset_tag": a.asset_tag,
                "name": a.name,
                "type": str(_valor(a.type)),
                "status": str(_valor(a.status)),
                "assigned_to_id": a.assigned_to_id,
                "assigned_to_name": a.assigned_to.full_name if a.assigned_to else None,
                "ci_id": a.ci_id,
                "ci_name": a.ci.name if a.ci else None,
            }
            for a in impacted_assets
        ],
        "recommendations": recommendations,
    }
