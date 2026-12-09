"""Correo entrante al Service Desk: de un correo a un ticket, o a su comentario.

Auditoria 2026-11. La entrada de correo era un webhook que abria SIEMPRE un
ticket nuevo (`EML-xxxx`, fuera de la numeracion), asignado al primer
administrador, sin organizacion y sin reconocer al remitente. La respuesta del
cliente a un aviso abria otro ticket. Ahora, venga del buzon (IMAP o
Microsoft 365, ver `buzones.py`) o de una pasarela por webhook:

1. Se descartan los correos automaticos (fuera de oficina, rebotes, listas) y
   los repetidos: sin eso, dos sistemas que se contestan solos se llenan de
   tickets.
2. Si el asunto lleva `[INC-0042]` —lo ponen todos los avisos— es una
   respuesta: se añade como comentario del solicitante. Un ticket resuelto se
   reabre; uno cerrado o cancelado da lugar a uno nuevo enlazado.
3. Si no, se crea el ticket por el camino de siempre: numeracion, politica de
   SLA, reglas de enrutado y asignacion automatica.
4. El remitente se reconoce como contacto del portal o como usuario interno.
5. Los adjuntos se guardan como documentos del ticket.

Auditoria 2026-11 (#32). El remitente es solo la cabecera `From`, que
cualquiera escribe. Antes: con la direccion de soporte sin organizacion, el
`[INC-0042]` del asunto se buscaba en TODAS las organizaciones, y un `From`
con el correo de un agente comentaba como ese agente y cambiaba el estado del
ticket. Ahora:

- sin organizacion resuelta no se busca ningun ticket ni se reconoce a nadie
  (se crea uno nuevo, de un externo);
- el contacto se reconoce solo dentro de la organizacion;
- si el servidor que recibio el correo dejo `Authentication-Results` (la
  primera, la de mas arriba) y SPF/DKIM/DMARC no pasan para el dominio del
  `From`, el correo se trata como de un externo: comenta sin actuar como el
  agente o el contacto y sin cambiar el estado.
"""
from __future__ import annotations

import email
import email.policy
import hashlib
import html
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import getaddresses, parseaddr
from typing import Optional

from sqlalchemy.orm import Session

from app.models.service_desk._enums import ESTADOS_DE_TICKET_EN_ESPERA
from app.models.client_portal import ClientUser
from app.models.service_desk import (
    InboundMessage,
    Ticket,
    TicketComment,
    TicketLink,
    TicketLinkType,
    TicketStatus,
)
from app.models.user import User, UserRole
from app.services import settings_service as _ss
from app.services.service_desk.ticket_events import como_organizacion
from app.services.sla_service import TICKET_PREFIXES
from app.services.textos_de_salida import texto_para

logger = logging.getLogger(__name__)

#: `[INC-0042]` con cualquiera de los prefijos de ticket.
_MARCA = re.compile(r"\[(" + "|".join(sorted(set(TICKET_PREFIXES.values()) | {"TKT"})) + r")-(\d{1,9})\]")

#: Donde empieza el texto citado de una respuesta, en los clientes habituales.
_CORTES_DE_CITA = [
    re.compile(p, re.IGNORECASE | re.MULTILINE) for p in (
        r"^\s*-{2,}\s*(original message|mensaje original|forwarded message|mensaje reenviado)\s*-{2,}",
        r"^\s*On .{3,200}wrote:\s*$",
        r"^\s*El .{3,200}escribi[oó]:\s*$",
        r"^\s*Le .{3,200}a écrit\s*:\s*$",
        r"^\s*(From|De|Von)\s*:\s.+$",
        r"^\s*_{10,}\s*$",
    )
]

_REMITENTES_AUTOMATICOS = re.compile(r"^(mailer-daemon|postmaster|no-?reply|do-?not-?reply)@", re.IGNORECASE)


@dataclass
class Adjunto:
    nombre: str
    tipo: str
    contenido: bytes


@dataclass
class CorreoEntrante:
    remitente: str
    nombre: str
    asunto: str
    texto: str
    message_id: Optional[str] = None
    para: list[str] = field(default_factory=list)
    cabeceras: dict = field(default_factory=dict)
    adjuntos: list[Adjunto] = field(default_factory=list)
    #: La `Authentication-Results` de mas arriba: la que anadio NUESTRO servidor
    #: al recibirlo. Las de debajo pueden venir escritas por el remitente.
    autenticacion: Optional[str] = None


