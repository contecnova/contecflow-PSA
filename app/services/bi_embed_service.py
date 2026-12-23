"""
BI Embedded Analytics SDK Service
===================================
Gestiona tokens JWT seguros para iframes embebidos, configuración CSP/origins
y el flujo SSO para aplicaciones externas.

Diseño:
- Tokens firmados con PyJWT (HS256, TTL configurable)
- Configuración (CSP, orígenes, SSO) en AppSetting JSON por empresa
- Tokens emitidos y su revocación en `bi_embed_tokens` (migración 217, 29-11-2026)
"""
from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma as _idioma_de
from app.core.codigos_de_error import error
from app.core.constantes import MAX_LISTA_COMPLETA
import hashlib
import hmac
import html
from app.core.encryption import claves_secretas
from app.db.session import publicar_empresa
from app.models.cierres_multitenant import BiEmbedToken
from app.services.settings_service.por_empresa import fila_de_ajuste_para_leer, guardar_ajuste_propio

logger = logging.getLogger(__name__)

_EMBED_ALGO = "HS256"


# ── AppSetting helpers ────────────────────────────────────────────────────────

def _get_json(db: Session, key: str) -> dict:
    # 29-11-2026 (revisión multitenant): la fila de la empresa de la sesión, no la global.
    row = fila_de_ajuste_para_leer(db, key)
    if not row or not row.value:
        return {}
    try:
        return json.loads(row.value)
    except (json.JSONDecodeError, TypeError):
        return {}


def _set_json(db: Session, key: str, data: dict) -> None:
    # 29-11-2026 (revisión multitenant): la fila de la empresa de la sesión, no la global.
    guardar_ajuste_propio(db, key, json.dumps(data))
    # Revisión 2026-11: antes sólo hacía `flush` y ningún endpoint confirmaba:
    # la lista de tokens, las revocaciones y la configuración no se guardaban
    # nunca (revocar un token no servía de nada).
    db.commit()


def _embed_secret(org_id: str, secreto: str | None = None) -> str:
    """Clave HS256 de embebido de la empresa, derivada por HMAC de la clave del servidor.

    M60 (auditoría 22-11-2026): antes era la concatenación `SECRET_KEY:embed:org`
    (la clave del servidor dentro del material de firma) y quedaba fuera de la
    rotación: al cambiar SECRET_KEY todos los enlaces embebidos dejaban de valer
    de golpe. Ahora HMAC-SHA256(clave, «embed:<org>») y se validan también con
    las claves anteriores (`SECRET_KEY_PREVIOUS`), como el resto del cifrado.
    """
    clave = secreto if secreto is not None else settings.SECRET_KEY
    return hmac.new(str(clave).encode(), f"embed:{org_id}".encode(), hashlib.sha256).hexdigest()


# ── Embed token generation / validation ───────────────────────────────────────

def create_embed_token(
    db: Session,
    org_id: str,
    user_id: str | None,
    dashboard_id: str,
    permissions: list[str] | None = None,
    ttl_minutes: int = 60,
) -> dict:
    """Generate a signed JWT embed token.

    Returns:
        {"token": str, "expires_at": iso8601, "dashboard_id": str}
    """
    if not org_id or org_id == "global":
        # 29-11-2026 (multitenant §6.5): el token y su revocación son de una empresa.
        raise error(409, "empresa_requerida")
    if ttl_minutes < 1 or ttl_minutes > 10080:  # max 1 week
        raise error(400, "bi_ttl_fuera_de_rango", detail="ttl_minutes debe estar entre 1 y 10080")

    now = datetime.now(tz=timezone.utc)
    exp = now + timedelta(minutes=ttl_minutes)
    jti = str(uuid.uuid4())

    payload = {
        "sub": user_id or "anonymous",
        "org": org_id,
        "dash": dashboard_id,
        "perms": permissions or ["read"],
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "type": "embed",
    }
    token = jwt.encode(payload, _embed_secret(org_id), algorithm=_EMBED_ALGO)

    # 29-11-2026 (multitenant §6.5): cada token tiene su fila en `bi_embed_tokens`.
    # Antes iba a un JSON de `app_settings` recortado a 200: con más de 200 vigentes,
    # revocar uno que ya había salido de la lista no hacía nada y seguía valiendo.
    # Las filas caducadas las borra la limpieza diaria (`caducados_de_seguridad`).
    db.add(BiEmbedToken(id=jti, organization_id=org_id, dashboard_id=str(dashboard_id)[:120],
                        subject=str(user_id or "anonymous")[:64], issued_at=now, expires_at=exp))
    db.commit()

    return {"token": token, "expires_at": exp.isoformat(), "dashboard_id": dashboard_id, "jti": jti}


