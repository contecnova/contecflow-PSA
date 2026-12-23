"""Tokens de BI externo y los datos que exponen.

Auditoria 2026-08 (hallazgo 22). Estas rutas vivian en
`app/api/v1/endpoints/mfa.py`, un fichero de 640 lineas con **38 rutas de ocho
dominios** —MFA, organizaciones, Slack, presupuestos, planificacion asistida,
escenarios, PDF y tokens de BI— servidas por un router llamado «mfa».

La mala ubicacion no fue solo desorden: el CRUD de organizaciones estaba
escondido ahi, y por eso nadie noto que a esos endpoints les faltaba la guarda de
superadministrador que su propio `summary` anunciaba. Fue la causa proxima del P0
numero 1 de la auditoria.

**Los paths no han cambiado.** ABAC y GRC derivan el modulo de la ruta, asi que
tocarlos alteraria los permisos en silencio.
"""
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel
from app.db.session import get_db, sesion_de_sistema
from app.core.deps import requiere_capacidad
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIListResponse, APIResponse
import app.services.bi_tokens_service as _bi
from app.core.codigos_de_error import error_http
from app.core.topes_de_texto import TextoCodigo, largo_de_columna
from pydantic import Field
from app.core.constantes import MAX_EXPORTACION_POR_PETICION

router = APIRouter()


def get_bi_token(request: Request) -> Optional[str]:
    """Extrae el BI Personal Access Token del header Authorization.

    Los endpoints `/bi/data/*` usan un esquema propio (tokens `bi_*`) en lugar
    del JWT estándar de usuarios. Centralizar aquí el parseo evita repetir la
    misma lógica en cada handler y facilita testear/instrumentar la entrada.
    Devuelve `None` si no hay token BI; el servicio decide cómo responder
    (típicamente 401 vía ValueError).
    """
    auth_header = request.headers.get("Authorization", "")
    if "bi_" not in auth_header:
        return None
    # Acepta tanto "Bearer bi_xxx" como "bi_xxx" para compatibilidad legacy.
    return auth_header.replace("Bearer bi_", "bi_")


@router.get("/bi/tokens", summary="Listar tokens BI")
def list_bi_tokens(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    return APIListResponse.ok(items=_bi.list_bi_tokens(db))


class BITokenCreate(BaseModel):
    name: str = Field(max_length=largo_de_columna("bi_tokens.name"))
    tool: str = Field("powerbi", max_length=largo_de_columna("bi_tokens.tool"))
    scopes: Optional[List[TextoCodigo]] = None
    expires_days: Optional[int] = None


@router.post("/bi/tokens", summary="Crear token BI")
def create_bi_token(
    payload: BITokenCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    return APIResponse.ok(data=_bi.create_bi_token(payload.model_dump(), current_user.id, db))


@router.delete("/bi/tokens/{token_id}", summary="Revocar token BI")
def revoke_bi_token(
    token_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    enforce_abac(db, current_user, "bi_token", token_id, action="delete")
    try:
        return APIResponse.ok(data=_bi.revoke_bi_token(token_id, db))
    except ValueError:
        raise error_http(404, "no_encontrado", que="token")


@router.get("/bi/data/projects", summary="Datos de proyectos para BI")
def bi_data_projects(
    bi_token: Optional[str] = Depends(get_bi_token),
    db: Session = Depends(sesion_de_sistema("bi: token BI")),
):
    try:
        # Contrato externo consumido por herramientas BI (PowerBI) vía tokens bi_*:
        # NO se envuelve en el envelope canónico (rompería a esos consumidores externos).
        return _bi.bi_data_projects(bi_token, db)
    except ValueError:
        raise error_http(401, "token_no_valido", detail="Token BI inválido o caducado")


@router.get("/bi/data/timesheets", summary="Datos de imputaciones para BI")
def bi_data_timesheets(
    date_from: Optional[str] = Query(None, description="Compatibilidad: igual que `desde`."),
    date_to: Optional[str] = Query(None, description="Compatibilidad: último día incluido."),
    desde: Optional[str] = Query(None, description="Inicio (ISO 8601, incluido). Sin zona: la de `tz` o la de la empresa del token."),
    hasta: Optional[str] = Query(None, description="Fin (ISO 8601, excluido). Por defecto, ahora."),
    granularidad: Optional[str] = Query(None, description="day, week, month o auto: devuelve la serie agregada del periodo en vez de filas."),
    tz: Optional[str] = Query(None, description="Zona IANA; por defecto, la de la empresa del token."),
    page: int = Query(1, ge=1),
    page_size: int = Query(500, ge=1, le=MAX_EXPORTACION_POR_PETICION),
    bi_token: Optional[str] = Depends(get_bi_token),
    db: Session = Depends(sesion_de_sistema("bi: token BI")),
):
    """Periodo libre (16-11-2026): no hay usuario, así que el periodo se
    resuelve DESPUÉS de validar el token (401 antes que 422) y con la zona de
    la empresa del token. Errores del periodo: 422 ``periodo.<motivo>``."""
    try:
        # Contrato externo BI (PowerBI): sin envelope.
        return _bi.bi_data_timesheets(bi_token, date_from, date_to, page, page_size, db,
                                      desde=desde, hasta=hasta, granularidad=granularidad, tz=tz)
    except ValueError:
        raise error_http(401, "token_no_valido", detail="Token BI inválido")


@router.get("/bi/data/kpis", summary="KPIs globales para BI")
def bi_data_kpis(
    bi_token: Optional[str] = Depends(get_bi_token),
    db: Session = Depends(sesion_de_sistema("bi: token BI")),
):
    try:
        # Contrato externo BI (PowerBI): sin envelope.
        return _bi.bi_data_kpis(bi_token, db)
    except ValueError:
        raise error_http(401, "token_no_valido", detail="Token BI inválido")
