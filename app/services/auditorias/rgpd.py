"""RGPD del módulo Auditorías: copia (art. 15/20) y supresión (art. 17) de una persona interna.

- **Copia** (`copia`, la llama `cab_service/gdpr._gdpr_portability_export`): sus papeles en
  auditorías del módulo (auditor, auditado, responsable, equipo), respuestas que dio,
  evidencias que subió (tipo, documento, si llevaba ubicación) y hallazgos/acciones donde
  corrige, cierra, es responsable, hace o verifica. Lo nacido en Certificaciones lo copia
  `certificaciones/rgpd.copia_de_usuario` (no se duplica).
  F2 (30-11-2026): también las auditorías que creó, los hallazgos que registró y las acciones
  que creó, y sus firmas (evidencias de tipo `firma`, como auditor o como auditado).
  F1 (30-11-2026): también las plantillas de formulario que creó y las versiones que creó o
  publicó (`form_templates`); autoría de la configuración de la empresa, que se conserva
  en la supresión como parte del registro de cambios (art. 17.3.b).
  F3 (30-11-2026): también los escalados que recibió (`aud_escalados.destinatario_id`), los planes
  donde figura como auditor o que creó y los programas de los que es responsable o que aprobó.
  F4 (30-11-2026): también sus copias de trabajo sin conexión (`aud_copias_sin_conexion`: respuestas,
  evidencias con su ubicación si la hubo, dispositivo, cuándo capturó y cuándo se recibió) y el dispositivo
  con el que ejecutó sus auditorías.
- **Supresión** (`suprimir`, la llama `supresion_service.suprimir_persona`, sin confirmar):
  la ficha de la persona se seudonimiza aparte; aquí se quita lo que es dato personal
  ADICIONAL: la **ubicación** de sus evidencias y la de inicio/fin de las auditorías que
  hizo (D8), y su id de la lista JSON del equipo. Lo auditado, las respuestas, las fotos
  y las firmas se conservan como registro de la empresa (art. 17.3.b/e: obligación legal
  de certificación y SST). Lo que está bajo bloqueo legal (`auditorias`,
  `auditoria_evidencias`) no se toca. F3: se le quita de los auditores de los planes (no recibe
  auditorías nuevas); los escalados que recibió se conservan como registro (retención
  `auditoria_escalados`). F4: se quitan el dispositivo de las auditorías que ejecutó y de sus copias sin
  conexión y la ubicación de las evidencias de esas copias (salvo bloqueo legal
  `auditoria_copias_sin_conexion`); las respuestas de la copia se conservan como registro.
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
                        AudAuditoria.responsable_id == user_id, AudAuditoria.bloqueada_por == user_id,
                        AudAuditoria.creado_por == user_id)
        en_equipo = [a for a in _q(AudAuditoria, AudAuditoria.equipo.isnot(None)) if user_id in (a.equipo or [])]
        respuestas = _q(AudRespuesta, AudRespuesta.respondida_por == user_id)
        evidencias = _q(AudEvidencia, AudEvidencia.subida_por == user_id)
        hallazgos = _q(AudHallazgo, AudHallazgo.corregido_por == user_id, AudHallazgo.cerrado_por == user_id,
                       AudHallazgo.creado_por == user_id)
        acciones = _q(AudAccion, AudAccion.responsable_id == user_id, AudAccion.hecho_por == user_id,
                      AudAccion.verificado_por == user_id, AudAccion.creado_por == user_id)
        from app.models.formularios import FrmPlantilla, FrmVersion
        plantillas = _q(FrmPlantilla, FrmPlantilla.autor_id == user_id)
        versiones = _q(FrmVersion, FrmVersion.created_by == user_id, FrmVersion.publicada_por == user_id)
        from app.models.auditorias import AudEscalado, AudPlan, AudPrograma
        escalados = _q(AudEscalado, AudEscalado.destinatario_id == user_id)
        planes = [p for p in _q(AudPlan, AudPlan.created_by == user_id, AudPlan.auditores.isnot(None))
                  if p.created_by == user_id or user_id in (p.auditores or [])]
        programas = _q(AudPrograma, AudPrograma.responsable_id == user_id, AudPrograma.aprobado_por == user_id,
                       AudPrograma.created_by == user_id)
        from app.models.auditorias import AudCopiaSinConexion
        copias = _q(AudCopiaSinConexion, AudCopiaSinConexion.user_id == user_id)
    vistas = {a.id for a in auditorias}
    return {
        "audits": [{"codigo": a.codigo, "tipo": a.tipo, "estado": a.estado,
                    "papel": ("auditor" if a.auditor_usuario_id == user_id else
                              "auditado" if a.auditado_id == user_id else
                              "responsable" if a.responsable_id == user_id else
                              "ejecutor" if a.bloqueada_por == user_id else "creador"),
                    "ubicacion_inicio": a.ubicacion_inicio if a.auditor_usuario_id == user_id else None,
                    "ubicacion_fin": a.ubicacion_fin if a.auditor_usuario_id == user_id else None,
                    "dispositivo": a.dispositivo if a.bloqueada_por == user_id else None,
                    "sin_conexion": bool(a.sin_conexion) if a.bloqueada_por == user_id else None}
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
                            "cerro": h.cerrado_por == user_id, "registro": h.creado_por == user_id}
                           for h in hallazgos],
        "audit_actions": [{"id": x.id, "clase": x.clase, "estado": x.estado} for x in acciones],
        "form_templates": [{"clave": p.clave, "papel": "autor"} for p in plantillas]
        + [{"plantilla_id": v.plantilla_id, "version": v.numero,
            "papel": "publico" if v.publicada_por == user_id else "creo"} for v in versiones],
        "audit_escalations": [{"evento": e.evento, "entidad": e.entidad, "nivel": e.nivel,
                               "codigo": (e.detalle or {}).get("codigo"),
                               "en": str(e.en)[:19] if e.en else None,
                               "resuelto_en": str(e.resuelto_en)[:19] if e.resuelto_en else None} for e in escalados],
        "audit_plans": [{"codigo": p.codigo, "papel": "auditor" if user_id in (p.auditores or []) else "creador"}
                        for p in planes],
        "audit_programmes": [{"codigo": p.codigo, "papel": ("responsable" if p.responsable_id == user_id else
                                                            "aprobo" if p.aprobado_por == user_id else "creador")}
                             for p in programas],
        "audit_offline_copies": [{"auditoria_id": c.auditoria_id, "motivo": c.motivo, "estado": c.estado,
                                  "dispositivo": c.dispositivo, "respuestas": c.respuestas or [],
                                  "evidencias": [{k: x.get(k) for k in ("tipo", "pregunta", "document_id", "tomada_en",
                                                                         "ubicacion")} for x in (c.evidencias or [])],
                                  "capturado_desde": str(c.capturado_desde)[:19] if c.capturado_desde else None,
                                  "capturado_hasta": str(c.capturado_hasta)[:19] if c.capturado_hasta else None,
                                  "recibida_en": str(c.recibida_en)[:19] if c.recibida_en else None}
                                 for c in copias],
        # F7 (docs/AUDITORIAS.md §16): lo que respondió en los formularios de otros módulos sobre el motor común
        # (PIR, evaluaciones de desempeño, actas, campos de tickets), con la versión y el resultado.
        "form_submissions": _envios(db, user_id, org),
    }


def _envios(db, user_id: str, org: Optional[str]) -> list:
    from app.models.formularios import FrmEnvio
    q = db.query(FrmEnvio).filter(FrmEnvio.respondido_por == user_id)
    if org:
        q = q.filter(FrmEnvio.organization_id == org)
    return [{"uso": e.uso, "origen": e.origen_tipo, "estado": e.estado, "respuestas": e.respuestas or {},
             "resultado": e.resultado, "creado": str(e.created_at)[:19] if e.created_at else None}
            for e in q.order_by(FrmEnvio.created_at).all()]


def _bloqueado(db):
    """`bloq(clave, fila)`: si la fila está bajo bloqueo legal (los bloqueos de cada empresa se leen una vez)."""
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    bloqueos: dict = {}

    def bloq(clave, fila):
        if fila.organization_id not in bloqueos:
            bloqueos[fila.organization_id] = bloqueos_activos(db, fila.organization_id)
        return _bloqueo_de(clave, fila, bloqueos[fila.organization_id]) is not None
    return bloq


def _quitar_ubicaciones(db, user, informe: dict, bloq) -> None:
    """D8: ubicación de las evidencias que subió y de inicio/fin de las auditorías que hizo; su id del equipo."""
    from app.models.auditorias import AudAuditoria, AudEvidencia
    for e in db.query(AudEvidencia).filter(AudEvidencia.subida_por == user.id,
                                           AudEvidencia.ubicacion.isnot(None)).all():
        if e.ubicacion is None:      # JSON `null` guardado: nada que quitar
            continue
        if bloq("auditoria_evidencias", e):
            informe["held"] += 1
            continue
        e.ubicacion = None
        informe["ubicaciones_evidencias"] += 1
    for a in db.query(AudAuditoria).filter(AudAuditoria.auditor_usuario_id == user.id).all():
        if a.ubicacion_inicio is None and a.ubicacion_fin is None:
            continue
        if bloq("auditorias", a):
            informe["held"] += 1
            continue
        a.ubicacion_inicio = a.ubicacion_fin = None
        informe["ubicaciones_auditorias"] += 1
    for a in db.query(AudAuditoria).filter(AudAuditoria.equipo.isnot(None)).all():
        if user.id in (a.equipo or []) and not bloq("auditorias", a):
            a.equipo = [u for u in a.equipo if u != user.id]
            informe["equipos"] += 1


def _quitar_de_planes(db, user, informe: dict) -> None:
    """F3: deja de recibir auditorías nuevas (fuera de los auditores de los planes; es configuración)."""
    from app.models.auditorias import AudPlan
    informe["planes"] = 0
    # Los auditores de un plan son personas de su empresa: se acota a la de la persona.
    for p in db.query(AudPlan).filter(AudPlan.organization_id == user.organization_id,
                                      AudPlan.auditores.isnot(None)).all():
        if user.id in (p.auditores or []):
            p.auditores = [u for u in p.auditores if u != user.id] or None
            informe["planes"] += 1


def _quitar_dispositivos(db, user, informe: dict, bloq) -> None:
    """F4: dispositivo de las auditorías que ejecutó y de sus copias sin conexión, y ubicación de las evidencias
    de esas copias (las respuestas se conservan como registro)."""
    from app.models.auditorias import AudAuditoria, AudCopiaSinConexion
    informe["dispositivos"] = informe["copias_sin_conexion"] = 0
    for a in db.query(AudAuditoria).filter(AudAuditoria.bloqueada_por == user.id,
                                           AudAuditoria.dispositivo.isnot(None)).all():
        if bloq("auditorias", a):
            informe["held"] += 1
            continue
        a.dispositivo = None
        informe["dispositivos"] += 1
    for c in db.query(AudCopiaSinConexion).filter(AudCopiaSinConexion.user_id == user.id).all():
        if bloq("auditoria_copias_sin_conexion", c):
            informe["held"] += 1
            continue
        c.dispositivo = None
        c.evidencias = [{**x, "ubicacion": None} for x in (c.evidencias or [])] or None
        informe["copias_sin_conexion"] += 1


def suprimir(db, user) -> dict:
    from app.db.session import sin_filtro_de_tenant
    informe = {"ubicaciones_evidencias": 0, "ubicaciones_auditorias": 0, "equipos": 0, "held": 0}
    bloq = _bloqueado(db)
    with sin_filtro_de_tenant(db):
        _quitar_ubicaciones(db, user, informe, bloq)
        _quitar_de_planes(db, user, informe)
        _quitar_dispositivos(db, user, informe, bloq)
    return informe
