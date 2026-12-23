"""
csrf.py — CSRF protection middleware (Audit #C1).

Two layered defences against cross-site request forgery on cookie-authenticated
endpoints:

1. **Origin/Referer check (always on)**
   For every "unsafe" method (POST, PUT, PATCH, DELETE) the middleware verifies
   that the request's Origin (or Referer fallback) is present in the configured
   `ALLOWED_ORIGINS` set. Browsers always send Origin on cross-site fetch with
   credentials; absence of Origin on a state-changing request is itself
   suspicious and is rejected.

2. **Double-submit cookie token (opt-in via CSRF_DOUBLE_SUBMIT=1)**
   When enabled, the middleware additionally requires the `X-CSRF-Token` header
   to match the value of the `csrf_token` cookie. The token is rotated on each
   login (see `ensure_csrf_cookie` helper). This blocks even sophisticated
   attacks where the browser leaks credentials via misconfigured CORS.

Both layers are bypassed for:
  - Safe methods (GET, HEAD, OPTIONS).
  - Authorization-header-only requests (no cookie auth used).
  - Public endpoints declared in `CSRF_EXEMPT_PATHS` (configurable list, includes
    third-party webhooks that use HMAC signature verification instead).
"""
from __future__ import annotations

import logging
import secrets
from typing import Iterable, Optional, Set
from urllib.parse import urlparse

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.core.entorno import en_pruebas

logger = logging.getLogger(__name__)

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

# Paths that are CSRF-exempt by design: third-party webhooks that authenticate
# via HMAC signature instead of cookies, and public/health endpoints.
_DEFAULT_EXEMPT_PREFIXES = (
    "/api/v1/webhooks/",
    "/api/v1/cab/webhooks/",
    "/api/v1/integrations-hub/slack",  # revisión 2026-11: decía integrations_hub y no casaba con la ruta
    "/api/v1/integrations-hub/teams",
    "/api/v1/esign/webhooks/",  # auditoria 2026-11: las rutas reales son /esign/webhooks/{docusign,adobe}
    "/api/v1/invoices/stripe/webhook",
    "/api/v1/client-errors",  # 2026-11: informe de error del frontend, solo escribe en el log
    "/api/v1/sd/voice/webhook/twilio",  # 2026-11: decía /service-desk/voice/twilio y no casaba con la ruta
    "/api/v1/sd/multichannel/inbound/",  # 2026-11: decía /service-desk/... y no casaba
    # Service desk, mejoras de mercado 16-11-2026: webhooks firmados (HMAC).
    "/api/v1/sd/channels/slack/",
    "/api/v1/sd/channels/whatsapp/",
    "/api/v1/collaboration/bots/",
    "/api/v1/m365/webhook",
    "/api/v1/scim/",
    # 23-11-2026: ACS de SAML. Lo envía el navegador desde el IdP (POST entre
    # sitios); se autentica con la firma XML del IdP, la audiencia, el destino
    # y el InResponseTo de un solo uso (app/services/auth_service/saml.py).
    "/api/v1/auth/saml/callback",
    "/health",
    "/status",
    "/metrics",
)


def _normalised_origins() -> Set[str]:
    out: Set[str] = set()
    for origin in settings.ALLOWED_ORIGINS or []:
        try:
            p = urlparse(origin)
            if p.scheme and p.netloc:
                out.add(f"{p.scheme}://{p.netloc}".lower())
        except Exception:
            logger.debug("_normalised_origins: excepcion ignorada", exc_info=True)
            continue
    return out


def _request_origin(request: Request) -> str | None:
    """Return the request's Origin (preferred) or Referer-derived origin."""
    origin = request.headers.get("origin")
    if origin:
        try:
            p = urlparse(origin)
            if p.scheme and p.netloc:
                return f"{p.scheme}://{p.netloc}".lower()
        except Exception:  # motivo: cabecera ilegible: se trata como ausente (la comprobacion CSRF sigue exigiendola)
            logger.debug("_request_origin: fallo best-effort ignorado", exc_info=True)
    referer = request.headers.get("referer")
    if referer:
        try:
            p = urlparse(referer)
            if p.scheme and p.netloc:
                return f"{p.scheme}://{p.netloc}".lower()
        except Exception:  # motivo: cabecera ilegible: se trata como ausente (la comprobacion CSRF sigue exigiendola)
            logger.debug("_request_origin: fallo best-effort ignorado", exc_info=True)
    return None


def _is_exempt_path(path: str, exempt_prefixes: Iterable[str]) -> bool:
    return any(path.startswith(prefix) for prefix in exempt_prefixes)


#: Cookies que autentican por sí solas (las manda el navegador sin que la página
#: lo pida): personal, refresco y portal de clientes.
COOKIES_DE_SESION = ("access_token", "refresh_token", "portal_access_token")


