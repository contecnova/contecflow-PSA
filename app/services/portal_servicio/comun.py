"""Piezas comunes del portal, bloques 5-7 (PENDIENTE 76; docs/portal/PORTAL_SERVICIO.md).

Reutiliza las del portal de valor (`app/services/portal_valor/comun.py`: empresa cliente del usuario, usuarios de un
cliente, rastro del usuario del portal, avisos en la campana) y añade:

- ajustes en vivo del grupo `portal_servicio`;
- papeles del cliente (`portal_papeles`: administrador, usuario clave, responsable de formación o grupos propios);
- aviso a la herramienta del cliente (Teams/Slack/webhook) junto al de la campana;
- ficheros SIEMPRE por `app/services/s3_service.py` (`guardar_fichero`, `url_firmada`, `bytes_de`).
"""
from __future__ import annotations

import hashlib
import logging
from typing import Iterable, Optional

from sqlalchemy import or_

from app.core.codigos_de_error import error
from app.models.portal_autoservicio import SuscripcionPushDelPortal
from app.models.training import Course
from app.services.portal_valor.comun import (ahora, auditar_cliente, cliente_de, hoy, iso, num,  # noqa: F401
                                             ultima_entrada_por_cliente, usuarios_del_cliente)
import io
from app.core.capacidades import CAPACIDADES
from app.models.client_portal import ClientUser
from app.models.clients import Client
from app.models.portal_autoservicio import PapelDelPortal
from app.models.user import User
from app.services.avisos_del_portal import avisar_al_cliente
from app.services.collaboration import _push
from app.services.idiomas_del_portal import idioma_para_el_cliente
from app.services.numbering import siguiente_codigo
from app.services.settings_service import get_runtime_namespace
from app.services.textos_de_salida import texto

logger = logging.getLogger(__name__)

#: Ajustes en vivo del grupo `portal_servicio` (tipo de cada uno).
AJUSTES = {
    "PORTAL_ALERTAS_ACUSES_RETENCION_DIAS": "int", "PORTAL_ALERTAS_REENVIO_DIAS": "int",
    "PORTAL_ALERTAS_FUENTES": "str", "PORTAL_ALERTAS_FUENTE_NVD_URL": "str", "PORTAL_ALERTAS_FUENTE_CERT_URL": "str",
    "PORTAL_ALERTAS_CVSS_MINIMO": "float", "PORTAL_ALERTAS_FUENTES_HORAS": "int",
    "PORTAL_FORMACION_APROBADO_PCT": "int", "PORTAL_FORMACION_CERTIFICADO_MESES": "int",
    "PORTAL_FORMACION_RECORDATORIO_DIAS": "int", "PORTAL_FORMACION_RETENCION_DIAS": "int", "PORTAL_PAPELES": "str",
    "PORTAL_AUTOSERVICIO_IMPORTE_SIN_APROBACION": "float", "PORTAL_RESERVAS_MINUTOS": "int",
    "PORTAL_RESERVAS_HORA_INICIO": "int", "PORTAL_RESERVAS_HORA_FIN": "int", "PORTAL_RESERVAS_DIAS": "int",
    "PORTAL_COMENTARIOS_RETENCION_DIAS": "int", "PORTAL_ADOPCION_DIAS": "int", "PORTAL_COMPARATIVA_MINIMO": "int",
    "PORTAL_MODO_DEMO": "bool",
}

#: Prefijos de los códigos (numeración común).
PREFIJOS = {"portal_alerta": "ALR-", "portal_peticion": "PET-", "portal_curso": "CUR-", "portal_certificado": "CER-"}

PAPEL_ADMIN = "administrador"
PAPEL_FORMACION = "responsable_formacion"


def ajustes(db, org: str):
    return get_runtime_namespace(db, AJUSTES, org_id=org)


def codigo_nuevo(db, entidad: str, org: str) -> str:
    return siguiente_codigo(db, entidad, prefijo=PREFIJOS[entidad], relleno=4, org_id=org)


def papeles_validos(db, org: str) -> list[str]:
    return [p.strip() for p in str(ajustes(db, org).PORTAL_PAPELES or "").split(",") if p.strip()]


def papeles_de(db, cliente) -> set[str]:
    return {p for (p,) in db.query(PapelDelPortal.papel).filter(PapelDelPortal.organization_id == cliente.organization_id,
                                                               PapelDelPortal.client_user_id == cliente.id)}


