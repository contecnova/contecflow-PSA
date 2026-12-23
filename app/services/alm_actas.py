"""Actas de entrega y devolución de activos (licencias y hardware, fase 1 — 16-11-2026).

Cuando un activo pasa a una persona (o vuelve de ella) se emite un acta:
checklist configurable (`ALM_HANDOVER_CHECKLIST`), estado físico,
observaciones, un PDF guardado en el sistema de documentos y una solicitud de
firma en el módulo de firma electrónica (`esign_service`), con el proveedor
de `ALM_ACT_ESIGN_PROVIDER`:

- ``manual`` (por defecto): firma en la aplicación. La persona entra en su acta
  y pulsa «Firmar»; queda la fecha, la IP y la huella del PDF (firma
  electrónica simple, con la evidencia en el historial inmutable).
- ``docusign`` / ``adobe_sign``: el proveedor envía el documento; el webhook de
  firma actualiza el sobre y el acta lee su estado (`sincronizar`).

Las fotos del estado (y cualquier documento) van al gestor documental, con su PDF
o imagen validados como cualquier subida. D-27 (01-12-2026, migración 257): ya no hay
tabla `alm_adjuntos`; cada adjunto es un enlace del documento (`documentos_enlaces`)
con su activo, su acta o su factura (`alm_asset`, `alm_acta`, `alm_factura`) y la clase
del adjunto en `rol`. El id del adjunto es el de su primer enlace (activo, acta, factura).

Sin persona que firme (titular proyecto, cliente...) el acta queda
``unsigned``: sirve de constancia, sin firma.

Auditorías F7 (30-11-2026, docs/AUDITORIAS.md §16): el checklist del acta vive en el motor de
formularios común. Sus elementos son las preguntas (`ok_nok_na` sin N/A) de la plantilla de actas de
la empresa (una versión congelada por cada lista distinta de elementos) y lo marcado son las
respuestas del envío del acta (`frm_envios`, mismo id que el acta). `checklist_del_acta` lo devuelve
con la forma de siempre (`[{item, ok, note}]`); la columna `alm_actas.checklist` se retiró en la
migración 242 tras copiarla y comprobarla fila a fila.

Cierre de F7 (01-12-2026): los modales que capturan el checklist (asignar, devolver y registrar la
recepción de una devolución) lo pintan con el ejecutor común (`RellenarFormulario`/`CampoDePregunta`)
a partir de `formulario_de_acta`: la definición de la plantilla `acta_alm` del catálogo de formularios
(la versión vigente si es la de la configuración de la empresa; si la configuración cambió y aún no se
ha emitido ningún acta con ella, la definición que se publicará con la primera).
"""
from __future__ import annotations

import hashlib
import io
import logging
import uuid
from dataclasses import dataclass
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.core import timeutil
from app.core.errores import ErrorDeDominio
from app.models.alm import ALMActa, ALMAsignacion, ALMAsset
from app.services.formato_regional import IDIOMA_DE_RESPALDO
from app.core.codigos_de_error import error
from app.models.alm import ALMFacturaProveedor
from app.models.documents import Document, DocumentVersion, DocumentoEnlace
from app.models.esign import ESignEnvelope, ESignProvider, ESignSigner, ESignStatus
from app.models.user import User, UserPreference
from app.services.alm_ajustes import ajuste_bool, ajuste_lista, ajuste_str
from app.services.documentos.tipos import asignar
from app.services.documents_service import validate_upload
from app.services.esign_service import create_provider_envelope, mark_signer_signed, void_envelope
from app.services.etiquetas_legibles import nombre_de_fichero
from app.services.formularios import adaptadores, modulos
from app.services.settings_service import por_empresa as _pe
from app.services.textos_de_salida import rotulo
from xml.sax.saxutils import escape

logger = logging.getLogger(__name__)

TIPOS_DE_ACTA = ("delivery", "return")
TIPOS_DE_ADJUNTO = ("photo", "disposal_certificate", "invoice", "other")

#: D-27: entidad del enlace de cada ficha de ALM, en el orden en que el primero da el id del adjunto.
ENLACES_DE_ADJUNTO = (("asset_id", "alm_asset"), ("act_id", "alm_acta"), ("invoice_id", "alm_factura"))


@dataclass(frozen=True)
class AdjuntoDeALM:
    """Lo que devuelve `adjuntar`: el id del adjunto (su primer enlace) y su documento."""
    id: str
    document_id: str


