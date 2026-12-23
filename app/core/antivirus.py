"""Antivirus de todas las subidas — punto único (PENDIENTE 121, 22-12-2026).

Antes el análisis con clamd vivía en `app/services/collaboration/_storage.py` (`scan_with_av`) y solo lo
llamaban el chat, ausencias, demanda, el portal del proveedor y los adjuntos de canal; el gestor documental,
el portal de clientes, los recibos de gastos, la base de conocimiento, las importaciones y los adjuntos de
auditorías guardaban el fichero sin pasar por el antivirus.

Ahora:

- `escanear(datos)` es el único que habla con clamd (protocolo INSTREAM por trozos, TCP o socket UNIX).
  Devuelve `(estado, detalle)` con los estados de siempre: `clean`, `infected`, `skipped` (antivirus
  desactivado, o caído con `CLAMAV_SI_NO_RESPONDE=aceptar`, con aviso en el log) y `unavailable` (caído con
  `CLAMAV_SI_NO_RESPONDE=rechazar`, el valor por defecto: se falla cerrado, A24).
  `collaboration._storage.scan_with_av` delega aquí.
- `exigir_fichero_limpio(datos, nombre)` lo llama `app.core.uploads.validate_upload` (y con ello
  `read_and_validate_upload[_sync]` y `validate_audio_upload`), que es por donde pasan todas las rutas con
  `UploadFile`. Infectado → 422 `antivirus_bloqueado`; antivirus caído y `rechazar` → 503
  `antivirus_no_disponible`. Lanza `FicheroBloqueado` (un `ErrorDeDominio`), que la auditoría común de la
  API (`app/core/auditoria_de_escrituras.py`) deja en la cadena `audit_logs` como `UPLOAD_BLOCKED`.
- Las rutas que ya tenían su propio tratamiento (cuarentena del chat, auditoría con el recurso concreto)
  llaman `validate_upload(..., antivirus=False)` y escanean ellas mismas con `scan_with_av`: un solo
  análisis por fichero.

Vigilante: `tests/test_antivirus_en_subidas_121.py` (toda ruta con `UploadFile` llega al escáner).
Despliegue: servicio `clamav` del `docker-compose.yml` (perfil `antivirus`), `docs/DESPLIEGUE.md`.
"""
from __future__ import annotations

import logging
import socket
from typing import Optional

from app.core.codigos_de_error import texto
from app.core.config import settings
from app.core.errores import ErrorDeDominio

logger = logging.getLogger(__name__)

#: Firma de prueba estándar (no es un virus): se detecta siempre, haya clamd o no.
EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"

#: Tamaño de cada trozo del protocolo INSTREAM (detalle del protocolo, no un ajuste de negocio).
_TROZO = 1024 * 1024

#: Valores de `CLAMAV_SI_NO_RESPONDE`.
RECHAZAR = "rechazar"
ACEPTAR = "aceptar"


class FicheroBloqueado(ErrorDeDominio):
    """El antivirus no deja pasar el fichero (infectado o antivirus caído con `rechazar`)."""

    def __init__(self, status_code: int, codigo: str, *, estado: str, detalle: dict, nombre: str) -> None:
        super().__init__(status_code, texto(codigo, {}), code=codigo, params={})
        self.estado = estado
        self.detalle = detalle
        self.nombre = nombre


def _abrir() -> socket.socket:
    timeout = float(settings.CLAMAV_TIMEOUT)
    if settings.CLAMAV_SOCKET:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)  # type: ignore[attr-defined]
        sock.settimeout(timeout)
        sock.connect(settings.CLAMAV_SOCKET)
        return sock
    return socket.create_connection((settings.CLAMAV_HOST, int(settings.CLAMAV_PORT)), timeout=timeout)


