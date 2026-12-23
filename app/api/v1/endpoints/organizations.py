"""Organizaciones: alta, edicion y asignacion de usuarios.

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
from app.schemas._enlaces import EnlaceSeguro
from fastapi import APIRouter, Depends, Body, Response
from sqlalchemy.orm import Session
from typing import Optional
from pydantic import BaseModel
from app.db.session import get_db
from app.core.deps import require_superadmin
from app.models.user import User
from app.core.config import settings
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIListResponse, APIResponse
import app.services.organizations_service as _orgs
from app.schemas.auth_payloads import (
    AssignUserOrgIn,
)
from app.core.codigos_de_error import error_http, desde_valor
from app.core.topes_de_texto import TextoId, TextoLargo, TextoNombre, largo_de_columna
from pydantic import Field
import time as _time
from app.api.cookies_de_sesion import poner_fin_de_sesion
from app.services.entrada_service import entrar_como
from app.services.scim_service import rotar_token_scim

router = APIRouter()


# Quitar usuario de organización
@router.delete("/organizations/{org_id}/remove-user/{user_id}", summary="Quitar usuario de organización")
def remove_user_from_org(
    org_id: str,
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    enforce_abac(db, current_user, "organization", org_id, action="delete")
    try:
        return APIResponse.ok(data=_orgs.remove_user_from_org(org_id, user_id, db, actor=current_user))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("404:"):
            raise error_http(404, getattr(e, "codigo", "no_encontrado_generico"), detail=msg[4:],
                             **(getattr(e, "params", None) or {}))
        raise desde_valor(400, e)


@router.get("/organizations", summary="Listar organizaciones (super-admin)")
def list_organizations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    return APIListResponse.ok(items=_orgs.list_organizations(db))


class OrgCreate(BaseModel):
    name: str = Field(max_length=largo_de_columna("organizations.name"))
    slug: str = Field(max_length=largo_de_columna("organizations.slug"))
    plan: str = Field("starter", max_length=largo_de_columna("organizations.plan"))
    # Sin valor: ajustes de plataforma ORG_DEFAULT_MAX_USERS / ORG_DEFAULT_MAX_PROJECTS (25 / 100).
    max_users: Optional[int] = None
    max_projects: Optional[int] = None
    admin_email: Optional[str] = Field(None, max_length=largo_de_columna("organizations.admin_email"))
    admin_name: Optional[TextoNombre] = None
    domain: Optional[str] = Field(None, max_length=largo_de_columna("organizations.domain"))
    timezone: str = Field(settings.DEFAULT_TIMEZONE, max_length=largo_de_columna("organizations.timezone"))
    locale: str = Field(settings.DEFAULT_LANGUAGE, max_length=largo_de_columna("organizations.locale"))
    primary_color: Optional[str] = Field(None, max_length=largo_de_columna("organizations.primary_color"))


class OrgUpdate(BaseModel):
    """Tipado explícito de campos editables de una organización.

    El servicio `_orgs.update_organization` ya tenía un whitelist de campos —
    este schema lo hace explícito en el contrato API y previene mass-assignment.
    """
    name: Optional[str] = Field(None, max_length=largo_de_columna("organizations.name"))
    plan: Optional[str] = Field(None, max_length=largo_de_columna("organizations.plan"))
    max_users: Optional[int] = None
    max_projects: Optional[int] = None
    is_active: Optional[bool] = None
    admin_email: Optional[str] = Field(None, max_length=largo_de_columna("organizations.admin_email"))
    timezone: Optional[str] = Field(None, max_length=largo_de_columna("organizations.timezone"))
    locale: Optional[str] = Field(None, max_length=largo_de_columna("organizations.locale"))
    primary_color: Optional[str] = Field(None, max_length=largo_de_columna("organizations.primary_color"))
    logo_url: EnlaceSeguro = Field(None, max_length=largo_de_columna("organizations.logo_url"))
    require_mfa: Optional[bool] = None
    domain: Optional[str] = Field(None, max_length=largo_de_columna("organizations.domain"))
    suspension_reason: Optional[TextoLargo] = None


@router.post("/organizations", summary="Crear nueva organización (tenant)")
def create_organization(
    payload: OrgCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    try:
        from app.services.settings_service import get_runtime_int
        datos = payload.model_dump()
        if datos.get("max_users") is None:
            datos["max_users"] = get_runtime_int(db, "ORG_DEFAULT_MAX_USERS")
        if datos.get("max_projects") is None:
            datos["max_projects"] = get_runtime_int(db, "ORG_DEFAULT_MAX_PROJECTS")
        return APIResponse.ok(data=_orgs.create_organization(datos, current_user, db))
    except ValueError as e:
        raise desde_valor(400, e)


@router.get("/organizations/{org_id}", summary="Detalle de organización")
def get_organization(
    org_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    try:
        return APIResponse.ok(data=_orgs.get_organization(org_id, db))
    except ValueError:
        raise error_http(404, "no_encontrado", que="organizacion")


@router.patch("/organizations/{org_id}", summary="Actualizar organización")
def update_organization(
    org_id: str,
    payload: OrgUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    try:
        return APIResponse.ok(data=_orgs.update_organization(org_id, payload.model_dump(exclude_unset=True), db))
    except ValueError as e:
        if str(e) == "motivo_requerido":
            raise error_http(422, "suspension_requiere_motivo")
        if str(e) != "not_found":
            raise desde_valor(400, e)
        raise error_http(404, "no_encontrado", que="organizacion")


@router.post("/organizations/{org_id}/assign-user", summary="Asignar usuario a organización")
def assign_user_to_org(
    org_id: str,
    payload: AssignUserOrgIn = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    try:
        return APIResponse.ok(data=_orgs.assign_user_to_org(org_id, payload.user_id, db, actor=current_user))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("404:"):
            raise error_http(404, getattr(e, "codigo", "no_encontrado_generico"), detail=msg[4:],
                             **(getattr(e, "params", None) or {}))
        raise desde_valor(400, e)


# ── Revision multitenant 2026-11: baja definitiva y «entrar como» ────────────

class MotivoIn(BaseModel):
    reason: TextoLargo


class EntrarComoIn(BaseModel):
    user_id: TextoId
    reason: TextoLargo


def _org_o_404(db: Session, org_id: str):
    from app.services import baja_de_empresa_service as _baja
    try:
        return _baja.obtener(db, org_id)
    except ValueError:
        raise error_http(404, "no_encontrado", detail="Empresa no encontrada", que="empresa")


@router.post("/organizations/{org_id}/deletion", summary="Pedir la baja definitiva (cuarentena)")
def request_deletion(org_id: str, payload: MotivoIn, db: Session = Depends(get_db),
                     current_user: User = Depends(require_superadmin)):
    from app.services import baja_de_empresa_service as _baja
    org = _baja.pedir_baja_auditada(db, org_id, payload.reason, current_user)
    return APIResponse.ok(data=_orgs.serialize_organization(org, db))


@router.delete("/organizations/{org_id}/deletion", summary="Deshacer la baja (sigue suspendida)")
def cancel_deletion(org_id: str, db: Session = Depends(get_db),
                    current_user: User = Depends(require_superadmin)):
    from app.services import baja_de_empresa_service as _baja
    org = _baja.deshacer_baja_auditada(db, org_id, current_user)
    return APIResponse.ok(data=_orgs.serialize_organization(org, db))


@router.get("/organizations/{org_id}/export", summary="Exportar todos los datos de la empresa (ZIP)")
def export_organization(org_id: str, db: Session = Depends(get_db),
                        current_user: User = Depends(require_superadmin)):
    from fastapi.responses import Response
    from app.services import baja_de_empresa_service as _baja
    org, contenido = _baja.exportar_auditado(db, org_id, current_user)
    return Response(contenido, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{org.slug}-export.zip"'})


@router.post("/organizations/{org_id}/impersonate", summary="Entrar como un usuario de la empresa (soporte)")
def impersonate(org_id: str, payload: EntrarComoIn, response: Response, db: Session = Depends(get_db),
                current_user: User = Depends(require_superadmin)):
    from app.services import baja_de_empresa_service as _baja
    from app.services.auth_service import COOKIE_OPTS
    org = _org_o_404(db, org_id)
    try:
        usuario = _baja.usuario_de(db, payload.user_id)
    except ValueError:
        raise error_http(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    token = entrar_como(db, current_user, org, usuario, payload.reason)
    # Solo la cookie de acceso: la de refresco sigue siendo la del superadmin,
    # y refrescar le devuelve su propia sesion.
    # Segunda auditoria 2026-11: la respuesta se montaba a mano como
    # `{"data": ...}`, sin el `meta` del sobre. La cookie va
    # en la `Response` que FastAPI inyecta y el cuerpo es un `APIResponse`.
    response.set_cookie("access_token", token, **COOKIE_OPTS)
    # 19-11-2026: el fin de ESTA sesión (la de entrar como), para que la pantalla
    # no la renueve antes de tiempo con el refresco del superadmin.
    # import tardío: los tests sustituyen `decode_token`
    from app.core.security import decode_token
    _exp = (decode_token(token) or {}).get("exp")
    if _exp:
        poner_fin_de_sesion(response, max(1, int(_exp) - int(_time.time())))
    return APIResponse.ok(data={"ok": True, "user": usuario.email})


# Ronda 2 auditoria 2026-11-22 (23-11-2026): el token SCIM propio de la empresa.
# Antes `generate_scim_token` no tenia llamantes y solo valia el token global.
@router.post("/organizations/{org_id}/scim-token", summary="Generar el token SCIM de la empresa (se muestra una vez)")
def generar_token_scim(org_id: str, db: Session = Depends(get_db),
                       current_user: User = Depends(require_superadmin)):
    token = rotar_token_scim(db, org_id, getattr(current_user, "id", None))
    return APIResponse.ok(data={"token": token})