def actas_activadas(db: Session, org: Optional[str]) -> bool:
    return ajuste_bool(db, "ALM_HANDOVER_ACT_ENABLED", org)


def checklist_de(db: Session, org: Optional[str]) -> list[str]:
    """Los códigos del checklist de la empresa (la interfaz los traduce: `alm.chk_<código>`)."""
    return ajuste_lista(db, "ALM_HANDOVER_CHECKLIST", org)


ORIGEN_FRM = "acta_alm"


def _guardar_checklist(db: Session, acta: ALMActa, lista: list[dict], actor=None) -> None:
    """El checklist del acta en el motor común: definición (versión congelada) y respuestas."""
    # import tardío: los tests sustituyen `idioma`
    from app.services.formato_regional import idioma
    org = acta.organization_id
    plantilla = modulos.plantilla_de_modulo(db, org, uso="acta", clave="acta_alm",
                                            nombres=dict(adaptadores.NOMBRES["acta"]),
                                            usuario_id=getattr(actor, "id", None))
    definicion = adaptadores.acta_definicion(lista, idioma(db, org_id=org) or IDIOMA_DE_RESPALDO)
    version = modulos.definir(db, plantilla, definicion, usuario_id=getattr(actor, "id", None))
    d = modulos.definicion(db, version)
    modulos.guardar_envio(db, org, uso="acta", origen_tipo=ORIGEN_FRM, origen_id=acta.id, version=version,
                          respuestas=adaptadores.acta_respuestas(d, lista), usuario_id=getattr(actor, "id", None),
                          estado="enviado", definicion_=d)


def formulario_de_acta(db: Session, org: Optional[str]) -> dict:
    """La definición del checklist para las pantallas (`GET /alm/actas/formulario`), del catálogo de
    formularios: `{version_id, version, definicion}`. No escribe nada: si la configuración
    (`ALM_HANDOVER_CHECKLIST`) aún no tiene versión publicada, devuelve la definición normalizada que
    `_guardar_checklist` publicará con la primera acta (`version_id` nulo)."""
    # import tardío: los tests sustituyen `idioma`
    from app.services.formato_regional import idioma
    datos = adaptadores.acta_definicion(checklist_de(db, org), idioma(db, org_id=org) or IDIOMA_DE_RESPALDO)
    plantilla = modulos.plantilla_por_clave(db, org, "acta_alm") if org is not None else None
    version = modulos.vigente_si_igual(db, plantilla, datos)
    if version is not None:
        return {"version_id": version.id, "version": version.numero, "definicion": modulos.definicion(db, version)}
    return {"version_id": None, "version": None, "definicion": modulos.limpia(datos)}


def checklist_del_acta(db: Session, acta: ALMActa) -> list[dict]:
    """`[{item, ok, note}]` del acta, leído del motor común (F7)."""
    e = modulos.envio(db, acta.organization_id, ORIGEN_FRM, acta.id)
    if e is None:
        return []
    return adaptadores.acta_desde_motor(modulos.definicion_de_envio(db, e), e.respuestas)


def _normalizar_checklist(db: Session, org, checklist: Optional[list]) -> list[dict]:
    """Una fila por elemento de la plantilla; lo que no llegó queda sin marcar."""
    recibido = {}
    for fila in checklist or []:
        if isinstance(fila, dict) and fila.get("item"):
            recibido[str(fila["item"])[:60]] = {"ok": bool(fila.get("ok")), "note": (fila.get("note") or "")[:300]}
    salida = []
    for item in checklist_de(db, org):
        r = recibido.pop(item, {"ok": False, "note": ""})
        salida.append({"item": item, **r})
    for item, r in recibido.items():   # elementos añadidos a mano en el acta
        salida.append({"item": item, **r})
    return salida


# ── PDF ───────────────────────────────────────────────────────────────────────

