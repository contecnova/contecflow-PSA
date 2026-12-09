"""Auditorías F2: bandeja única del auditor y del auditado (docs/AUDITORIAS.md §11.5).

Lo que tiene pendiente la persona, de las DOS procedencias que comparten las tablas `aud_*` (columna `origen`):
el módulo Auditorías y Certificaciones (D2). Una sola consulta por clase, sobre las clases base (`AudAuditoria`,
`AudHallazgo`, `AudAccion`), así que no hay dos bandejas de no conformidades ni dos de acciones.

Elementos (`clase`):

- `ejecutar`: auditorías asignadas a mí (auditor, equipo o quien la tiene bloqueada) sin enviar; en las de
  Certificaciones, las que llevo como responsable sin cerrar.
- `firmar`: auditorías en las que soy el auditado y el tipo pide mi firma (aún sin firmar).
- `revisar`: auditorías enviadas que llevo como responsable (con `auditorias.gestionar` y si no las ejecuté yo,
  cuando el tipo exige independencia).
- `corregir`: hallazgos abiertos de auditorías en las que soy el auditado.
- `cerrar_hallazgo`: hallazgos corregidos de auditorías que llevo (si no los corregí yo).
- `hacer`: acciones a mi cargo abiertas o en curso (de los dos orígenes).
- `verificar`: acciones hechas, con el plazo de verificación cumplido, de hallazgos de auditorías que llevo o
  acciones que creé (si no las hice yo).

Cada elemento trae `origen`, `url` (la ficha del módulo o la pestaña de Certificaciones) y `vencido`.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.auditorias import ORIGEN_MODULO, AudAccion, AudAuditoria, AudHallazgo
from app.services.auditorias.comun import org_o_nada, puede
from app.services.auditorias.ejecucion import PLANIFICACION, independencia
from app.services.auditorias.nucleo import hoy, iso, tipo_de

URL = "/auditorias/{id}"
URL_CERT = "/certificaciones?tab=auditorias"


def _url(a: Optional[AudAuditoria]) -> str:
    if a is None:
        return "/auditorias"
    return URL.format(id=a.id) if a.origen == ORIGEN_MODULO else URL_CERT


def _item(clase: str, a: Optional[AudAuditoria], *, id_: str, codigo: str, titulo: Optional[str], estado: str,
          fecha=None, extra: Optional[dict] = None) -> dict:
    return {"clase": clase, "origen": a.origen if a is not None else ORIGEN_MODULO, "id": id_, "codigo": codigo,
            "titulo": titulo, "estado": estado, "auditoria_id": a.id if a is not None else None,
            "auditoria": a.codigo if a is not None else None, "fecha": iso(fecha),
            "vencido": fecha is not None and fecha < hoy(), "url": _url(a), **(extra or {})}


def _de_origen(q, modelo, origen: Optional[str]):
    return q.filter(modelo.origen == origen) if origen else q


def _auditorias_mias(db: Session, org: str, uid: str, origen: Optional[str]) -> list:
    """Las auditorías en que soy auditor, quien la bloquea, responsable, auditado o del equipo."""
    q = _de_origen(db.query(AudAuditoria).filter(AudAuditoria.organization_id == org), AudAuditoria, origen)
    mias = q.filter(or_(AudAuditoria.auditor_usuario_id == uid, AudAuditoria.bloqueada_por == uid,
                        AudAuditoria.responsable_id == uid, AudAuditoria.auditado_id == uid)).all()
    # El equipo es una lista JSON: se mira en Python (pocas filas por persona).
    for a in q.filter(AudAuditoria.estado.in_(PLANIFICACION + ("en_curso",))).all():
        if uid in (a.equipo or []) and a not in mias:
            mias.append(a)
    return mias


def _items_del_modulo(db: Session, a: AudAuditoria, uid: str, gestiona: bool) -> list[dict]:
    """Ejecutar, firmar y revisar de una auditoría del módulo."""
    items: list[dict] = []
    ejecuta = uid in {a.auditor_usuario_id, a.bloqueada_por} or uid in (a.equipo or [])
    if ejecuta and a.estado in PLANIFICACION + ("en_curso",):
        items.append(_item("ejecutar", a, id_=a.id, codigo=a.codigo, titulo=a.titulo, estado=a.estado,
                           fecha=a.ventana_hasta or a.fecha_prevista))
    t = tipo_de(db, a)
    if a.auditado_id == uid and t is not None and t.exige_firma_auditado \
            and not a.firma_auditado_document_id and a.estado in ("enviada", "en_revision"):
        items.append(_item("firmar", a, id_=a.id, codigo=a.codigo, titulo=a.titulo, estado=a.estado))
    if gestiona and a.responsable_id == uid and a.estado == "enviada" \
            and not (independencia(db, a) and uid in {a.auditor_usuario_id, a.bloqueada_por}):
        items.append(_item("revisar", a, id_=a.id, codigo=a.codigo, titulo=a.titulo, estado=a.estado,
                           fecha=a.enviada_en.date() if a.enviada_en else None))
    return items


def _items_de_auditorias(db: Session, mias: list, uid: str, gestiona: bool) -> list[dict]:
    items: list[dict] = []
    for a in mias:
        if a.origen == ORIGEN_MODULO:
            items.extend(_items_del_modulo(db, a, uid, gestiona))
        elif a.responsable_id == uid and a.estado in ("planificada", "en_curso", "informe"):
            items.append(_item("ejecutar", a, id_=a.id, codigo=a.codigo, titulo=a.titulo, estado=a.estado,
                               fecha=a.fecha_fin or a.fecha_inicio))
    return items


def _items_de_hallazgos(db: Session, org: str, mias: list, uid: str, gestiona: bool,
                        origen: Optional[str]) -> list[dict]:
    """Hallazgos: corregir (soy el auditado) y cerrar (llevo la auditoría y no lo corregí)."""
    items: list[dict] = []
    auds = {a.id: a for a in mias}
    hq = _de_origen(db.query(AudHallazgo).filter(AudHallazgo.organization_id == org,
                                                 AudHallazgo.auditoria_id.in_(list(auds) or [""]),
                                                 AudHallazgo.estado != "cerrado"), AudHallazgo, origen)
    for h in hq.all():
        a = auds.get(h.auditoria_id)
        if a is None:
            continue
        if a.auditado_id == uid and h.estado in ("abierto", "en_correccion"):
            items.append(_item("corregir", a, id_=h.id, codigo=h.codigo, titulo=h.titulo, estado=h.estado,
                               fecha=h.fecha_limite, extra={"clasificacion": h.tipo}))
        if gestiona and a.responsable_id == uid and h.estado == "corregido" and h.corregido_por != uid:
            items.append(_item("cerrar_hallazgo", a, id_=h.id, codigo=h.codigo, titulo=h.titulo, estado=h.estado,
                               fecha=h.fecha_limite, extra={"clasificacion": h.tipo}))
    return items


def _hallazgo_y_auditoria(db: Session, x: AudAccion) -> tuple:
    h = db.get(AudHallazgo, x.hallazgo_id)
    return h, (db.get(AudAuditoria, h.auditoria_id) if h else None)


def _items_de_acciones(db: Session, org: str, uid: str, gestiona: bool, origen: Optional[str]) -> list[dict]:
    """Acciones a mi cargo (los dos orígenes) y verificaciones pendientes."""
    items: list[dict] = []
    xq = _de_origen(db.query(AudAccion).filter(AudAccion.organization_id == org), AudAccion, origen)
    for x in xq.filter(AudAccion.responsable_id == uid, AudAccion.estado.in_(("abierta", "en_curso", "no_eficaz"))):
        h, a = _hallazgo_y_auditoria(db, x)
        items.append(_item("hacer", a, id_=x.id, codigo=h.codigo if h else "", titulo=x.plan[:300],
                           estado=x.estado, fecha=x.fecha_limite, extra={"clase_accion": x.clase}))
    if not gestiona:
        return items
    for x in xq.filter(AudAccion.estado == "hecha", AudAccion.hecho_por != uid).all():
        if x.verificar_el is not None and x.verificar_el > hoy():
            continue
        h, a = _hallazgo_y_auditoria(db, x)
        if x.creado_por != uid and (a is None or a.responsable_id != uid):
            continue
        items.append(_item("verificar", a, id_=x.id, codigo=h.codigo if h else "", titulo=x.plan[:300],
                           estado=x.estado, fecha=x.verificar_el, extra={"clase_accion": x.clase}))
    return items


def bandeja(db: Session, usuario, *, origen: Optional[str] = None) -> dict:
    org = org_o_nada(usuario)
    if not org:
        return {"elementos": [], "totales": {}}
    uid = usuario.id
    gestiona = puede(db, usuario, "auditorias.gestionar")
    mias = _auditorias_mias(db, org, uid, origen)
    items = _items_de_auditorias(db, mias, uid, gestiona)
    items += _items_de_hallazgos(db, org, mias, uid, gestiona, origen)
    items += _items_de_acciones(db, org, uid, gestiona, origen)
    items.sort(key=lambda i: (not i["vencido"], i["fecha"] or "9999-12-31"))
    totales: dict[str, int] = {}
    for i in items:
        totales[i["clase"]] = totales.get(i["clase"], 0) + 1
    return {"elementos": items, "totales": totales}
