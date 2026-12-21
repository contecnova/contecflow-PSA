"""Peticiones RGPD: alta, borrado y portabilidad.

Parte de `app.services.cab_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy.orm import Session, joinedload
from app.models.cab import GDPRRequest
from app.models.cab import GDPRRequestType, GDPRRequestStatus
from app.models.imputation import Imputation as Imp
from app.models.user import User as UserModel
from app.services.audit import audit_log
from app.core import timeutil
from app.core.paginacion import Pagina, Paginacion, paginar
from app.core.codigos_de_error import error


# ─── GDPR ─────────────────────────────────────────────────────────────────────

def _de_la_empresa(db: Session, org):
    q = db.query(GDPRRequest)
    return q.filter(GDPRRequest.organization_id == org) if org else q


def list_gdpr_requests(db: Session, pagina: Optional[Paginacion] = None, org: Optional[str] = None) -> Pagina:
    q = _de_la_empresa(db, org).options(
        joinedload(GDPRRequest.subject_user),
        joinedload(GDPRRequest.processor),
    ).order_by(GDPRRequest.created_at.desc(), GDPRRequest.id)
    # Revisión GRC 16-11-2026: `subject_name` llevaba «Usuario eliminado» escrito
    # en castellano; ahora va vacío y `subject_deleted` lo dice (la interfaz lo
    # traduce). `has_export` permite descargar el resultado de acceso/portabilidad.
    return paginar(q, pagina, "gdpr.requests").mapear(lambda r: {
        "id": r.id, "request_type": getattr(r.request_type, "value", r.request_type),
        "status": getattr(r.status, "value", r.status),
        "subject_email": r.subject_email or (r.subject_user.email if r.subject_user else None),
        "subject_name": r.subject_user.full_name if r.subject_user else None,
        # Migración 263: el interesado que solo existe en BI no es «persona eliminada»; nunca se enseña su id.
        "subject_deleted": r.subject_user is None and not r.subject_ref,
        "subject_bi": bool(r.subject_ref),
        # PENDIENTE 59: el interesado y quien la registró (no se muestran) no pueden rechazarla.
        "subject_user_id": r.subject_user_id, "requestor_id": r.requestor_id,
        "deadline": str(r.deadline) if r.deadline else None,
        "completed_at": str(r.completed_at)[:10] if r.completed_at else None,
        "processor": r.processor.full_name if r.processor else None,
        "created_at": str(r.created_at)[:10] if r.created_at else None,
        "notes": r.notes,
        "has_export": _tipo(r) in _CON_COPIA and r.status == GDPRRequestStatus.completed and bool(r.export_data)
                      and not _copia_caducada(db, r),
    })


# ── Copia de los datos: cifrada y con caducidad (auditoría 22-11-2026, A64) ──
#
# `export_data` guardaba la copia de los datos personales EN CLARO y para
# siempre. Ahora se guarda cifrada (`encrypt_value`, la clave de la plataforma)
# y caduca a los `COMPLIANCE_GDPR_EXPORT_TTL_DAYS` días de completarse: al
# pedirla caducada se borra y responde 410; el barrido diario
# (`purgar_copias_caducadas`) las borra aunque nadie las pida.

def _ttl_de_copia(db: Session, org) -> int:
    from app.core.config import settings
    from app.services.settings_service import get_runtime_int
    return int(get_runtime_int(db, "COMPLIANCE_GDPR_EXPORT_TTL_DAYS", org)
               or settings.COMPLIANCE_GDPR_EXPORT_TTL_DAYS)


def _copia_caducada(db: Session, req) -> bool:
    if not req.completed_at:
        return False
    fin = req.completed_at if req.completed_at.tzinfo else req.completed_at.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) > fin + timedelta(days=_ttl_de_copia(db, req.organization_id))


def _guardar_copia(req, datos: dict) -> None:
    from app.core.encryption import encrypt_value
    req.export_data = encrypt_value(json.dumps(datos, default=str))


def _leer_copia(req) -> dict:
    from app.core.encryption import decrypt_value
    crudo = req.export_data or ""
    if not crudo.lstrip().startswith("{"):
        crudo = decrypt_value(crudo) or "{}"
    return json.loads(crudo)


def purgar_copias_caducadas(db: Session, org: Optional[str] = None) -> int:
    """Borra las copias RGPD caducadas de la empresa `org` (barrido diario de
    retención, `app.worker.aplicar_retencion`)."""
    n = 0
    q = db.query(GDPRRequest).filter(GDPRRequest.export_data.isnot(None), GDPRRequest.completed_at.isnot(None))
    if org:
        q = q.filter(GDPRRequest.organization_id == org)
    for req in q.all():
        if _copia_caducada(db, req):
            req.export_data = None
            n += 1
    if n:
        db.commit()
    return n


#: Tipos cuyo resultado es una copia de los datos de la persona (art. 15 y 20).
_CON_COPIA = (GDPRRequestType.access, GDPRRequestType.portability)


def _tipo(req) -> GDPRRequestType:
    return GDPRRequestType(getattr(req.request_type, "value", req.request_type))


def _sujeto(db: Session, user_id: Optional[str], org: Optional[str]):
    """La persona, si es de la empresa (o None)."""
    from app.db.session import _miembros_de
    if not user_id:
        return None
    q = db.query(UserModel).filter(UserModel.id == user_id)
    return (q.filter(_miembros_de(UserModel, org)) if org else q).first()


def _plazo(db: Session, org) -> int:
    """Plazo legal en días: `COMPLIANCE_GDPR_MAX_DAYS` (el mismo que mide el informe)."""
    from app.core.config import settings
    from app.services.settings_service import get_runtime_int
    return int(get_runtime_int(db, "COMPLIANCE_GDPR_MAX_DAYS", org) or settings.COMPLIANCE_GDPR_MAX_DAYS)


def create_gdpr_request(payload, current_user, db: Session) -> dict:
    """Alta de una solicitud RGPD.

    Revisión GRC 16-11-2026: el plazo era 30 días escrito aquí (el ajuste
    `COMPLIANCE_GDPR_MAX_DAYS` sólo lo leía el informe), la persona podía ser
    de otra empresa y la empresa de la solicitud dependía del sellado de la
    sesión.
    """
    org = current_user.organization_id
    if payload.subject_user_id and _sujeto(db, payload.subject_user_id, org) is None:
        raise error(404, "persona_no_existe_en_empresa_rgpd")
    deadline = timeutil.today() + timedelta(days=_plazo(db, org))
    req = GDPRRequest(
        organization_id=org,
        request_type=payload.request_type,
        subject_user_id=payload.subject_user_id or None,
        subject_email=payload.subject_email or None,
        subject_ref=getattr(payload, "subject_ref", None) or None,   # migración 263: interesado solo de BI
        requestor_id=current_user.id,
        notes=payload.notes,
        deadline=deadline,
    )
    db.add(req)
    audit_log(db, current_user, "GDPR_REQUEST", "users",
              payload.subject_user_id or "unknown",
              payload.subject_email or "",
              new_values={"type": getattr(payload.request_type, "value", payload.request_type)})
    db.commit()
    return {"ok": True, "id": req.id, "deadline": str(deadline)}


def _gdpr_erase_user(db: Session, user) -> dict:
    """Supresión de una persona (el mismo borrado que Gobierno del dato). No guarda su correo original."""
    from app.services.supresion_service import suprimir_persona
    detalle = suprimir_persona(db, user)
    # Migracion 189: su ficha de persona externa (y la de proveedor si es freelance).
    from app.services.proveedores.grc import suprimir as suprimir_ficha_de_proveedor
    detalle["tablas"]["proveedor"] = suprimir_ficha_de_proveedor(db, user)
    # Gestor documental F1 (docs/DOCUMENTOS.md §11): fuera sus concesiones personales de documento
    # y de carpeta (los documentos son de la empresa y se conservan).
    from app.services.documentos.rgpd import suprimir_concesiones
    detalle["tablas"]["concesiones_documentales"] = suprimir_concesiones(db, user.id)
    return {"anonymised": True, "tablas": detalle["tablas"], "credenciales": detalle["credenciales"],
            "almacen": detalle["almacen"], "meetings": detalle.get("reuniones"),
            "notebooks": detalle.get("cuadernos"), "pir_reviews": detalle.get("pir"), "analytics": detalle.get("analitica"), "knowledge": detalle.get("conocimiento"), "dashboards": detalle.get("paneles_bi"), "records_kept": ["imputations", "timesheets", "expenses", "overtime_requests"]}


def _gdpr_portability_export(db: Session, user) -> dict:
    """Copia de los datos de la persona (art. 15 acceso y art. 20 portabilidad).

    Revisión GRC 16-11-2026: era un resumen (perfil y NÚMERO de imputaciones)
    con la nota «Solicite el fichero completo al administrador del sistema»,
    cuando quien procesa la solicitud ES el administrador. Ahora lleva sus
    imputaciones y los tickets que abrió, y se descarga desde la solicitud.
    """
    from app.models.service_desk.tickets import Ticket
    imputaciones = db.query(Imp).filter(Imp.user_id == user.id).order_by(Imp.date, Imp.id).all()
    tickets = db.query(Ticket).filter(Ticket.requester_user_id == user.id).order_by(Ticket.created_at).all()
    # 18-11-2026: sus horas extra (pedidas, declaradas, decididas, compensadas) con su línea de tiempo.
    from app.services.horas_extra.consultas import mis_datos as horas_extra_de
    horas_extra = horas_extra_de(db, user.id)
    # 19-11-2026: sus reuniones (como asistente o hablante): lo que dijo, su
    # consentimiento y sus acciones (`app/services/reuniones/rgpd.py`).
    from app.services.reuniones import rgpd as rgpd_reuniones
    reuniones = rgpd_reuniones.copia(db, None, user_id=user.id, email=user.email)
    # Migracion 202: sus cuadernos («Mi cuaderno»), cada página en Markdown (docs/CUADERNO.md).
    from app.services.cuaderno import rgpd as rgpd_cuaderno
    cuadernos = rgpd_cuaderno.copia(db, None, user.id)
    # Migracion 204: procesos BPM que arrancó y pasos que completó, con lo que aportó (docs/BPM.md §GRC).
    from app.services import bpmn_gobierno
    procesos = bpmn_gobierno.copia(db, user.id)
    # Migracion 206: las PIR donde es responsable, participante, autora o aprobadora (docs/PIR.md §5).
    from app.services.pir import rgpd as rgpd_pir
    pir = rgpd_pir.copia(db, user.id)
    # Migracion 212: sus papeles en Certificaciones (responsable, implanta, evalúa, prueba, corrige, cierra).
    from app.services.certificaciones import rgpd as rgpd_cert
    certificaciones = rgpd_cert.copia_de_usuario(db, user.id)
    # Migracion 215: sus conversaciones, preguntas y valoraciones del motor analitico (docs/MOTOR_ANALITICO.md §7).
    from app.services.analitica.gobierno import rgpd as rgpd_analitica
    analitica = rgpd_analitica.copia(db, user.id)
    # Migracion 222: gestor documental (documentos que creó, versiones que subió, concesiones y accesos).
    from app.services.documentos import rgpd as rgpd_documentos
    documentos = rgpd_documentos.copia(db, user.id)
    # Migracion 224: sus preguntas a los documentos con sus citas y dónde están indexados sus documentos.
    from app.services.conocimiento import rgpd as rgpd_conocimiento
    conocimiento = rgpd_conocimiento.copia(db, user.id)
    # Migracion 225: sus papeles en el modulo Auditorias (auditor, auditado, respuestas, evidencias,
    # hallazgos y acciones; lo de Certificaciones va en `certificaciones`) (docs/AUDITORIAS.md §6).
    from app.services.auditorias import rgpd as rgpd_auditorias
    auditorias = rgpd_auditorias.copia(db, user.id)
    # 30-11-2026 (F5b): sus comentarios y reacciones en paneles de BI (docs/MOTOR_ANALITICO.md §17.6).
    from app.services.bi_collaboration_service import rgpd as rgpd_paneles
    paneles = rgpd_paneles.copia(db, user.id)
    # PENDIENTE 25 (06-12-2026): lo suyo en los bloques JSON de BI (`app_settings` `bi.*`).
    from app.services import bi_datos_personales
    bloques_bi = bi_datos_personales.copia(db, user)
    # 10-12-2026 (PENDIENTE 64, hueco GRC): sus preferencias (idioma elegido, tema, densidad, panel). Antes no salían
    # en la copia; la supresión ya las borra en cascada con el usuario (`user_preferences.user_id` ON DELETE CASCADE).
    from app.models.user import UserPreference
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    preferencias = None if pref is None else {
        "language": pref.language, "theme_mode": pref.theme_mode, "accent_color": pref.accent_color,
        "ui_density": pref.ui_density, "sidebar_collapsed": pref.sidebar_collapsed,
        "dashboard_widgets": pref.dashboard_widgets, "extra": pref.extra,
    }
    return {
        **bloques_bi,
        "preferences": preferencias,
        **analitica,
        **documentos,
        **conocimiento,
        **auditorias,
        **paneles,
        "bpm_instances": procesos["bpm_instances"],
        "bpm_steps": procesos["bpm_steps"],
        "pir_reviews": pir["pir_reviews"],
        "pir_actions": pir["pir_actions"],
        **certificaciones,
        "notebooks": cuadernos["notebooks"],
        "notebook_tags": cuadernos["notebook_tags"],
        "meetings": reuniones["meetings"],
        "user": {
            "email": user.email, "full_name": user.full_name,
            "username": user.username, "role": getattr(user.role, "value", user.role),
            "department": user.department,
            "created_at": str(user.created_at)[:10] if user.created_at else None,
        },
        "imputations": [{"date": str(i.date), "hours": i.hours, "project_id": i.project_id,
                         "task_id": i.task_id, "description": i.description} for i in imputaciones],
        "tickets": [{"number": t.number, "title": t.title, "status": str(getattr(t.status, "value", t.status)),
                     "created_at": str(t.created_at)[:19] if t.created_at else None} for t in tickets],
        "overtime_requests": horas_extra,
        # Migracion 189: si es persona externa (o freelance), su ficha de proveedor y accesos.
        "supplier": _datos_de_proveedor(db, user),
        # 23-11-2026: su seguridad de cuenta (sin contraseñas, hashes ni secretos).
        "account_security": _seguridad_de_cuenta(db, user),
        # Migracion 200: sus llamadas al agente de voz (por la huella de su telefono).
        "voice_sessions": _sesiones_de_voz(db, user),
        # 30-11-2026 (inventario GRC/BPM): el resto de tablas con datos de la persona (ausencias, gastos,
        # partes, evaluaciones, tareas, ALM, IA, avisos...), genérico y acotado a la empresa
        # (app/services/rgpd_cobertura.py).
        "other_records": _copia_generica(db, user),
        "data_summary": {"imputations": len(imputaciones), "tickets": len(tickets),
                         "overtime_requests": len(horas_extra), "meetings": reuniones["meetings_count"],
                         "notebook_pages": cuadernos["notebook_pages_count"]},
        "export_date": str(timeutil.today()),
        "format": "JSON",
    }


def _copia_generica(db: Session, user):
    from app.services.rgpd_cobertura import copia_generica
    return copia_generica(db, user)


def _sesiones_de_voz(db: Session, user):
    from app.services.service_desk.voice_agent_service import copia_rgpd
    return copia_rgpd(db, getattr(user, "phone", None), getattr(user, "organization_id", None))


def _seguridad_de_cuenta(db: Session, user):
    from app.services.seguridad_de_cuentas.rgpd import copia
    return copia(db, user)


def _datos_de_proveedor(db: Session, user):
    from app.services.proveedores.grc import datos_personales
    return datos_personales(db, user)


def _de_la_empresa_o_404(db: Session, request_id: str, org):
    req = _de_la_empresa(db, org).filter(GDPRRequest.id == request_id).first()
    if not req:
        raise error(404, "no_encontrado", detail="Solicitud no encontrada", que="solicitud")
    return req


def process_gdpr_request(request_id: str, current_user, db: Session) -> dict:
    org = current_user.organization_id
    req = _de_la_empresa_o_404(db, request_id, org)
    if req.status in (GDPRRequestStatus.completed, GDPRRequestStatus.rejected):
        raise error(409, "solicitud_ya_cerrada")

    tipo = _tipo(req)
    user = _sujeto(db, req.subject_user_id, org)
    # Revisión GRC 16-11-2026: con la persona apuntada pero fuera de la empresa
    # (o borrada a mano), la solicitud se daba por completada sin hacer nada.
    if req.subject_user_id and user is None:
        raise error(404, "rgpd_persona_ya_no_existe")
    # 18-11-2026: la persona también puede ser contacto de un cliente o usuario
    # de su portal (sin cuenta en la aplicación): se le identifica por su email.
    from app.services import datos_personales_de_contactos as contactos_rgpd
    email = (user.email if user else None) or req.subject_email
    es_contacto = bool(contactos_rgpd.contactos_de(db, email, org) or contactos_rgpd.usuarios_del_portal_de(db, email, org))
    # 19-11-2026: también quien solo fue asistente o hablante de una reunión (sin cuenta).
    from app.services.reuniones import rgpd as rgpd_reuniones
    en_reuniones = bool(user is None and email and rgpd_reuniones.hay_datos(db, org, None, email))
    # 24-11-2026 (migración 212): o auditor/consultor externo de Certificaciones (sin cuenta).
    from app.services.certificaciones import rgpd as rgpd_cert
    es_auditor = bool(email and rgpd_cert.auditores_por_email(db, email, org))
    # 09-12-2026 (PENDIENTE 42): o persona traída por un conector del marketplace (p. ej. candidato).
    from app.services.conectores_marketplace import rgpd as rgpd_conectores
    en_conectores = rgpd_conectores.hay_datos(db, email, org)
    if tipo in _CON_COPIA and user is None and not es_contacto and not en_reuniones and not es_auditor \
            and not en_conectores and not req.subject_ref:
        raise error(422, "rgpd_sin_persona")
    if tipo == GDPRRequestType.erasure:
        # Segunda auditoría 2026-11: bajo bloqueo legal, 409 antes de marcarla en curso.
        if es_auditor:
            rgpd_cert.exigir_sin_bloqueo_legal(db, rgpd_cert.auditores_por_email(db, email, org))
        if user:
            from app.services.supresion_service import exigir_sin_bloqueo_legal
            exigir_sin_bloqueo_legal(db, user)
        if en_conectores:
            rgpd_conectores.exigir_sin_bloqueo_legal(db, email, org)
        if es_contacto:
            contactos_rgpd.exigir_sin_bloqueo_legal(db, email, org)
            # 24-11-2026: también sus adjuntos del chat del portal.
            from app.services.portal_conversation_service import rgpd as rgpd_chat_portal
            rgpd_chat_portal.exigir_sin_bloqueo_legal(
                db, [u.id for u in contactos_rgpd.usuarios_del_portal_de(db, email, org)], org)
            from app.services.collaboration import portal_chat as chat_colaboracion
            chat_colaboracion.exigir_sin_bloqueo_legal_rgpd(
                db, [u.id for u in contactos_rgpd.usuarios_del_portal_de(db, email, org)], org)
            # 24-11-2026 (migracion 211): y sus adjuntos del chat en vivo de Soporte.
            from app.services.service_desk import chat_en_vivo as chat_de_soporte
            chat_de_soporte.exigir_sin_bloqueo_legal_rgpd(
                db, [u.id for u in contactos_rgpd.usuarios_del_portal_de(db, email, org)], org)
            # 24-11-2026 (migración 214): y sus consentimientos, grabaciones y transcripciones.
            from app.services.portal_conversation_service import grabacion as grabaciones_del_portal
            grabaciones_del_portal.exigir_sin_bloqueo_legal_rgpd(
                db, [u.id for u in contactos_rgpd.usuarios_del_portal_de(db, email, org)], org)

    # A64: todo en UNA transacción. Antes se confirmaba «processing» y, si la
    # supresión fallaba a medias, la solicitud quedaba atascada en curso con
    # parte de los datos anonimizados. Ahora, si algo falla, se deshace todo y
    # la solicitud sigue como estaba.
    req.status = GDPRRequestStatus.processing
    req.processed_by = current_user.id
    try:
        export_data = _ejecutar_solicitud(db, req, tipo, user, email, es_contacto, en_reuniones, org)
    except Exception:
        db.rollback()
        raise

    req.status = GDPRRequestStatus.completed
    req.completed_at = datetime.now(timezone.utc)
    _guardar_copia(req, export_data)
    audit_log(db, current_user, "GDPR_PROCESS", "users",
              req.subject_user_id or "unknown", "",
              new_values={"type": tipo.value, "result": req.status.value})
    db.commit()
    return {"ok": True, "status": req.status.value, "data": export_data}


def _como_externo_de_auditorias(db: Session, tipo, org, cuentas_del_portal: list, email, export_data: dict) -> dict:
    """Lo que respondió y subió como externo de Auditorías (cliente del portal o auditor por enlace)."""
    from app.services.auditorias import externos as externos_aud
    prefijos = externos_aud.prefijos_de(db, org, cuentas_del_portal=cuentas_del_portal, email=email) if org else []
    if not prefijos:
        return export_data
    if tipo == GDPRRequestType.erasure:
        return {**(export_data or {"anonymised": True}), "audit_external": externos_aud.suprimir_rgpd(db, prefijos, org)}
    if tipo in _CON_COPIA:
        export_data.update(externos_aud.copia_rgpd(db, prefijos, org))
    return export_data


def _traido_por_conectores(db: Session, tipo, org, email, export_data: dict) -> dict:
    """PENDIENTE 42: copia o supresión de lo que los conectores del marketplace trajeron de la persona."""
    from app.services.conectores_marketplace import rgpd as rgpd_conectores
    if not rgpd_conectores.hay_datos(db, email, org):
        return export_data
    if tipo == GDPRRequestType.erasure:
        return {**(export_data or {"anonymised": True}), "connector_records": rgpd_conectores.suprimir(db, email, org)}
    if tipo in _CON_COPIA:
        export_data.update(rgpd_conectores.copia(db, email, org))
    return export_data


def _solo_en_bi(db: Session, req, tipo, org, export_data: dict) -> dict:
    """Migración 263: el interesado que solo existe en los consentimientos de BI (antes, registro paralelo)."""
    from app.services import bi_gdpr_service as bi
    if tipo == GDPRRequestType.erasure:
        informe = bi.execute_erasure(db, subject_id=req.subject_ref, org_id=org, commit=False)
        req.subject_ref = bi._anon_hash(req.subject_ref)   # la solicitud guarda solo el seudónimo
        return {**(export_data or {}), "bi": informe}
    if tipo in _CON_COPIA:
        return {**(export_data or {}), "bi": bi.execute_portability(db, subject_id=req.subject_ref, org_id=org)}
    return export_data


def _suprimir_del_portal(db: Session, cuentas_del_portal: list, org) -> dict:
    """24-11-2026 (chat del portal completo): sus mensajes, adjuntos, reacciones y llamadas del chat del portal, por
    sus cuentas del portal; y (30-11-2026, gestor documental F5) sus preguntas a la documentación desde el portal."""
    if not cuentas_del_portal:
        return {}
    from app.services.portal_conversation_service import rgpd as rgpd_chat_portal
    chat_portal_suprimido = rgpd_chat_portal.suprimir(db, cuentas_del_portal, org)
    from app.services.collaboration import portal_chat as chat_colaboracion
    chat_colab_suprimido = chat_colaboracion.suprimir_rgpd(db, cuentas_del_portal, org)
    from app.services.service_desk import chat_en_vivo as chat_de_soporte
    chat_soporte_suprimido = chat_de_soporte.suprimir_rgpd(db, cuentas_del_portal, org)
    from app.services.portal_conversation_service import grabacion as grabaciones_del_portal
    grabaciones_suprimidas = grabaciones_del_portal.suprimir_rgpd(db, cuentas_del_portal, org)
    from app.services.conocimiento import portal as conocimiento_portal
    preguntas_suprimidas = sum(conocimiento_portal.portal_rgpd_suprimir(db, c) for c in cuentas_del_portal)
    # 18-12-2026 (PENDIENTE 91): conversaciones con el asistente único del portal.
    from app.services.portal_valor import asistente_unico as asistente_del_portal
    asistente_suprimido = asistente_del_portal.rgpd_suprimir(db, cuentas_del_portal, org)
    # 13-12-2026 (PENDIENTE 76, bloques 5-7): acuses, formación, certificados, comentarios, reservas, papeles y push.
    from app.services.portal_servicio import rgpd as rgpd_portal_servicio
    servicio_suprimido = rgpd_portal_servicio.suprimir(db, cuentas_del_portal, org)
    suprimido = {"portal_chat": chat_portal_suprimido, "portal_collaboration_chat": chat_colab_suprimido,
                 "livechat": chat_soporte_suprimido, "portal_call_recordings": grabaciones_suprimidas,
                 "portal_knowledge_questions": {"erased": preguntas_suprimidas},
                 "portal_assistant": asistente_suprimido or None,
                 "portal_service": servicio_suprimido or None}
    return {k: v for k, v in suprimido.items() if v is not None}


def _suprimir_titular(db: Session, user, email, es_contacto: bool, en_reuniones: bool, org,
                      cuentas_del_portal: list) -> dict:
    """Supresión (art. 17): lo del portal, luego sus fichas de contacto (con el email original) y por último la
    cuenta."""
    from app.services import datos_personales_de_contactos as contactos_rgpd
    from app.services.reuniones import rgpd as rgpd_reuniones
    del_portal = _suprimir_del_portal(db, cuentas_del_portal, org)
    contactos_suprimidos = contactos_rgpd.anonimizar(db, email, org) if es_contacto else None
    reuniones_suprimidas = rgpd_reuniones.suprimir(db, org, email=email) if en_reuniones else None
    export_data = _gdpr_erase_user(db, user) if user else {"anonymised": True}
    if contactos_suprimidos is not None:
        export_data["client_contacts"] = contactos_suprimidos
    if reuniones_suprimidas is not None:
        export_data["meetings"] = reuniones_suprimidas
    export_data.update(del_portal)
    return export_data


def _copia_del_portal(db: Session, cuentas_del_portal: list, org, export_data: dict) -> None:
    """Copia de lo suyo en el chat del portal, colaboración, soporte, grabaciones y preguntas a la documentación."""
    from app.services.portal_conversation_service import rgpd as rgpd_chat_portal
    export_data.update(rgpd_chat_portal.copia(db, cuentas_del_portal, org))
    from app.services.collaboration import portal_chat as chat_colaboracion
    export_data.update(chat_colaboracion.copia_rgpd(db, cuentas_del_portal, org))
    from app.services.service_desk import chat_en_vivo as chat_de_soporte
    export_data.update(chat_de_soporte.copia_rgpd(db, cuentas_del_portal, org))
    from app.services.portal_conversation_service import grabacion as grabaciones_del_portal
    export_data.update(grabaciones_del_portal.copia_rgpd(db, cuentas_del_portal, org))
    from app.services.conocimiento import portal as conocimiento_portal
    export_data["portal_knowledge_questions"] = [
        p for c in cuentas_del_portal for p in conocimiento_portal.portal_rgpd_copia(db, c)]
    # 18-12-2026 (PENDIENTE 91): conversaciones con el asistente único del portal.
    from app.services.portal_valor import asistente_unico as asistente_del_portal
    export_data.update(asistente_del_portal.rgpd_copia(db, cuentas_del_portal, org))
    # 13-12-2026 (PENDIENTE 76, bloques 5-7): alertas leídas, formación, certificados, peticiones, reservas...
    from app.services.portal_servicio import rgpd as rgpd_portal_servicio
    servicio = rgpd_portal_servicio.copia(db, cuentas_del_portal, org)
    if servicio:
        export_data["portal_service"] = servicio


def _copia_del_titular(db: Session, user, email, es_contacto: bool, en_reuniones: bool, org,
                       cuentas_del_portal: list) -> dict:
    """Acceso (art. 15) y portabilidad (art. 20). Revisión GRC 16-11-2026: «acceso» se marcaba completada sin
    entregar nada; da la misma copia que la portabilidad."""
    from app.services import datos_personales_de_contactos as contactos_rgpd
    from app.services.reuniones import rgpd as rgpd_reuniones
    export_data = _gdpr_portability_export(db, user) if user else {
        "export_date": str(timeutil.today()), "format": "JSON"}
    if es_contacto:
        export_data.update(contactos_rgpd.copia(db, email, org))
        if cuentas_del_portal:
            _copia_del_portal(db, cuentas_del_portal, org, export_data)
    if en_reuniones:
        export_data["meetings"] = rgpd_reuniones.copia(db, org, email=email)["meetings"]
    return export_data


def _como_auditor_de_certificaciones(db: Session, tipo, email, org, export_data):
    """24-11-2026 (migración 212): su ficha de auditor externo de Certificaciones (por su correo)."""
    from app.services.certificaciones import rgpd as rgpd_cert
    if tipo == GDPRRequestType.erasure and email:
        auditor_suprimido = rgpd_cert.suprimir_por_email(db, email, org)
        if auditor_suprimido is not None:
            export_data = {**(export_data or {"anonymised": True}), **auditor_suprimido}
    elif tipo in _CON_COPIA and email and rgpd_cert.auditores_por_email(db, email, org):
        export_data.update(rgpd_cert.copia_por_email(db, email, org))
    return export_data


def _ejecutar_solicitud(db: Session, req, tipo, user, email, es_contacto: bool, en_reuniones: bool, org) -> dict:
    from app.services import datos_personales_de_contactos as contactos_rgpd
    export_data: dict = {}
    # Sus cuentas del portal, antes de anonimizarlas: se las encuentra por el correo original.
    cuentas_del_portal = [u.id for u in contactos_rgpd.usuarios_del_portal_de(db, email, org)] if es_contacto else []
    if tipo == GDPRRequestType.erasure and (user or es_contacto or en_reuniones):
        export_data = _suprimir_titular(db, user, email, es_contacto, en_reuniones, org, cuentas_del_portal)
    elif tipo in _CON_COPIA:
        export_data = _copia_del_titular(db, user, email, es_contacto, en_reuniones, org, cuentas_del_portal)
    elif tipo == GDPRRequestType.rectification:
        # La rectificación la hace una persona en la ficha: aquí se deja
        # constancia de quién la confirma.
        export_data = {"rectification": "confirmed_by_processor"}
    elif tipo == GDPRRequestType.restriction:
        # Migración 263 (PENDIENTE 7): art. 18. Antes se rechazaba con 422 por no tener circuito.
        export_data = _limitar(db, req, user, email, org)
    if req.subject_ref and user is None:
        export_data = _solo_en_bi(db, req, tipo, org, export_data)
    # 30-11-2026 (Auditorías F5, docs/AUDITORIAS.md §14): lo que respondió y subió como externo (cliente del portal o
    # auditor por enlace). Antes de la supresión del auditor de Certificaciones, que seudonimiza su correo.
    export_data = _como_externo_de_auditorias(db, tipo, org, cuentas_del_portal, email, export_data)
    # 09-12-2026 (PENDIENTE 42): lo traído por los conectores del marketplace, por su correo.
    export_data = _traido_por_conectores(db, tipo, org, email, export_data)
    return _como_auditor_de_certificaciones(db, tipo, email, org, export_data)


def reject_gdpr_request(request_id: str, motivo: str, current_user, db: Session) -> dict:
    """Rechazo motivado (art. 12.4). Revisión GRC 16-11-2026: el estado existía y nada lo ponía."""
    req = _de_la_empresa_o_404(db, request_id, current_user.organization_id)
    if req.status in (GDPRRequestStatus.completed, GDPRRequestStatus.rejected):
        raise error(409, "solicitud_ya_cerrada")
    # PENDIENTE 59 (09-12-2026, decisión del usuario): nadie rechaza una solicitud sobre sus propios datos ni la que
    # registró él mismo; la tramita otra persona (403 `sod_no_puedes_aprobar_lo_tuyo`, infracción en la cadena).
    from app.services.approval_engine._base import exigir_que_no_sea_suyo
    exigir_que_no_sea_suyo(db, req.subject_user_id, current_user, "gdpr_request", req.id)
    exigir_que_no_sea_suyo(db, req.requestor_id, current_user, "gdpr_request", req.id)
    req.status = GDPRRequestStatus.rejected
    req.processed_by = current_user.id
    req.completed_at = datetime.now(timezone.utc)
    req.notes = (req.notes + "\n" if req.notes else "") + motivo
    audit_log(db, current_user, "GDPR_REJECT", "users", req.subject_user_id or "unknown", "",
              new_values={"type": _tipo(req).value, "reason": motivo})
    db.commit()
    return {"ok": True, "status": req.status.value}


def export_of_gdpr_request(request_id: str, current_user, db: Session) -> dict:
    """La copia generada al procesar una solicitud de acceso o portabilidad."""
    req = _de_la_empresa_o_404(db, request_id, current_user.organization_id)
    if _tipo(req) not in _CON_COPIA or req.status != GDPRRequestStatus.completed or not req.export_data:
        raise error(404, "rgpd_sin_copia")
    if _copia_caducada(db, req):
        req.export_data = None
        db.commit()
        raise error(410, "rgpd_copia_caducada", dias=_ttl_de_copia(db, req.organization_id))
    audit_log(db, current_user, "EXPORT", "gdpr_request", req.id, "gdpr export",
              metadata={"type": _tipo(req).value})
    db.commit()
    return _leer_copia(req)


# ── Limitación del tratamiento (art. 18; migración 263, PENDIENTE 7) ──────────

def _limitar(db: Session, req, user, email, org) -> dict:
    """Abre la limitación del interesado (si no tiene ya una vigente) y la deja como resultado."""
    from app.models.cab import RgpdLimitacion
    vigente = limitacion_vigente(db, org, user_id=getattr(user, "id", None), email=email, ref=req.subject_ref)
    if vigente is None:
        vigente = RgpdLimitacion(organization_id=org, request_id=req.id, subject_user_id=getattr(user, "id", None),
                                 subject_email=(None if user else email), subject_ref=req.subject_ref,
                                 motivo=req.notes)
        db.add(vigente)
        db.flush()
        from app.services.rgpd_tratamiento import olvidar
        olvidar(db)   # PENDIENTE 7b: desde ya, fuera de los tratamientos
    return {"restriction": "active", "since": str(vigente.desde or datetime.now(timezone.utc))[:19]}


def limitacion_vigente(db: Session, org, *, user_id: Optional[str] = None, email: Optional[str] = None,
                       ref: Optional[str] = None):
    """La limitación vigente del interesado (por persona, correo o identificador de BI), o None."""
    from sqlalchemy import or_
    from app.models.cab import RgpdLimitacion
    condiciones = []
    if user_id:
        condiciones.append(RgpdLimitacion.subject_user_id == user_id)
    if email:
        condiciones.append(RgpdLimitacion.subject_email == email)
    if ref:
        condiciones.append(RgpdLimitacion.subject_ref == ref)
    if not condiciones or not org:
        return None
    return db.query(RgpdLimitacion).filter(RgpdLimitacion.organization_id == org,
                                           RgpdLimitacion.levantada_at.is_(None), or_(*condiciones)).first()


def esta_limitado(db: Session, org, *, user_id: Optional[str] = None, email: Optional[str] = None,
                  ref: Optional[str] = None) -> bool:
    """¿Tiene el interesado el tratamiento limitado? La analítica (BI) lo excluye mientras lo esté."""
    return limitacion_vigente(db, org, user_id=user_id, email=email, ref=ref) is not None


def listar_limitaciones(db: Session, org, vigentes: bool = True) -> list[dict]:
    """Las limitaciones de la empresa, con el nombre o correo del interesado (nunca su id)."""
    from app.models.cab import RgpdLimitacion
    from app.services.etiquetas_legibles import etiquetas
    q = db.query(RgpdLimitacion).filter(RgpdLimitacion.organization_id == org)
    if vigentes:
        q = q.filter(RgpdLimitacion.levantada_at.is_(None))
    filas = q.order_by(RgpdLimitacion.desde.desc()).all()
    nombres = etiquetas(db, org, "user", [f.subject_user_id for f in filas] + [f.levantada_por for f in filas])
    return [{"id": f.id, "subject_label": nombres.get(str(f.subject_user_id or "")) or f.subject_email,
             "motivo": f.motivo, "desde": str(f.desde)[:19] if f.desde else None,
             "levantada_at": str(f.levantada_at)[:19] if f.levantada_at else None,
             "levantada_por_nombre": nombres.get(str(f.levantada_por or "")),
             "motivo_levantamiento": f.motivo_levantamiento} for f in filas]


def levantar_limitacion(db: Session, limitacion_id: str, motivo: str, current_user) -> dict:
    """Levanta la limitación (art. 18.3: el responsable avisa antes al interesado; el motivo queda escrito)."""
    from app.models.cab import RgpdLimitacion
    org = current_user.organization_id
    fila = db.query(RgpdLimitacion).filter(RgpdLimitacion.id == limitacion_id,
                                           RgpdLimitacion.organization_id == org).first()
    if fila is None:
        raise error(404, "no_encontrado", que="limitacion_rgpd")
    if fila.levantada_at is not None:
        raise error(409, "limitacion_ya_levantada")
    fila.levantada_at = datetime.now(timezone.utc)
    fila.levantada_por = current_user.id
    fila.motivo_levantamiento = motivo
    from app.services.rgpd_tratamiento import olvidar
    olvidar(db)
    audit_log(db, current_user, "GDPR_RESTRICTION_LIFTED", "users", fila.subject_user_id or "unknown", "",
              new_values={"reason": motivo})
    db.commit()
    return {"ok": True}
