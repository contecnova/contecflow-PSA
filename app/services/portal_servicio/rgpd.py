"""RGPD de los bloques 5-7 del portal (PENDIENTE 76; docs/portal/PORTAL_SERVICIO.md §4).

Datos personales de los usuarios del portal que se guardan aquí y su tratamiento:

| Dato | Tabla | Retención (ajuste) | Bloqueo legal (tipo) |
|---|---|---|---|
| Acuses de alertas (leída, aplicada, nota) | `portal_alerta_acuses` | `PORTAL_ALERTAS_ACUSES_RETENCION_DIAS` | `portal_alerta_acuses` |
| Avance y notas de formación | `training_enrollments` (`client_user_id`) | `PORTAL_FORMACION_RETENCION_DIAS` | `portal_formacion` |
| Certificados | `user_certifications` (`client_user_id`) + PDF | `PORTAL_FORMACION_RETENCION_DIAS` | `portal_formacion_certificados` |
| Comentarios en documentación | `portal_doc_comentarios` | `PORTAL_COMENTARIOS_RETENCION_DIAS` | `portal_doc_comentarios` |
| Peticiones, reservas, papeles, primer acceso, push | sus tablas | mientras exista la cuenta | — |

«Mis datos» (copia, art. 15/20) y supresión (art. 17) entran por `cab_service/gdpr.py` (`_copia_del_portal`,
`_suprimir_del_portal`) para las cuentas del portal del titular. La supresión borra lo personal y deja las
peticiones de la empresa sin el vínculo a la persona (son de la empresa cliente).
"""
from __future__ import annotations

from app.models.portal_alertas import AcuseDeAlerta, AlertaDelPortal
from app.models.portal_autoservicio import (ComentarioDeDocumento, PapelDelPortal, PeticionDelPortal, PrimerAcceso,
                                            ReservaDelPortal, SuscripcionPushDelPortal)
from app.models.training import Certification, Course, CourseEnrollment
from app.services.portal_servicio import comun


def _ids(cuentas: list) -> list[str]:
    return [getattr(c, "id", c) for c in cuentas if c]


def copia(db, cuentas: list, org) -> dict:
    ids = _ids(cuentas)
    if not ids:
        return {}
    acuses = [{"alerta": a.codigo, "titulo": a.titulo, "leida": comun.iso(ac.leida_at),
               "aplicada": comun.iso(ac.aplicada_at), "nota": ac.nota}
              for ac, a in db.query(AcuseDeAlerta, AlertaDelPortal).join(
                  AlertaDelPortal, AlertaDelPortal.id == AcuseDeAlerta.alerta_id).filter(
                  AcuseDeAlerta.organization_id == org, AcuseDeAlerta.client_user_id.in_(ids))]
    formacion = [{"curso": c.codigo, "titulo": c.title, "estado": getattr(e.status, "value", e.status),
                  "avance_pct": e.avance_pct, "nota": e.score, "intentos": e.intentos,
                  "completado": comun.iso(e.completado_at), "plazo": comun.iso(e.plazo)}
                 for e, c in db.query(CourseEnrollment, Course).join(Course, Course.id == CourseEnrollment.course_id)
                 .filter(CourseEnrollment.organization_id == org, CourseEnrollment.client_user_id.in_(ids))]
    certificados = [{"codigo": c.cert_id, "nombre": c.name, "obtenido": comun.iso(c.obtained_at),
                     "caduca": comun.iso(c.expires_at)}
                    for c in db.query(Certification).filter(Certification.organization_id == org,
                                                            Certification.client_user_id.in_(ids))]
    peticiones = [{"codigo": p.codigo, "tipo": p.tipo, "titulo": p.titulo, "estado": p.estado,
                   "creada": comun.iso(p.created_at)}
                  for p in db.query(PeticionDelPortal).filter(PeticionDelPortal.organization_id == org,
                                                              PeticionDelPortal.solicitado_por.in_(ids))]
    reservas = [{"motivo": r.motivo, "inicio": comun.iso(r.inicio), "estado": r.estado}
                for r in db.query(ReservaDelPortal).filter(ReservaDelPortal.organization_id == org,
                                                           ReservaDelPortal.client_user_id.in_(ids))]
    comentarios = [{"texto": c.texto, "fecha": comun.iso(c.created_at)}
                   for c in db.query(ComentarioDeDocumento).filter(ComentarioDeDocumento.organization_id == org,
                                                                   ComentarioDeDocumento.client_user_id.in_(ids))]
    papeles = [p for (p,) in db.query(PapelDelPortal.papel).filter(PapelDelPortal.organization_id == org,
                                                                    PapelDelPortal.client_user_id.in_(ids))]
    return {"portal_alert_acknowledgements": acuses, "portal_training": formacion,
            "portal_certificates": certificados, "portal_self_service_requests": peticiones,
            "portal_bookings": reservas, "portal_document_comments": comentarios, "portal_roles": papeles}


def suprimir(db, cuentas: list, org) -> dict:
    ids = _ids(cuentas)
    if not ids:
        return {}
    certs = db.query(Certification).filter(Certification.organization_id == org,
                                           Certification.client_user_id.in_(ids)).all()
    for c in certs:
        comun.borrar_fichero(c.pdf_clave, org)
        db.delete(c)
    salida = {"portal_certificates": len(certs)}
    for clave, modelo, col in (
            ("portal_alert_acknowledgements", AcuseDeAlerta, AcuseDeAlerta.client_user_id),
            ("portal_training", CourseEnrollment, CourseEnrollment.client_user_id),
            ("portal_bookings", ReservaDelPortal, ReservaDelPortal.client_user_id),
            ("portal_document_comments", ComentarioDeDocumento, ComentarioDeDocumento.client_user_id),
            ("portal_roles", PapelDelPortal, PapelDelPortal.client_user_id),
            ("portal_first_access", PrimerAcceso, PrimerAcceso.client_user_id),
            ("portal_push", SuscripcionPushDelPortal, SuscripcionPushDelPortal.client_user_id)):
        salida[clave] = int(db.query(modelo).filter(modelo.organization_id == org, col.in_(ids))
                            .delete(synchronize_session=False) or 0)
    salida["portal_self_service_requests_unlinked"] = int(db.query(PeticionDelPortal).filter(
        PeticionDelPortal.organization_id == org, PeticionDelPortal.solicitado_por.in_(ids)).update(
        {PeticionDelPortal.solicitado_por: None}, synchronize_session=False) or 0)
    db.query(PeticionDelPortal).filter(PeticionDelPortal.organization_id == org,
                                       PeticionDelPortal.aprobado_por_cliente.in_(ids)).update(
        {PeticionDelPortal.aprobado_por_cliente: None}, synchronize_session=False)
    return {"erased": salida}