@dataclass
class Resultado:
    accion: str                    # created | commented | ignored
    ticket_id: Optional[str] = None
    numero: Optional[str] = None
    motivo: Optional[str] = None


# ── Lectura del mensaje ──────────────────────────────────────────────────────

def _html_a_texto(contenido: str) -> str:
    sin_bloques = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", contenido)
    con_saltos = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", sin_bloques)
    texto = html.unescape(re.sub(r"<[^>]+>", "", con_saltos))
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def desde_mime(crudo: bytes) -> CorreoEntrante:
    """Un correo RFC 822 tal como lo entregan IMAP o Microsoft 365."""
    msg: EmailMessage = email.message_from_bytes(crudo, policy=email.policy.default)
    nombre, remitente = parseaddr(str(msg.get("From", "")))
    cuerpo = msg.get_body(preferencelist=("plain", "html"))
    texto = ""
    if cuerpo is not None:
        contenido = cuerpo.get_content()
        texto = _html_a_texto(contenido) if cuerpo.get_content_type() == "text/html" else contenido
    adjuntos = []
    for parte in msg.iter_attachments():
        datos = parte.get_payload(decode=True)
        if datos:
            adjuntos.append(Adjunto(parte.get_filename() or "adjunto", parte.get_content_type(), datos))
    para = [a for _, a in getaddresses(msg.get_all("To", []) + msg.get_all("Cc", []) + msg.get_all("Delivered-To", []))]
    return CorreoEntrante(
        remitente=remitente.strip().lower(), nombre=nombre.strip(), asunto=str(msg.get("Subject", "")).strip(),
        texto=texto, message_id=(msg.get("Message-ID") or "").strip() or None,
        para=[p.lower() for p in para if p],
        cabeceras={k.lower(): str(v) for k, v in msg.items()},
        adjuntos=adjuntos,
        autenticacion=(str((msg.get_all("Authentication-Results") or [""])[0]) or None),
    )


def desde_webhook(payload: dict) -> CorreoEntrante:
    """El formato de las pasarelas (Mailgun, Postmark, SendGrid)."""
    nombre, remitente = parseaddr(str(payload.get("from") or payload.get("From") or payload.get("sender") or ""))
    texto = payload.get("stripped-text") or payload.get("body-plain") or payload.get("text") or payload.get("TextBody")
    if not texto:
        texto = _html_a_texto(str(payload.get("html") or payload.get("body-html") or payload.get("HtmlBody") or ""))
    destino = str(payload.get("recipient") or payload.get("to") or payload.get("To") or "")
    cabeceras = {}
    for clave in ("auto-submitted", "precedence", "x-autoreply", "x-autorespond"):
        for variante in (clave, clave.title()):
            if variante in payload:
                cabeceras[clave] = str(payload[variante])
    autenticacion = payload.get("authentication-results") or payload.get("Authentication-Results")
    return CorreoEntrante(
        autenticacion=str(autenticacion) if autenticacion else None,
        remitente=remitente.strip().lower(), nombre=nombre.strip(),
        asunto=str(payload.get("subject") or payload.get("Subject") or "").strip(),
        texto=str(texto), message_id=str(payload.get("Message-Id") or payload.get("message-id")
                                          or payload.get("MessageID") or "").strip() or None,
        para=[a.lower() for _, a in getaddresses([destino]) if a],
        cabeceras=cabeceras,
    )


def es_automatico(correo: CorreoEntrante) -> Optional[str]:
    """El motivo si es un correo que nadie ha escrito; None si es de una persona."""
    c = correo.cabeceras
    if (c.get("auto-submitted") or "no").strip().lower() != "no":
        return "auto-submitted"
    if c.get("x-autoreply") or c.get("x-autorespond"):
        return "respuesta automática"
    if (c.get("precedence") or "").strip().lower() in {"bulk", "junk", "list", "auto_reply"}:
        return "envío masivo"
    if _REMITENTES_AUTOMATICOS.match(correo.remitente or ""):
        return "remitente automático"
    if c.get("x-contecflow-verificacion"):
        # 29-11-2026 (multitenant §6.1): el código de verificación de una dirección
        # de soporte nunca se convierte en ticket (lo leería quien la ocupa).
        return "verificación de identificador"
    return None


def quitar_cita(texto: str) -> str:
    """Lo que el cliente ha escrito, sin el correo anterior citado debajo."""
    corte = len(texto)
    for patron in _CORTES_DE_CITA:
        m = patron.search(texto)
        if m and m.start() < corte:
            corte = m.start()
    lineas = [li for li in texto[:corte].splitlines() if not li.lstrip().startswith(">")]
    return "\n".join(lineas).strip()


