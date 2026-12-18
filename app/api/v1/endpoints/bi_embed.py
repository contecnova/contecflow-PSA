"""
BI Embedded Analytics SDK — endpoints
========================================
Iframes seguros, JS SDK configuration, SSO token exchange.

EXENTO del envelope canónico a propósito (audit #67 / auditoría 2026-07): estos
endpoints son un contrato con embebedores EXTERNOS (iframes de terceros y el JS SDK),
no con nuestro frontend. `/sdk-config` es público. Envolver las respuestas en
{data, meta} rompería a los consumidores del SDK. Mismo criterio que los endpoints
de BI para PowerBI en app/api/v1/endpoints/mfa.py. No lo migres.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from app.db.session import sesion_de_sistema

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.services import bi_embed_service as svc
from app.services import m365_bi_embed_service
from app.core.deps import requiere_capacidad

router = APIRouter(prefix="/bi/embed", tags=["BI Embedded SDK"])


# ── Token generation ──────────────────────────────────────────────────────────

@router.post("/token", summary="Generar embed token JWT para iframe seguro")
def create_embed_token(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: tokens de incrustacion
):
    """Genera un JWT firmado para incrustar un dashboard en un iframe externo.

    Body JSON:
        dashboard_id  (str, required)
        permissions   (list[str], default ["read"])
        ttl_minutes   (int, default 60)
        user_id       (str, optional — si se omite se usa current_user.id)
    """
    org_id = str(current_user.organization_id or "global")
    user_id = payload.get("user_id") or str(current_user.id)
    dashboard_id = payload.get("dashboard_id", "default")
    permissions = payload.get("permissions", ["read"])
    ttl = int(payload.get("ttl_minutes", 60))
    return svc.create_embed_token(db, org_id, user_id, dashboard_id, permissions, ttl)


@router.delete("/token/{jti}", summary="Revocar embed token")
def revoke_embed_token(
    jti: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: tokens de incrustacion
):
    enforce_abac(db, current_user, "bi_embed_token", jti, action="delete")
    org_id = str(current_user.organization_id or "global")
    # 29-11-2026 (multitenant §6.5): un jti que no es de la empresa da 404 (antes, 200 sin efecto).
    if not svc.revoke_embed_token(db, org_id, jti, current_user):
        from app.core.codigos_de_error import error_http
        raise error_http(404, "no_encontrado", que="token")
    return {"revoked": True, "jti": jti}


@router.get("/tokens", summary="Tokens de embebido de la empresa (vigentes o todos)")
def list_embed_tokens(
    incluir_inactivos: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = str(current_user.organization_id or "global")
    return {"items": svc.list_embed_tokens(db, org_id, incluir_inactivos)}


# ── SSO exchange ──────────────────────────────────────────────────────────────

@router.post("/sso", summary="Intercambiar token SSO externo por embed token")
def sso_exchange(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: tokens de incrustacion
):
    """Intercambia un token JWT de un proveedor SSO externo por un embed token.

    Body JSON:
        external_token  (str, required)
        dashboard_id    (str, required)
        ttl_minutes     (int, default 60)
    """
    org_id = str(current_user.organization_id or "global")
    return svc.sso_exchange_token(
        db,
        org_id,
        payload["external_token"],
        payload.get("dashboard_id", "default"),
        int(payload.get("ttl_minutes", 60)),
    )


# ── JS SDK config ─────────────────────────────────────────────────────────────

@router.get("/sdk-config", summary="Obtener configuración del JS SDK (validación de token)")
def get_sdk_config(
    dashboard_id: str = Query("default"),
    token: str = Query(...),
    org_id: str = Query(...),
    db: Session = Depends(sesion_de_sistema("bi: token de embebido")),
):
    """Endpoint público que valida el embed token y retorna la config JS SDK.
    No requiere autenticación Contecflow — el token embed actúa como credencial.
    """
    return svc.get_sdk_config(db, org_id, dashboard_id, token)


# ── Página para un iframe (revisión 2026-11) ──────────────────────────────────

@router.get("/view", summary="Página de indicadores para un iframe (Teams, SharePoint…); el token es la credencial",
            response_class=HTMLResponse)
def embed_view(
    dashboard_id: str = Query("executive", max_length=120),
    token: str = Query(...),
    org: str = Query(..., max_length=64),
    db: Session = Depends(sesion_de_sistema("bi: token de embebido")),
):
    contenido = svc.pagina(db, org, dashboard_id, token, m365_bi_embed_service.get_dashboard_snapshot)
    return HTMLResponse(contenido, headers={
        "Content-Security-Policy": (f"default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
                                    f"frame-ancestors {svc.frame_ancestors(db, org)}; base-uri 'none'; form-action 'none'"),
        "Cache-Control": "no-store",
    })


# ── Embed configuration (admin) ───────────────────────────────────────────────

@router.get("/config", summary="Obtener configuración embed (CSP, origins)")
def get_embed_config(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = str(current_user.organization_id or "global")
    return svc.public_embed_config(svc.get_embed_config(db, org_id))


@router.put("/config", summary="Actualizar configuración embed")
def save_embed_config(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: tokens de incrustacion
):
    org_id = str(current_user.organization_id or "global")
    result = svc.save_embed_config(db, org_id, payload, usuario=current_user)
    return svc.public_embed_config(result)