def validate_embed_token(db: Session, org_id: str, token: str) -> dict:
    """Validate an embed token.  Returns decoded claims or raises 401."""
    claims = None
    ultimo = None
    for secreto in claves_secretas():
        try:
            claims = jwt.decode(token, _embed_secret(org_id, secreto), algorithms=[_EMBED_ALGO])
            break
        except jwt.ExpiredSignatureError as exc:
            raise error(401, "token_no_valido", detail="Token de embed caducado") from exc
        except jwt.PyJWTError as exc:
            ultimo = exc
    if claims is None:
        raise error(401, "token_no_valido", detail=f"Token de embed inválido: {ultimo}") from ultimo

    if claims.get("type") != "embed":
        raise error(401, "token_no_valido", detail="Token no es de tipo embed")

    # 29-11-2026 (multitenant §6.5): el token tiene que tener su fila (de la empresa
    # del token) y no estar revocado. Un token sin fila no lo emitió este servidor
    # con revocación posible: se rechaza.
    fila = _fila_del_token(db, org_id, claims.get("jti"))
    if fila is None:
        raise error(401, "token_no_valido", detail="Token de embed desconocido")
    if fila.revoked_at is not None:
        raise error(401, "oauth_token_revocado", detail="Token de embed revocado")

    return claims


def _fila_del_token(db: Session, org_id: str, jti):
    if not jti:
        return None
    return db.query(BiEmbedToken).filter(BiEmbedToken.id == str(jti),
                                         BiEmbedToken.organization_id == org_id).first()