# ── Autenticidad del remitente ───────────────────────────────────────────────

_RESULTADO = re.compile(r"\b(spf|dkim|dmarc)\s*=\s*([a-z]+)([^;]*)", re.IGNORECASE)


def _dominio(direccion: str) -> str:
    return (direccion or "").rsplit("@", 1)[-1].strip().lower()


def _alineado(dominio_from: str, dominio: str) -> bool:
    dominio = (dominio or "").strip().lower().lstrip("@")
    return bool(dominio) and (dominio == dominio_from or dominio_from.endswith("." + dominio)
                              or dominio.endswith("." + dominio_from))


#: Dónde dice cada mecanismo de qué dominio es su `pass` (DMARC ya va alineado con el `From`).
_DOMINIO_DEL_MECANISMO = {
    "dkim": re.compile(r"header\.(?:d|i)\s*=\s*@?([^\s;]+)", re.IGNORECASE),
    "spf": re.compile(r"smtp\.(?:mailfrom|helo)\s*=\s*([^\s;]+)", re.IGNORECASE),
}


def _emisor_de_la_cabecera(crudo: str) -> str:
    """El servidor que escribió `Authentication-Results` (su primer campo), en minúsculas."""
    primero = crudo.split(";", 1)[0].strip()
    return primero.split()[0].lower() if primero else ""


def _pasa_alineado(mecanismo: str, resto: str, dominio_from: Optional[str]) -> bool:
    """Un `pass` cuenta si es DMARC, o DKIM/SPF de un dominio alineado con el del `From`."""
    if mecanismo == "dmarc":
        return True
    patron = _DOMINIO_DEL_MECANISMO.get(mecanismo)
    m = patron.search(resto) if patron else None
    if not m:
        return False
    return bool(_alineado(dominio_from, _dominio(m.group(1)) if "@" in m.group(1) else m.group(1)))


def autenticacion_del_remitente(correo: CorreoEntrante, authserv_id: Optional[str] = None) -> Optional[bool]:
    """True si SPF/DKIM/DMARC pasan para el dominio del `From`; False si no; None sin datos.

    Lee solo la `Authentication-Results` de arriba (la del servidor que lo
    recibio). DMARC `pass` basta; si no hay DMARC, vale un DKIM `pass` con
    `header.d` del dominio del `From` o un SPF `pass` con `smtp.mailfrom` de ese
    dominio. Un resultado explicito sin ninguno de esos es False.

    `authserv_id` (2026-11-22, A-SD6): si se indica, la cabecera solo cuenta si
    la escribio ese servidor (primer campo de `Authentication-Results`); una
    cabecera de otro —que puede traer el propio remitente— es «sin datos».
    """
    crudo = (correo.autenticacion or "").strip()
    if not crudo:
        return None
    if authserv_id and _emisor_de_la_cabecera(crudo) != authserv_id.strip().lower():
        return None
    dominio_from = _dominio(correo.remitente)
    hubo_resultado = False
    for mecanismo, resultado, resto in _RESULTADO.findall(crudo):
        hubo_resultado = True
        if resultado.lower() == "pass" and _pasa_alineado(mecanismo.lower(), resto, dominio_from):
            return True
    return False if hubo_resultado else None


def remitente_fiable(db: Session, correo: CorreoEntrante, org_id: Optional[str]) -> bool:
    """¿Actua el `From` como la persona que dice ser?

    Auditoria 2026-11-22 (A-SD6): `autenticacion_del_remitente(...) is not
    False`, asi que un correo SIN `Authentication-Results` se daba por fiable y
    un `From:` falsificado de un agente comentaba y cambiaba el estado. Ahora,
    con `SD_INBOUND_REQUIRE_SENDER_AUTH` (por defecto, si), hace falta un
    resultado positivo (SPF/DKIM/DMARC alineados con el `From`), y con
    `SD_INBOUND_AUTHSERV_ID` solo vale la cabecera de nuestro servidor. Sin la
    exigencia (pasarela que no anota los resultados), el criterio anterior.
    """
    from app.services import settings_service as _ss
    exigir = _ss.get_runtime_bool(db, "SD_INBOUND_REQUIRE_SENDER_AUTH", org_id)
    resultado = autenticacion_del_remitente(
        correo, _ss.get_runtime_str(db, "SD_INBOUND_AUTHSERV_ID", org_id) or None)
    return resultado is True if exigir else resultado is not False


