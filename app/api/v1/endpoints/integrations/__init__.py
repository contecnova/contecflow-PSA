from fastapi import APIRouter, status, Depends, Body, Query
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_org_id, get_db
from app.core.deps import requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIResponse, APIListResponse
from app.services import marketplace_service
from app.core.codigos_de_error import error_http
from app.services.textos_de_salida import texto

router = APIRouter()


@router.get("/marketplace", status_code=status.HTTP_200_OK)
def list_marketplace(
    category: str = None,
    certified_only: bool = False,
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    return APIListResponse.ok(items=marketplace_service.list_marketplace_connectors(
        category=category,
        certified_only=certified_only,
        organization_id=org_id,
        db=db,
    ))


@router.post("/instances", status_code=status.HTTP_201_CREATED)
def install_connector(
    payload: dict = Body(...),
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    user=Depends(requiere_capacidad("integraciones.administrar")),
):
    slug = payload.get("connector_slug")
    if not slug:
        raise error_http(400, "campo_obligatorio", detail="connector_slug is required", campo="connector_slug")

    return APIResponse.ok(data=marketplace_service.install_integration_connector(
        connector_slug=slug,
        name=payload.get("name") or slug,
        config=payload.get("config") or {},
        sync_direction=payload.get("sync_direction"),
        sync_frequency=payload.get("sync_frequency", "hourly"),
        organization_id=org_id,
        user_id=str(user.id),
        db=db,
    ))


@router.get("/instances", status_code=status.HTTP_200_OK)
def list_instances(
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    return APIListResponse.ok(items=marketplace_service.list_integration_instances(organization_id=org_id, db=db))


@router.delete("/instances/{instance_id}", status_code=status.HTTP_200_OK)
def uninstall_integration(
    instance_id: str,
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    user=Depends(requiere_capacidad("integraciones.administrar")),
):
    enforce_abac(db, user, "integration_instance", instance_id, action="delete")
    marketplace_service.uninstall_integration_connector(
        instance_id=instance_id, organization_id=org_id, db=db, user=user,
    )
    return APIResponse.ok(data={"ok": True, "message": texto("int.instancia_eliminada")})


# ── PENDIENTE 42 (09-12-2026): configurar, probar y sincronizar cada instalación ──────────────────
# Las mismas cinco rutas para los 7 conectores de `app/services/conectores_marketplace/` y Salesforce.
# Guarda: `integraciones.administrar` (configura credenciales y trae datos personales de RR. HH.) +
# ABAC sobre la instalación; todo por la empresa de la sesión. La configuración nunca devuelve secretos.

@router.get("/instances/{instance_id}/config", status_code=status.HTTP_200_OK)
def instance_config(
    instance_id: str,
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    user=Depends(requiere_capacidad("integraciones.administrar")),
):
    from app.services.conectores_marketplace import sincronizacion
    enforce_abac(db, user, "integration_instance", instance_id, action="read")
    return APIResponse.ok(data=sincronizacion.config_publica(db, instance_id, org_id))


@router.put("/instances/{instance_id}/config", status_code=status.HTTP_200_OK)
def save_instance_config(
    instance_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    user=Depends(requiere_capacidad("integraciones.administrar")),
):
    from app.services.conectores_marketplace import sincronizacion
    enforce_abac(db, user, "integration_instance", instance_id, action="update")
    valores = payload.get("config") if isinstance(payload.get("config"), dict) else {}
    return APIResponse.ok(data=sincronizacion.guardar_config(db, user, instance_id, valores))


@router.post("/instances/{instance_id}/test", status_code=status.HTTP_200_OK)
def test_instance(
    instance_id: str,
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    user=Depends(requiere_capacidad("integraciones.administrar")),
):
    from app.services.conectores_marketplace import sincronizacion
    enforce_abac(db, user, "integration_instance", instance_id, action="read")
    return APIResponse.ok(data=sincronizacion.probar(db, instance_id, org_id, usuario=user))


@router.post("/instances/{instance_id}/sync", status_code=status.HTTP_200_OK)
def sync_instance(
    instance_id: str,
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    user=Depends(requiere_capacidad("integraciones.administrar")),
):
    """Con cola: 202 `{status: "queued"}` y el resultado en el estado de la instalación."""
    from app.core.segundo_plano import EN_COLA, encolar, respuesta_en_cola
    from app.services.conectores_marketplace import sincronizacion
    enforce_abac(db, user, "integration_instance", instance_id, action="update")
    sincronizacion.instancia(db, instance_id, org_id)     # 404 en la petición, no en el worker
    resultado = encolar(sincronizacion.sincronizar, instance_id=instance_id, org_id=org_id,
                        actor_id=str(user.id), _organizacion=org_id, _sesion=db)
    if resultado is EN_COLA:
        return respuesta_en_cola()
    return APIResponse.ok(data=resultado)


@router.get("/instances/{instance_id}/records", status_code=status.HTTP_200_OK)
def instance_records(
    instance_id: str,
    entidad: str = None,
    limit: int = Query(100, ge=1, le=MAX_TAMANO_DE_PAGINA),
    offset: int = Query(0, ge=0),
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    user=Depends(requiere_capacidad("integraciones.administrar")),
):
    from app.services.conectores_marketplace import sincronizacion
    enforce_abac(db, user, "integration_instance", instance_id, action="read")
    return APIResponse.ok(data=sincronizacion.registros(db, instance_id, org_id, entidad=entidad, limite=limit,
                                                        desplazamiento=offset))
