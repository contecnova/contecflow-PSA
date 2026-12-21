from fastapi import APIRouter, status, Depends
from app.api.deps import get_current_user
from app.core.deps import requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services.customer_health_service import compute_composite_health
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.core.codigos_de_error import desde_valor

router = APIRouter()


# Barrido final 2026-11: antes un HTTPException/ErrorDeDominio que no fuera
# 400/404/422 (p. ej. un 403) se convertía en 500, y cualquier otra excepción
# devolvía `f"Error interno: {e}"` al cliente. Ahora sólo ValueError es 400; lo
# demás conserva su código o llega al manejador genérico de 500.
# Revisión 21-12-2026 (PENDIENTE 94 D): bastaba la sesión, así que cualquier
# empleado veía la salud (presupuesto, NPS, tickets) de cualquier cliente. Ahora
# exige `clientes.dirigir`, la misma capacidad que las fotos y el cálculo de salud
# de `/nps/{id}/health-*`, y el cliente se busca en la empresa de quien pregunta.
def _health(client_id: str, db: Session, user: User):
    try:
        return APIResponse.ok(data=compute_composite_health(
            client_id, db, organization_id=getattr(user, "organization_id", None)))
    except ValueError as e:
        raise desde_valor(400, e)


@router.get("/customers/{client_id}/health-composite", status_code=status.HTTP_200_OK)
def get_health_composite(client_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                         _rol: User = Depends(requiere_capacidad("clientes.dirigir"))):
    return _health(client_id, db, user)


@router.get("/clients/{client_id}/health-composite", status_code=status.HTTP_200_OK)
def get_health_composite_clients(client_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                                 _rol: User = Depends(requiere_capacidad("clientes.dirigir"))):
    return _health(client_id, db, user)