def _hablar_con_clamd(datos: bytes, abrir=_abrir) -> str:
    """Envía `datos` a clamd por INSTREAM y devuelve su respuesta. Lanza `OSError` si no responde."""
    sock = abrir()
    try:
        sock.sendall(b"zINSTREAM\0")
        for i in range(0, len(datos), _TROZO):
            trozo = datos[i:i + _TROZO]
            sock.sendall(len(trozo).to_bytes(4, "big") + trozo)
        sock.sendall((0).to_bytes(4, "big"))
        buf = b""
        while True:
            parte = sock.recv(4096)
            if not parte:
                break
            buf += parte
            if b"\0" in parte:
                break
        return buf.decode(errors="replace").strip("\0\r\n ")
    finally:
        try:
            sock.close()
        except OSError:  # motivo: cierre de socket; sin consecuencia
            logger.debug("antivirus: no se pudo cerrar el socket de clamd", exc_info=True)


def _interpretar(respuesta: str) -> Optional[tuple[str, dict]]:
    """Respuesta de clamd → (estado, detalle); `None` si no es un veredicto (límite superado, error)."""
    if respuesta.endswith("OK"):
        return "clean", {"clamd_response": respuesta}
    if respuesta.endswith("FOUND"):
        firma = respuesta.split(":", 1)[-1].rsplit(" ", 1)[0].strip()
        return "infected", {"clamd_response": respuesta, "signature": firma}
    return None


def _sin_veredicto(motivo: str) -> tuple[str, dict]:
    """clamd no ha dado veredicto: lo que diga `CLAMAV_SI_NO_RESPONDE`."""
    if (settings.CLAMAV_SI_NO_RESPONDE or RECHAZAR).strip().lower() == ACEPTAR:
        logger.warning("antivirus: sin veredicto de clamd (%s); se acepta el fichero sin analizar "
                       "(CLAMAV_SI_NO_RESPONDE=aceptar)", motivo)
        return "skipped", {"reason": f"clamd: {motivo}", "aviso": "aceptado sin analizar"}
    logger.warning("antivirus: sin veredicto de clamd (%s); se rechaza el fichero", motivo)
    return "unavailable", {"reason": f"clamd: {motivo}: fail closed"}


def escanear(datos: bytes, *, abrir=_abrir) -> tuple[str, dict]:
    """Analiza `datos`. Estados: clean | infected | skipped | unavailable (ver la cabecera)."""
    if EICAR in datos:
        return "infected", {"signature": "EICAR-Test-File"}
    if not settings.CLAMAV_ENABLED:
        return "skipped", {"reason": "AV disabled"}
    try:
        respuesta = _hablar_con_clamd(datos, abrir)
    except OSError as exc:
        return _sin_veredicto(f"sin respuesta ({type(exc).__name__})")
    veredicto = _interpretar(respuesta)
    if veredicto is None:
        return _sin_veredicto(f"respuesta inesperada: {respuesta[:200]}")
    return veredicto


def exigir_fichero_limpio(datos: bytes, nombre: str = "") -> str:
    """Punto de entrada de las subidas: lanza `FicheroBloqueado` si no se puede aceptar; si no, el estado."""
    estado, detalle = escanear(datos)
    if estado == "infected":
        logger.warning("antivirus: fichero infectado rechazado (%s)", detalle.get("signature"))
        raise FicheroBloqueado(422, "antivirus_bloqueado", estado=estado, detalle=detalle, nombre=nombre)
    if estado == "unavailable":
        raise FicheroBloqueado(503, "antivirus_no_disponible", estado=estado, detalle=detalle, nombre=nombre)
    return estado


def auditar_bloqueo(db, exc: FicheroBloqueado, *, ruta: str, ip: Optional[str], agente: Optional[str]) -> bool:
    """Deja el bloqueo en la cadena `audit_logs` (lo llama la auditoría común). `False` si no hay empresa."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    usuario = db.info.get("current_user")
    org = db.info.get("organization_id") or getattr(usuario, "organization_id", None)
    if not org:
        logger.warning("antivirus: bloqueo sin empresa en la sesión (%s); solo queda en el log", ruta)
        return False
    audit_log(db, usuario, "UPLOAD_BLOCKED", "upload", None, (exc.nombre or "")[:255] or None,
              metadata={"antivirus": exc.estado, "detalle": exc.detalle, "ruta": ruta[:500]},
              ip_address=ip, user_agent=agente, organization_id=org,
              user_name=None if usuario else "Portal")
    return True
