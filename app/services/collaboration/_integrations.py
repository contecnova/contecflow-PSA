"""OAuth integrations para Bridge (Jira, GitHub, GitLab, Google Calendar, M365).

Flujo:
  1. /collaboration/integrations/{kind}/oauth/start  → redirige al provider
  2. provider redirige a /collaboration/integrations/oauth/callback?state=...&code=...
  3. backend intercambia code por tokens, guarda encriptados en
     el almacén común de credenciales (`integration_credentials`, proveedor `conexion.colaboracion`,
     `conexion_id` = id de la integración; D-16 resto, migración 253).

Variables de entorno por proveedor:
  Jira:    JIRA_CLIENT_ID JIRA_CLIENT_SECRET JIRA_REDIRECT_URI
  GitHub:  GITHUB_CLIENT_ID GITHUB_CLIENT_SECRET GITHUB_REDIRECT_URI
  GitLab:  GITLAB_CLIENT_ID GITLAB_CLIENT_SECRET GITLAB_REDIRECT_URI
  Google:  GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET GOOGLE_REDIRECT_URI
  M365:    MS365_CLIENT_ID MS365_CLIENT_SECRET MS365_REDIRECT_URI MS365_TENANT_ID

Las llamadas reales (listar calendario de Google y M365) viven en
_integrations_clients.py.
"""
from __future__ import annotations

import base64
import hashlib
import logging
import secrets
import urllib.parse
from dataclasses import dataclass
from typing import Optional

import httpx

from app.core.config import settings
from app.services.settings_service import outbound_http_timeout
from app.services.textos_de_salida import texto

logger = logging.getLogger(__name__)

_CALLBACK_PATH = "/api/v1/collaboration/integrations/oauth/callback"


def _default_redirect_uri() -> str:
    """OAuth callback URL derived from BACKEND_URL — never a hardcoded localhost,
    which would break the flow (or leak the auth code) in staging/production."""
    return f"{settings.BACKEND_URL.rstrip('/')}{_CALLBACK_PATH}"


@dataclass
class OAuthProvider:
    kind: str
    client_id_env: str
    client_secret_env: str
    redirect_env: str
    auth_url: str
    token_url: str
    scopes: list[str]
    extra_auth_params: dict | None = None
    extra_token_params: dict | None = None


PROVIDERS: dict[str, OAuthProvider] = {
    "jira": OAuthProvider(
        kind="jira",
        client_id_env="JIRA_CLIENT_ID", client_secret_env="JIRA_CLIENT_SECRET",  # noqa: S106
        redirect_env="JIRA_REDIRECT_URI",
        auth_url="https://auth.atlassian.com/authorize",
        token_url="https://auth.atlassian.com/oauth/token",  # noqa: S106
        scopes=["read:jira-work", "write:jira-work", "offline_access"],
        extra_auth_params={"audience": "api.atlassian.com", "prompt": "consent"},
    ),
    "github": OAuthProvider(
        kind="github",
        client_id_env="GITHUB_CLIENT_ID", client_secret_env="GITHUB_CLIENT_SECRET",  # noqa: S106
        redirect_env="GITHUB_REDIRECT_URI",
        # 19-11-2026: GitHub Enterprise Server con GITHUB_WEB_BASE.
        auth_url=f"{settings.GITHUB_WEB_BASE.rstrip('/')}/login/oauth/authorize",
        token_url=f"{settings.GITHUB_WEB_BASE.rstrip('/')}/login/oauth/access_token",  # noqa: S106
        scopes=["repo", "read:user", "read:org"],
    ),
    "gitlab": OAuthProvider(
        kind="gitlab",
        client_id_env="GITLAB_CLIENT_ID", client_secret_env="GITLAB_CLIENT_SECRET",  # noqa: S106
        redirect_env="GITLAB_REDIRECT_URI",
        # 19-11-2026: GitLab propio con GITLAB_BASE_URL.
        auth_url=f"{settings.GITLAB_BASE_URL.rstrip('/')}/oauth/authorize",
        token_url=f"{settings.GITLAB_BASE_URL.rstrip('/')}/oauth/token",  # noqa: S106
        scopes=["api", "read_user", "read_repository"],
    ),
    "google_calendar": OAuthProvider(
        kind="google_calendar",
        client_id_env="GOOGLE_CLIENT_ID", client_secret_env="GOOGLE_CLIENT_SECRET",  # noqa: S106
        redirect_env="GOOGLE_REDIRECT_URI",
        auth_url=f"{settings.GOOGLE_OAUTH_BASE}/o/oauth2/v2/auth",
        token_url=settings.GOOGLE_TOKEN_URL,
        scopes=[
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/calendar.events",
        ],
        extra_auth_params={"access_type": "offline", "prompt": "consent"},
    ),
    "microsoft_365": OAuthProvider(
        kind="microsoft_365",
        client_id_env="MS365_CLIENT_ID", client_secret_env="MS365_CLIENT_SECRET",  # noqa: S106
        redirect_env="MS365_REDIRECT_URI",
        auth_url=settings.MICROSOFT_OAUTH_BASE + "/{tenant}/oauth2/v2.0/authorize",
        token_url=settings.MICROSOFT_OAUTH_BASE + "/{tenant}/oauth2/v2.0/token",  # noqa: S106
        scopes=["offline_access", "Calendars.ReadWrite", "Mail.Send", "User.Read"],
    ),
}