_TEXTOS = {
    "es": {"delivery": "Acta de entrega de equipo", "return": "Acta de devolución de equipo",
           "asset": "Equipo", "serial": "N.º de serie", "tag": "Etiqueta", "holder": "Persona",
           "issued_by": "Emitida por", "date": "Fecha", "condition": "Estado físico", "checklist": "Comprobaciones",
           "yes": "Sí", "no": "No", "observations": "Observaciones", "loan_due": "Devolución prevista",
           "sign": "Firma de la persona", "legal": "La persona declara recibir (o devolver) el equipo en el estado descrito."},
    "en": {"delivery": "Equipment delivery act", "return": "Equipment return act",
           "asset": "Equipment", "serial": "Serial number", "tag": "Asset tag", "holder": "Person",
           "issued_by": "Issued by", "date": "Date", "condition": "Physical condition", "checklist": "Checks",
           "yes": "Yes", "no": "No", "observations": "Observations", "loan_due": "Due back",
           "sign": "Signature", "legal": "The person declares receiving (or returning) the equipment as described."},
    "zh": {"delivery": "设备交付单", "return": "设备归还单",
           "asset": "设备", "serial": "序列号", "tag": "资产标签", "holder": "人员",
           "issued_by": "签发人", "date": "日期", "condition": "外观状态", "checklist": "检查项",
           "yes": "是", "no": "否", "observations": "备注", "loan_due": "预计归还日期",
           "sign": "本人签名", "legal": "本人确认已按上述状态接收（或归还）该设备。"},
}

#: 16-11-2026: el acta salía en español o inglés y el chino caía al inglés
#: (y las fuentes base de reportlab no tienen glifos CJK). Ahora sale en el
#: idioma de la persona del acta (sus preferencias; si no, el de la plataforma)
#: y el chino usa la fuente CID estándar STSong-Light, que no requiere ficheros.
_FUENTE_CJK = "STSong-Light"


def _idioma_del_acta(db: Session, asignacion: ALMAsignacion) -> str:
    idioma = None
    if asignacion.holder_type == "user" and asignacion.holder_user_id:
        pref = db.query(UserPreference).filter(UserPreference.user_id == asignacion.holder_user_id).first()
        idioma = getattr(pref, "language", None)
    idioma = (idioma or _pe.idioma_de_empresa(db, registro=asignacion) or IDIOMA_DE_RESPALDO)[:2].lower()  # 18-11-2026
    return idioma if idioma in _TEXTOS else "en"


def _fuentes(idioma: str) -> tuple[str, str]:
    """(normal, negrita) para el idioma; en chino, la CID registrada una vez."""
    if idioma != "zh":
        return "Helvetica", "Helvetica-Bold"
    # import tardío: reportlab.pdfbase no se carga al arrancar
    from reportlab.pdfbase import pdfmetrics
    # import tardío: reportlab.pdfbase.cidfonts no se carga al arrancar
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    if _FUENTE_CJK not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(UnicodeCIDFont(_FUENTE_CJK))
    return _FUENTE_CJK, _FUENTE_CJK


def _pdf(db: Session, acta: ALMActa, activo: ALMAsset, titular: str, emisor: str, checklist: list[dict],
         asignacion: ALMAsignacion) -> bytes:
    # import tardío: reportlab.lib.pagesizes no se carga al arrancar
    from reportlab.lib.pagesizes import A4
    # import tardío: reportlab.lib.styles no se carga al arrancar
    from reportlab.lib.styles import getSampleStyleSheet
    # import tardío: reportlab.lib.units no se carga al arrancar
    from reportlab.lib.units import cm
    # import tardío: reportlab.platypus no se carga al arrancar
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    # import tardío: reportlab.lib no se carga al arrancar
    from reportlab.lib import colors
    # import tardío: app.services._pdf_marca carga reportlab.lib, que no se carga al arrancar
    from app.services._pdf_marca import marca_de_organizacion

    idioma = _idioma_del_acta(db, asignacion)
    tx = _TEXTOS[idioma]
    normal, negrita = _fuentes(idioma)
    marca = marca_de_organizacion(db, acta.organization_id)
    paleta = marca.paleta
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    st = getSampleStyleSheet()
    for nombre in ("Title", "Heading3", "BodyText", "Italic"):
        st[nombre].fontName = negrita if nombre in ("Title", "Heading3") else normal
    e = lambda v: escape(str(v)) if v not in (None, "") else "—"  # noqa: E731
    filas = [
        [tx["asset"], e(activo.name)], [tx["serial"], e(activo.serial_number)], [tx["tag"], e(activo.asset_tag)],
        [tx["holder"], e(titular)], [tx["issued_by"], e(emisor)],
        [tx["date"], timeutil.today().isoformat()], [tx["condition"], e(acta.condition)],
    ]
    if asignacion.mode == "loan" and asignacion.valid_to:
        filas.append([tx["loan_due"], asignacion.valid_to.isoformat()])
    tabla = Table(filas, colWidths=[5 * cm, 11 * cm])
    tabla.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), normal),
                               ("FONTNAME", (0, 0), (0, -1), negrita),
                               ("TEXTCOLOR", (0, 0), (0, -1), paleta.color("acento")),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    # 01-12-2026: el texto de cada elemento en el idioma del documento (antes se imprimía su código,
    # p. ej. `charger`); un elemento añadido a mano no está en el catálogo y sale tal cual.
    chk = Table([[e(rotulo("alm.chk", c["item"], idioma)), tx["yes"] if c["ok"] else tx["no"], e(c.get("note"))]
                 for c in checklist] or [["—", "", ""]],
                colWidths=[6 * cm, 2 * cm, 8 * cm])
    chk.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                             ("FONTNAME", (0, 0), (-1, -1), normal)]))
    contenido = [Paragraph(e(tx[acta.kind]), st["Title"]), Spacer(1, 10), tabla, Spacer(1, 14),
                 Paragraph(tx["checklist"], st["Heading3"]), chk, Spacer(1, 12),
                 Paragraph(tx["observations"], st["Heading3"]), Paragraph(e(acta.observations), st["BodyText"]),
                 Spacer(1, 18), Paragraph(tx["legal"], st["Italic"]), Spacer(1, 36),
                 Paragraph(f"{tx['sign']}: ______________________________", st["BodyText"])]
    doc.build(contenido)
    return buf.getvalue()


