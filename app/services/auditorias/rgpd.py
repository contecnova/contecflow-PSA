"""RGPD del módulo Auditorías: copia (art. 15/20) y supresión (art. 17) de una persona interna.

- **Copia** (`copia`, la llama `cab_service/gdpr._gdpr_portability_export`): sus papeles en
  auditorías del módulo (auditor, auditado, responsable, equipo), respuestas que dio,
  evidencias que subió (tipo, documento, si llevaba ubicación) y hallazgos/acciones donde
  corrige, cierra, es responsable, hace o verifica. Lo nacido en Certificaciones lo copia
  `certificaciones/rgpd.copia_de_usuario` (no se duplica).
  F1 (30-11-2026): también las plantillas de formulario que creó y las versiones que creó o
  publicó (`form_templates`); autoría de la configuración de la empresa, que se conserva
  en la supresión como parte del registro de cambios (art. 17.3.b).
- **Supresión** (`suprimir`, la llama `supresion_service.suprimir_persona`, sin confirmar):
  la ficha de la persona se seudonimiza aparte; aquí se quita lo que es dato personal
  ADICIONAL: la **ubicación** de sus evidencias y la de inicio/fin de las auditorías que
  hizo (D8), y su id de la lista JSON del equipo. Lo auditado, las respuestas, las fotos
  y las firmas se conservan como registro de la empresa (art. 17.3.b/e: obligación legal
  de certificación y SST). Lo que está bajo bloqueo legal (`auditorias`,
  `auditoria_evidencias`) no se toca.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import or_


def copia(db, user_id: str, org: Optional[str] = None) -> dict:
    from app.db.session import sin_filtro_de_tenant
    from app.models.auditorias import AudAccion, AudAuditoria, AudEvidencia, AudHallazgo, AudRespuesta
    with sin_filtro_de_tenant(db):
        def _q(modelo, *conds):
            q = db.query(modelo).filter(or_(*conds))
            if hasattr(modelo, "origen"):
                q = q.filter(modelo.origen == "auditorias")
            return q.filter(modelo.organization_id == org).all() if org else q.all()
        auditorias = _q(AudAuditoria, AudAuditoria.auditor_usuario_id == user_id, AudAuditoria.auditado_id == user_id,
                        AudAuditoria.responsable_id == user_id, AudAuditoria.bloqueada_por == user_id)
        en_equipo = [a for a in _q(AudAuditoria, AudAuditoria.equipo.isnot(None)) if user_id in (a.equipo or [])]
        respuestas = _q(AudRespuesta, AudRespuesta.respondida_por == user_id)
        evidencias = _q(AudEvidencia, AudEvidencia.subida_por == user_id)
        hallazgos = _q(AudHallazgo, AudHallazgo.corregido_por == user_id, AudHallazgo.cerrado_por == user_id)
        acciones = _q(AudAccion, AudAccion.responsable_id == user_id, AudAccion.hecho_por == user_id,
                      AudAccion.verificado_por == user_id)
        from app.models.formularios import FrmPlantilla, FrmVersion
        plantillas = _q(FrmPlantilla, FrmPlantilla.autor_id == user_id)
        versiones = _q(FrmVersion, FrmVersion.created_by == user_id, FrmVersion.publicada_por == user_id)
    vistas = {a.id for a in auditorias}
    return {
        "audits": [{"codigo": a.codigo, "tipo": a.tipo, "estado": a.estado,
                    "papel": ("auditor" if a.auditor_usuario_id == user_id else
                              "auditado" if a.auditado_id == user_id else
                              "responsable" if a.responsable_id == user_id else "ejecutor"),
                    "ubicacion_inicio": a.ubicacion_inicio if a.auditor_usuario_id == user_id else None,
                    "ubicacion_fin": a.ubicacion_fin if a.auditor_usuario_id == user_id else None}
                   for a in auditorias] + [{"codigo": a.codigo, "tipo": a.tipo, "estado": a.estado, "papel": "equipo"}
                                           for a in en_equipo if a.id not in vistas],
        "audit_answers": [{"auditoria_id": r.auditoria_id, "pregunta": r.pregunta_clave, "muestra": r.muestra,
                           "valor": r.valor, "na": r.na, "comentario": r.comentario,
                           "respondida_en": str(r.respondida_en)[:19] if r.respondida_en else None}
                          for r in respuestas],
        "audit_evidence": [{"auditoria_id": e.auditoria_id, "tipo": e.tipo, "document_id": e.document_id,
                            "ubicacion": e.ubicacion, "tomada_en": str(e.tomada_en)[:19] if e.tomada_en else None}
                           for e in evidencias],
        "audit_findings": [{"codigo": h.codigo, "corrigio": h.corregido_por == user_id,
                            "cerro": h.cerrado_por == user_id} for h in hallazgos],
        "audit_actions": [{"id": x.id, "clase": x.clase, "estado": x.estado} for x in acciones],
        "form_templates": [{"clave": p.clave, "papel": "autor"} for p in plantillas]
        + [{"plantilla_id": v.plantilla_id, "version": v.numero,
            "papel": "publico" if v.publicada_por == user_id else "creo"} for v in versiones],
    }


def suprimir(db, user) -> dict:
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    from app.db.session import sin_filtro_de_tenant
    from app.models.auditorias import AudAuditoria, AudEvidencia
    informe = {"ubicaciones_evidencias": 0, "ubicaciones_auditorias": 0, "equipos": 0, "held": 0}
    bloqueos: dict = {}

    def _bloq(clave, fila):
        if fila.organization_id not in bloqueos:
            bloqueos[fila.organization_id] = bloqueos_activos(db, fila.organization_id)
        return _bloqueo_de(clave, fila, bloqueos[fila.organization_id]) is not None

    with sin_filtro_de_tenant(db):
        for e in db.query(AudEvidencia).filter(AudEvidencia.subida_por == user.id,
                                               AudEvidencia.ubicacion.isnot(None)).all():
            if e.ubicacion is None:      # JSON `null` guardado: nada que quitar
                continue
            if _bloq("auditoria_evidencias", e):
                informe["held"] += 1
                continue
            e.ubicacion = None
            informe["ubicaciones_evidencias"] += 1
        for a in db.query(AudAuditoria).filter(AudAuditoria.auditor_usuario_id == user.id).all():
            if a.ubicacion_inicio is None and a.ubicacion_fin is None:
                continue
            if _bloq("auditorias", a):
                informe["held"] += 1
                continue
            a.ubicacion_inicio = a.ubicacion_fin = None
            informe["ubicaciones_auditorias"] += 1
        for a in db.query(AudAuditoria).filter(AudAuditoria.equipo.isnot(None)).all():
            if user.id in (a.equipo or []) and not _bloq("auditorias", a):
                a.equipo = [u for u in a.equipo if u != user.id]
                informe["equipos"] += 1
    return informe
