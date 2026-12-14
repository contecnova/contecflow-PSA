"""Guardrail: toda ruta /api declara autenticación como DEPENDENCIA, o es pública a propósito.

Por qué existe este test (auditoría 2026-07, docs/AUDIT_2026_07_FULL.md §1.3):

La superficie del portal de cliente autenticaba llamando a `require_portal_client(...)`
DENTRO del handler en lugar de vía `Depends`. Consecuencia: la authz era invisible para
cualquier herramienta, no aparecía en OpenAPI y no había red de seguridad en tiempo de
colección. Dos endpoints acabaron descartando el principal o sin acotar por tenant, y
eso produjo dos IDOR cross-tenant reales (CSAT y comentarios de portal).

Este test recorre `route.dependant` —el árbol que FastAPI resuelve de verdad en cada
request— y exige que cada ruta tenga una dependencia de auth reconocida o figure en
PUBLIC_ROUTES con un motivo. Así, una ruta nueva sin auth rompe CI en vez de pasar
inadvertida.

Si añades una ruta pública legítima, añádela a PUBLIC_ROUTES CON SU MOTIVO. Si la
autenticas dentro del cuerpo, este test fallará: conviértela en dependencia.
"""

from app.main import app


# Dependencias que constituyen autenticación. Nombres EXACTOS a propósito: una
# coincidencia por substring daría falsos positivos y dejaría pasar rutas abiertas.
AUTH_DEPENDENCY_NAMES = frozenset({
    # Usuarios internos
    "get_current_user",
    "require_admin",
    "require_any_manager",
    "require_admin_or_pm",
    "require_superadmin",
    "_require_admin",
    # Clientes del portal
    "get_current_client",
    "get_current_portal_client",
    # Cliente del portal o usuario interno (catalogo y base de conocimiento).
    "get_portal_client_or_user",
    # Tokens de máquina / integraciones
    "_require_scim_token",
    "get_bi_token",
    # Clave de API del cliente del portal (X-Api-Key, solo su huella; PENDIENTE 76): exportación para su BI.
    "get_portal_api_key",
})


# Rutas públicas por diseño. La clave es (método, path); el valor, el motivo.
# Regla: nada entra aquí sin una razón que sobreviva a una revisión de seguridad.
_ENLACE_AUDITORIAS = ("enlace del auditor externo: credencial = token (solo su huella en aud_accesos) y, si el "
                      "acceso lo exige, la sesión del código por correo; límite por IP; docs/seguridad/rutas_anonimas.md")
_ENLACE_CERTIFICACIONES = ("acceso temporal del auditor de Certificaciones: credencial = token (solo su huella en "
                           "cert_accesos), cada consulta registrada; docs/seguridad/rutas_anonimas.md")