# ── Documentos ────────────────────────────────────────────────────────────────

def guardar_documento(db: Session, actor, contenido: bytes, nombre: str, mime: str, titulo: str,
                      categoria: str = "other", validar: bool = True) -> str:
    """Sube el fichero al almacén de documentos y crea su `Document` (versión 1). Devuelve el id."""
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    if validar:
        validate_upload(nombre, mime, contenido)
    # 29-11-2026 (revisión multitenant): la empresa en la ruta (antes `documents/alm/` común a todas).
    clave, tam = file_storage.upload_file(file_content=contenido, file_name=nombre, document_id="alm",
                                          version_num=1, content_type=mime,
                                          organization_id=getattr(actor, "organization_id", None))
    doc = Document(title=titulo[:255], created_by=getattr(actor, "id", None))
    db.add(doc)
    db.flush()
    asignar(db, doc, categoria)     # F5 (docs/DOCUMENTOS.md §27.6): la categoría es el tipo de esa clave
    db.add(DocumentVersion(document_id=doc.id, version_num=1, file_key=clave, file_name=nombre[:255],
                           file_size=tam, file_mime_type=mime, change_note="ALM",
                           created_by=getattr(actor, "id", None)))
    db.flush()
    return doc.id


def _ultimas_versiones(db: Session, document_ids) -> dict:
    """{documento: su última versión} de muchos documentos, en una consulta."""
    ids = {i for i in document_ids if i}
    if not ids:
        return {}
    return {v.document_id: v for v in db.query(DocumentVersion).filter(DocumentVersion.document_id.in_(ids))
            .order_by(DocumentVersion.version_num)}


def _url_de_version(v) -> Optional[str]:
    """URL de descarga temporal de una versión (quien llama ya comprobó el permiso)."""
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    if v is None or not v.file_key:
        return None
    try:
        return file_storage.generate_presigned_url(v.file_key)
    except Exception:
        logger.warning("sin URL para el documento %s", v.document_id, exc_info=True)
        return None


def _huella(db: Session, document_id: Optional[str]) -> Optional[str]:
    if not document_id:
        return None
    v = db.query(DocumentVersion).filter(DocumentVersion.document_id == document_id).first()
    return hashlib.sha256((v.file_key or "").encode()).hexdigest() if v else None


# ── Crear, firmar, sincronizar ────────────────────────────────────────────────

