"""Alta, edicion, borrado y estadisticas de proveedores; probar sin guardar e importar el del `.env`.

Parte de `app.services.ai_provider_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.encryption import encrypt_value
from app.models.ai_providers import AIProvider
from app.models.ai_providers import AIUsageLog
from app.models.user import User
from app.core.asignacion import es_asignable
from sqlalchemy import func as sqlfunc
from app.services.ai_provider_service.catalogo import PROVIDER_CATALOG
from app.services.ai_provider_service.resolucion import proveedor_desde_entorno
from app.core.codigos_de_error import error as error_con_codigo, ErrorConCodigo
from app.core.encryption import decrypt_value
from app.services.integration_credentials_service import CONEXION_IA, guardar_secreto_de_conexion
from types import SimpleNamespace

def _validar_base_url(url):
    """`api_base_url` editable por el admin de empresa: guardia SSRF al guardar.

    Auditoría 22-11-2026 (02 C4). Un destino de la configuración de plataforma
    (`settings.*_API_URL`, `OLLAMA_BASE_URL`) se acepta tal cual; cualquier otro
    debe pasar `validate_outbound_url` (la llamada lo vuelve a comprobar con la IP
    conectada, ver `clientes._http`).
    """
    url = (url or "").strip() or None
    if url:
        from app.services.ai_provider_service.clientes import _es_de_plataforma
        if not _es_de_plataforma(url):
            # import tardío: los tests sustituyen `validate_outbound_url`
            from app.core.outbound_url import validate_outbound_url
            validate_outbound_url(url, field="api_base_url")
    return url


# ── CRUD service functions ────────────────────────────────────────────────────

def list_providers(db: Session, *, is_superadmin: bool, organization_id) -> list:
    q = db.query(AIProvider).filter(AIProvider.is_active == True)  # audit #36 soft-delete
    if not is_superadmin and organization_id:
        q = q.filter(AIProvider.organization_id == organization_id)
    return q.order_by(AIProvider.is_default.desc(), AIProvider.name).all()


def _clear_default(db: Session, *, is_superadmin: bool, organization_id) -> None:
    """Quita el «por defecto» SOLO del ámbito del proveedor que lo toma.

    M44 (auditoría 22-11-2026): sin empresa (superadmin o sesión sin empresa)
    el UPDATE iba sin filtro y quitaba el proveedor por defecto de TODAS las
    empresas. Ahora: con empresa, los de esa empresa; sin ella, los globales.
    """
    q = db.query(AIProvider)
    if organization_id:
        q = q.filter(AIProvider.organization_id == organization_id)
    else:
        q = q.filter(AIProvider.organization_id.is_(None))
    q.update({"is_default": False}, synchronize_session=False)


def create_provider(db: Session, *, organization_id, created_by, data: dict,
                    is_superadmin: bool) -> object:
    count_q = db.query(AIProvider)
    if not is_superadmin and organization_id:
        count_q = count_q.filter(AIProvider.organization_id == organization_id)
    count = count_q.count()
    raw_key = data.get("api_key") or None
    p = AIProvider(
        id=str(uuid.uuid4()),
        organization_id=organization_id,
        name=data.get("name", ""),
        provider=data.get("provider", "anthropic"),
        api_base_url=_validar_base_url(data.get("api_base_url")),
        default_model=data.get("default_model"),
        available_models=",".join(data.get("available_models", [])) if data.get("available_models") else None,
        is_default=data.get("is_default", count == 0),
        max_tokens=data.get("max_tokens", 2000),
        temperature=data.get("temperature", 0.7),
        priority=int(data.get("priority") or 100),
        created_by=created_by,
    )
    if p.is_default:
        _clear_default(db, is_superadmin=is_superadmin, organization_id=organization_id)
    db.add(p)
    db.flush()
    _guardar_clave(db, p, raw_key, actor_id=created_by)
    db.commit()
    db.refresh(p)
    return p


def _guardar_clave(db: Session, p, clave, *, actor_id=None) -> None:
    """La API key del proveedor, en el almacén común (D-16, migración 258), con su auditoría. No confirma."""
    if not clave:
        return
    guardar_secreto_de_conexion(db, proveedor=CONEXION_IA, conexion_id=p.id, clave="api_key", valor=str(clave),
                                organization_id=p.organization_id, actor_id=actor_id)


def get_provider(db: Session, pid: str, *, is_superadmin: bool, organization_id) -> object | None:
    q = db.query(AIProvider).filter(AIProvider.id == pid)
    if not is_superadmin and organization_id:
        q = q.filter(AIProvider.organization_id == organization_id)
    return q.first()


#: Lo que se puede editar de un proveedor. Revisión 2026-11: se escribía
#: cualquier atributo que llegara (también `organization_id`, `total_cost_usd`
#: o `created_by`), así que un administrador podía mover un proveedor a otra
#: empresa o falsear su gasto acumulado.
CAMPOS_EDITABLES_DEL_PROVEEDOR = frozenset({
    "name", "provider", "api_key", "api_base_url", "api_version", "default_model", "available_models",
    "priority", "is_default", "max_tokens", "temperature", "timeout_seconds", "is_active",
})


#: Campos que cambian cómo se llama al proveedor (tras tocarlos se vuelve a dar por activo).
_CAMPOS_DE_EJECUCION = frozenset({"api_key", "api_base_url", "default_model", "provider", "available_models"})


def _aplicar_campo(db: Session, provider, k: str, v, actor_id) -> bool:
    """Aplica un campo editado. Devuelve si es de los que cambian cómo se llama al proveedor."""
    if k == "available_models" and isinstance(v, list):
        v = ",".join(v)
    if k == "api_key":
        if not v:
            return False
        _guardar_clave(db, provider, v, actor_id=actor_id)   # D-16: en el almacén común, no en la fila
        return True
    if k == "api_base_url":
        v = _validar_base_url(v)
    if es_asignable(provider, k):
        setattr(provider, k, v)
    return k in _CAMPOS_DE_EJECUCION


def update_provider(db: Session, provider, data: dict, *,
                    is_superadmin: bool, organization_id, actor_id=None) -> object:
    fuera = set(data) - CAMPOS_EDITABLES_DEL_PROVEEDOR
    if fuera:
        raise error_con_codigo(400, "campos_no_editables", campos=', '.join(sorted(fuera)))
    if data.get("is_default"):
        _clear_default(db, is_superadmin=is_superadmin, organization_id=organization_id)

    changed_runtime_fields = False
    for k, v in data.items():
        if _aplicar_campo(db, provider, k, v, actor_id):
            changed_runtime_fields = True

    if changed_runtime_fields:
        provider.status = "active"
        provider.last_error = None

    db.commit()
    db.refresh(provider)
    return provider


def delete_provider(db: Session, provider) -> None:
    # audit #36 soft-delete — preserva trazabilidad de uso (AIUsageLog).
    provider.is_active = False
    db.commit()


def set_default_provider(db: Session, pid: str, *, is_superadmin: bool,
                         organization_id) -> object | None:
    _clear_default(db, is_superadmin=is_superadmin, organization_id=organization_id)
    q = db.query(AIProvider).filter(AIProvider.id == pid)
    if not is_superadmin and organization_id:
        q = q.filter(AIProvider.organization_id == organization_id)
    p = q.first()
    if p:
        p.is_default = True
        db.commit()
    return p


def update_provider_test_result(db: Session, provider, *, success: bool,
                                error: str | None = None) -> None:
    if success:
        provider.status = "active"
        provider.last_error = None
    else:
        provider.status = "error"
        provider.last_error = (error or "")[:500]
        provider.last_error_at = datetime.now(timezone.utc)
    db.commit()


def get_stats(db: Session, *, is_superadmin: bool, organization_id) -> dict:
    p_q = db.query(AIProvider)
    l_q = db.query(
        AIUsageLog.module,
        sqlfunc.count(AIUsageLog.id).label("calls"),
        sqlfunc.sum(AIUsageLog.tokens_in + AIUsageLog.tokens_out).label("tokens"),
        sqlfunc.sum(AIUsageLog.cost_usd).label("cost"),
    )
    if not is_superadmin and organization_id:
        p_q = p_q.filter(AIProvider.organization_id == organization_id)
        org_user_ids = db.query(User.id).filter(
            User.organization_id == organization_id
        ).scalar_subquery()
        l_q = l_q.filter(AIUsageLog.user_id.in_(org_user_ids))
    providers = p_q.all()
    logs = l_q.group_by(AIUsageLog.module).all()
    return {
        "providers": providers,
        "logs": logs,
        "total_cost": round(sum(p.total_cost_usd for p in providers), 4),
        "total_requests": sum(p.total_requests for p in providers),
    }


# ── Probar y descubrir modelos ANTES de guardar (revision 2026-11, del producto de origen)

def proveedor_sin_guardar(datos: dict):
    """Un proveedor en memoria con lo escrito en el formulario (nada se guarda)."""
    tipo = (datos.get("provider") or "").strip()
    if tipo not in PROVIDER_CATALOG:
        raise ErrorConCodigo("proveedor_no_soportado", proveedor=tipo)
    clave = (datos.get("api_key") or "").strip()
    return SimpleNamespace(
        provider=tipo, name=datos.get("name") or tipo, api_key=encrypt_value(clave) if clave else None,
        api_base_url=_validar_base_url(datos.get("api_base_url")),
        default_model=(datos.get("default_model") or PROVIDER_CATALOG[tipo].get("default_model")),
        max_tokens=int(datos.get("max_tokens") or 50), temperature=datos.get("temperature"),
    )


def importar_proveedor_de_entorno(db: Session, actor) -> "AIProvider":
    """El proveedor del `.env`, como fila editable de la empresa de `actor`."""
    entorno = proveedor_desde_entorno()
    if entorno is None:
        raise ErrorConCodigo("ia_sin_proveedor", detail="No hay proveedor de IA en el .env")
    org = None if getattr(actor, "is_superadmin", False) else actor.organization_id
    ya = db.query(AIProvider).filter(AIProvider.provider == entorno.provider, AIProvider.is_active == True,
                                     AIProvider.organization_id == org).first()
    if ya is not None:
        raise ErrorConCodigo("ia_proveedor_ya_existe", tipo=entorno.provider, nombre=ya.name)
    hay_por_defecto = db.query(AIProvider.id).filter(AIProvider.is_default == True,
                                                     AIProvider.is_active == True).first()
    p = AIProvider(
        id=str(uuid.uuid4()),
        name=entorno.provider.capitalize(), provider=entorno.provider, organization_id=org,
        api_base_url=entorno.api_base_url, default_model=entorno.default_model,
        max_tokens=entorno.max_tokens, temperature=entorno.temperature,
        is_default=hay_por_defecto is None, status="active", is_active=True, created_by=actor.id,
    )
    db.add(p)
    db.flush()
    # La clave del `.env` (el ProveedorDeEntorno la lleva cifrada), al almacén común (D-16).
    _guardar_clave(db, p, decrypt_value(entorno.api_key) if entorno.api_key else None, actor_id=actor.id)
    db.commit()
    db.refresh(p)
    return p