PUBLIC_ROUTES: dict[tuple[str, str], str] = {
    # ── Flujos de autenticación (no pueden exigir autenticación previa) ──────
    ("POST", "/api/v1/auth/login"): "emite el token",
    ("POST", "/api/v1/auth/refresh"): "rota el token vía cookie",
    ("POST", "/api/v1/auth/mfa/validate"): "segundo factor durante el login",
    ("POST", "/api/v1/auth/mfa/webauthn/authenticate/start"): "reto WebAuthn previo al login",
    # Auditoria 2026-11: acceso con passkey sin contrasena; la passkey es la credencial.
    ("POST", "/api/v1/auth/passkey/login/start"): "reto WebAuthn del acceso sin contraseña",
    ("POST", "/api/v1/auth/passkey/login/finish"): "acceso sin contraseña: verifica la passkey",
    ("GET", "/api/v1/portal/valor/informe-firmado"): "PDF del informe ejecutivo por el enlace firmado del correo (PENDIENTE 76): token JWT de tipo propio con empresa, informe y huella del PDF; caduca y deja de valer si se retira o cambia el PDF",
    ("GET", "/api/v1/approvals/email-decision"): "enlace del correo de aprobación: el token firmado identifica al aprobador y solo enseña el resumen",
    ("POST", "/api/v1/approvals/email-decision"): "decidir con el enlace del correo: token firmado, de un aprobador y un paso, con caducidad",
    ("POST", "/api/v1/auth/select-organization"): "elegir empresa tras la contraseña: exige el token de elección firmado",
    ("GET", "/api/v1/auth/entry-config"): "el login necesita saber el modo de entrada y la marca de la empresa del host",
    ("POST", "/api/v1/auth/mfa/webauthn/authenticate/finish"): "respuesta WebAuthn que emite el token",
    ("GET", "/api/v1/auth/sso/{config_id}/authorize"): "redirección al IdP",
    ("POST", "/api/v1/auth/password/forgot"): "recuperación de contraseña",
    ("POST", "/api/v1/auth/password/reset"): "reset con token de un solo uso",
    ("POST", "/api/v1/auth/password/reset/policy"): "reglas de la contraseña para la pantalla de reset: exige el token firmado y vigente",
    ("POST", "/api/v1/portal/auth/password/forgot"): "recuperación de contraseña del portal (misma respuesta exista o no)",
    ("POST", "/api/v1/portal/auth/password/reset"): "reset del portal con token de un solo uso",
    ("POST", "/api/v1/portal/auth/password/policy"): "reglas de la contraseña del portal: exige el token firmado y vigente",
    ("GET", "/api/v1/auth/saml/metadata"): "metadata SP de SAML, público por spec",
    # SAML 2.0 (23-11-2026): flujo completo del SP.
    ("GET", "/api/v1/auth/saml/{config_id}/login"): "redirección al IdP con la AuthnRequest",
    ("POST", "/api/v1/auth/saml/callback"): "ACS: firma del IdP + InResponseTo de un solo uso",
    ("POST", "/api/v1/auth/saml/canjear"): "ticket de un solo uso emitido por el ACS",
    ("GET", "/api/v1/auth/saml/logout"): "SLO del IdP: LogoutRequest con firma de query obligatoria",
    ("GET", "/api/v1/auth/sso/providers"): "lista de IdP para pintar el botón de login",
    ("POST", "/api/v1/auth/sso/{config_id}/callback"): "callback del IdP",
    ("POST", "/api/v1/portal/auth/login"): "emite el token de portal",
    # 10-12-2026 (PENDIENTE 62, tras fusionar PENDIENTE 63 [M4]: SSO con Entra ID u otro OIDC en la app y el portal).
    # El cierre devuelve solo la URL pública `end_session_endpoint` del IdP; `post_logout_redirect_uri` tiene que ser
    # un origen permitido (400 si no) y lleva límite SSO_RATE_LIMIT. Las del portal repiten los controles de la app
    # (state firmado de un solo uso, PKCE, nonce, JWKS) con proveedores de ámbito «portal» y la cookie del portal.
    ("GET", "/api/v1/auth/sso/{config_id}/logout"): "URL de cierre del IdP (sin secretos); redirect solo a orígenes permitidos; límite SSO",
    ("GET", "/api/v1/portal/auth/sso/providers"): "lista de IdP del portal para pintar el botón de login (por dominio)",
    ("GET", "/api/v1/portal/auth/sso/{config_id}/authorize"): "redirección al IdP del portal (state firmado, PKCE, nonce)",
    ("POST", "/api/v1/portal/auth/sso/{config_id}/callback"): "callback del IdP del portal: state de un solo uso, PKCE, firma JWKS, aud/iss/tid",
    ("GET", "/api/v1/portal/auth/sso/{config_id}/logout"): "URL de cierre del IdP del portal; redirect solo a orígenes permitidos; límite SSO",
    ("POST", "/api/v1/portal/auth/logout"): "revoca sesión de portal",
    # ── OAuth2 como proveedor (developer portal) ─────────────────────────────
    ("POST", "/api/v1/developer/token"): "token endpoint OAuth2: autentica por client_credentials",
    ("POST", "/api/v1/developer/token/revoke"): "revocación OAuth2: autentica por el propio token",
    ("GET", "/api/v1/developer/userinfo"): "userinfo OIDC: autentica por bearer del propio flujo",
    ("GET", "/api/v1/collaboration/integrations/oauth/callback"): "callback OAuth de integración",
    # ── Webhooks entrantes: firmados con HMAC dentro del handler ─────────────
    ("POST", "/api/v1/git/webhooks/github"): "HMAC de GitHub",
    ("POST", "/api/v1/invoices/stripe/webhook"): "firma Stripe-Signature (payments_service)",
    ("POST", "/api/v1/client-errors"): "informe de error del frontend: solo log, tamaño y frecuencia limitados",
    ("POST", "/api/v1/git/webhooks/gitlab"): "token de GitLab",
    ("POST", "/api/v1/git/webhooks/github/{slug}"): "HMAC de GitHub con el secreto de esa empresa",
    ("POST", "/api/v1/git/webhooks/gitlab/{slug}"): "token de GitLab con el secreto de esa empresa",
    ("POST", "/api/v1/jira/webhook"): "HMAC de Jira",
    ("POST", "/api/v1/integrations/jira/webhook"): "HMAC de Jira",
    ("POST", "/api/v1/esign/webhooks/docusign"): "HMAC de DocuSign",
    ("POST", "/api/v1/esign/webhooks/adobe"): "HMAC de Adobe Sign",
    ("GET", "/api/v1/esign/webhooks/adobe"): "handshake de verificación de Adobe Sign",
    ("POST", "/api/v1/integrations-hub/slack/commands"): "firma de Slack",
    ("POST", "/api/v1/integrations-hub/teams/commands"): "firma de Teams",
    # Canales del service desk (16-11-2026): webhooks sin sesión; la empresa sale
    # del workspace o del número y se verifica con su secreto (canal_slack /
    # canal_whatsapp, 403 si no cuadra).
    ("POST", "/api/v1/sd/channels/slack/interactions"): "firma de Slack (X-Slack-Signature, secreto de la empresa del workspace)",
    ("POST", "/api/v1/sd/channels/whatsapp/webhook"): "firma de Meta (X-Hub-Signature-256, app_secret de la empresa del número)",
    ("POST", "/api/v1/sd/channels/slack/events"): "firma de Slack (X-Slack-Signature, signing secret de la empresa del workspace; canal_slack.leer_evento, 403 si no cuadra)",
    ("GET", "/api/v1/sd/channels/whatsapp/webhook"): "alta del webhook de Meta: verify_token de la empresa (compare_digest)",
    ("POST", "/api/v1/sd/voice/webhook/twilio"): "firma de Twilio",
    ("POST", "/api/v1/sd/voice/webhook/twilio/gather"): "firma de Twilio",
    ("POST", "/api/v1/sd/inbound-email"): "secreto de email entrante",
    ("POST", "/api/v1/sd/multichannel/inbound/email"): "secreto de email entrante",
    ("POST", "/api/v1/sd/events/{source}"): "token de monitorización de la organización (X-Contecflow-Event-Token)",
    ("POST", "/api/v1/sd/multichannel/inbound/sms"): "secreto de SMS entrante",
    ("POST", "/api/v1/collaboration/webhooks/incoming/{token}"): "token de capacidad en la URL",
    ("POST", "/api/v1/sd/cmdb/agents/checkin"): "token de registro del agente CMDB",
    # Slug secreto con expiración (slug_expires_at) + HMAC X-Contecflow-Signature
    # + rate-limit 20/min. Ver app/api/v1/endpoints/cab.py:180.
    ("POST", "/api/v1/webhooks/fire/{slug}"): "slug secreto caducable + HMAC + rate-limit",
    # Asistente de reuniones (19-11-2026): firmados con el secreto de esa empresa
    # (app/services/reuniones/webhooks.py, 403 sin secreto o con firma mala).
    ("POST", "/api/v1/webhooks/meetings/recall/{org_id}"): "firma Svix (webhook-signature) del proveedor de bots",
    ("POST", "/api/v1/webhooks/meetings/zoom/{org_id}"): "firma x-zm-signature de Zoom (HMAC, ventana de 5 min)",
    ("POST", "/api/v1/webhooks/meetings/teams/{org_id}"): "clientState de Microsoft Graph (compare_digest)",
    # 10-12-2026 (PENDIENTE 62, tras fusionar PENDIENTE 51): aviso del egress de LiveKit, JWT HS256 verificado con
    # las credenciales de la empresa del {org_id} (401 `portal_grabacion_firma_no_valida`); idempotente por id externo.
    ("POST", "/api/v1/webhooks/livekit-egress/{org_id}"): "firma JWT HS256 de LiveKit con la clave de esa empresa (401 si no cuadra)",
    # ── Enlaces de capacidad: el token de la URL ES la credencial ────────────
    ("GET", "/api/v1/forms/public/{token}"): "formulario público por token",
    ("POST", "/api/v1/forms/public/{token}/submit"): "envío de formulario público por token",
    ("GET", "/api/v1/portal/view/{token}"): "vista de estado compartida por token",
    ("GET", "/api/v1/collaboration/files/by-token/{token}"): "descarga por token de capacidad",
    ("GET", "/api/v1/bi/bookmarks/shared/{share_token}"): "bookmark de BI compartido por token",
    # ── Contenido deliberadamente público (portal/status page) ───────────────
    ("GET", "/api/v1/sd/status-page"): "página de estado pública",
    ("GET", "/api/v1/collaboration/push/public-key"): "clave pública VAPID",
    ("GET", "/api/v1/collaboration/slash/help"): "ayuda estática de comandos",
    ("GET", "/api/v1/ai-governance/pii-types"): "catálogo estático de tipos de PII",
    ("GET", "/api/v1/bi/embed/sdk-config"): "config pública del SDK de embed",
    ("GET", "/api/v1/bi/embed/view"): "página de indicadores para un iframe (Teams, SharePoint); el token de embed es la credencial y se valida dentro",
    ("OPTIONS", "/api/v1/collaboration/tus"): "descubrimiento de capacidades TUS por spec",
    # ── Tickets WebSocket: la credencial se valida al abrir el socket ────────
    ("GET", "/api/v1/ws/portal-ticket"): "emite ticket WS de un solo uso para el portal",
    # ── Externos por enlace (sin sesión): el token del enlace ES la credencial ──
    # Anónimas por diseño y documentadas en docs/seguridad/rutas_anonimas.md (Certificaciones,
    # migración 212; Auditorías F5-F6, 30-11-2026). Token malo, caducado o revocado: el mismo 401.
    ("GET", "/api/v1/certificaciones/auditor/{token}"): _ENLACE_CERTIFICACIONES,
    ("GET", "/api/v1/certificaciones/auditor/{token}/paquete"): _ENLACE_CERTIFICACIONES,
    ("GET", "/api/v1/auditorias/externo/{token}"): _ENLACE_AUDITORIAS,
    ("POST", "/api/v1/auditorias/externo/{token}/codigo"): _ENLACE_AUDITORIAS,
    ("POST", "/api/v1/auditorias/externo/{token}/codigo/verificar"): _ENLACE_AUDITORIAS,
    ("GET", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}"): _ENLACE_AUDITORIAS,
    ("POST", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/empezar"): _ENLACE_AUDITORIAS,
    ("PUT", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/respuestas"): _ENLACE_AUDITORIAS,
    ("POST", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/evidencias"): _ENLACE_AUDITORIAS,
    ("GET", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/evidencias/{evidencia_id}"): _ENLACE_AUDITORIAS,
    ("DELETE", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/evidencias/{evidencia_id}"): _ENLACE_AUDITORIAS,
    ("POST", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/firmas"): _ENLACE_AUDITORIAS,
    ("POST", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/enviar"): _ENLACE_AUDITORIAS,
    ("GET", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/imagenes/{document_id}"): _ENLACE_AUDITORIAS,
    # 10-12-2026 (PENDIENTE 62, tras fusionar PENDIENTE 37): copia de lo hecho sin conexión por el auditor externo;
    # mismo token + sesión del código, alcance de la auditoría (auditoria_del_alcance) y límite por IP.
    ("POST", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/sin-conexion/copias"): _ENLACE_AUDITORIAS,
    ("POST", "/api/v1/auditorias/externo/{token}/auditorias/{auditoria_id}/sin-conexion/copias/{copia_id}/ficheros"): _ENLACE_AUDITORIAS,
    # El chat IA del portal ya NO está aquí: desde la auditoría 2026-08 §6 exige
    # Depends(get_current_portal_client) y tiene rate limit, así que lo cubre el
    # camino normal de este test.
}


# Los WebSocket no llevan métodos HTTP y autentican por ticket al hacer el handshake.
PUBLIC_WEBSOCKETS = frozenset({
    "/api/v1/ws/notifications",
    "/api/v1/ws/doc/{doc_id}",
    # 23-11-2026 («Mi cuaderno», migración 202): edición simultánea de una página;
    # ticket o token al abrir, `cuaderno.usar` y permiso en la página (4003 si no).
    "/api/v1/ws/notebook/{page_id}",
    "/api/v1/ws/portal-notifications",
    "/api/v1/collaboration/ws",
    "/api/v1/bi/collaboration/dashboards/{dashboard_key}/updates",
    "/api/v1/bi/intelligence/realtime/stream",
})


def _dependency_names(dependant, seen=None) -> set[str]:
    """Nombres de todas las dependencias del árbol, recursivamente."""
    if seen is None:
        seen = set()
    names: set[str] = set()
    call = getattr(dependant, "call", None)
    if call is not None:
        names.add(getattr(call, "__name__", ""))
    for sub in getattr(dependant, "dependencies", []) or []:
        if id(sub) in seen:
            continue
        seen.add(id(sub))
        names |= _dependency_names(sub, seen)
    return names


def _api_routes():
    for route in app.routes:
        path = getattr(route, "path", "")
        if not path.startswith("/api/"):
            continue
        if getattr(route, "dependant", None) is None:
            continue
        yield route, path, sorted(getattr(route, "methods", []) or [])


def test_every_api_route_declares_auth_as_dependency_or_is_explicitly_public() -> None:
    offenders: list[str] = []

    for route, path, methods in _api_routes():
        names = _dependency_names(route.dependant)
        if names & AUTH_DEPENDENCY_NAMES:
            continue
        if not methods:  # WebSocket
            if path not in PUBLIC_WEBSOCKETS:
                offenders.append(f"WS {path}")
            continue
        for method in methods:
            if method in ("HEAD",):
                continue
            if (method, path) not in PUBLIC_ROUTES:
                offenders.append(f"{method} {path}")

    assert not offenders, (
        "Rutas sin dependencia de autenticación y sin entrada en PUBLIC_ROUTES.\n"
        "Si la ruta autentica dentro del handler, conviértela en dependencia "
        "(ver get_current_portal_client). Si es pública de verdad, añádela a "
        "PUBLIC_ROUTES con su motivo.\n  - " + "\n  - ".join(sorted(offenders))
    )


def test_public_allowlist_has_no_stale_entries() -> None:
    """Impide que el allowlist acumule rutas que ya no existen o que ya autentican.

    Sin esto el allowlist se convierte en un cajón de sastre que va tapando rutas
    reales a medida que se renombran paths.
    """
    live: set[tuple[str, str]] = set()
    for route, path, methods in _api_routes():
        names = _dependency_names(route.dependant)
        if names & AUTH_DEPENDENCY_NAMES:
            continue
        for method in methods:
            live.add((method, path))

    stale = sorted(f"{m} {p}" for (m, p) in PUBLIC_ROUTES if (m, p) not in live)
    assert not stale, (
        "Entradas de PUBLIC_ROUTES que ya no corresponden a una ruta sin auth "
        "(renombrada, eliminada, o ya protegida). Bórralas:\n  - " + "\n  - ".join(stale)
    )