def crear_acta(db: Session, asignacion: ALMAsignacion, kind: str, actor, *, checklist: Optional[list] = None,
               condition: Optional[str] = None, observations: Optional[str] = None) -> ALMActa:
    """Emite el acta de la asignación (no confirma). Si el PDF o la firma fallan, el
    acta queda emitida sin ellos y se puede regenerar (`regenerar`)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.alm_asignaciones import registrar_evento
    if kind not in TIPOS_DE_ACTA:
        raise ErrorDeDominio(422, "alm_acta_tipo_invalido")
    if condition and condition not in ("new", "good", "fair", "poor"):
        raise ErrorDeDominio(422, "alm_estado_fisico_invalido")
    activo = asignacion.asset
    acta = ALMActa(kind=kind, assignment_id=asignacion.id, asset_id=activo.id,
                   signer_user_id=asignacion.holder_user_id if asignacion.holder_type == "user" else None,
                   issued_by=getattr(actor, "id", None),
                   condition=condition or getattr(activo.condition, "value", activo.condition),
                   observations=(observations or None),
                   status="pending_signature" if asignacion.holder_type == "user" else "unsigned")
    acta.organization_id = asignacion.organization_id
    db.add(acta)
    db.flush()
    _guardar_checklist(db, acta, _normalizar_checklist(db, asignacion.organization_id, checklist), actor)
    _documento_y_firma(db, acta, actor)
    registrar_evento(db, evento="act_created", resource_type="asset", asignacion=asignacion,
                     actor_id=getattr(actor, "id", None), datos={"act_id": acta.id, "kind": kind})
    return acta


def _documento_y_firma(db: Session, acta: ALMActa, actor) -> None:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.alm_asignaciones import nombre_de_titular
    asignacion = acta.assignment
    try:
        titular = nombre_de_titular(db, asignacion.holder_type, asignacion.holder_id) or ""
        emisor = getattr(actor, "full_name", None) or ""
        contenido = _pdf(db, acta, acta.asset, titular, emisor, checklist_del_acta(db, acta), asignacion)
        with db.begin_nested():
            acta.document_id = guardar_documento(
                db, actor, contenido, f"acta-{acta.kind}-{acta.asset.asset_tag or nombre_de_fichero(acta.asset.name)}.pdf",
                "application/pdf", f"{acta.kind} · {acta.asset.name}", categoria="legal", validar=False)
    except Exception as exc:
        # M90 (auditoría 22-11-2026): el fallo ya no se traga: queda como evento
        # del activo (historial visible) además del log; el acta existe y se
        # puede regenerar.
        logger.exception("acta %s: no se pudo generar o guardar el PDF", acta.id)
        _anotar_fallo(db, acta, actor, "act_pdf_failed", exc)
        return
    if acta.signer_user_id and acta.document_id:
        try:
            with db.begin_nested():
                _pedir_firma(db, acta, actor)
        except Exception as exc:
            logger.exception("acta %s: no se pudo crear la solicitud de firma", acta.id)
            _anotar_fallo(db, acta, actor, "act_signature_failed", exc)


def _anotar_fallo(db: Session, acta: ALMActa, actor, evento: str, exc: Exception) -> None:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.alm_asignaciones import registrar_evento
    try:
        registrar_evento(db, evento=evento, resource_type="asset", asignacion=acta.assignment,
                         actor_id=getattr(actor, "id", None),
                         datos={"act_id": acta.id, "error": type(exc).__name__})
    except Exception:
        logger.warning("acta %s: no se pudo anotar el fallo", acta.id, exc_info=True)


def _pedir_firma(db: Session, acta: ALMActa, actor) -> None:
    firmante = db.get(User, acta.signer_user_id)
    if firmante is None or not firmante.email:
        return
    try:
        proveedor = ESignProvider(ajuste_str(db, "ALM_ACT_ESIGN_PROVIDER", acta.organization_id) or "manual")
    except ValueError:
        proveedor = ESignProvider.manual
    doc = db.get(Document, acta.document_id)
    sobre = ESignEnvelope(document_id=acta.document_id, provider=proveedor, created_by_id=getattr(actor, "id", None),
                          subject=f"{acta.kind}: {acta.asset.name}"[:500], status=ESignStatus.draft)
    sobre.organization_id = acta.organization_id
    sobre.signers = [ESignSigner(name=firmante.full_name or firmante.email, email=firmante.email,
                                 routing_order=1, user_id=firmante.id)]
    resultado = create_provider_envelope(sobre, doc, db) if proveedor != ESignProvider.manual else \
        {"provider_envelope_id": None, "signing_url": None, "status": ESignStatus.sent}
    sobre.provider_envelope_id = resultado.get("provider_envelope_id")
    sobre.signing_url = resultado.get("signing_url")
    sobre.status = resultado.get("status", ESignStatus.sent)
    if sobre.status == ESignStatus.sent:
        sobre.sent_at = timeutil.utcnow()
    for s in sobre.signers:
        s.organization_id = acta.organization_id
    db.add(sobre)
    db.flush()
    acta.envelope_id = sobre.id
    _avisar_firmante(db, acta)


def _avisar_firmante(db: Session, acta: ALMActa) -> None:
    try:
        from app.services.notifications import notify_user
        from app.services.alm_ajustes import texto_de_aviso
        notify_user(db, acta.signer_user_id, "system", texto_de_aviso("act_to_sign_title", nombre=acta.asset.name),
                    body=texto_de_aviso(f"act_to_sign_{acta.kind}"), resource="alm_act", resource_id=acta.id,
                    action_url="/my-equipment")
    except Exception:
        logger.warning("acta %s: no se pudo avisar a quien firma", acta.id, exc_info=True)


def regenerar(db: Session, acta_id: str, actor) -> ALMActa:
    """Vuelve a generar el PDF y la solicitud de firma de un acta que no los tiene."""
    acta = _acta(db, acta_id)
    if acta.status == "signed":
        raise ErrorDeDominio(409, "alm_acta_ya_firmada")
    if acta.document_id and (acta.envelope_id or not acta.signer_user_id):
        return acta
    if not acta.document_id:
        _documento_y_firma(db, acta, actor)
    elif acta.signer_user_id and not acta.envelope_id:
        with db.begin_nested():
            _pedir_firma(db, acta, actor)
    db.commit()
    return acta


def _acta(db: Session, acta_id: str) -> ALMActa:
    acta = db.query(ALMActa).filter(ALMActa.id == acta_id).first()
    if acta is None:
        raise ErrorDeDominio(404, "alm_acta_no_encontrada")
    return acta


def sincronizar(db: Session, acta: ALMActa, confirmar: bool = True) -> ALMActa:
    """El estado del sobre manda: si el proveedor la completó, el acta queda firmada.

    M90 (auditoría 22-11-2026): con `confirmar=False` (las LECTURAS, `serializar`)
    no se confirma nada: un GET ya no hace commit; el estado se refleja en la
    respuesta y lo guarda la siguiente escritura o el aviso del proveedor.
    """
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.alm_asignaciones import registrar_evento
    if acta.status != "pending_signature" or not acta.envelope_id:
        return acta
    sobre = db.get(ESignEnvelope, acta.envelope_id)
    if sobre is None:
        return acta
    estado = getattr(sobre.status, "value", sobre.status)
    if estado == ESignStatus.completed.value:
        acta.status = "signed"
        acta.signed_at = sobre.completed_at or timeutil.utcnow()
        registrar_evento(db, evento="act_signed", resource_type="asset", asignacion=acta.assignment,
                         actor_id=acta.signer_user_id, datos={"act_id": acta.id, "provider": getattr(sobre.provider, "value", sobre.provider)})
        if confirmar:
            db.commit()
    elif estado in (ESignStatus.voided.value, ESignStatus.declined.value):
        acta.status = "void"
        if confirmar:
            db.commit()
    return acta


def firmar(db: Session, acta_id: str, usuario, ip: Optional[str] = None) -> ALMActa:
    """Firma en la aplicación (proveedor ``manual``): solo la persona del acta."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.alm_asignaciones import registrar_evento
    acta = _acta(db, acta_id)
    if acta.signer_user_id != getattr(usuario, "id", None):
        raise ErrorDeDominio(403, "alm_acta_no_es_tuya")
    if acta.status == "signed":
        raise ErrorDeDominio(409, "alm_acta_ya_firmada")
    if acta.status != "pending_signature":
        raise ErrorDeDominio(409, "alm_acta_no_firmable")
    if not acta.envelope_id:
        raise ErrorDeDominio(409, "alm_acta_sin_solicitud")
    sobre = db.get(ESignEnvelope, acta.envelope_id)
    if sobre is None or getattr(sobre.provider, "value", sobre.provider) != ESignProvider.manual.value:
        raise ErrorDeDominio(409, "alm_acta_firma_externa")
    firmante = db.query(ESignSigner).filter(ESignSigner.envelope_id == sobre.id,
                                            ESignSigner.user_id == usuario.id).first()
    if firmante is None:
        raise ErrorDeDominio(403, "alm_acta_no_es_tuya")
    mark_signer_signed(db, firmante, sobre)   # confirma; con un firmante completa el sobre
    acta = _acta(db, acta_id)
    acta.status = "signed"
    acta.signed_at = timeutil.utcnow()
    registrar_evento(db, evento="act_signed", resource_type="asset", asignacion=acta.assignment,
                     actor_id=usuario.id, datos={"act_id": acta.id, "provider": "manual", "ip": ip,
                                                 "document_sha256": _huella(db, acta.document_id)})
    db.commit()
    db.refresh(acta)
    return acta