# ── Organizacion, contacto y ticket ──────────────────────────────────────────

def organizacion_por_direccion(db: Session, direcciones: list[str]) -> Optional[str]:
    """La organizacion cuya direccion de soporte (`SD_INBOUND_ADDRESS`) recibio el correo."""
    from app.db.session import sin_filtro_de_tenant
    from app.models.settings import AppSetting

    buscadas = {d.strip().lower() for d in direcciones if d}
    if not buscadas:
        return None
    with sin_filtro_de_tenant(db):
        filas = db.query(AppSetting).filter(AppSetting.key == "SD_INBOUND_ADDRESS").all()
    # 29-11-2026 (revisión multitenant): se quedaba con la PRIMERA fila que casara, sin
    # orden. El administrador de A podía declarar la dirección de soporte de B y
    # recibir sus correos como tickets de A (y B perderlos). Una dirección declarada
    # por más de una organización no es de ninguna: se rechaza, como WhatsApp y SMS.
    orgs = {fila.organization_id for fila in filas
            if fila.organization_id and (fila.value or "").strip().lower() in buscadas}
    if len(orgs) > 1:
        # 29-11-2026 (multitenant §6.1): la ÚNICA que ha verificado la dirección por
        # correo se la queda; si ninguna (o varias), ninguna.
        from app.services.identificadores_reclamables import organizacion_unica
        for direccion in sorted(buscadas):
            declarantes = {f.organization_id for f in filas
                           if f.organization_id and (f.value or "").strip().lower() == direccion}
            elegida = organizacion_unica(db, "correo_soporte", direccion, declarantes) if declarantes else None
            if elegida:
                return elegida
        logger.error("correo entrante: %s declarada por %d organizaciones; se rechaza", sorted(buscadas), len(orgs))
        return None
    return orgs.pop() if orgs else None


@dataclass
class Contacto:
    email: str
    nombre: str
    usuario: Optional[User] = None
    cliente: Optional[ClientUser] = None


def _externo(correo: CorreoEntrante) -> Contacto:
    return Contacto(correo.remitente, correo.nombre or correo.remitente)


def contacto_de(db: Session, correo: CorreoEntrante, org_id: Optional[str] = None) -> Contacto:
    """Quien escribe: contacto del portal, usuario interno o un externo sin cuenta.

    Solo se reconoce a alguien de `org_id`; sin organizacion, siempre externo.
    """
    from sqlalchemy import func

    if not org_id:
        return _externo(correo)
    cliente = db.query(ClientUser).filter(func.lower(ClientUser.email) == correo.remitente,
                                          ClientUser.organization_id == org_id,
                                          ClientUser.is_active == True).first()  # noqa: E712
    if cliente is not None:
        return Contacto(correo.remitente, cliente.full_name, cliente=cliente)
    from app.db.session import _miembros_de
    usuario = db.query(User).filter(func.lower(User.email) == correo.remitente,
                                    _miembros_de(User, org_id),
                                    User.is_active == True).first()  # noqa: E712
    if usuario is not None:
        return Contacto(correo.remitente, usuario.full_name, usuario=usuario)
    return _externo(correo)


def ticket_citado(db: Session, asunto: str, org_id: Optional[str] = None) -> Optional[Ticket]:
    """El ticket del `[INC-0042]` del asunto, en `org_id`. Sin organizacion, ninguno."""
    m = _MARCA.search(asunto or "")
    if not m or not org_id:
        return None
    return db.query(Ticket).filter(Ticket.number == f"{m.group(1)}-{m.group(2).zfill(4)}",
                                   Ticket.organization_id == org_id).first()


def clave_del_mensaje(correo: CorreoEntrante) -> str:
    """El Message-ID; sin él, una huella estable del remitente, asunto y texto.

    Estable entre procesos: `hash()` de Python cambia en cada arranque, y dos
    workers no reconocerian el mismo correo.
    """
    if correo.message_id:
        return correo.message_id[:255]
    huella = hashlib.sha1(f"{correo.remitente}|{correo.asunto}|{correo.texto}".encode(), usedforsecurity=False)
    return f"sin-id:{huella.hexdigest()}"


def _es_del_ticket(ticket: Ticket, contacto: Contacto) -> bool:
    """Si quien responde puede comentar el ticket: el solicitante o alguien de dentro."""
    if contacto.usuario is not None:
        return True
    if contacto.cliente is not None:
        return contacto.cliente.id == ticket.requester_client_id or (
            ticket.client_id is not None and contacto.cliente.client_org_id == ticket.client_id)
    return bool(ticket.requester_email) and ticket.requester_email.lower() == contacto.email