def revoke_embed_token(db: Session, org_id: str, jti: str, usuario=None) -> bool:
    """Revoca el token `jti` de la empresa. Devuelve si existía (y queda en la auditoría)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    fila = _fila_del_token(db, org_id, jti)
    if fila is None:
        return False
    if fila.revoked_at is None:
        fila.revoked_at = datetime.now(tz=timezone.utc)
        fila.revoked_by = getattr(usuario, "id", None)
        audit_log(db, usuario, "BI_EMBED_TOKEN_REVOKED", "bi_embed_token", fila.id, fila.dashboard_id)
    db.commit()
    return True


def list_embed_tokens(db: Session, org_id: str, incluir_inactivos: bool = False) -> list[dict]:
    """Los tokens de la empresa (por defecto, solo los vigentes y sin revocar)."""
    ahora = datetime.now(tz=timezone.utc)
    q = db.query(BiEmbedToken).filter(BiEmbedToken.organization_id == org_id)
    salida = []
    for t in q.order_by(BiEmbedToken.issued_at.desc()).limit(MAX_LISTA_COMPLETA).all():
        exp = t.expires_at if t.expires_at.tzinfo else t.expires_at.replace(tzinfo=timezone.utc)
        vigente = t.revoked_at is None and exp > ahora
        if vigente or incluir_inactivos:
            salida.append({"jti": t.id, "dashboard_id": t.dashboard_id, "subject": t.subject,
                           "issued_at": t.issued_at, "expires_at": t.expires_at,
                           "revoked_at": t.revoked_at, "active": vigente})
    return salida


# ── Embed configuration (CSP, allowed origins) ────────────────────────────────

_DEFAULT_EMBED_CONFIG: dict[str, Any] = {
    "allowed_origins": [],
    "csp_frame_ancestors": ["self"],
    "sandbox_flags": [
        "allow-scripts",
        "allow-same-origin",
        "allow-popups",
        "allow-forms",
    ],
    "default_ttl_minutes": 60,
    "sso_enabled": False,
    "sso_trusted_issuers": [],
}


def get_embed_config(db: Session, org_id: str) -> dict:
    cfg = _get_json(db, f"bi.embed.config.{org_id}")
    return {**_DEFAULT_EMBED_CONFIG, **cfg}


_SECRETO_OCULTO = "********"


def public_embed_config(cfg: dict) -> dict:
    """La config sin los secretos de los emisores SSO, para devolverla por la API.

    Auditoria 2026-11: GET /bi/embed/config la devolvia entera a cualquier
    usuario autenticado, con `sso_trusted_issuers[].secret` incluido: con ese
    secreto se firman tokens SSO externos que se canjean por tokens de embed.
    """
    emisores = [
        {**e, "secret": _SECRETO_OCULTO} if isinstance(e, dict) and e.get("secret") else e
        for e in cfg.get("sso_trusted_issuers") or []
    ]
    return {**cfg, "sso_trusted_issuers": emisores}


def _conservar_secretos(nuevos: list, existentes: list) -> list:
    """Un emisor que llega sin secreto o con el oculto conserva el que ya tenia.

    Se empareja por `issuer` y, si no lo hay, por posicion: asi un cliente que
    reenvia la config leida (con secretos ocultos) no los machaca.
    """
    por_emisor = {e.get("issuer"): e for e in existentes if isinstance(e, dict) and e.get("issuer")}
    salida = []
    for i, e in enumerate(nuevos):
        if isinstance(e, dict) and e.get("secret") in (None, "", _SECRETO_OCULTO):
            previo = por_emisor.get(e.get("issuer")) or (existentes[i] if i < len(existentes) else None)
            e = {**e, "secret": (previo or {}).get("secret")}
        salida.append(e)
    return salida


#: Valores que entiende cada campo (PENDIENTE 90, 18-12-2026). Antes se guardaba cualquier cosa: un
#: origen con `;` metía directivas nuevas en el `Content-Security-Policy` de `/bi/embed/view`.
_ORIGEN = re.compile(r"^(self|https?://(\*\.)?[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*(:\d{1,5})?)$")
SANDBOX_VALIDOS = frozenset({
    "allow-scripts", "allow-same-origin", "allow-popups", "allow-forms", "allow-modals", "allow-downloads",
    "allow-popups-to-escape-sandbox", "allow-presentation", "allow-top-navigation-by-user-activation",
})
ALGORITMOS_SSO = ("HS256", "HS384", "HS512")
_MAX_ELEMENTOS = 50


def _no_valido(valor) -> Exception:
    return error(422, "valor_no_valido", valor=str(valor)[:80])


def _lista_de_origenes(valor) -> list[str]:
    if not isinstance(valor, list) or len(valor) > _MAX_ELEMENTOS:
        raise _no_valido(valor)
    limpios = [str(v).strip() for v in valor if str(v).strip()]
    for v in limpios:
        if len(v) > 200 or not _ORIGEN.match(v):
            raise _no_valido(v)
    return list(dict.fromkeys(limpios))


def _emisores(valor) -> list[dict]:
    if not isinstance(valor, list) or len(valor) > _MAX_ELEMENTOS:
        raise _no_valido(valor)
    salida = []
    for e in valor:
        if not isinstance(e, dict) or set(e) - {"issuer", "secret", "algorithm"}:
            raise _no_valido(e)
        emisor = str(e.get("issuer") or "").strip()
        algoritmo = e.get("algorithm") or "HS256"
        secreto = e.get("secret")
        if not emisor or len(emisor) > 200 or algoritmo not in ALGORITMOS_SSO \
                or (secreto is not None and (not isinstance(secreto, str) or len(secreto) > 500)):
            raise _no_valido(emisor or e)
        salida.append({"issuer": emisor, "algorithm": algoritmo, "secret": secreto})
    return salida


def _validar_config(config: dict) -> dict:
    limpio = dict(config)
    for campo in ("allowed_origins", "csp_frame_ancestors"):
        if campo in limpio:
            limpio[campo] = _lista_de_origenes(limpio[campo])
    if "sandbox_flags" in limpio:
        flags = limpio["sandbox_flags"]
        if not isinstance(flags, list) or not set(flags) <= SANDBOX_VALIDOS:
            raise _no_valido(flags)
        limpio["sandbox_flags"] = list(dict.fromkeys(flags))
    if "default_ttl_minutes" in limpio:
        ttl = limpio["default_ttl_minutes"]
        if isinstance(ttl, bool) or not isinstance(ttl, int) or not 1 <= ttl <= 10080:
            raise _no_valido(ttl)
    if "sso_enabled" in limpio and not isinstance(limpio["sso_enabled"], bool):
        raise _no_valido(limpio["sso_enabled"])
    if "sso_trusted_issuers" in limpio:
        limpio["sso_trusted_issuers"] = _emisores(limpio["sso_trusted_issuers"])
    return limpio


def save_embed_config(db: Session, org_id: str, config: dict, usuario=None) -> dict:
    allowed_keys = set(_DEFAULT_EMBED_CONFIG.keys())
    unknown = set(config.keys()) - allowed_keys
    if unknown:
        raise error(422, "campos_no_permitidos", detail=f"Campos no permitidos en embed config: {unknown}", campos=unknown)
    config = _validar_config(config)
    existing = get_embed_config(db, org_id)
    if "sso_trusted_issuers" in config:
        config = {**config, "sso_trusted_issuers": _conservar_secretos(
            config.get("sso_trusted_issuers") or [], existing.get("sso_trusted_issuers") or [])}
    merged = {**existing, **config}
    _set_json(db, f"bi.embed.config.{org_id}", merged)
    # PENDIENTE 90 (18-12-2026): el cambio no dejaba rastro. Sin secretos (solo si están puestos).
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, usuario, "UPDATE", "bi_embed_config", org_id, "bi.embed.config",
              old_values=public_embed_config(existing), new_values=public_embed_config(merged))
    db.commit()
    return merged


# ── SSO Exchange ──────────────────────────────────────────────────────────────

def sso_exchange_token(
    db: Session,
    org_id: str,
    external_token: str,
    dashboard_id: str,
    ttl_minutes: int = 60,
) -> dict:
    """Exchange a trusted external SSO token for a Contecflow embed token.

    The external token is validated against the trusted issuers configured
    in embed_config.sso_trusted_issuers.  If not configured, the exchange
    always fails with 403.
    """
    cfg = get_embed_config(db, org_id)
    if not cfg.get("sso_enabled"):
        raise error(403, "bi_sso_embed_desactivado", detail="SSO embed no está habilitado para esta organización")

    trusted_issuers: list[dict] = cfg.get("sso_trusted_issuers", [])
    if not trusted_issuers:
        raise error(403, "bi_sin_emisores_sso")

    # Try each trusted issuer
    external_claims: dict | None = None
    for issuer_cfg in trusted_issuers:
        secret = issuer_cfg.get("secret")
        algorithm = issuer_cfg.get("algorithm", "HS256")
        if not secret:
            continue
        try:
            external_claims = jwt.decode(external_token, secret, algorithms=[algorithm])
            break
        except jwt.PyJWTError:
            continue

    if external_claims is None:
        raise error(401, "token_no_valido", detail="Token SSO externo inválido o expirado")

    user_id = external_claims.get("sub") or external_claims.get("email")
    return create_embed_token(
        db, org_id, user_id, dashboard_id,
        permissions=external_claims.get("perms", ["read"]),
        ttl_minutes=ttl_minutes,
    )


# ── JS SDK configuration blob ─────────────────────────────────────────────────

def get_sdk_config(db: Session, org_id: str, dashboard_id: str, token: str) -> dict:
    """Return the JS SDK configuration payload consumed by the frontend SDK."""
    claims = validate_embed_token(db, org_id, token)
    # PENDIENTE 106 (22-12-2026): como `pagina`, el token tiene que ser de la empresa pedida (antes solo lo
    # aseguraba que el secreto y la fila fueran de esa empresa) y lo que sigue va en ella (filtro del ORM y RLS).
    if not org_id or claims.get("org") != org_id:
        raise error(401, "bi_token_otro_panel")
    publicar_empresa(db, org_id)
    cfg = get_embed_config(db, org_id)
    return {
        "dashboard_id": dashboard_id,
        "embed_token": token,
        "permissions": claims.get("perms", ["read"]),
        "allowed_origins": cfg.get("allowed_origins", []),
        "sandbox_flags": cfg.get("sandbox_flags", []),
        "csp_frame_ancestors": cfg.get("csp_frame_ancestors", ["self"]),
        "theme": "auto",
        "locale": _idioma_de(db, org_id=org_id),
        "sdk_version": "1.0.0",
    }


# ── Página de incrustación (revisión 2026-11) ─────────────────────────────────
#
# La pestaña de Teams y la parte web de SharePoint (`m365_bi_embed_service`)
# enlazaban a `/embed/bi`, una página que no existía; y la web se sirve con
# `X-Frame-Options: DENY`, así que ningún iframe ajeno la habría mostrado. La
# sirve la API: valida el token en el servidor (firma, tipo, revocación, empresa
# y panel) y pinta la foto de indicadores de `get_dashboard_snapshot` —la misma
# de las tarjetas de Teams y de los Word/Excel—, sin la aplicación ni sesión.
# Quién puede incrustarla lo dice su `frame-ancestors`: `BI_EMBED_FRAME_ANCESTORS`
# (Admin) más los `csp_frame_ancestors` de la configuración de la empresa.

_TEXTOS = {
    "es": {"titulo": "Indicadores", "ingresos": "Ingresos", "coste": "Coste", "horas": "Horas", "mes": "Último mes",
           "prevision": "Previsión de ingresos (3 meses)", "anomalias": "Anomalías detectadas",
           "desvios": "Proyectos con riesgo de sobrecoste", "sin_datos": "Sin datos", "generado": "Generado"},
    "en": {"titulo": "Indicators", "ingresos": "Revenue", "coste": "Cost", "horas": "Hours", "mes": "Last month",
           "prevision": "Revenue forecast (3 months)", "anomalias": "Anomalies detected",
           "desvios": "Projects at risk of overrun", "sin_datos": "No data", "generado": "Generated"},
    "zh": {"titulo": "指标", "ingresos": "收入", "coste": "成本", "horas": "工时", "mes": "上月",
           "prevision": "收入预测(3个月)", "anomalias": "检测到的异常",
           "desvios": "有超支风险的项目", "sin_datos": "无数据", "generado": "生成时间"},
}


def frame_ancestors(db: Session, org_id: str) -> str:
    """Quién puede incrustar la página: el ajuste de Admin más la lista de la empresa."""
    # import tardío: los tests sustituyen `get_runtime_str`
    from app.services.settings_service import get_runtime_str
    base = (get_runtime_str(db, "BI_EMBED_FRAME_ANCESTORS", org_id) or "").split()
    extra = [("'self'" if a == "self" else a) for a in get_embed_config(db, org_id).get("csp_frame_ancestors", [])]
    vistos: list[str] = []
    for a in base + extra:
        if a and a not in vistos:
            vistos.append(a)
    return " ".join(vistos) or "'none'"


def pagina(db: Session, org_id: str, dashboard_id: str, token: str, get_dashboard_snapshot) -> str:
    """HTML de la foto de indicadores para un iframe. Lanza 401 si el token no vale para ese panel.

    `get_dashboard_snapshot` lo pasa la ruta (el de `m365_bi_embed_service`, que
    ya importa este modulo: importarlo aqui cerraba un ciclo).
    """
    # import tardío: los tests sustituyen `get_runtime_str`
    from app.services.settings_service import get_runtime_str
    claims = validate_embed_token(db, org_id, token)
    if not org_id or claims.get("org") != org_id or claims.get("dash") != dashboard_id:
        raise error(401, "bi_token_otro_panel")
    # Petición sin usuario: la sesión se acota a la empresa del token.
    # 29-11-2026 (revisión multitenant): `publicar_empresa` en vez de tocar `info` a
    # mano: además del filtro, corta si la empresa está desactivada.
    publicar_empresa(db, org_id)
    foto = get_dashboard_snapshot(db, organization_id=org_id, dashboard_id=dashboard_id)
    idioma = (get_runtime_str(db, "DEFAULT_LANGUAGE", org_id) or IDIOMA_DE_RESPALDO)[:2]
    tx = _TEXTOS.get(idioma, _TEXTOS[IDIOMA_DE_RESPALDO])
    e = html.escape

    def numero(v) -> str:
        return e(f"{v:,.0f}") if isinstance(v, (int, float)) else "—"

    def filas(items, celdas) -> str:
        if not items:
            return f'<tr><td colspan="2" class="vacio">{e(tx["sin_datos"])}</td></tr>'
        return "".join("<tr>" + "".join(f"<td>{c}</td>" for c in celdas(i)) + "</tr>" for i in items)

    prevision = filas(foto.get("forecast_3m") or [], lambda f: (e(str(f.get("month"))), numero(f.get("predicted"))))
    desvios = filas(foto.get("overrun_predictions") or [],
                    lambda p: (e(str(p.get("project_name") or p.get("project_code") or p.get("project_id") or "—")),
                               e(str(p.get("risk_level") or p.get("overrun_probability") or ""))))
    return f"""<!doctype html><html lang="{e(idioma)}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(tx["titulo"])} · {e(dashboard_id)}</title>