def _uses_cookie_auth(request: Request) -> bool:
    """Cookie auth is the CSRF-vulnerable surface. Authorization header is safe."""
    # Auditoría 22-11-2026 (M3): también la cookie del portal de clientes; sus
    # rutas autenticadas por cookie no pasaban la comprobación de origen.
    has_cookie = any(request.cookies.get(c) for c in COOKIES_DE_SESION)
    has_bearer = bool(request.headers.get("authorization"))
    # If the client uses Authorization header, cookies are irrelevant for the
    # auth path — CSRF is not exploitable against pure-header auth.
    return has_cookie and not has_bearer


class CSRFMiddleware(BaseHTTPMiddleware):
    """Enforce Origin/Referer + (optional) double-submit token on unsafe methods."""

    def __init__(self, app, *, exempt_prefixes: Iterable[str] | None = None) -> None:
        super().__init__(app)
        self._exempt_prefixes = tuple(exempt_prefixes or _DEFAULT_EXEMPT_PREFIXES)
        self._double_submit = bool(settings.CSRF_DOUBLE_SUBMIT)
        # In test mode we relax the origin check because the TestClient does not
        # send an Origin header by default.
        self._enabled = not settings.DISABLE_CSRF_MIDDLEWARE and not en_pruebas()

    def _rechazo_por_origen(self, request: Request, method: str, path: str) -> Optional[Response]:
        """Capa 1: el `Origin`/`Referer` tiene que ser uno de los permitidos.

        Es la defensa de verdad contra CSRF con cookies: un formulario de otro
        sitio no puede falsear estas cabeceras. Sin orígenes configurados la
        capa no aplica —no hay contra qué comparar—, y entonces manda la capa 2.
        """
        permitidos = _normalised_origins()
        if not permitidos:
            return None

        origen = _request_origin(request)
        if origen is None:
            logger.warning("CSRF block: missing Origin/Referer on %s %s", method, path)
            return JSONResponse(
                {"detail": "CSRF protection: missing Origin/Referer header"}, status_code=403,
            )
        if origen not in permitidos:
            logger.warning(
                "CSRF block: Origin %s not in ALLOWED_ORIGINS for %s %s", origen, method, path,
            )
            return JSONResponse(
                {"detail": "CSRF protection: origin not allowed"}, status_code=403,
            )
        return None

    def _rechazo_por_doble_envio(self, request: Request) -> Optional[Response]:
        """Capa 2: la cabecera y la cookie tienen que llevar el mismo testigo.

        La comparación es en tiempo constante: comparar testigos con `==` filtra
        información por el tiempo de respuesta.
        """
        if not self._double_submit:
            return None

        cabecera = request.headers.get("x-csrf-token")
        cookie = request.cookies.get("csrf_token")
        if not cabecera or not cookie:
            return JSONResponse(
                {"detail": "CSRF protection: missing csrf token"}, status_code=403,
            )
        if not secrets.compare_digest(cabecera, cookie):
            return JSONResponse(
                {"detail": "CSRF protection: csrf token mismatch"}, status_code=403,
            )
        return None

    async def dispatch(self, request: Request, call_next) -> Response:
        """Dos capas de protección CSRF sobre las peticiones que cambian estado.

        Sólo aplica a métodos inseguros, rutas no exentas y **autenticación por
        cookie**: una petición con `Authorization: Bearer` no es vulnerable a
        CSRF, porque el navegador no manda esa cabecera sola.
        """
        if not self._enabled:
            return await call_next(request)

        method = request.method.upper()
        if method not in _UNSAFE_METHODS:
            return await call_next(request)

        path = request.url.path or "/"
        if _is_exempt_path(path, self._exempt_prefixes):
            return await call_next(request)
        if not _uses_cookie_auth(request):
            return await call_next(request)

        rechazo = self._rechazo_por_origen(request, method, path)
        if rechazo is not None:
            return rechazo
        rechazo = self._rechazo_por_doble_envio(request)
        if rechazo is not None:
            return rechazo

        return await call_next(request)


def issue_csrf_cookie(response: Response) -> str:
    """Mint a fresh CSRF token and attach it as a readable cookie.

    Called after login/refresh. The cookie is intentionally NOT httpOnly because
    the SPA must read it and echo it back in the X-CSRF-Token header.
    """
    token = secrets.token_urlsafe(32)
    response.set_cookie(
        "csrf_token",
        token,
        httponly=False,
        samesite="lax",
        secure=settings.ENVIRONMENT in {"production", "staging"},
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )
    return token


__all__ = ["CSRFMiddleware", "issue_csrf_cookie"]