def tiene_papel(db, cliente, papel: str) -> bool:
    return papel in papeles_de(db, cliente)


def exigir_papel(db, cliente, papel: str) -> None:
    if not tiene_papel(db, cliente, papel):
        raise error(403, "portal_sin_permiso", permiso=papel)


def usuarios_con_papel(db, org: str, client_id: Optional[str], papel: str) -> list:
    q = (db.query(ClientUser).join(PapelDelPortal, PapelDelPortal.client_user_id == ClientUser.id)
         .filter(PapelDelPortal.organization_id == org, PapelDelPortal.papel == papel,
                 ClientUser.is_active.isnot(False), ClientUser.archived_at.is_(None)))
    if client_id:
        q = q.filter(PapelDelPortal.client_id == client_id)
    return q.all()


def ref_cliente(db, org: str, client_id: Optional[str]) -> Optional[dict]:
    """«código · nombre» de la empresa cliente (nunca su id en pantalla)."""
    if not client_id:
        return None
    c = db.query(Client).filter(Client.organization_id == org, Client.id == client_id).first()
    if c is None:
        return None
    return {"codigo": c.short_name or "", "nombre": c.name}


def refs_clientes(db, org: str, ids: Iterable[Optional[str]]) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {c.id: {"codigo": c.short_name or "", "nombre": c.name}
            for c in db.query(Client).filter(Client.organization_id == org, Client.id.in_(ids))}


def ref_persona_portal(cu) -> Optional[dict]:
    if cu is None:
        return None
    return {"nombre": cu.full_name, "correo": cu.email}


def curso_del_portal(db, org: str, codigo: str) -> Course:
    """El curso del catálogo del portal por su código (o su clave interna, al elegir). Aquí y no en `formacion`:
    lo usan `formacion` y `formacion_asignar`, que se llaman entre sí, y así no hay ciclo de imports."""
    c = db.query(Course).filter(Course.organization_id == org, Course.destinatario == "portal",
                                or_(Course.codigo == codigo, Course.id == codigo)).first()   # ficha: id
    if c is None:
        raise error(404, "no_encontrado", que="curso")
    return c


def push_al_usuario(db, client_user_id: str, titulo: str, seccion: str) -> int:
    """Push de la PWA a las suscripciones activas del usuario (aquí y no en `apariencia`: lo usa `avisar_usuario`
    y así no hay ciclo de imports)."""
    if not _push.is_configured():
        return 0
    n = 0
    for s in db.query(SuscripcionPushDelPortal).filter(SuscripcionPushDelPortal.client_user_id == client_user_id,
                                                       SuscripcionPushDelPortal.activa.is_(True)).limit(10):
        ok = _push.send({"endpoint": s.endpoint, "keys": {"p256dh": s.p256dh, "auth": s.auth}},
                        {"title": titulo, "url": f"/portal?seccion={seccion}"})
        if not ok:
            s.activa = False
        n += 1 if ok else 0
    return n


def avisar_usuario(db, org: str, client_user, clave: str, seccion: str, **datos) -> None:
    """Campana del portal (bandeja `notifications`) en el idioma del usuario y, si la tiene, push de la PWA."""
    # PENDIENTE 97: su idioma si su empresa lo ofrece en el portal; si no, el de por defecto del portal.
    titulo = texto(clave, idioma_para_el_cliente(db, client_user), **datos)[:200]
    avisar_al_cliente(db, organization_id=org, client_user_id=client_user.id, titulo=titulo, tipo="system",
                      seccion=seccion)
    try:
        push_al_usuario(db, client_user.id, titulo, seccion)
    except Exception:  # el push es un extra; la campana ya tiene el aviso
        logger.debug("push del portal no enviado a %s", client_user.id, exc_info=True)


def avisar_equipo(db, org: str, capacidad: str, clave: str, url: str, **datos) -> int:
    """Aviso en la campana del back a quien tiene una capacidad (por su rol base), en su idioma."""
    # import tardío: los tests sustituyen `notify_user`
    from app.services.notifications import notify_user
    roles = CAPACIDADES[capacidad].roles
    respaldo = texto(clave, None, **datos)[:200]
    n = 0
    for u in db.query(User).filter(User.organization_id == org, User.is_active.is_(True),
                                   User.role.in_(roles)).limit(200).all():
        notify_user(db, u.id, "approval_requested" if "aprobar" in clave else "system", respaldo, None,
                    action_url=url, aviso={"titulo": clave, "cuerpo": None, "params": datos})
        n += 1
    return n