def anular(db: Session, acta_id: str, actor, motivo: Optional[str]) -> ALMActa:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.alm_asignaciones import registrar_evento
    acta = _acta(db, acta_id)
    if acta.status == "signed":
        raise ErrorDeDominio(409, "alm_acta_ya_firmada")
    acta.status = "void"
    if acta.envelope_id:
        sobre = db.get(ESignEnvelope, acta.envelope_id)
        if sobre is not None:
            void_envelope(db, sobre)
    registrar_evento(db, evento="cancelled", resource_type="asset", asignacion=acta.assignment,
                     actor_id=getattr(actor, "id", None), motivo=motivo, datos={"act_id": acta.id})
    db.commit()
    return acta


# ── Adjuntos ──────────────────────────────────────────────────────────────────

def adjuntar(db: Session, actor, contenido: bytes, nombre: str, mime: str, *, kind: str = "photo",
             asset_id: Optional[str] = None, act_id: Optional[str] = None,
             invoice_id: Optional[str] = None) -> AdjuntoDeALM:
    if kind not in TIPOS_DE_ADJUNTO:
        raise ErrorDeDominio(422, "alm_adjunto_tipo_invalido")
    org = None
    titulo = nombre
    if act_id:
        acta = _acta(db, act_id)
        asset_id = asset_id or acta.asset_id
        org = acta.organization_id
    if asset_id:
        activo = db.query(ALMAsset).filter(ALMAsset.id == asset_id).first()
        if activo is None:
            raise ErrorDeDominio(404, "alm_activo_no_encontrado")
        org = org or activo.organization_id
        titulo = f"{activo.name} · {nombre}"
    if invoice_id:
        f = db.query(ALMFacturaProveedor).filter(ALMFacturaProveedor.id == invoice_id).first()
        if f is None:
            raise ErrorDeDominio(404, "alm_factura_no_encontrada")
        org = org or f.organization_id
    doc_id = guardar_documento(db, actor, contenido, nombre, mime, titulo)
    fichas = {"asset_id": asset_id, "act_id": act_id, "invoice_id": invoice_id}
    enlaces = []
    for campo, entidad in ENLACES_DE_ADJUNTO:
        if fichas[campo]:
            e = DocumentoEnlace(id=str(uuid.uuid4()), organization_id=org or getattr(actor, "organization_id", None),
                                documento_id=doc_id, entidad=entidad, entidad_id=str(fichas[campo]), rol=kind,
                                created_by=getattr(actor, "id", None))
            db.add(e)
            enlaces.append(e)
    if not enlaces:
        raise error(422, "campo_obligatorio", campo="asset_id")
    db.commit()
    return AdjuntoDeALM(id=enlaces[0].id, document_id=doc_id)


