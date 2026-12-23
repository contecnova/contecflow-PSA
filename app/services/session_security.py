from __future__ import annotations

import ipaddress
import json
import logging
from datetime import timedelta
from app.core.timeutil import utcnow_aware as _utcnow_aware
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.network import extract_client_ip
from app.models.sessions import UserSession
from app.models.user import User as UserModel
import time
from app.core.network import cabeceras_de_proxy_fiables
from app.db import contexto_de_tenant as _ctx
from app.models.user import User as _Usuario
from app.services.seguridad_de_cuentas.sesiones import al_abrir
from app.services.settings_service.runtime import outbound_http_timeout
from contextlib import nullcontext

logger = logging.getLogger("contecflow.session_security")


# PENDIENTE 146: un único reloj (app/core/timeutil.py); el nombre local se conserva por compatibilidad.
_now = _utcnow_aware


def _pick_ip_from_request(request) -> Optional[str]:
    ip = extract_client_ip(request)
    return None if ip == "unknown" else ip


def _ip_is_public(ip_raw: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_raw)
        return not (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    except ValueError:
        return False


# ── Reconocimiento del `User-Agent` ──────────────────────────────────────────
#
# Auditoria 2026-08 (hallazgo 18). Esto eran dos cascadas de `elif` dentro de
# `_parse_device_name`, complejidad 12 para lo que es una lista de reglas
# probadas en orden. **El orden es la parte importante y era justo la que no se
# veia**: el `User-Agent` de Edge contiene `chrome/` y `safari/`, y el de Chrome
# contiene `safari/`. Si alguien reordena estas filas por parecerle mas logico,
# Edge pasa a reconocerse como Chrome sin que nada falle a gritos.
#
# Se prueban de arriba abajo y gana la primera que encaje.
_NAVEGADORES = (
    ("Edge",    lambda ua: "edg/" in ua or "edge/" in ua),
    ("Chrome",  lambda ua: "chrome/" in ua and "safari/" in ua),
    ("Safari",  lambda ua: "safari/" in ua and "chrome/" not in ua),
    ("Firefox", lambda ua: "firefox/" in ua),
)

_SISTEMAS = (
    ("iPhone",  lambda ua: "iphone" in ua),
    ("iPad",    lambda ua: "ipad" in ua),
    ("Android", lambda ua: "android" in ua),
    ("Windows", lambda ua: "windows" in ua),
    ("macOS",   lambda ua: "mac os" in ua or "macintosh" in ua),
    ("Linux",   lambda ua: "linux" in ua),
)


def _primera_regla_que_encaje(tabla, ua: str, por_defecto: str) -> str:
    for nombre, encaja in tabla:
        if encaja(ua):
            return nombre
    return por_defecto


def _parse_device_name(user_agent: Optional[str]) -> str:
    ua = (user_agent or "").lower()
    if not ua:
        return "Unknown device"
    navegador = _primera_regla_que_encaje(_NAVEGADORES, ua, "Browser")
    sistema = _primera_regla_que_encaje(_SISTEMAS, ua, "Unknown OS")
    return f"{navegador} on {sistema}"


#: Respuestas del servicio de geo-IP por IP: `ip -> (caduca_en, datos)`.
#: Segunda auditoría 2026-11 (hallazgo 30): cada inicio de sesión y cada
#: refresco preguntaban a ipapi.co sin caché. Las respuestas fallidas también se
#: guardan, menos tiempo, para no esperar al servicio caído en cada petición.
_CACHE_GEOIP: dict[str, tuple[float, dict]] = {}
_CACHE_GEOIP_MAX = 10_000
_TTL_GEOIP_FALLO = 300


def _consultar_geoip(ip_address: str, db=None) -> dict:
    """Pregunta al servicio de geo-IP (con caché). `{}` si está apagado o falla.

    Apagado por defecto (`GEOIP_LOOKUP_ENABLED=0`): mandar la IP de cada usuario
    a un tercero es una transferencia de datos personales que el operador tiene
    que decidir. Sólo IPs públicas; nunca privadas, de bucle o reservadas.
    """
    if not settings.GEOIP_LOOKUP_ENABLED or not _ip_is_public(ip_address):
        return {}

    ahora = time.monotonic()
    en_cache = _CACHE_GEOIP.get(ip_address)
    if en_cache and en_cache[0] > ahora:
        return en_cache[1]

    # import tardío: los tests sustituyen `cliente_httpx`
    from app.core.outbound_url import cliente_httpx

    datos: dict = {}
    try:
        url = settings.GEOIP_LOOKUP_URL.replace("{ip}", ip_address)
        with cliente_httpx(timeout=outbound_http_timeout(db)) as client:
            resp = client.get(url)
        if resp.status_code == 200:
            datos = resp.json() or {}
    except Exception as exc:  # motivo: inteligencia de IP opcional: no bloquea el acceso
        logger.debug("IP intel lookup failed for %s: %s", ip_address, exc)
    ttl = settings.GEOIP_CACHE_TTL_SECONDS if datos else min(_TTL_GEOIP_FALLO, settings.GEOIP_CACHE_TTL_SECONDS)
    if len(_CACHE_GEOIP) >= _CACHE_GEOIP_MAX:
        _CACHE_GEOIP.pop(next(iter(_CACHE_GEOIP)))
    _CACHE_GEOIP[ip_address] = (ahora + max(ttl, 0), datos)
    return datos


def _lookup_ip_intel(ip_address: Optional[str], request, db=None) -> dict:
    # Ronda 2 auditoria 2026-11-22: las cabeceras de geo solo valen si las pone
    # un proxy de confianza (TRUST_PROXY_HEADERS + TRUSTED_PROXY_CIDRS); antes
    # cualquiera mandaba `cf-ipcountry` y elegia su pais ante el riesgo y el
    # bloqueo por pais.
    h = request.headers if cabeceras_de_proxy_fiables(request) else {}
    out = {
        "country_code": h.get("cf-ipcountry") or None,
        "region": None,
        "city": None,
        "ip_asn": h.get("x-asn") or None,
        "ip_org": h.get("x-isp") or h.get("x-org") or None,
    }
    if not ip_address:
        return out
    data = _consultar_geoip(ip_address, db)
    if not data:
        return out
    out["country_code"] = out["country_code"] or data.get("country_code")
    out["region"] = data.get("region")
    out["city"] = data.get("city")
    out["ip_asn"] = out["ip_asn"] or data.get("asn")
    out["ip_org"] = out["ip_org"] or data.get("org")
    return out


#: Qué cambia respecto a la sesión anterior y cuánto pesa. Auditoría 2026-09
#: (hallazgo 18): eran cuatro `if` con la misma forma. Como tabla se ve de un
#: vistazo la escala relativa —cambiar de ASN pesa más que cambiar de IP, porque
#: una IP nueva del mismo operador es normal y un operador nuevo no—, que es lo
#: que hay que poder discutir de un cálculo de riesgo.
_CAMBIOS_DE_SESION: tuple[tuple[str, int, str], ...] = (
    ("ip_address",   20, "ip_change"),
    ("ip_asn",       25, "asn_change"),
    ("country_code", 20, "country_change"),
)

#: Palabras en el nombre del operador que sugieren anonimización u hosting.
_OPERADORES_SOSPECHOSOS = (
    "vpn", "proxy", "hosting", "cloud", "digitalocean", "ovh", "linode",
)

#: Umbrales de nivel, de más grave a menos. El primero que alcance manda.
_NIVELES_DE_RIESGO: tuple[tuple[int, str], ...] = (
    (75, "critical"), (50, "high"), (25, "medium"), (0, "low"),
)


def _riesgo_de_la_ip(ip_address: Optional[str]) -> tuple[int, Optional[str]]:
    """Cuánto suma la IP por sí sola.

    Sin IP suma más que una IP pública: no saber de dónde viene una sesión es
    peor que saber que viene de un sitio corriente.
    """
    if not ip_address:
        return 20, "ip_missing"
    if not _ip_is_public(ip_address):
        return 5, "ip_private"
    return 10, None


def _riesgo_por_cambios(previous, *, ip_address, ip_asn, country_code,
                        user_agent) -> tuple[int, list[str]]:
    """Cuánto suman las diferencias con la sesión anterior.

    Un campo que falta en cualquiera de las dos **no cuenta como cambio**: no
    tener el dato no es lo mismo que tenerlo distinto.
    """
    if previous is None:
        return 0, []

    actuales = {"ip_address": ip_address, "ip_asn": ip_asn, "country_code": country_code}
    puntos, motivos = 0, []
    for campo, peso, motivo in _CAMBIOS_DE_SESION:
        anterior = getattr(previous, campo, None)
        actual = actuales[campo]
        if anterior and actual and anterior != actual:
            puntos += peso
            motivos.append(motivo)

    # El agente de usuario se compara recortado: las versiones menores del
    # navegador cambian solas y dispararían la alarma en cada actualización.
    ua_anterior = (previous.user_agent or "")[:180]
    ua_actual = (user_agent or "")[:180]
    if ua_anterior and ua_actual and ua_anterior != ua_actual:
        puntos += 10
        motivos.append("ua_change")
    return puntos, motivos


def _compute_risk(
    db: Session,
    user_id: str,
    ip_address: Optional[str],
    ip_asn: Optional[str],
    country_code: Optional[str],
    user_agent: Optional[str],
    ip_org: Optional[str],
) -> tuple[int, str, list[str]]:
    """Riesgo de una sesión: puntuación de 0 a 100, nivel y los motivos."""
    puntos, motivo = _riesgo_de_la_ip(ip_address)
    motivos = [motivo] if motivo else []

    anterior = (
        db.query(UserSession)
        .filter(UserSession.user_id == user_id)
        .order_by(UserSession.last_seen_at.desc())
        .first()
    )
    por_cambios, motivos_de_cambio = _riesgo_por_cambios(
        anterior, ip_address=ip_address, ip_asn=ip_asn,
        country_code=country_code, user_agent=user_agent,
    )
    puntos += por_cambios
    motivos += motivos_de_cambio

    operador = (ip_org or "").lower()
    if any(palabra in operador for palabra in _OPERADORES_SOSPECHOSOS):
        puntos += 20
        motivos.append("anonymizing_asn")

    puntos = min(puntos, 100)
    nivel = next(etiqueta for umbral, etiqueta in _NIVELES_DE_RIESGO if puntos >= umbral)
    return puntos, nivel, motivos


def _organizacion_del_usuario(db: Session, user_id: str) -> Optional[str]:
    """La organizacion del usuario que esta iniciando sesion.

    Auditoria 2026-08. `user_sessions.organization_id` existe desde la auditoria
    #7 y **nadie la rellenaba**, asi que toda sesion nacia con NULL. Con el
    filtro de tenant —`organization_id == org`— una fila con NULL no la ve su
    propia organizacion, de modo que `GET /auth/sessions/active` devolvia
    **cero sesiones a cualquier usuario** y `DELETE /auth/sessions/{id}` no
    encontraba nada que revocar. Un panel vacio y un boton de seguridad muerto,
    sin un solo error en los registros.

    El sellado automatico del `flush` no puede taparlo, y no es un descuido
    suyo: **iniciar sesion es anonimo por definicion**. Cuando se crea esta fila
    todavia no hay usuario autenticado, asi que la sesion de base de datos no
    tiene contexto publicado y `_sellar_organizacion` sale por la puerta de
    atras. Aqui hay que preguntarlo explicitamente.

    Se consulta con la sesion tal cual, sin contexto y por tanto sin filtrar,
    que es lo correcto: buscar al usuario por id es justo el paso que todavia no
    sabe de que organizacion es. Es el mismo patron que `get_current_user` y que
    los WebSocket, documentado en `publicar_contexto_de_tenant`.

    Devuelve `None` solo si el usuario **no existe**, porque
    `users.organization_id` es NOT NULL: no hay usuario sin organizacion, ni
    siquiera un superadmin. Y una sesion cuyo usuario no existe no vale nada
    —no se puede refrescar, porque el refresco busca por usuario—, asi que se
    queda sin organizacion en lugar de adoptarla una cualquiera. La revision 095
    de alembic hace lo mismo con el relleno historico, y por la misma razon.
    """
    fila = (
        db.query(UserModel.organization_id)
        .filter(UserModel.id == user_id)
        .first()
    )
    return fila[0] if fila else None


def register_or_rotate_user_session(
    db: Session,
    user_id: str,
    request,
    refresh_token_jti: str,
    auth_method: str,
    previous_refresh_token_jti: Optional[str] = None,
    organization_id: Optional[str] = None,
) -> UserSession:
    """Registra (o rota) la sesión. `organization_id`: la empresa en la que se entra; sin
    ella, la de la ficha del usuario (`_organizacion_del_usuario`)."""
    user_agent = request.headers.get("user-agent") if request else None
    ip_address = _pick_ip_from_request(request) if request else None
    intel = _lookup_ip_intel(ip_address, request, db) if request else {
        "country_code": None,
        "region": None,
        "city": None,
        "ip_asn": None,
        "ip_org": None,
    }
    risk_score, risk_level, risk_reasons = _compute_risk(
        db=db,
        user_id=user_id,
        ip_address=ip_address,
        ip_asn=intel.get("ip_asn"),
        country_code=intel.get("country_code"),
        user_agent=user_agent,
        ip_org=intel.get("ip_org"),
    )

    existing = None
    if previous_refresh_token_jti:
        existing = (
            db.query(UserSession)
            .filter(
                UserSession.user_id == user_id,
                UserSession.refresh_token_jti == previous_refresh_token_jti,
                UserSession.revoked_at.is_(None),
            )
            .first()
        )

    if existing is None:
        existing = (
            db.query(UserSession)
            .filter(
                UserSession.user_id == user_id,
                UserSession.refresh_token_jti == refresh_token_jti,
                UserSession.revoked_at.is_(None),
            )
            .first()
        )

    organizacion = str(organization_id) if organization_id else _organizacion_del_usuario(db, user_id)

    nueva = existing is None
    if existing is None:
        existing = UserSession(
            user_id=user_id,
            organization_id=organizacion,
            refresh_token_jti=refresh_token_jti,
            session_key=refresh_token_jti,
            auth_method=auth_method,
            created_at=_now(),
        )
        db.add(existing)

    # Auditoria 2026-08. Las filas que ya existen con NULL se curan al rotar el
    # refresh, asi que un usuario que vuelve a entrar recupera su panel sin
    # esperar a nada. La migracion 095 hace el relleno de una vez para los que
    # no vuelvan pronto; esto es el cinturon.
    if existing.organization_id is None:
        existing.organization_id = organizacion

    existing.refresh_token_jti = refresh_token_jti
    existing.ip_address = ip_address
    existing.ip_asn = intel.get("ip_asn")
    existing.ip_org = intel.get("ip_org")
    existing.country_code = intel.get("country_code")
    existing.region = intel.get("region")
    existing.city = intel.get("city")
    existing.user_agent = user_agent[:512] if user_agent else None
    existing.device_name = _parse_device_name(user_agent)
    existing.risk_score = risk_score
    existing.risk_level = risk_level
    existing.risk_reasons = json.dumps(risk_reasons)
    existing.auth_method = auth_method
    existing.last_seen_at = _now()
    try:
        from app.services.settings_service import get_runtime_int
        _refresh_days = get_runtime_int(db, "REFRESH_TOKEN_EXPIRE_DAYS") or settings.REFRESH_TOKEN_EXPIRE_DAYS
    except Exception:
        logger.debug("register_or_rotate_user_session: excepcion ignorada", exc_info=True)
        _refresh_days = settings.REFRESH_TOKEN_EXPIRE_DAYS
    existing.expires_at = _now() + timedelta(days=_refresh_days)
    existing.revoked_at = None
    existing.revoke_reason = None
    if existing.session_key is None:
        existing.session_key = previous_refresh_token_jti or refresh_token_jti
    if nueva:
        # 23-11-2026 (docs/seguridad/politicas_de_cuenta.md): IP, horario y país
        # permitidos, alerta de IP nueva y máximo de sesiones concurrentes.
        al_abrir(db, db.get(_Usuario, user_id), existing, ip_address, request, intel.get("country_code"))
    return existing


def revoke_session_by_jti(db: Session, user_id: str, refresh_token_jti: Optional[str], reason: str) -> None:
    if not refresh_token_jti:
        return
    session = (
        db.query(UserSession)
        .filter(
            UserSession.user_id == user_id,
            UserSession.refresh_token_jti == refresh_token_jti,
            UserSession.revoked_at.is_(None),
        )
        .first()
    )
    if session is None:
        return
    session.revoked_at = _now()
    session.revoke_reason = reason[:255]


def parse_risk_reasons(raw: Optional[str], idioma: Optional[str] = None) -> list[str]:
    """Motivos de riesgo; en BD van como códigos estables y salen en `idioma`.

    Los textos que ya estaban guardados (filas anteriores a los códigos) salen
    tal cual.
    """
    if not raw:
        return []
    try:
        value = json.loads(raw)
        if isinstance(value, list):
            from app.services.textos_de_salida import TEXTOS, texto
            return [texto(f"sesion.riesgo.{v}", idioma) if f"sesion.riesgo.{v}" in TEXTOS else str(v)
                    for v in value]
    # intentional: best-effort fallback, log noise outweighs diagnostic value
    except Exception:  # motivo: inteligencia de IP opcional: no bloquea el acceso
        logger.debug("parse_risk_reasons: fallo best-effort ignorado", exc_info=True)
    return []


def registrar_sesion_en_empresa(db: Session, user_id: str, request, refresh_token_jti: str, auth_method: str,
                                destino: Optional[str]) -> None:
    """Registra la sesión DENTRO de la empresa en la que se entra (sin confirmar).

    01-12-2026 (prueba general): al cambiar de empresa la petición sigue en la de ORIGEN y la
    fila nueva de `user_sessions` nacía con la empresa de ficha: la guarda de escrituras entre
    empresas (`app/db/session.py`) cortaba el guardado y en Postgres lo habría cortado la RLS.
    02-12-2026: sacado de `auth_core._abrir_sesion` (capa API sin acceso a base).
    """
    otra_empresa = bool(destino and _ctx.estado(db.info) == _ctx.EMPRESA
                        and str(db.info.get("organization_id")) != str(destino))
    with (_ctx.con_empresa(db, destino) if otra_empresa else nullcontext()):
        register_or_rotate_user_session(db=db, user_id=user_id, request=request,
                                        refresh_token_jti=refresh_token_jti, auth_method=auth_method,
                                        organization_id=destino)
        if otra_empresa:
            db.flush()
