"""Per-organization integration credential storage with field-level encryption.

This service is the storage half of Phase 2 of the env → UI migration (see
docs/CONFIG_MIGRATION_INVENTORY.md). It exposes a declarative provider
registry: each provider lists the keys it owns and which ones are secret.
Secret values are encrypted with :func:`app.core.encryption.encrypt_value`
before persistence; reads expose a ``masked=True`` flag instead of the
plaintext so the UI can show "•••• set" without ever revealing the secret
again.

Consumers should call ``get_credential(db, provider, key, org_id)`` (or its
batch sibling ``get_provider_config``) and treat the result as the source of
truth: if the DB row is missing the helper falls back to the legacy env
variable so we can migrate provider-by-provider without breaking anything.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import settings as _env_settings
from app.core.encryption import decrypt_value, encrypt_value
from app.models.settings import IntegrationCredential
from app.core.codigos_de_error import ErrorConCodigo

logger = logging.getLogger("contecflow.integrations")

_CACHE_TTL_SECONDS = 60.0
_cache: dict[tuple[str, str, Optional[str]], tuple[float, Optional[str]]] = {}
_cache_lock = threading.Lock()


# ── Provider registry ─────────────────────────────────────────────────────────
# Each provider lists its fields as (key, type, secret?, label, env_fallback).
# ``env_fallback`` is the name of the corresponding setting in app.core.config —
# used to keep behaviour identical until a DB row exists. ``type`` is one of
# "str" | "int" | "bool" — drives UI input rendering and validation.

ProviderField = tuple[str, str, bool, str, Optional[str]]

PROVIDER_REGISTRY: dict[str, dict[str, Any]] = {
    "smtp": {
        "label": "SMTP (outbound email)",
        "fields": [
            ("host",     "str",  False, "Host",        "SMTP_HOST"),
            ("port",     "int",  False, "Port",        "SMTP_PORT"),
            ("user",     "str",  False, "User",        "SMTP_USER"),
            ("password", "str",  True,  "Password",    "SMTP_PASS"),
            ("from",     "str",  False, "From address","SMTP_FROM"),
        ],
    },
    "sd_mailbox": {
        "label": "Service Desk mailbox (inbound email)",
        "fields": [
            ("protocol", "str",  False, "Protocol: imap or graph", None),
            ("host",     "str",  False, "IMAP host",               None),
            ("port",     "int",  False, "IMAP port (993)",         None),
            ("user",     "str",  False, "IMAP user",               None),
            ("password", "str",  True,  "IMAP password",           None),
            ("folder",   "str",  False, "Folder (INBOX)",          None),
            ("mailbox",  "str",  False, "Microsoft 365 mailbox (graph)", None),
        ],
    },
    "monitoring": {
        "label": "Monitoring alerts (inbound)",
        "fields": [
            ("ingest_token", "str", True, "Ingest token (X-Contecflow-Event-Token)", None),
        ],
    },
    "aws_s3": {
        "label": "AWS S3 (documents)",
        "fields": [
            ("bucket",     "str", False, "Bucket",     "AWS_S3_BUCKET"),
            ("region",     "str", False, "Region",     "AWS_REGION"),
            ("access_key", "str", True,  "Access key", "AWS_ACCESS_KEY"),
            ("secret_key", "str", True,  "Secret key", "AWS_SECRET_KEY"),
        ],
    },
    # PENDIENTE 52 (09-12-2026, docs/ALMACENAMIENTO.md): el destino S3 compatible PROPIO de la empresa. Sin respaldo
    # del entorno ni de la fila global (`_SIN_RESPALDO_GLOBAL`): una empresa nunca hereda el bucket de otra ni el de la
    # plataforma por esta vía. Lo lee `app/services/almacen_por_empresa.py`.
    "almacen_empresa": {
        "label": "Own S3-compatible storage",
        "fields": [
            ("bucket",           "str",  False, "Bucket",                       None),
            ("region",           "str",  False, "Region",                       None),
            ("endpoint_url",     "str",  False, "Endpoint URL (empty = AWS)",   None),
            ("force_path_style", "bool", False, "Path-style addressing",        None),
            ("access_key",       "str",  True,  "Access key",                   None),
            ("secret_key",       "str",  True,  "Secret key",                   None),
            ("kms_key_id",       "str",  False, "KMS key (SSE-KMS)",            None),
        ],
    },
    "ms_graph": {
        "label": "Microsoft 365 / Graph",
        "fields": [
            ("tenant_id",         "str", False, "Tenant ID",          "AZURE_TENANT_ID"),
            ("client_id",         "str", False, "Client ID",          "AZURE_CLIENT_ID"),
            ("client_secret",     "str", True,  "Client secret",      "AZURE_CLIENT_SECRET"),
            ("teams_webhook",     "str", True,  "Teams webhook URL",  "TEAMS_WEBHOOK_URL"),
            ("teams_bot_app_id",  "str", False, "Teams bot App ID",   "TEAMS_BOT_APP_ID"),
            ("sharepoint_site_id","str", False, "SharePoint site ID", "SHAREPOINT_SITE_ID"),
        ],
    },
    # D-16 (migración 232): el webhook de Teams de las configuraciones de canal (`slack_configs`
    # con plataforma «teams»). La 232 lo guardó aquí y el registro no lo tenía: leerlo o
    # escribirlo daba «campo desconocido» (01-12-2026). Distinto del de M365 BI (`ms_graph`).
    "microsoft": {
        "label": "Microsoft Teams (channel notifications)",
        "fields": [
            ("teams_webhook", "str", True, "Teams webhook URL", "TEAMS_WEBHOOK_URL"),
        ],
    },
    "slack": {
        "label": "Slack",
        "fields": [
            ("webhook_url",    "str", True, "Webhook URL",    "SLACK_WEBHOOK_URL"),
            ("signing_secret", "str", True, "Signing secret", "SLACK_SIGNING_SECRET"),
            # Canales en tiempo real (17-11-2026): token del bot (xoxb-) de ESA
            # empresa para publicar en hilos y bajar adjuntos. Sin respaldo del entorno.
            ("bot_token",      "str", True, "Bot token (xoxb-): thread replies and files", None),
        ],
    },
    "twilio": {
        "label": "Twilio (SMS / WhatsApp)",
        "fields": [
            ("account_sid", "str", False, "Account SID",  None),
            ("auth_token",  "str", True,  "Auth token",   None),
            ("from_number", "str", False, "From number",  None),
        ],
    },
    # Service desk, mejoras de mercado 16-11-2026: WhatsApp Business (Cloud API
    # de Meta). Sin respaldo del entorno: cada empresa, su numero y sus claves.
    # El numero (`phone_number_id`) dice de que empresa es un mensaje entrante.
    "whatsapp": {
        "label": "WhatsApp Business (Meta Cloud API) — service desk channel",
        "fields": [
            ("phone_number_id", "str", False, "Phone number ID", None),
            ("access_token",    "str", True,  "Access token (system user)", None),
            ("app_secret",      "str", True,  "App secret (verifies X-Hub-Signature-256)", None),
            ("verify_token",    "str", True,  "Webhook verify token", None),
            ("api_version",     "str", False, "Graph API version (v20.0)", None),
            # 17-11-2026: plantilla aprobada para escribir fuera de la ventana de
            # 24 h (dos variables: numero del ticket y texto).
            ("template_name",     "str", False, "Template outside the 24 h window (vars: ticket number, text)", None),
            ("template_language", "str", False, "Template language code (es, en_US...)", None),
        ],
    },
    # Traduccion en tiempo real (16-11-2026). Sin respaldo del entorno ni de la
    # fila global: cada empresa traduce SOLO con sus claves
    # (`app.services.traduccion.proveedores.credenciales_de_la_empresa`).
    "deepl": {
        "label": "DeepL (translation)",
        "fields": [
            ("api_key",  "str", True,  "API key (a key ending in :fx is a Free key)", None),
            ("base_url", "str", False, "API URL (empty: the one of the key's plan)", None),
        ],
    },
    "azure_translator": {
        "label": "Azure AI Translator (translation)",
        "fields": [
            ("api_key",  "str", True,  "Resource key", None),
            ("region",   "str", False, "Resource region (empty for a global resource)", None),
            ("endpoint", "str", False, "Endpoint (empty: the global Translator endpoint)", None),
        ],
    },
    "stripe": {
        "label": "Stripe (payments)",
        "fields": [
            ("publishable_key", "str", False, "Publishable key", "STRIPE_PUBLISHABLE_KEY"),
            ("secret_key",      "str", True,  "Secret key",      "STRIPE_SECRET_KEY"),
            ("webhook_secret",  "str", True,  "Webhook secret",  "STRIPE_WEBHOOK_SECRET"),
        ],
    },
    "docusign": {
        "label": "DocuSign (e-signature)",
        "fields": [
            ("integration_key", "str", True,  "Integration key", "DOCUSIGN_INTEGRATION_KEY"),
            ("secret_key",      "str", True,  "Secret key",      "DOCUSIGN_SECRET_KEY"),
            ("account_id",      "str", False, "Account ID",      "DOCUSIGN_ACCOUNT_ID"),
            ("base_url",        "str", False, "Base URL",        "DOCUSIGN_BASE_URL"),
        ],
    },
    "adobe_sign": {
        "label": "Adobe Sign (e-signature)",
        "fields": [
            ("client_id",     "str", False, "Client ID",     "ADOBE_SIGN_CLIENT_ID"),
            ("client_secret", "str", True,  "Client secret", "ADOBE_SIGN_CLIENT_SECRET"),
            ("base_url",      "str", False, "Base URL",      "ADOBE_SIGN_BASE_URL"),
        ],
    },
    "ai_providers": {
        "label": "AI provider keys",
        "fields": [
            ("anthropic_api_key", "str", True, "Anthropic API key", "ANTHROPIC_API_KEY"),
            ("openai_api_key",    "str", True, "OpenAI API key",    "OPENAI_API_KEY"),
            ("azure_speech_key",  "str", True, "Azure Speech key",  "AZURE_SPEECH_KEY"),
            ("google_stt_api_key","str", True, "Google STT API key","GOOGLE_STT_API_KEY"),
        ],
    },
    "webhooks": {
        "label": "Inbound webhooks (signing secrets)",
        "fields": [
            ("webhook_secret",      "str", True, "Outbound webhook signing secret",  "WEBHOOK_SECRET"),
            ("inbound_email_secret","str", True, "Inbound email relay secret",       "INBOUND_EMAIL_SECRET"),
            ("github_secret",       "str", True, "GitHub webhook secret",            "GITHUB_WEBHOOK_SECRET"),
            ("gitlab_secret",       "str", True, "GitLab webhook secret",            "GITLAB_WEBHOOK_SECRET"),
            ("scim_bearer_token",   "str", True, "SCIM bearer token",                "SCIM_BEARER_TOKEN"),
        ],
    },
    "open_exchange_rates": {
        "label": "OpenExchangeRates (currency)",
        "fields": [
            ("app_id", "str", True, "App ID", "OPEN_EXCHANGE_RATES_APP_ID"),
        ],
    },
    # Licencias y hardware — fase 2: uso real (16-11-2026). Fuentes de uso de
    # licencias y equipos (`app/services/alm_uso/`). Sin respaldo del entorno ni
    # de la fila global: cada empresa lee SOLO con sus credenciales
    # (`alm_uso.conexiones.credenciales`). Intune usa las de Microsoft 365.
    "alm_m365": {
        "label": "Licence usage — Microsoft 365 / Entra ID / Intune (Graph, application permissions)",
        "fields": [
            ("tenant_id",     "str", False, "Directory (tenant) ID", None),
            ("client_id",     "str", False, "Application (client) ID", None),
            ("client_secret", "str", True,  "Client secret", None),
        ],
    },
    "alm_google": {
        "label": "Licence usage — Google Workspace (service account with domain-wide delegation)",
        "fields": [
            ("service_account_json", "str", True,  "Service account key (JSON)", None),
            ("admin_email",          "str", False, "Admin to impersonate", None),
            ("customer_id",          "str", False, "Customer ID (my_customer)", None),
        ],
    },
    "alm_okta": {
        "label": "Licence usage — Okta (read-only API token)",
        "fields": [
            ("base_url",  "str", False, "Org URL (https://<org>.okta.com)", None),
            ("api_token", "str", True,  "API token", None),
        ],
    },
    "alm_jamf": {
        "label": "Licence usage — Jamf Pro (API client)",
        "fields": [
            ("base_url",      "str", False, "Jamf Pro URL", None),
            ("client_id",     "str", False, "Client ID", None),
            ("client_secret", "str", True,  "Client secret", None),
        ],
    },
    # «Del ticket al PR» (23-11-2026, docs/integraciones/TICKET_A_PR.md): credenciales Git de la
    # empresa para abrir PR. Nunca llegan al contenedor del agente. Sin respaldo global.
    "ticket_pr": {
        "label": "Ticket to PR — Git (GitHub App / GitLab project token)",
        "fields": [
            ("github_app_id",          "str", False, "GitHub App ID", None),
            ("github_installation_id", "str", False, "GitHub App installation ID", None),
            ("github_private_key",     "str", True,  "GitHub App private key (PEM)", None),
            ("github_api_url",         "str", False, "GitHub API URL (https://api.github.com)", None),
            ("gitlab_base_url",        "str", False, "GitLab URL (https://gitlab.com)", None),
            ("gitlab_token",           "str", True,  "GitLab project access token (Developer, api)", None),
        ],
    },
    # PENDIENTE 51 (09-12-2026, docs/portal/CHAT_DEL_PORTAL.md §12.1): egress de LiveKit de la empresa para grabar
    # en el servidor las llamadas del portal con consentimiento, y el S3 intermedio donde deja el fichero. Sin
    # respaldo de la fila global; la pareja de la API cae al LiveKit de la plataforma (donde están las salas).
    "livekit_egress": {
        "label": "Portal call recording — LiveKit egress (API, webhook signing and staging S3)",
        "fields": [
            ("api_url",             "str",  False, "LiveKit API URL (https://…; empty: LIVEKIT_URL)", None),
            ("api_key",             "str",  False, "LiveKit API key (also signs the webhooks)", "LIVEKIT_API_KEY"),
            ("api_secret",          "str",  True,  "LiveKit API secret", "LIVEKIT_API_SECRET"),
            ("s3_bucket",           "str",  False, "Staging S3 bucket", None),
            ("s3_region",           "str",  False, "Staging S3 region", None),
            ("s3_endpoint",         "str",  False, "Staging S3 endpoint (empty: AWS)", None),
            ("s3_access_key",       "str",  True,  "Staging S3 access key", None),
            ("s3_secret_key",       "str",  True,  "Staging S3 secret key", None),
            ("s3_prefix",           "str",  False, "Staging S3 key prefix", None),
            ("s3_force_path_style", "bool", False, "Staging S3 path-style addressing", None),
        ],
    },
}


def _field_spec(provider: str, key: str) -> Optional[ProviderField]:
    spec = PROVIDER_REGISTRY.get(provider)
    if spec is None:
        return None
    return next((f for f in spec["fields"] if f[0] == key), None)


def es_campo_secreto(provider: str, key: str) -> bool:
    """Si `provider.key` es un secreto: lo dice el registro; fuera del registro, sí (lado seguro)."""
    field = _field_spec(provider, key)
    return True if field is None else bool(field[2])


def _invalidar_al_confirmar(db: Session, provider: str) -> None:
    """Caché local ya; la de los demás procesos, cuando quien llama confirme."""
    from sqlalchemy import event
    _invalidate_cache_local(provider)

    def _tras_confirmar(_sesion) -> None:
        invalidate_cache(provider)

    event.listen(db, "after_commit", _tras_confirmar, once=True)


def _coerce(value: str, type_: str) -> Any:
    if value is None or value == "":
        return None
    if type_ == "int":
        return int(value)
    if type_ == "bool":
        return str(value).strip().lower() in {"1", "true", "yes", "on", "y"}
    return value


def _env_value(env_name: Optional[str]) -> Any:
    if not env_name:
        return None
    return getattr(_env_settings, env_name, None)


def _invalidate_cache_local(provider: Optional[str] = None) -> None:
    """In-process only. Called by the pub/sub subscriber after a remote write."""
    with _cache_lock:
        if provider is None:
            _cache.clear()
            return
        for ck in list(_cache.keys()):
            if ck[0] == provider:
                _cache.pop(ck, None)


def invalidate_cache(provider: Optional[str] = None) -> None:
    """Drop cache entries locally AND broadcast to other workers via Redis pub/sub."""
    _invalidate_cache_local(provider)
    try:
        from app.core.settings_pubsub import publish_invalidation
        publish_invalidation("integration", provider)
    except Exception:
        logger.debug("invalidate_cache: fallo best-effort ignorado", exc_info=True)


#: M93 (auditoría 22-11-2026): proveedores que el propio registro declara «sin
#: respaldo de la fila global» (cada empresa usa SOLO sus credenciales:
#: traducción y uso de licencias). `_read_row` caía igualmente a la fila global
#: y una empresa podía usar las claves (y el gasto) de la plataforma.
#: 29-11-2026 (revisión multitenant): también el buzón del Service Desk. Campo a campo,
#: una empresa que guardara solo `protocol = imap` heredaba host, usuario y contraseña
#: del buzón GLOBAL, lo leía y convertía sus correos en tickets suyos.
_SIN_RESPALDO_GLOBAL = ("deepl", "azure_translator", "ticket_pr", "sd_mailbox", "livekit_egress", "almacen_empresa")
_PREFIJOS_SIN_RESPALDO = ("alm_",)


def _sin_respaldo_global(provider: str) -> bool:
    return provider in _SIN_RESPALDO_GLOBAL or provider.startswith(_PREFIJOS_SIN_RESPALDO)


def _read_row(db: Session, provider: str, key: str, org_id: Optional[str]) -> Optional[IntegrationCredential]:
    q = db.query(IntegrationCredential).filter(
        IntegrationCredential.provider == provider,
        IntegrationCredential.key == key,
        IntegrationCredential.conexion_id.is_(None),   # D-16: las de una conexión van aparte
    )
    if org_id is None:
        return q.filter(IntegrationCredential.organization_id.is_(None)).first()
    row = q.filter(IntegrationCredential.organization_id == org_id).first()
    if row is not None or _sin_respaldo_global(provider):
        return row
    return q.filter(IntegrationCredential.organization_id.is_(None)).first()


def _resolve_value(row: Optional[IntegrationCredential], field: ProviderField) -> Any:
    _, type_, is_secret, _, env_name = field
    if row is not None:
        raw = decrypt_value(row.value_encrypted) if is_secret else row.value
        if raw is not None and raw != "":
            return _coerce(raw, type_)
    return _env_value(env_name)


def get_credential(db: Session, provider: str, key: str, org_id: Optional[str] = None) -> Any:
    """Return the effective value (DB row → env fallback). Cached per (provider,key,org)."""
    field = _field_spec(provider, key)
    if field is None:
        raise ErrorConCodigo("integracion_campo_desconocido", detail=f"unknown integration field: {provider}.{key}", proveedor=provider, campo=key)

    ck = (provider, key, org_id)
    now = time.time()
    with _cache_lock:
        entry = _cache.get(ck)
        if entry is not None and entry[0] > now:
            return entry[1]

    row = _read_row(db, provider, key, org_id)
    value = _resolve_value(row, field)
    with _cache_lock:
        _cache[ck] = (now + _CACHE_TTL_SECONDS, value)
    return value


def secreto_propio_de_la_organizacion(
    db: Session, provider: str, key: str, setting_key: str, org_id: Optional[str],
) -> Optional[str]:
    """El secreto declarado por ESA organizacion, sin caer al global ni al entorno.

    Segunda auditoria 2026-11 (#8, #9): los webhooks entrantes (Slack, Twilio)
    verifican con el secreto de la organizacion destinataria. Primero la
    credencial cifrada `provider.key`; si no, y solo si el campo NO es secreto
    (D-16, migración 258), el ajuste de ejecucion `setting_key` de esa
    organizacion. `None` si no tiene propio: quien llama
    usa entonces el global. Sin cache: se lee una vez por peticion entrante y un
    secreto rotado tiene que valer al instante.
    """
    if not org_id:
        return None
    from app.db.session import sin_filtro_de_tenant
    from app.models.settings import AppSetting

    with sin_filtro_de_tenant(db):
        fila = db.query(IntegrationCredential).filter(
            IntegrationCredential.provider == provider,
            IntegrationCredential.key == key,
            IntegrationCredential.conexion_id.is_(None),   # D-16
            IntegrationCredential.organization_id == org_id,
        ).first()
        if fila is not None:
            valor = decrypt_value(fila.value_encrypted) if fila.value_encrypted else fila.value
            if valor:
                return str(valor)
        # D-16 resto completo (01-12-2026, migración 258): un SECRETO ya no se lee de un ajuste
        # (`app_settings`, en claro); la migración pasó los que había a la credencial. Lo no
        # secreto (id de tenant, sitio de SharePoint...) sigue pudiendo venir de su ajuste.
        if es_campo_secreto(provider, key):
            return None
        ajuste = db.query(AppSetting).filter(
            AppSetting.key == setting_key, AppSetting.organization_id == org_id,
        ).first()
    return (ajuste.value or None) if ajuste is not None else None


def valor_guardado(db: Session, provider: str, key: str, org_id: Optional[str]) -> Optional[str]:
    """Lo guardado en la base (la fila de la empresa o, si el proveedor lo admite, la global), en claro.

    Sin el respaldo del entorno ni caché: para quien pone su propio respaldo (e-firma, D-16).
    """
    if _field_spec(provider, key) is None:
        raise ErrorConCodigo("integracion_campo_desconocido", detail=f"unknown integration field: {provider}.{key}", proveedor=provider, campo=key)
    def _de(fila):
        if fila is None:
            return None
        valor = decrypt_value(fila.value_encrypted) if fila.value_encrypted else fila.value
        return str(valor) if valor else None

    valor = _de(_read_row(db, provider, key, org_id))
    if not valor and org_id and not _sin_respaldo_global(provider):
        valor = _de(_read_row(db, provider, key, None))   # la propia vacía no cuenta: la global
    return valor


def get_provider_config(db: Session, provider: str, org_id: Optional[str] = None) -> dict[str, Any]:
    """Bulk-load every key of a provider as ``{key: value}``."""
    spec = PROVIDER_REGISTRY.get(provider)
    if spec is None:
        raise ErrorConCodigo("proveedor_no_soportado", detail=f"unknown provider: {provider}", proveedor=provider)
    return {f[0]: get_credential(db, provider, f[0], org_id) for f in spec["fields"]}


# ── Read for UI: never returns secrets in plaintext ──────────────────────────

def describe_provider(db: Session, provider: str, org_id: Optional[str] = None) -> dict[str, Any]:
    spec = PROVIDER_REGISTRY.get(provider)
    if spec is None:
        raise ErrorConCodigo("proveedor_no_soportado", detail=f"unknown provider: {provider}", proveedor=provider)

    items: list[dict[str, Any]] = []
    for key, type_, is_secret, label, env_name in spec["fields"]:
        row = _read_row(db, provider, key, org_id)
        has_db_value = row is not None and (
            (row.value_encrypted not in (None, "")) if is_secret else (row.value not in (None, ""))
        )
        env_val = _env_value(env_name)
        items.append({
            "key": key,
            "type": type_,
            "label": label,
            "is_secret": is_secret,
            # Never echo a secret back. For non-secret fields show the value so
            # the admin can see what's configured.
            "value": (None if is_secret else (_coerce(row.value, type_) if has_db_value else env_val)),
            "configured": bool(has_db_value or (env_val is not None and env_val != "")),
            "source": "db" if has_db_value else ("env" if (env_val is not None and env_val != "") else "unset"),
        })
    return {"provider": provider, "label": spec["label"], "items": items}


def list_providers() -> list[dict[str, Any]]:
    return [{"provider": p, "label": spec["label"]} for p, spec in PROVIDER_REGISTRY.items()]


# ── Write ────────────────────────────────────────────────────────────────────

def _cifrar(db: Session, org_id: Optional[str], value: str) -> str:
    """PENDIENTE 54: con la clave de la empresa (sobre del KMS) si la tiene; si no, `encrypt_value`."""
    from app.services.cifrado import cifrar_secreto
    return cifrar_secreto(db, org_id, value)


def _upsert_credential(
    db: Session,
    provider: str,
    key: str,
    value: Optional[str],
    org_id: Optional[str],
    updated_by: Optional[str],
) -> IntegrationCredential:
    field = _field_spec(provider, key)
    if field is None:
        raise ErrorConCodigo("integracion_campo_desconocido", detail=f"unknown integration field: {provider}.{key}", proveedor=provider, campo=key)
    _, type_, is_secret, _, _ = field

    # Validate type by attempting a coercion (raises ValueError on bad input).
    if value not in (None, ""):
        try:
            _coerce(value, type_)
        except (TypeError, ValueError) as exc:
            raise ErrorConCodigo("integracion_valor_no_valido", detail=f"invalid value for {provider}.{key} (expected {type_}): {exc}", proveedor=provider, campo=key, esperado=type_) from exc

    row = (
        db.query(IntegrationCredential)
        .filter(
            IntegrationCredential.provider == provider,
            IntegrationCredential.key == key,
            IntegrationCredential.conexion_id.is_(None),   # D-16
            IntegrationCredential.organization_id == org_id if org_id is not None
            else IntegrationCredential.organization_id.is_(None),
        )
        .first()
    )

    is_blank = value is None or value == ""

    if row is None:
        if is_blank:
            return None  # nothing to write — admin cleared an already-empty field
        row = IntegrationCredential(
            provider=provider,
            key=key,
            organization_id=org_id,
            is_secret=is_secret,
            updated_by=updated_by,
        )
        if is_secret:
            row.value_encrypted = _cifrar(db, org_id, value)
        else:
            row.value = value
        if org_id is None:
            # 01-12-2026: `org_id=None` es la credencial GLOBAL del despliegue. Sin declararlo,
            # el sellado del flush le ponía la empresa de la sesión (o la de la ficha del
            # superadmin) y la «global» acababa siendo de una empresa.
            from app.services.acceso_de_superadmin import fila_de_plataforma
            with fila_de_plataforma(db):
                db.add(row)
                db.flush()
            return row
        db.add(row)
    else:
        if is_blank:
            # Blank → admin wants to reset and fall back to env.
            db.delete(row)
            db.flush()   # M93: confirma `set_credential` con su auditoría
            return None
        if is_secret:
            row.value_encrypted = _cifrar(db, org_id, value)
            row.value = None
        else:
            row.value = value
            row.value_encrypted = None
        row.is_secret = is_secret
        row.updated_by = updated_by

    db.flush()   # M93: la confirmación la hace `set_credential` junto con su auditoría
    return row


def _numero_validado(provider: str, key: str, value) -> str:
    # Incidencia 10 de usuarios (23-11-2026): un número que no lo es se guardaba
    # tal cual y `_coerce` reventaba después al leerlo (prueba y lectura del
    # buzón con 500). Se valida al guardar, con código traducible.
    try:
        numero = int(str(value).strip())
    except ValueError:
        raise ErrorConCodigo("integracion_valor_no_numerico", proveedor=provider, campo=key) from None
    if key == "port" and not 1 <= numero <= 65535:
        raise ErrorConCodigo("integracion_puerto_no_valido", proveedor=provider, campo=key)
    return str(numero)


def _exigir_destino_permitido(provider: str, key: str, value) -> None:
    """23-11-2026 (02 M94): los campos de destino (`*url*`, `host`) se validan al
    guardar con el guardia SSRF central; la llamada lo vuelve a comprobar con
    la IP conectada. Un host interno legítimo va en OUTBOUND_PRIVATE_HOSTS_ALLOWED."""
    if "url" not in key.lower() and key.lower() != "host":
        return
    from app.core.outbound_url import validar_host_saliente, validate_outbound_url
    if key.lower() == "host":
        validar_host_saliente(str(value), field=f"{provider}.{key}")
    else:
        validate_outbound_url(str(value).strip(), field=f"{provider}.{key}")


def _valor_validado(provider: str, key: str, type_: str, value):
    if value in (None, ""):
        return value
    if type_ == "int":
        value = _numero_validado(provider, key, value)
    if provider == "sd_mailbox" and key == "protocol":
        value = str(value).strip().lower()
        if value not in ("imap", "graph"):
            raise ErrorConCodigo("buzon_protocolo_no_valido", valor=value[:20])
    _exigir_destino_permitido(provider, key, value)
    return value


def _crudo_de(fila, is_secret: bool) -> Optional[str]:
    """El valor tal como está guardado (cifrado si es secreto), o None sin fila."""
    if fila is None:
        return None
    return fila.value_encrypted if is_secret else fila.value


def _confirmar_o_aplazar(db: Session, provider: str, row, confirmar: bool) -> None:
    if not confirmar:
        _invalidar_al_confirmar(db, provider)
        return
    db.commit()
    invalidate_cache(provider)   # después del commit: nadie relee el valor viejo
    if row is not None and row.id is not None:
        db.refresh(row)


def set_credential(
    db: Session,
    provider: str,
    key: str,
    value: Optional[str],
    org_id: Optional[str],
    updated_by: Optional[str] = None,
    *,
    actor_ip: Optional[str] = None,
    actor_ua: Optional[str] = None,
    confirmar: bool = True,
) -> dict[str, Any]:
    """Guarda la credencial con su auditoría.

    `confirmar=False` (D-16 resto, 01-12-2026): no confirma; la caché se invalida cuando
    confirme quien llama (para guardar varias credenciales y otros ajustes en una sola
    transacción, como la pantalla de e-firma).
    """
    field = _field_spec(provider, key)
    if field is None:
        raise ErrorConCodigo("integracion_campo_desconocido", detail=f"unknown integration field: {provider}.{key}", proveedor=provider, campo=key)
    _, type_, is_secret, _, _ = field

    value = _valor_validado(provider, key, type_, value)

    # 29-11-2026 (multitenant §6.1): el número de WhatsApp o de Twilio que enruta
    # mensajes hacia una empresa no puede declararlo otra (409 `identificador_ya_reclamado`).
    from app.services.identificadores_reclamables import comprobar_credencial
    comprobar_credencial(db, provider, key, value, org_id)

    # Capture old value pre-write (raw — encrypted form for secrets).
    pre_row = _read_row(db, provider, key, org_id)
    old_raw = _crudo_de(pre_row, is_secret)

    row = _upsert_credential(db, provider, key, value, org_id, updated_by)

    # Persistent audit log. For secrets we pass the ENCRYPTED ciphertext to
    # record_change as the "raw" — the audit service hashes it (sha256), so
    # the plaintext never reaches the audit table either.
    new_raw = _crudo_de(row, is_secret)

    logger.info(
        "integration_credential_changed provider=%s key=%s org=%s by=%s reset=%s secret=%s",
        provider, key, org_id, updated_by, row is None, is_secret,
    )

    # M93 (auditoría 22-11-2026): el cambio y su auditoría van en la MISMA
    # transacción (antes la auditoría se escribía después del commit y, si
    # fallaba, se tragaba: un cambio de credencial sin rastro).
    from app.services.settings_audit_service import record_change
    record_change(
        db,
        scope="integration",
        provider=provider,
        key=key,
        is_secret=is_secret,
        old_value=old_raw,
        new_value=new_raw,
        actor_id=updated_by,
        actor_ip=actor_ip,
        actor_ua=actor_ua,
        organization_id=org_id,
        en_la_transaccion=True,
    )
    _confirmar_o_aplazar(db, provider, row, confirmar)

    if row is None:
        return {"provider": provider, "key": key, "configured": False, "source": "unset"}
    return {
        "provider": provider,
        "key": key,
        "configured": True,
        "source": "db",
        "is_secret": is_secret,
    }


# ── Secretos de una conexión (D-16 resto, 01-12-2026, migración 253) ─────────
#
# Las integraciones que admiten VARIAS conexiones por empresa (cada fila de su tabla es una
# conexión: `integration_configs`, `sd_jira_configs`, `collaboration_integrations`,
# `integration_instances`, `sw_config`) guardan aquí sus secretos, con `conexion_id` = el id de
# la fila. Mismo cifrado (`encrypt_value`), misma rotación de clave (la de `value_encrypted`) y
# misma auditoría (`record_change`, scope «integration», dentro de la transacción de quien
# llama) que las credenciales de la empresa. Las filas de conexión no salen en el formulario de
# credenciales (`describe_provider` solo lee las de `conexion_id` NULL) ni sirven de respaldo.

#: Proveedores de las conexiones (no están en `PROVIDER_REGISTRY`: no tienen formulario propio).
CONEXION_INTEGRACION = "conexion.integracion"        # integration_configs (GitHub, calendario, contabilidad…)
CONEXION_JIRA = "conexion.jira"                      # sd_jira_configs
CONEXION_COLABORACION = "conexion.colaboracion"      # collaboration_integrations (OAuth del chat)
CONEXION_MARKETPLACE = "conexion.marketplace"        # integration_instances (configuración cifrada entera)
CONEXION_CMDB_SOFTWARE = "conexion.cmdb_software"    # sw_config (NVD y GHSA)
# D-16 resto completo (01-12-2026, migración 258): los últimos secretos que vivían fuera.
CONEXION_IA = "conexion.ia"                          # ai_providers.api_key -> `api_key`
CONEXION_SSO = "conexion.sso"                        # sso_configs.oidc_client_secret -> `oidc_client_secret`
CONEXION_WEBHOOK = "conexion.webhook"                # webhooks.secret (firma de los salientes) -> `secret`
CONEXION_CMDB_DISCOVERY = "conexion.cmdb_discovery"  # cmdb_discovery_providers.config_json -> `config` (JSON entero)
# Blobs JSON de `app_settings` con secretos anidados: `conexion_id` = id de la fila del ajuste.
AJUSTE_BI_ETL = "ajuste.bi_etl"                      # `bi.phase2.connector_configs` -> `<conector>.<campo>`
AJUSTE_BI_O365 = "ajuste.bi_o365"                    # `bi.o365.config` -> `client_secret`
AJUSTE_REUNIONES = "ajuste.reuniones"                # `reuniones.config` -> `<bloque>.<campo>`
PROVEEDORES_DE_CONEXION = (CONEXION_INTEGRACION, CONEXION_JIRA, CONEXION_COLABORACION, CONEXION_MARKETPLACE,
                           CONEXION_CMDB_SOFTWARE, CONEXION_IA, CONEXION_SSO, CONEXION_WEBHOOK,
                           CONEXION_CMDB_DISCOVERY, AJUSTE_BI_ETL, AJUSTE_BI_O365, AJUSTE_REUNIONES)

#: Qué tabla es cada proveedor de conexión (para el oyente que borra los secretos de una fila
#: borrada, `app/db/secretos_de_conexiones.py`, y para la documentación).
TABLA_DE_CADA_PROVEEDOR = {
    CONEXION_INTEGRACION: "integration_configs", CONEXION_JIRA: "sd_jira_configs",
    CONEXION_COLABORACION: "collaboration_integrations", CONEXION_MARKETPLACE: "integration_instances",
    CONEXION_CMDB_SOFTWARE: "sw_config", CONEXION_IA: "ai_providers", CONEXION_SSO: "sso_configs",
    CONEXION_WEBHOOK: "webhooks", CONEXION_CMDB_DISCOVERY: "cmdb_discovery_providers",
    AJUSTE_BI_ETL: "app_settings", AJUSTE_BI_O365: "app_settings", AJUSTE_REUNIONES: "app_settings",
}


def _fila_de_conexion(db: Session, proveedor: str, conexion_id: str, clave: str) -> Optional[IntegrationCredential]:
    from app.db.session import sin_filtro_de_tenant
    # Por `conexion_id` (el id de la fila de la conexión, único): no hace falta la empresa y así
    # lo leen también los trabajos de fondo y los webhooks, que corren sin empresa publicada.
    with sin_filtro_de_tenant(db):
        return (db.query(IntegrationCredential)
                .filter(IntegrationCredential.provider == proveedor,
                        IntegrationCredential.conexion_id == conexion_id,
                        IntegrationCredential.key == clave)
                .first())


def secreto_de_conexion(db: Session, proveedor: str, conexion_id: Optional[str], clave: str) -> Optional[str]:
    """El secreto `clave` de la conexión, descifrado (None si no hay)."""
    if not conexion_id:
        return None
    fila = _fila_de_conexion(db, proveedor, conexion_id, clave)
    if fila is None or not fila.value_encrypted:
        return None
    return decrypt_value(fila.value_encrypted)


def secretos_de_conexion(db: Session, proveedor: str, conexion_id: Optional[str]) -> dict[str, str]:
    """Todos los secretos de la conexión, `{clave: valor}` descifrados."""
    if not conexion_id:
        return {}
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        filas = (db.query(IntegrationCredential)
                 .filter(IntegrationCredential.provider == proveedor,
                         IntegrationCredential.conexion_id == conexion_id).all())
    salida = {}
    for f in filas:
        valor = decrypt_value(f.value_encrypted) if f.value_encrypted else None
        if valor is not None:
            salida[f.key] = valor
    return salida


def tiene_secreto_de_conexion(db: Session, proveedor: str, conexion_id: Optional[str], clave: str) -> bool:
    if not conexion_id:
        return False
    fila = _fila_de_conexion(db, proveedor, conexion_id, clave)
    return bool(fila is not None and fila.value_encrypted)


def guardar_secreto_de_conexion(db: Session, *, proveedor: str, conexion_id: str, clave: str, valor: Optional[str],
                                organization_id: Optional[str], actor_id: Optional[str] = None) -> None:
    """Guarda (o borra, con valor vacío) el secreto de la conexión, con su auditoría. No confirma."""
    if proveedor not in PROVEEDORES_DE_CONEXION:
        raise ErrorConCodigo("proveedor_no_soportado", detail=f"unknown provider: {proveedor}", proveedor=proveedor)
    fila = _fila_de_conexion(db, proveedor, conexion_id, clave)
    anterior = fila.value_encrypted if fila is not None else None
    if valor in (None, ""):
        if fila is None:
            return
        db.delete(fila)
        nuevo = None
    else:
        nuevo = _cifrar(db, organization_id, str(valor))
        if fila is None:
            fila = IntegrationCredential(provider=proveedor, key=clave, conexion_id=conexion_id,
                                         organization_id=organization_id, is_secret=True, updated_by=actor_id)
            db.add(fila)
        fila.value_encrypted, fila.value, fila.is_secret, fila.updated_by = nuevo, None, True, actor_id
    db.flush()
    from app.services.settings_audit_service import record_change
    record_change(db, scope="integration", provider=proveedor, key=f"{clave}@{conexion_id}", is_secret=True,
                  old_value=anterior, new_value=nuevo, actor_id=actor_id, organization_id=organization_id,
                  en_la_transaccion=True)


def borrar_secretos_de_conexion(db: Session, proveedor: str, conexion_id: Optional[str], *,
                                organization_id: Optional[str], actor_id: Optional[str] = None) -> int:
    """Borra todos los secretos de la conexión (al desactivarla o borrarla), con su auditoría. No confirma."""
    if not conexion_id:
        return 0
    claves = list(secretos_de_conexion(db, proveedor, conexion_id))
    for clave in claves:
        guardar_secreto_de_conexion(db, proveedor=proveedor, conexion_id=conexion_id, clave=clave, valor=None,
                                    organization_id=organization_id, actor_id=actor_id)
    return len(claves)


def mover_secretos_de_conexion(db: Session, proveedor: str, conexion_id: Optional[str],
                               organization_id: Optional[str]) -> int:
    """Los secretos de la conexión pasan a la empresa `organization_id` (la conexión cambió de empresa)."""
    if not conexion_id:
        return 0
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        filas = (db.query(IntegrationCredential)
                 .filter(IntegrationCredential.provider == proveedor,
                         IntegrationCredential.conexion_id == conexion_id).all())
    for f in filas:
        f.organization_id = organization_id
    if filas:
        db.flush()
    return len(filas)


# ── Configuración con secretos de una conexión de `integration_configs` ──────

def _rutas_secretas(valor, prefijo: str = "") -> list[tuple[str, str]]:
    """[(ruta, valor)] de las cadenas con nombre sensible (`secret_utils`), en cualquier nivel."""
    from app.core.secret_utils import _is_sensitive_key
    salida: list[tuple[str, str]] = []
    if isinstance(valor, dict):
        for k, v in valor.items():
            ruta = f"{prefijo}.{k}" if prefijo else str(k)
            if isinstance(v, str) and v and _is_sensitive_key(str(k)):
                salida.append((ruta, v))
            else:
                salida += _rutas_secretas(v, ruta)
    elif isinstance(valor, list):
        for i, v in enumerate(valor):
            salida += _rutas_secretas(v, f"{prefijo}[{i}]")
    return salida


def _sin_secretos(valor):
    """La configuración sin las cadenas sensibles (se quedan en el almacén común)."""
    from app.core.secret_utils import _is_sensitive_key
    if isinstance(valor, dict):
        return {k: _sin_secretos(v) for k, v in valor.items()
                if not (isinstance(v, str) and v and _is_sensitive_key(str(k)))}
    if isinstance(valor, list):
        return [_sin_secretos(v) for v in valor]
    return valor


def _poner(destino, ruta: str, valor) -> None:
    import re
    partes = [p for p in re.split(r"\.|(\[\d+\])", ruta) if p]
    actual = destino
    for i, parte in enumerate(partes):
        ultimo = i == len(partes) - 1
        indice = int(parte[1:-1]) if parte.startswith("[") else None
        if indice is not None:
            if not isinstance(actual, list) or indice >= len(actual):
                return
            if ultimo:
                actual[indice] = valor
            else:
                actual = actual[indice]
        else:
            if not isinstance(actual, dict):
                return
            if ultimo:
                actual[parte] = valor
            else:
                actual = actual.setdefault(parte, {})


def config_de_conexion(db: Session, fila) -> dict:
    """La configuración de una fila de `integration_configs` con sus secretos (del almacén común)."""
    import json
    try:
        cfg = json.loads(fila.config or "{}")
    except (TypeError, ValueError):
        cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    for clave, valor in secretos_de_conexion(db, CONEXION_INTEGRACION, fila.id).items():
        if clave.startswith("config."):
            _poner(cfg, clave[len("config."):], valor)
    return cfg


def guardar_config_de_conexion(db: Session, fila, config: Optional[dict], *, actor_id: Optional[str] = None) -> None:
    """Guarda la configuración: lo no secreto en la fila; cada secreto, en el almacén común. No confirma."""
    import json
    actuales = {k for k in secretos_de_conexion(db, CONEXION_INTEGRACION, fila.id) if k.startswith("config.")}
    nuevos = dict(_rutas_secretas(config or {})) if config else {}
    fila.config = json.dumps(_sin_secretos(config)) if config else None
    for ruta, valor in nuevos.items():
        guardar_secreto_de_conexion(db, proveedor=CONEXION_INTEGRACION, conexion_id=fila.id, clave=f"config.{ruta}",
                                    valor=valor, organization_id=fila.organization_id, actor_id=actor_id)
    for clave in actuales - {f"config.{r}" for r in nuevos}:
        guardar_secreto_de_conexion(db, proveedor=CONEXION_INTEGRACION, conexion_id=fila.id, clave=clave,
                                    valor=None, organization_id=fila.organization_id, actor_id=actor_id)


# ── Secretos internos de la empresa (D-16 resto completo, 01-12-2026, migración 258) ──
#
# Secretos que NO teclea nadie en el formulario de credenciales (los obtiene el propio
# servidor: tokens OAuth de e-firma, secreto del webhook de Jira que se genera al
# registrarlo). Antes eran filas de `app_settings`. Son filas de empresa (`conexion_id`
# NULL) con un proveedor `interno.*` que no está en `PROVIDER_REGISTRY` (no sale en la
# pantalla). Mismo cifrado, rotación y auditoría que el resto. Sin `org_id`, la fila global.

INTERNO_DOCUSIGN = "interno.docusign"        # access_token, refresh_token (antes `esign.docusign_*_token`)
INTERNO_ADOBE_SIGN = "interno.adobe_sign"    # access_token, refresh_token (antes `esign.adobe_sign_*_token`)
INTERNO_JIRA = "interno.jira"                # webhook_secret (antes el ajuste `jira_webhook_secret`)
#: Valores que la migración 258 sacó de `app_settings` o que perdieron frente a otro (conflicto) y
#: que NADIE lee: se conservan cifrados aquí para no perder un dato (clave `<origen>:<nombre>`),
#: con rotación; el deshacer de la migración los devuelve a su sitio.
INTERNO_HEREDADO = "interno.heredado"
PROVEEDORES_INTERNOS = (INTERNO_DOCUSIGN, INTERNO_ADOBE_SIGN, INTERNO_JIRA, INTERNO_HEREDADO)

#: Ajustes de `app_settings` que son secretos de una integración: no se pueden escribir por la API
#: de ajustes (D-16, migración 258: van al almacén común). Los nombres de entorno de los campos
#: secretos del registro, los ajustes de respaldo que leía `secreto_propio_de_la_organizacion`, el
#: secreto del webhook de Jira, el token de Jira heredado y los de e-firma.
AJUSTES_DE_RESPALDO_SECRETOS = {
    "SLACK_BOT_TOKEN": (("slack", "bot_token"),),
    "SLACK_WEBHOOK_URL": (("slack", "webhook_url"),),
    "SLACK_SIGNING_SECRET": (("slack", "signing_secret"),),
    "TEAMS_WEBHOOK_URL": (("microsoft", "teams_webhook"), ("ms_graph", "teams_webhook")),
    "AZURE_CLIENT_SECRET": (("ms_graph", "client_secret"),),
    "TWILIO_AUTH_TOKEN": (("twilio", "auth_token"),),
    "WHATSAPP_ACCESS_TOKEN": (("whatsapp", "access_token"),),
    "WHATSAPP_APP_SECRET": (("whatsapp", "app_secret"),),
    "WHATSAPP_VERIFY_TOKEN": (("whatsapp", "verify_token"),),
    "STRIPE_SECRET_KEY": (("stripe", "secret_key"),),
    "STRIPE_WEBHOOK_SECRET": (("stripe", "webhook_secret"),),
}
_OTROS_AJUSTES_SECRETOS = frozenset({
    "jira_webhook_secret", "jira_api_token",
    "esign.docusign_integration_key", "esign.docusign_secret_key", "esign.docusign_access_token",
    "esign.docusign_refresh_token", "esign.adobe_sign_client_id", "esign.adobe_sign_client_secret",
    "esign.adobe_sign_access_token", "esign.adobe_sign_refresh_token",
})


def es_ajuste_de_credencial(clave: str) -> bool:
    """Si `clave` (de `app_settings`) es en realidad un secreto de una integración (D-16)."""
    if clave in AJUSTES_DE_RESPALDO_SECRETOS or clave in _OTROS_AJUSTES_SECRETOS:
        return True
    return any(f[2] and f[4] == clave for spec in PROVIDER_REGISTRY.values() for f in spec["fields"])


def _fila_interna(db: Session, proveedor: str, clave: str, org_id: Optional[str]) -> Optional[IntegrationCredential]:
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        q = db.query(IntegrationCredential).filter(
            IntegrationCredential.provider == proveedor, IntegrationCredential.key == clave,
            IntegrationCredential.conexion_id.is_(None))
        q = q.filter(IntegrationCredential.organization_id == org_id) if org_id \
            else q.filter(IntegrationCredential.organization_id.is_(None))
        return q.first()


def secreto_interno(db: Session, proveedor: str, clave: str, org_id: Optional[str], *,
                    respaldo_global: bool = False) -> Optional[str]:
    """El secreto interno de la empresa, descifrado; con `respaldo_global`, si no tiene, el global."""
    fila = _fila_interna(db, proveedor, clave, org_id)
    if (fila is None or not fila.value_encrypted) and org_id and respaldo_global:
        fila = _fila_interna(db, proveedor, clave, None)
    if fila is None or not fila.value_encrypted:
        return None
    return decrypt_value(fila.value_encrypted)


def guardar_secreto_interno(db: Session, *, proveedor: str, clave: str, valor: Optional[str],
                            org_id: Optional[str], actor_id: Optional[str] = None) -> None:
    """Guarda (o borra, con valor vacío) un secreto interno, con su auditoría. No confirma."""
    if proveedor not in PROVEEDORES_INTERNOS:
        raise ErrorConCodigo("proveedor_no_soportado", detail=f"unknown provider: {proveedor}", proveedor=proveedor)
    fila = _fila_interna(db, proveedor, clave, org_id)
    anterior = fila.value_encrypted if fila is not None else None
    if valor in (None, ""):
        if fila is None:
            return
        db.delete(fila)
        nuevo = None
    else:
        nuevo = _cifrar(db, org_id, str(valor))
        if fila is None:
            fila = IntegrationCredential(provider=proveedor, key=clave, organization_id=org_id, is_secret=True)
            db.add(fila)
        fila.value_encrypted, fila.value, fila.is_secret, fila.updated_by = nuevo, None, True, actor_id
    db.flush()
    from app.services.settings_audit_service import record_change
    record_change(db, scope="integration", provider=proveedor, key=clave, is_secret=True, old_value=anterior,
                  new_value=nuevo, actor_id=actor_id, organization_id=org_id, en_la_transaccion=True)


# ── Secretos de un ajuste JSON (`app_settings`) ──────────────────────────────

def fila_de_ajuste(db: Session, clave: str, org_id: Optional[str], *, crear: bool = False,
                   descripcion: Optional[str] = None):
    """La fila de `app_settings` (`clave`, empresa o global) a la que cuelgan sus secretos.

    Con `crear`, la crea vacía (`{}`) y la escribe (flush) para tener su id. No confirma.
    """
    from app.models.settings import AppSetting
    q = db.query(AppSetting).filter(AppSetting.key == clave)
    q = q.filter(AppSetting.organization_id == org_id) if org_id else q.filter(AppSetting.organization_id.is_(None))
    fila = q.first()
    if fila is None and crear:
        fila = AppSetting(key=clave, organization_id=org_id, value="{}", description=descripcion)
        db.add(fila)
        db.flush()
    return fila


__all__ = [
    "PROVIDER_REGISTRY",
    "list_providers",
    "describe_provider",
    "get_credential",
    "get_provider_config",
    "set_credential",
    "invalidate_cache",
    "secreto_de_conexion",
    "secretos_de_conexion",
    "tiene_secreto_de_conexion",
    "guardar_secreto_de_conexion",
    "borrar_secretos_de_conexion",
    "config_de_conexion",
    "guardar_config_de_conexion",
    "es_campo_secreto",
    "es_ajuste_de_credencial",
    "valor_guardado",
    "mover_secretos_de_conexion",
    "secreto_interno",
    "guardar_secreto_interno",
    "fila_de_ajuste",
]