# Auditoria 2026-11 (#26): el `state` era aleatorio, guardado en un dict de
# memoria de proceso (no sobrevivia a varios workers) y no ligado a nadie. Ahora
# es el de `app.services.oauth_state` —firmado, de un solo uso, con el usuario y
# la organizacion que iniciaron el flujo— y ademas va ligado al navegador que lo
# inicio por la cookie `COOKIE_DE_VINCULO` (el callback llega sin sesion).
_PROPOSITO = "collab_integration"
COOKIE_DE_VINCULO = "collab_oauth_bind"
CALLBACK_PATH = _CALLBACK_PATH


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _pkce_pair() -> tuple[str, str]:
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
    return verifier, challenge


def auth_url_for(kind: str, integration_id: str, *, user_id: Optional[str] = None,
                 org_id: Optional[str] = None, vinculo: Optional[str] = None) -> Optional[str]:
    p = PROVIDERS.get(kind)
    if not p:
        return None
    # Credenciales por proveedor: el nombre sale de PROVIDERS y el valor de Settings.
    client_id = getattr(settings, p.client_id_env, None)
    redirect = getattr(settings, p.redirect_env, None) or _default_redirect_uri()
    if not client_id:
        return None
    from app.services import oauth_state

    verifier, challenge = _pkce_pair()
    state = oauth_state.emitir(
        _PROPOSITO, user_id=user_id, org_id=org_id, kind=kind, integration_id=integration_id,
        verifier=verifier, vinculo=oauth_state.huella(vinculo) if vinculo else None,
    )
    auth_url = p.auth_url
    if kind == "microsoft_365":
        tenant = settings.MS365_TENANT_ID or "common"
        auth_url = auth_url.format(tenant=tenant)
    params = {
        "client_id": client_id,
        "redirect_uri": redirect,
        "response_type": "code",
        "scope": " ".join(p.scopes),
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    if p.extra_auth_params:
        params.update(p.extra_auth_params)
    return f"{auth_url}?{urllib.parse.urlencode(params)}"


def consumir_estado(state: str, vinculo: Optional[str]) -> tuple[Optional[dict], str]:
    """El estado pendiente, si la firma vale, no se uso y lo trae el mismo navegador."""
    import hmac as _hmac

    from app.core.errores import ErrorDeDominio
    from app.services import oauth_state

    try:
        pending = oauth_state.consumir(_PROPOSITO, state)
    except ErrorDeDominio:
        return None, texto("chat.oauth.estado")
    esperado = pending.get("vinculo")
    if not esperado or not vinculo or not _hmac.compare_digest(esperado, oauth_state.huella(vinculo)):
        return None, texto("chat.oauth.otro_navegador")
    return pending, ""


async def handle_callback(state: str, code: str, vinculo: Optional[str] = None,
                          ) -> tuple[Optional[str], Optional[dict], str, Optional[str]]:
    """Returns (integration_id, token_data, error, org_id)."""
    pending, error = consumir_estado(state, vinculo)
    if not pending:
        return None, None, error, None
    p = PROVIDERS[pending["kind"]]
    client_id = getattr(settings, p.client_id_env, None)
    client_secret = getattr(settings, p.client_secret_env, None)
    redirect = getattr(settings, p.redirect_env, None) or _default_redirect_uri()
    if not client_id or not client_secret:
        return None, None, texto("chat.oauth.sin_credenciales"), None

    token_url = p.token_url
    if pending["kind"] == "microsoft_365":
        tenant = settings.MS365_TENANT_ID or "common"
        token_url = token_url.format(tenant=tenant)
    body = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect,
        "code_verifier": pending["verifier"],
    }
    if p.extra_token_params:
        body.update(p.extra_token_params)
    try:
        # SSRF: host fijo de plataforma (token_url del proveedor: settings.GITHUB_WEB_BASE/GITLAB_BASE_URL/GOOGLE_TOKEN_URL/MICROSOFT_OAUTH_BASE)
        async with httpx.AsyncClient(timeout=outbound_http_timeout(default=20)) as c:
            r = await c.post(token_url, data=body, headers={"Accept": "application/json"})
            if r.status_code >= 400:
                logger.warning("OAuth token exchange %s: HTTP %s", pending["kind"], r.status_code)
                return None, None, texto("chat.oauth.intercambio_http", estado=r.status_code), None
            data = r.json()
    except Exception:
        logger.warning("handle_callback: excepcion ignorada", exc_info=True)
        return None, None, texto("chat.oauth.intercambio"), None
    return pending["integration_id"], data, "", pending.get("org_id")


