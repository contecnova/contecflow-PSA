"""Portal de clientes: entrar con Entra ID u otro OIDC (PENDIENTE 63 [M4], 09-12-2026).

Mismos controles que el SSO de la aplicación (`auth_sso.py`: state firmado y de un solo uso ligado al proveedor,
PKCE S256, nonce, firma con JWKS, `aud`, `exp`, `iss` y `tid`), pero con proveedores de `ambito = "portal"` y la
sesión del portal (cookie `portal_access_token`), nunca la del personal.
"""
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

import logging

import app.services.auth_service as _svc
from app.api.v1.routers import auth_sso as _sso
from app.core.codigos_de_error import error_http
from app.core.config import settings
from app.core.errores import ErrorDeDominio
from app.core.ratelimit import limiter
from app.db.session import sesion_de_sistema
from app.schemas.auth_payloads import SSOCallbackIn

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/auth/sso/providers", summary="Proveedores SSO del portal (botones del login)")
def proveedores_del_portal(
    request: Request,
    email: Optional[str] = Query(None, max_length=320),
    domain: Optional[str] = Query(None, max_length=255),
    db: Session = Depends(sesion_de_sistema("portal: proveedores SSO")),
):
    return _svc.get_active_sso_providers(db, request, dominio=domain or email, ambito="portal")


@router.get("/auth/sso/{config_id}/authorize", summary="Portal: iniciar la entrada con SSO")
@limiter.limit(settings.SSO_RATE_LIMIT)
def autorizar_en_el_portal(
    request: Request,
    config_id: str,
    redirect_uri: str = Query(..., max_length=2000),
    db: Session = Depends(sesion_de_sistema("portal: SSO")),
):
    return _sso.iniciar_autorizacion(_svc.get_sso_config_or_404(db, config_id, ambito="portal"), redirect_uri)


@router.post("/auth/sso/{config_id}/callback", summary="Portal: completar la entrada con SSO")
@limiter.limit(settings.SSO_RATE_LIMIT)
def callback_del_portal(
    config_id: str,
    request: Request,
    response: Response,
    payload: SSOCallbackIn = Body(...),
    db: Session = Depends(sesion_de_sistema("portal: SSO")),
):
    from app.core.csrf import issue_csrf_cookie
    from app.services.auth_service.tokens_y_cookies import COOKIE_OPTS
    from app.services.client_portal_service.autenticacion import CLIENT_TOKEN_EXPIRE_HOURS
    from app.services.client_portal_service.sso import entrar_con_sso
    from app.services.seguridad_de_cuentas.auditoria import Origen
    try:
        config = _svc.get_sso_config_or_404(db, config_id, ambito="portal")
        estado = _sso._validar_peticion_y_consumir_estado(payload, config.id)
        tokens = _sso._intercambiar_codigo_por_tokens(config, payload.code, payload.redirect_uri,
                                                       estado.get("code_verifier"))
        claims, email, nombre = _sso._validar_id_token_y_extraer_identidad(config, tokens, estado.get("nonce"),
                                                                            config.id)
        resultado = entrar_con_sso(db, config, email, nombre, claims, origen=Origen.de(request))
    except (HTTPException, ErrorDeDominio):
        raise
    except Exception:
        logger.error("Portal SSO: error al completar la entrada", exc_info=True)
        raise error_http(500, "sso_login_error")
    response.set_cookie("portal_access_token", resultado["token"], max_age=CLIENT_TOKEN_EXPIRE_HOURS * 3600,
                        **COOKIE_OPTS)
    issue_csrf_cookie(response)
    from app.core.responses import APIResponse
    return APIResponse.ok(data={"ok": True, "client": resultado["client"]})


@router.get("/auth/sso/{config_id}/logout", summary="Portal: URL para cerrar también la sesión del proveedor")
@limiter.limit(settings.SSO_RATE_LIMIT)
def cierre_en_el_portal(
    request: Request,
    config_id: str,
    post_logout_redirect_uri: str = Query(..., max_length=2000),
    db: Session = Depends(sesion_de_sistema("portal: cierre SSO")),
):
    return _sso.url_de_cierre(_svc.get_sso_config_or_404(db, config_id, ambito="portal"), post_logout_redirect_uri)