def auditar(db, user, accion: str, recurso: str, ident: Optional[str], nombre: Optional[str],
            valores: Optional[dict] = None, anteriores: Optional[dict] = None) -> None:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, user, accion, recurso, ident, nombre, old_values=anteriores, new_values=valores or {},
              organization_id=getattr(user, "organization_id", None))


# ── Ficheros: siempre por el almacén común ─────────────────────────────────────────────────────────────────────────

def guardar_fichero(contenido: bytes, nombre: str, carpeta: str, org: str, version: int = 1,
                    tipo: str = "application/octet-stream") -> tuple[str, str]:
    """(clave, sha256) del fichero guardado en `s3_service.file_storage` (S3/MinIO o el respaldo local con cuota)."""
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    clave, _tam = file_storage.upload_file(contenido, nombre, carpeta, version, tipo, organization_id=org)
    return clave, hashlib.sha256(contenido).hexdigest()


def url_firmada(clave: str, org: str) -> Optional[str]:
    """URL firmada con caducidad (S3: directa al bucket, también para el vídeo; local: la de la API con token)."""
    if not clave:
        return None
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    try:
        return file_storage.generate_presigned_url(clave, organization_id=org)
    except Exception:  # sin almacén, sin enlace (la pantalla lo dice
        logger.warning("sin URL firmada para %s", clave, exc_info=True)
        return None


def bytes_de(clave: str, org: str) -> bytes:
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    try:
        return file_storage.get_file_bytes(clave, organization_id=org)
    except FileNotFoundError:
        raise error(404, "no_encontrado", que="documento")


def borrar_fichero(clave: Optional[str], org: str) -> None:
    if not clave:
        return
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    try:
        file_storage.delete_file(clave, organization_id=org)
    except Exception:
        logger.warning("no se pudo borrar %s del almacén", clave, exc_info=True)


def pdf_sencillo(db, org: str, idioma: Optional[str], titulo: str, parrafos: list[str],
                 filas: Optional[list[list]] = None, pie: Optional[str] = None) -> bytes:
    """PDF con la marca de la empresa (certificados, SLA, evidencias): título, párrafos y una tabla opcional."""
    # import tardío: reportlab.lib.pagesizes no se carga al arrancar
    from reportlab.lib.pagesizes import A4
    # import tardío: reportlab.lib.styles no se carga al arrancar
    from reportlab.lib.styles import ParagraphStyle
    # import tardío: reportlab.lib.units no se carga al arrancar
    from reportlab.lib.units import cm
    # import tardío: reportlab.platypus no se carga al arrancar
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    # import tardío: app.services._pdf_marca carga reportlab.lib, que no se carga al arrancar
    from app.services._pdf_marca import marca_de_organizacion, marco_de_marca
    # import tardío: app.services.invoice_pdf carga reportlab.lib, que no se carga al arrancar
    from app.services.invoice_pdf import _esc, _fuentes
    normal, negrita = _fuentes(idioma)
    marca = marca_de_organizacion(db, org)
    cabecera, pie_de_marca = marco_de_marca(marca, idioma, normal, negrita)
    color = marca.paleta.color
    est_t = ParagraphStyle("t", fontName=negrita, fontSize=18, leading=24, textColor=color("texto_principal"))
    est_c = ParagraphStyle("c", fontName=normal, fontSize=11, leading=16, textColor=color("texto_principal"))
    est_p = ParagraphStyle("p", fontName=normal, fontSize=8, leading=11, textColor=color("texto_secundario"))
    partes = [*cabecera, Paragraph(_esc(titulo), est_t), Spacer(1, 10)]
    partes += [Paragraph(_esc(p), est_c) for p in parrafos if p]
    if filas:
        tabla = Table([[Paragraph(_esc(c), est_c) for c in f] for f in filas], repeatRows=1)
        tabla.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.25, color("linea_separadora")),
                                   ("FONTNAME", (0, 0), (-1, 0), negrita),
                                   ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        partes += [Spacer(1, 10), tabla]
    if pie:
        partes += [Spacer(1, 14), Paragraph(_esc(pie), est_p)]
    partes += pie_de_marca
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                      bottomMargin=2 * cm, title=titulo).build(partes)
    return buf.getvalue()