async def refrescar_tokens(kind: str, refresh_token: Optional[str]) -> Optional[dict]:
    """Tokens nuevos con el `refresh_token` (PENDIENTE 24, 06-12-2026). `None` si no se puede.

    Antes nadie refrescaba: al caducar el `access_token` (1 h en Google y Microsoft 365) la integración dejaba de
    funcionar sin avisar. Mismo `token_url` y credenciales que el callback; en el log solo el estado HTTP.
    """
    p = PROVIDERS.get(kind)
    client_id = getattr(settings, p.client_id_env, None) if p else None
    client_secret = getattr(settings, p.client_secret_env, None) if p else None
    if not p or not refresh_token or not client_id or not client_secret:
        return None
    token_url = p.token_url
    body = {"grant_type": "refresh_token", "refresh_token": refresh_token,
            "client_id": client_id, "client_secret": client_secret}
    if kind == "microsoft_365":
        token_url = token_url.format(tenant=settings.MS365_TENANT_ID or "common")
        body["scope"] = " ".join(p.scopes)
    try:
        # SSRF: host fijo de plataforma (el mismo token_url del callback)
        async with httpx.AsyncClient(timeout=outbound_http_timeout(default=20)) as c:
            r = await c.post(token_url, data=body, headers={"Accept": "application/json"})
        if r.status_code >= 400:
            logger.warning("OAuth refresh %s: HTTP %s", kind, r.status_code)
            return None
        datos = r.json()
    except Exception:
        logger.warning("refrescar_tokens: excepcion ignorada (%s)", kind, exc_info=True)
        return None
    return datos if isinstance(datos, dict) and datos.get("access_token") else None


# ── Cifrado ─────────────────────────────────────────────────────────────────
# D-16 resto (01-12-2026, migración 253): los tokens OAuth ya no tienen cifrado propio (antes un
# MultiFernet derivado de SECRET_KEY): viven en el almacén común de credenciales, cifrados con
# `encrypt_value` (`integration_credentials_service.guardar_secreto_de_conexion`).


# ── Capabilities introspection ───────────────────────────────────────────────
def configured_providers() -> dict[str, bool]:
    out = {}
    for kind, p in PROVIDERS.items():
        out[kind] = bool(getattr(settings, p.client_id_env, None)) and bool(getattr(settings, p.client_secret_env, None))
    return out
