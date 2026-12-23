from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services import salesforce_service
from app.services.marketplace_service import sentido_para

router = APIRouter(tags=["Integrations", "Salesforce"])

# Se conserva el nombre: la tabla vive ahora en el servicio.
STAGE_MAP = salesforce_service.STAGE_MAP


@router.post(
    "/integrations/salesforce/test",
    summary="Probar la conexión con Salesforce (solo lectura)",
)
def test_salesforce_connection(
    instance_id: str = Query(..., description="IntegrationInstance ID for Salesforce"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("integraciones.responsables")),
):
    """23-11-2026: credencial (`/limits`) y lectura de oportunidades contra la
    instancia real; dice qué ha verificado (`verificado`) y, desde el 09-12-2026, si
    el usuario puede crear y editar oportunidades (`salida`, para la salida y lo
    bidireccional). docs/integraciones/pruebas_de_conexion.md."""
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=salesforce_service.probar_conexion(db, instance_id, org_id))


@router.post(
    "/integrations/salesforce/sync-opportunities",
    summary="Sincronizar oportunidades con Salesforce (entrada, salida o bidireccional)",
)
def sync_salesforce_opportunities(
    instance_id: str = Query(..., description="IntegrationInstance ID for Salesforce"),
    direction: str = Query(default="inbound", description="inbound | outbound | bidirectional"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("integraciones.responsables")),
):
    org_id = getattr(current_user, "organization_id", None)
    # 09-12-2026 (PENDIENTE 42): «outbound» y «bidirectional» hacen lo que dicen (salesforce_service).
    direction = sentido_para("salesforce", direction)
    # Las comprobaciones (instancia, conector, credenciales) siguen en la
    # peticion: sus 404/400/503 los necesita quien pulsa el boton.
    salesforce_service.preparar_sincronizacion(db, instance_id, org_id)

    # Segunda auditoria 2026-11 (n.º 20): la consulta a Salesforce (20 s) y el
    # volcado al pipeline van al worker. Con cola: 202 `{status: "queued"}`;
    # el resultado queda en el estado de sincronizacion de la instancia. Las
    # credenciales no viajan por la cola: el worker las vuelve a leer.
    # import tardío: los tests sustituyen `encolar`
    from app.core.segundo_plano import EN_COLA, encolar, respuesta_en_cola
    resultado = encolar(salesforce_service.sincronizar_oportunidades,
                        instance_id=instance_id, direction=direction, org_id=org_id,
                        _organizacion=org_id, _sesion=db)
    if resultado is EN_COLA:
        return respuesta_en_cola(direction=direction)
    return APIResponse.ok(data=resultado)