def adjuntos(db: Session, *, asset_id=None, act_id=None, invoice_id=None) -> list[dict]:
    """Los adjuntos de un activo, un acta o una factura (D-27: los documentos enlazados con esa ficha)."""
    filtro = {"asset_id": asset_id, "act_id": act_id, "invoice_id": invoice_id}
    docs = None
    for campo, entidad in ENLACES_DE_ADJUNTO:
        if filtro[campo]:
            ids = {d for (d,) in db.query(DocumentoEnlace.documento_id).filter(
                DocumentoEnlace.entidad == entidad, DocumentoEnlace.entidad_id == str(filtro[campo]))}
            docs = ids if docs is None else docs & ids
    if not docs:
        return []
    por_doc: dict = {}
    for e in db.query(DocumentoEnlace).filter(DocumentoEnlace.documento_id.in_(list(docs)),
                                              DocumentoEnlace.entidad.in_([x for _c, x in ENLACES_DE_ADJUNTO])):
        por_doc.setdefault(e.documento_id, {})[e.entidad] = e
    filas = []
    for doc_id, enlaces in por_doc.items():
        primero = next(enlaces[x] for _c, x in ENLACES_DE_ADJUNTO if x in enlaces)
        filas.append((primero, doc_id, enlaces))
    filas.sort(key=lambda f: (f[0].created_at is None, f[0].created_at), reverse=True)
    salida = []
    versiones = _ultimas_versiones(db, por_doc)
    for primero, doc_id, enlaces in filas:
        v = versiones.get(doc_id)
        fichas = {campo: (enlaces[entidad].entidad_id if entidad in enlaces else None)
                  for campo, entidad in ENLACES_DE_ADJUNTO}
        salida.append({"id": primero.id, "kind": primero.rol or "photo", "act_id": fichas["act_id"],
                       "asset_id": fichas["asset_id"], "invoice_id": fichas["invoice_id"], "document_id": doc_id,
                       "file_name": v.file_name if v else None, "mime": v.file_mime_type if v else None,
                       "url": _url_de_version(v),
                       "created_at": primero.created_at.isoformat() if primero.created_at else None})
    return salida