def _comentar(db: Session, ticket: Ticket, contacto: Contacto, texto: str, cambia_estado: bool = True) -> None:
    from app.schemas.service_desk import TicketUpdateIn
    from app.services.service_desk.ticket_update_service import apply_ticket_update

    db.add(TicketComment(
        ticket_id=ticket.id, organization_id=ticket.organization_id, body=texto, is_public=True,
        author_user_id=contacto.usuario.id if contacto.usuario else None,
        author_client_id=contacto.cliente.id if contacto.cliente else None,
        author_name=None if (contacto.usuario or contacto.cliente) else contacto.nombre,
    ))
    if not cambia_estado:
        return
    estado = getattr(ticket.status, "value", ticket.status)
    nuevo = None
    if estado in ESTADOS_DE_TICKET_EN_ESPERA:
        nuevo = "in_progress"   # el cliente ha contestado: el reloj vuelve a correr
    elif estado == "resolved" and _ss.get_runtime_bool(db, "SD_REOPEN_ON_REPLY", ticket.organization_id):
        nuevo = "in_progress"
    if nuevo:
        apply_ticket_update(db, ticket, ticket.id, TicketUpdateIn(status=nuevo), current_user_id=None,
                            old_assigned_to=ticket.assigned_to_user_id, old_support_level=ticket.support_level)


def _guardar_adjuntos(db: Session, ticket: Ticket, correo: CorreoEntrante) -> list[str]:
    """Los adjuntos como documentos del ticket. Devuelve los que no caben."""
    from app.models.documents import Document, DocumentVersion
    from app.core.errores import ErrorDeDominio
    from app.services.documentos.enlaces import asegurar as enlazar_ficha
    from app.services.documentos.tipos import tipo_de_clave
    from app.core.uploads import UploadProfile, max_bytes_for, safe_filename, validate_upload
    from app.services.s3_service import file_storage

    if not correo.adjuntos:
        return []
    # Tope de la empresa, sin pasar nunca del tope central de los adjuntos de canal.
    limite = min(_ss.get_runtime_int(db, "SD_MAIL_MAX_ATTACHMENT_MB", ticket.organization_id) * 1024 * 1024,
                 max_bytes_for(UploadProfile.CHANNEL))
    # El documento necesita un usuario dueño: el agente, quien lo creo o un
    # administrador. Sin dueño de la organizacion, el acceso por documento lo
    # esconderia de los agentes.
    dueño = ticket.assigned_to_user_id or ticket.created_by_user_id
    if dueño is None:
        admin = db.query(User.id).filter(User.role == UserRole.admin, User.is_active == True,  # noqa: E712
                                         User.organization_id == ticket.organization_id).first()
        dueño = admin[0] if admin else None
    fuera = []
    for adj in correo.adjuntos:
        if dueño is None or len(adj.contenido) > limite:
            fuera.append(adj.nombre)
            continue
        adj.nombre = safe_filename(adj.nombre)
        adj.tipo = (adj.tipo or "application/octet-stream").split(";")[0].strip().lower()
        try:
            validate_upload(adj.nombre, adj.tipo, adj.contenido, UploadProfile.CHANNEL)
        except ErrorDeDominio as e:
            # Se rechaza este adjunto y el correo sigue. Sin remitente ni nombre en el log (datos personales).
            logger.info("adjunto de correo entrante rechazado (ticket %s): %s", ticket.id, getattr(e, "code", None) or type(e).__name__)
            fuera.append(adj.nombre)
            continue
        clave, tamaño = file_storage.upload_file(
            file_content=adj.contenido, file_name=adj.nombre, document_id=ticket.id,
            version_num=1, content_type=adj.tipo, organization_id=ticket.organization_id,   # PENDIENTE 52
        )
        # F5 (docs/DOCUMENTOS.md §27.6): tipo «other» de la empresa del ticket y enlace al ticket.
        doc = Document(title=adj.nombre, description=f"Adjunto del correo de {correo.remitente}",
                       tipo_id=tipo_de_clave(db, ticket.organization_id, "other"),
                       organization_id=ticket.organization_id, created_by=dueño)
        db.add(doc)
        db.flush()
        enlazar_ficha(db, doc, "ticket", ticket.id)
        db.add(DocumentVersion(document_id=doc.id, version_num=1, file_key=clave, file_name=adj.nombre,
                               file_size=tamaño, file_mime_type=adj.tipo, change_note="Correo entrante",
                               created_by=dueño, organization_id=ticket.organization_id))
    return fuera


