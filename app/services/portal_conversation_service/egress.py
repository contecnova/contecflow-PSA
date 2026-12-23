"""Egress de LiveKit de una empresa: grabar una sala en el servidor y verificar sus avisos (PENDIENTE 51, 09-12-2026).

Docs: docs/portal/CHAT_DEL_PORTAL.md §12.1. Nada fijo en el código: todo sale de las credenciales de la empresa
(proveedor `livekit_egress` de `integration_credentials_service`, secretos cifrados, sin respaldo de la fila global):

- `api_url`: URL HTTP(S) de la API de LiveKit (vacía: la de `LIVEKIT_URL` con `wss` → `https`).
- `api_key` / `api_secret`: firman las peticiones a la API (JWT HS256 con `video.roomRecord`) y verifican los avisos
  (webhooks) que LiveKit firma con la misma pareja (vacías: `LIVEKIT_API_KEY` / `LIVEKIT_API_SECRET` del entorno, el
  LiveKit de la plataforma donde están las salas).
- `s3_bucket`, `s3_region`, `s3_endpoint`, `s3_access_key`, `s3_secret_key`, `s3_prefix`, `s3_force_path_style`:
  el almacén S3 intermedio donde el egress deja el fichero. El servidor lo descarga, lo guarda en el gestor
  documental de la empresa y lo borra de ahí (una sola copia gobernada).

Peticiones salientes con `outbound_url.cliente_httpx` (guardia SSRF; un LiveKit interno se declara en
`OUTBOUND_PRIVATE_HOSTS_ALLOWED`) y la espera de `OUTBOUND_HTTP_TIMEOUT_SECONDS`.

`cliente(db, org)` es el punto que las pruebas sustituyen por un doble (no hay LiveKit real en la suite; la prueba
con uno real queda para la prueba general, PENDIENTE 62).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import ErrorConCodigo
from app.services.settings_service import outbound_http_timeout

PROVEEDOR = "livekit_egress"
#: Margen (s) para la hora del firmante al verificar `nbf`/`exp` de un aviso.
_MARGEN_DE_RELOJ = 60
#: Vida (s) del token de una petición a la API de LiveKit (una sola petición).
_VIDA_DEL_TOKEN = 300


class EgressNoConfigurado(ErrorConCodigo):
    pass


class EgressFallo(ErrorConCodigo):
    pass


@dataclass(frozen=True)
class ConfigEgress:
    api_url: str
    api_key: str
    api_secret: str
    s3_bucket: str
    s3_region: str
    s3_endpoint: str
    s3_access_key: str
    s3_secret_key: str
    s3_prefix: str
    s3_force_path_style: bool

    @property
    def completa(self) -> bool:
        return bool(self.api_url and self.api_key and self.api_secret and self.s3_bucket
                    and self.s3_access_key and self.s3_secret_key)


def _http_de(url_ws: str) -> str:
    u = (url_ws or "").strip().rstrip("/")
    if u.startswith("wss://"):
        return "https://" + u[len("wss://"):]
    if u.startswith("ws://"):
        return "http://" + u[len("ws://"):]
    return u


def config(db: Session, org: str) -> ConfigEgress:
    """Las credenciales de egress de la empresa (sin respaldo de otra empresa ni de la fila global)."""
    from app.core.config import settings
    # import tardío: los tests sustituyen `get_credential`
    from app.services.integration_credentials_service import get_credential

    def _v(clave: str) -> str:
        v = get_credential(db, PROVEEDOR, clave, org)
        return "" if v is None else str(v).strip()

    return ConfigEgress(
        api_url=(_v("api_url") or _http_de(getattr(settings, "LIVEKIT_URL", "") or "")).rstrip("/"),
        api_key=_v("api_key"), api_secret=_v("api_secret"),
        s3_bucket=_v("s3_bucket"), s3_region=_v("s3_region"), s3_endpoint=_v("s3_endpoint"),
        s3_access_key=_v("s3_access_key"), s3_secret_key=_v("s3_secret_key"), s3_prefix=_v("s3_prefix"),
        s3_force_path_style=_v("s3_force_path_style").lower() in ("1", "true", "yes", "si", "sí"),
    )


# ── JWT HS256 (el mismo esquema que `collaboration/livekit.py`) ──────────────

def _b64url(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()


def _de_b64url(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def firmar(api_key: str, api_secret: str, reclamaciones: dict, vida: int = _VIDA_DEL_TOKEN) -> str:
    ahora = int(time.time())
    carga = {"iss": api_key, "nbf": ahora, "exp": ahora + vida, **reclamaciones}
    h = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    p = _b64url(json.dumps(carga, separators=(",", ":")).encode())
    s = _b64url(hmac.new(api_secret.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest())
    return f"{h}.{p}.{s}"


def _token(cabeceras: dict) -> str:
    h = {str(k).lower(): v for k, v in (cabeceras or {}).items()}
    token = (h.get("authorization") or "").strip()
    return token[7:].strip() if token.lower().startswith("bearer ") else token


def _partes_firmadas(conf: ConfigEgress, token: str) -> Optional[dict]:
    """La carga del JWT si la firma (tiempo constante) y el emisor son los de la empresa; si no, `None`."""
    partes = token.split(".")
    if len(partes) != 3:
        return None
    try:
        cabecera = json.loads(_de_b64url(partes[0]))
        carga = json.loads(_de_b64url(partes[1]))
        firma = _de_b64url(partes[2])
    except (ValueError, TypeError):
        return None
    if not isinstance(cabecera, dict) or cabecera.get("alg") != "HS256" or not isinstance(carga, dict):
        return None
    esperada = hmac.new(conf.api_secret.encode(), f"{partes[0]}.{partes[1]}".encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(esperada, firma) or carga.get("iss") != conf.api_key:
        return None
    return carga


def _vigente(carga: dict) -> bool:
    ahora = time.time()
    caducado = carga.get("exp") is not None and ahora > float(carga["exp"]) + _MARGEN_DE_RELOJ
    adelantado = carga.get("nbf") is not None and ahora + _MARGEN_DE_RELOJ < float(carga["nbf"])
    return not (caducado or adelantado)


def verificar_aviso(conf: ConfigEgress, cabeceras: dict, cuerpo: bytes) -> dict:
    """El aviso de LiveKit si su firma es buena; si no, `EgressFallo("portal_grabacion_firma_no_valida")`.

    LiveKit firma cada aviso con un JWT HS256 en `Authorization` (emisor = `api_key`) cuya reclamación `sha256` es el
    SHA-256 del cuerpo en base64. Se comprueban firma (tiempo constante), emisor, vigencia y la huella del cuerpo.
    """
    malo = EgressFallo("portal_grabacion_firma_no_valida")
    carga = _partes_firmadas(conf, _token(cabeceras)) if conf.api_key and conf.api_secret else None
    if carga is None or not _vigente(carga):
        raise malo
    digest = hashlib.sha256(cuerpo or b"").digest()
    if str(carga.get("sha256") or "") not in (base64.b64encode(digest).decode(), _b64url(digest)):
        raise malo
    try:
        aviso = json.loads(cuerpo or b"{}")
    except ValueError:
        raise malo
    if not isinstance(aviso, dict):
        raise malo
    return aviso


def _campo(d: Optional[dict], *nombres, defecto=None):
    """Un campo de un JSON de LiveKit, venga con el nombre de proto (`egress_id`) o en camelCase (`egressId`)."""
    for n in nombres:
        if isinstance(d, dict) and d.get(n) not in (None, ""):
            return d[n]
    return defecto


def leer_aviso(aviso: dict) -> dict:
    """`{id, evento, egress_id, sala, estado, error, ficheros:[{clave, tamano, duracion_ns}]}` del aviso."""
    info = _campo(aviso, "egressInfo", "egress_info", defecto={}) or {}
    ficheros = []
    for f in (_campo(info, "fileResults", "file_results", defecto=[]) or []) + \
            ([_campo(info, "file")] if _campo(info, "file") else []):
        ficheros.append({"clave": _campo(f, "filename", "location"), "tamano": _campo(f, "size"),
                         "duracion_ns": _campo(f, "duration")})
    return {"id": _campo(aviso, "id"), "evento": _campo(aviso, "event") or "",
            "egress_id": _campo(info, "egressId", "egress_id"), "sala": _campo(info, "roomName", "room_name"),
            "estado": str(_campo(info, "status", defecto="") or ""), "error": _campo(info, "error"),
            "ficheros": [f for f in ficheros if f["clave"]]}


# ── Cliente de la API y del almacén intermedio ────────────────────────────────

class ClienteEgress:
    """Lo que el servidor pide al LiveKit de la empresa. Las pruebas lo sustituyen por un doble."""

    def __init__(self, db: Session, conf: ConfigEgress):
        self.db = db
        self.conf = conf

    def _llamar(self, metodo: str, cuerpo: dict) -> dict:
        # import tardío: los tests sustituyen `cliente_httpx`
        from app.core.outbound_url import cliente_httpx
        token = firmar(self.conf.api_key, self.conf.api_secret, {"video": {"roomRecord": True}})
        url = f"{self.conf.api_url}/twirp/livekit.Egress/{metodo}"
        try:
            with cliente_httpx(timeout=outbound_http_timeout(self.db, default=30)) as http:
                r = http.post(url, json=cuerpo, headers={"Authorization": f"Bearer {token}"})
        except ErrorConCodigo:
            raise
        except Exception as exc:  # red, DNS o guardia SSRF: un código, nunca la traza al cliente
            raise EgressFallo("portal_grabacion_egress_fallo", detail=type(exc).__name__)
        if r.status_code >= 400:
            raise EgressFallo("portal_grabacion_egress_fallo", detail=f"HTTP {r.status_code}")
        try:
            return r.json() or {}
        except ValueError:
            return {}

    def iniciar(self, sala: str, clave: str, solo_audio: bool) -> str:
        """Pide grabar la sala en `clave` del almacén intermedio. Devuelve el id del egress."""
        s3 = {"access_key": self.conf.s3_access_key, "secret": self.conf.s3_secret_key,
              "bucket": self.conf.s3_bucket, "region": self.conf.s3_region, "endpoint": self.conf.s3_endpoint,
              "force_path_style": self.conf.s3_force_path_style}
        info = self._llamar("StartRoomCompositeEgress", {
            "room_name": sala, "audio_only": bool(solo_audio),
            "file_outputs": [{"file_type": "OGG" if solo_audio else "MP4", "filepath": clave,
                              "s3": {k: v for k, v in s3.items() if v not in ("", None)}}]})
        egress_id = _campo(info, "egress_id", "egressId")
        if not egress_id:
            raise EgressFallo("portal_grabacion_egress_fallo", detail="sin egress_id")
        return str(egress_id)

    def parar(self, egress_id: str) -> None:
        self._llamar("StopEgress", {"egress_id": egress_id})

    def _s3(self):
        # import tardío: boto3 no se carga al arrancar
        import boto3
        # import tardío: botocore.config no se carga al arrancar
        from botocore.config import Config
        return boto3.client("s3", region_name=self.conf.s3_region or None, endpoint_url=self.conf.s3_endpoint or None,
                            aws_access_key_id=self.conf.s3_access_key, aws_secret_access_key=self.conf.s3_secret_key,
                            config=Config(s3={"addressing_style": "path" if self.conf.s3_force_path_style
                                              else "auto"}))

    def descargar(self, clave: str, tope: int) -> bytes:
        """Los bytes del fichero que dejó el egress (falla si pasan de `tope`)."""
        if self.conf.s3_endpoint:
            # import tardío: los tests sustituyen `validate_outbound_url`
            from app.core.outbound_url import validate_outbound_url
            validate_outbound_url(self.conf.s3_endpoint, "s3_endpoint")
        cuerpo = self._s3().get_object(Bucket=self.conf.s3_bucket, Key=clave)["Body"]
        datos = cuerpo.read(tope + 1)
        if len(datos) > tope:
            raise EgressFallo("portal_grabacion_demasiado_grande")
        return datos

    def borrar(self, clave: str) -> None:
        self._s3().delete_object(Bucket=self.conf.s3_bucket, Key=clave)


def cliente(db: Session, org: str) -> ClienteEgress:
    """El cliente de egress de la empresa; 409 `portal_grabacion_servidor_sin_configurar` si faltan credenciales."""
    conf = config(db, org)
    if not conf.completa:
        raise EgressNoConfigurado("portal_grabacion_servidor_sin_configurar")
    return ClienteEgress(db, conf)