# ── Lectura ───────────────────────────────────────────────────────────────────

def serializar(db: Session, acta: ALMActa, con_url: bool = True) -> dict:
    return _serializar_varias(db, [acta], con_url)[0]


def _actas_con_adjuntos(db: Session, act_ids: list[str]) -> set:
    return {i for (i,) in db.query(DocumentoEnlace.entidad_id).filter(
        DocumentoEnlace.entidad == "alm_acta", DocumentoEnlace.entidad_id.in_(act_ids)).distinct()}


def _serializar_varias(db: Session, actas: list[ALMActa], con_url: bool = True) -> list[dict]:
    """Las fichas de varias actas leyendo sobres, nombres, checklists y documentos de una vez (PENDIENTE 89)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.alm_asignaciones import nombres_de_titulares
    if not actas:
        return []
    sobres = {s.id: s for s in db.query(ESignEnvelope).filter(
        ESignEnvelope.id.in_({a.envelope_id for a in actas if a.envelope_id} or {""}))}
    for acta in actas:
        sincronizar(db, acta, confirmar=False)   # M90: una lectura no confirma
    titulares = nombres_de_titulares(db, [(a.assignment.holder_type, a.assignment.holder_id) for a in actas if a.assignment])
    envios = modulos.envios(db, ORIGEN_FRM, [a.id for a in actas])
    definiciones = modulos.definiciones(db, [e.version_id for e in envios.values()])
    versiones = _ultimas_versiones(db, [a.document_id for a in actas]) if con_url else {}
    con_adjuntos = _actas_con_adjuntos(db, [a.id for a in actas]) if con_url else set()
    salida = []
    for acta in actas:
        e = envios.get(acta.id)
        checklist = [] if e is None else adaptadores.acta_desde_motor(
            definiciones.get(e.version_id) or {"secciones": []}, e.respuestas)
        salida.append(_ficha(acta, checklist, sobres.get(acta.envelope_id), titulares,
                             _url_de_version(versiones.get(acta.document_id)) if con_url else None,
                             adjuntos(db, act_id=acta.id) if acta.id in con_adjuntos else []))
    return salida


def _ficha(acta: ALMActa, checklist: list[dict], sobre, titulares: dict, pdf_url: Optional[str],
           anexos: list[dict]) -> dict:
    a = acta.assignment
    proveedor = getattr(sobre.provider, "value", sobre.provider) if sobre else None
    return {
        "id": acta.id, "kind": acta.kind, "status": acta.status, "assignment_id": acta.assignment_id,
        "asset_id": acta.asset_id, "asset_name": acta.asset.name if acta.asset else None,
        "holder_type": a.holder_type if a else None,
        "holder_name": titulares.get((a.holder_type, a.holder_id)) if a else None,
        "signer_user_id": acta.signer_user_id, "signer_name": acta.signer.full_name if acta.signer else None,
        "checklist": checklist, "condition": acta.condition, "observations": acta.observations,
        "document_id": acta.document_id, "pdf_url": pdf_url,
        "esign_provider": proveedor, "signed_at": acta.signed_at.isoformat() if acta.signed_at else None,
        "created_at": acta.created_at.isoformat() if acta.created_at else None,
        "attachments": anexos,
    }


def listar(db: Session, *, asset_id=None, assignment_id=None, signer_user_id=None, status=None) -> list[dict]:
    q = db.query(ALMActa)
    if asset_id:
        q = q.filter(ALMActa.asset_id == asset_id)
    if assignment_id:
        q = q.filter(ALMActa.assignment_id == assignment_id)
    if signer_user_id:
        q = q.filter(ALMActa.signer_user_id == signer_user_id)
    if status:
        q = q.filter(ALMActa.status == status)
    q = q.options(joinedload(ALMActa.assignment), joinedload(ALMActa.asset), joinedload(ALMActa.signer))
    return _serializar_varias(db, q.order_by(ALMActa.created_at.desc()).all())


def acta_para(db: Session, acta_id: str, usuario, es_gestor: bool) -> ALMActa:
    """El acta, si quien la pide es gestor o la persona que firma (si no, 404)."""
    acta = _acta(db, acta_id)
    if not es_gestor and acta.signer_user_id != getattr(usuario, "id", None):
        raise ErrorDeDominio(404, "alm_acta_no_encontrada")
    return acta