def _crear_ticket(db: Session, org_id: Optional[str], correo: CorreoEntrante, contacto: Contacto,
                  texto: str, sigue_a: Optional[Ticket] = None) -> Ticket:
    from app.services.service_desk.ticket_creation_service import build_channel_ticket

    descripcion = texto or "(sin texto)"
    if sigue_a is not None:
        descripcion = f"Sigue a {sigue_a.number}, que estaba cerrado.\n\n{descripcion}"
    ticket = build_channel_ticket(
        db, org_id=org_id, titulo=(correo.asunto or "(sin asunto)")[:500], descripcion=descripcion,
        source="email", requester_user=contacto.usuario, requester_client=contacto.cliente,
        requester_name=contacto.nombre, requester_email=contacto.email,
    )
    if sigue_a is not None:
        db.add(TicketLink(source_id=ticket.id, target_id=sigue_a.id, link_type=TicketLinkType.relates_to,
                          organization_id=org_id))
    return ticket


def procesar(db: Session, org_id: Optional[str], correo: CorreoEntrante) -> Resultado:
    """Convierte un correo en ticket o comentario. No confirma la transaccion.

    24-11-2026 (migración 208, `organization_id` obligatorio): sin empresa
    destinataria (ninguna `SD_INBOUND_ADDRESS` coincide y hay varias empresas)
    no se crea nada. Antes salía un ticket sin empresa que no veía nadie; ahora
    cortaría el guardado con `fila_sin_empresa`. Se ignora con su motivo y un
    aviso en el log (el webhook contesta 200: reintentar no lo arreglaría).
    """
    if not org_id:
        from app.services.git_service import unica_empresa
        org_id = unica_empresa(db)
    if not org_id:
        # Sin direcciones en el log (RGPD): solo cuántas traía.
        logger.warning("correo entrante sin empresa destinataria (%d destinatarios): ignorado",
                       len(correo.para or []))
        return Resultado("ignored", motivo="sin empresa destinataria")
    with como_organizacion(db, org_id):
        clave = clave_del_mensaje(correo)
        if db.query(InboundMessage.id).filter(InboundMessage.message_id == clave).first():
            return Resultado("ignored", motivo="ya procesado")

        motivo = es_automatico(correo) or (None if correo.remitente else "sin remitente")
        if motivo:
            resultado = Resultado("ignored", motivo=motivo)
        else:
            contacto = contacto_de(db, correo, org_id)
            # Un `From` que no supera la autenticacion de nuestro servidor no
            # actua como nadie: es un externo y no cambia el estado.
            fiable = remitente_fiable(db, correo, org_id)
            if not fiable:
                contacto = _externo(correo)
            texto = quitar_cita(correo.texto)
            citado = ticket_citado(db, correo.asunto, org_id)
            if citado is not None and _es_del_ticket(citado, contacto):
                estado = getattr(citado.status, "value", citado.status)
                if estado in (TicketStatus.closed.value, TicketStatus.cancelled.value):
                    ticket = _crear_ticket(db, org_id, correo, contacto, texto, sigue_a=citado)
                    resultado = Resultado("created", ticket.id, ticket.number)
                else:
                    _comentar(db, citado, contacto, texto or "(sin texto)", cambia_estado=fiable)
                    ticket = citado
                    resultado = Resultado("commented", ticket.id, ticket.number)
            else:
                ticket = _crear_ticket(db, org_id, correo, contacto, texto)
                resultado = Resultado("created", ticket.id, ticket.number)
            db.flush()
            fuera = _guardar_adjuntos(db, ticket, correo)
            if fuera:
                db.add(TicketComment(ticket_id=ticket.id, organization_id=ticket.organization_id, is_public=False,
                                     body=texto_para(db, "ticket.adjuntos_no_guardados", org_id=ticket.organization_id,
                                                     ficheros=", ".join(fuera))))
        # Si otro worker procesa el mismo correo a la vez, la restriccion unica
        # tumba esta transaccion entera y su ticket no llega a existir.
        db.add(InboundMessage(organization_id=org_id, message_id=clave, channel="email",
                              sender=correo.remitente[:255] or None, ticket_id=resultado.ticket_id,
                              outcome=resultado.accion, reason=resultado.motivo,
                              received_at=datetime.now(timezone.utc)))
    return resultado