<style>body{{font-family:system-ui,sans-serif;margin:16px;color:#1f2933;background:#fff}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:12px 0}}
.kpi{{border:1px solid #e4e7eb;border-radius:8px;padding:10px}}.kpi b{{display:block;font-size:20px}}
table{{width:100%;border-collapse:collapse;margin-top:6px}}td{{padding:5px 6px;border-bottom:1px solid #eef0f2;font-size:14px}}
h2{{font-size:15px;margin:18px 0 4px}}.vacio,small{{color:#7b8794}}
@media (prefers-color-scheme:dark){{body{{background:#14171c;color:#e4e7eb}}.kpi{{border-color:#2d333b}}td{{border-color:#232830}}}}</style>
</head><body><h1 style="font-size:18px;margin:0">{e(tx["titulo"])}</h1>
<small>{e(tx["mes"])}: {e(str(foto.get("latest_month") or "—"))}</small>
<div class="kpis"><div class="kpi">{e(tx["ingresos"])}<b>{numero(foto.get("latest_revenue"))}</b></div>
<div class="kpi">{e(tx["coste"])}<b>{numero(foto.get("latest_cost"))}</b></div>
<div class="kpi">{e(tx["horas"])}<b>{numero(foto.get("latest_hours"))}</b></div>
<div class="kpi">{e(tx["anomalias"])}<b>{numero(foto.get("anomaly_count"))}</b></div></div>
<h2>{e(tx["prevision"])}</h2><table>{prevision}</table>
<h2>{e(tx["desvios"])}</h2><table>{desvios}</table>
<p><small>{e(tx["generado"])}: {e(str(foto.get("generated_at") or ""))}</small></p></body></html>"""
