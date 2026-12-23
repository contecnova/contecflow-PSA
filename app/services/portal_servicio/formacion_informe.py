"""Formación del portal: seguimiento, informe por cliente, recordatorios y retención (PENDIENTE 76, bloque 7).

- `resumen` (back): por cliente, asignadas, completadas, vencidas, nota media, certificados vigentes y caducados y
  la **adopción** (usuarios del portal activos en `PORTAL_ADOPCION_DIAS` sobre el total) que usa el bloque 5.
- `informe_cliente` (back y evidencia para su auditor): por curso y por persona, también en CSV y PDF.
- `recordatorios` (diario): obligatorias sin completar a `PORTAL_FORMACION_RECORDATORIO_DIAS` del plazo (y cada
  tantos días ya vencidas); al responsable de formación del cliente, el recuento de vencidas de su gente.
- `renovar_caducados` (diario): certificado caducado de un curso obligatorio → la inscripción vuelve a empezar.
- `purgar` (diario): avance, notas y certificados de usuarios del portal archivados hace más de
  `PORTAL_FORMACION_RETENCION_DIAS` (dato personal), salvo bloqueo legal (tipo `portal_formacion`).
"""
from __future__ import annotations

from datetime import timedelta
from typing import Optional

from sqlalchemy import and_, case, func

from app.models.training import Certification, Course, CourseEnrollment, CourseStatus
from app.services.analitica.salida.exportar import csv_texto
from app.services.portal_servicio import comun
from app.core.constantes import MAX_EXPORTACION_POR_PETICION, MAX_INFORME_COMPLETO, MAX_LISTA_SIN_PAGINAR
from app.core.config import settings
from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
from app.models.client_portal import ClientUser
from app.services.textos_de_salida import texto
from datetime import timezone


def adopcion(db, org: str, client_id: str) -> dict:
    """% de usuarios del portal del cliente que han entrado en los últimos `PORTAL_ADOPCION_DIAS` días."""
    return adopciones(db, org, [client_id])[client_id]


def adopciones(db, org: str, client_ids: list[str]) -> dict:
    """{cliente: su adopción} de muchos clientes, en una consulta (PENDIENTE 89)."""
    dias = int(comun.ajustes(db, org).PORTAL_ADOPCION_DIAS or 30)
    desde = comun.ahora() - timedelta(days=dias)
    entradas = comun.ultima_entrada_por_cliente(db, org, client_ids)
    salida = {}
    for c in client_ids:
        ultimas = entradas.get(c, {}).values()
        n, activos = len(ultimas), sum(1 for u in ultimas if u is not None and u >= desde)
        salida[c] = {"usuarios": n, "activos": activos, "dias": dias, "pct": round(100 * activos / n) if n else None}
    return salida


def por_curso(db, org: str, client_id: str) -> list[dict]:
    hoy = comun.hoy()
    filas = (db.query(Course.codigo, Course.title, Course.tipo_contenido, func.count(CourseEnrollment.id),
                      func.count(CourseEnrollment.completado_at), func.avg(CourseEnrollment.score),
                      func.sum(case((and_(CourseEnrollment.plazo < hoy, CourseEnrollment.completado_at.is_(None)), 1),
                                    else_=0)))
             .join(CourseEnrollment, CourseEnrollment.course_id == Course.id)
             .filter(CourseEnrollment.organization_id == org, CourseEnrollment.client_id == client_id,
                     Course.destinatario == "portal")
             .group_by(Course.codigo, Course.title, Course.tipo_contenido).order_by(Course.title).all())
    return [{"codigo": c, "titulo": t, "tipo": tipo, "asignadas": n, "completadas": h,
             "pct": round(100 * h / n) if n else None, "nota_media": round(float(m), 1) if m is not None else None,
             "vencidas": int(v or 0)} for c, t, tipo, n, h, m, v in filas]


def _certificados(db, org: str, client_id: Optional[str] = None) -> dict:
    hoy = comun.hoy()
    q = db.query(Certification.client_id, func.count(Certification.id),
                 func.count(Certification.expires_at)).filter(Certification.organization_id == org,
                                                              Certification.client_user_id.isnot(None))
    caducados = db.query(Certification.client_id, func.count(Certification.id)).filter(
        Certification.organization_id == org, Certification.client_user_id.isnot(None),
        Certification.expires_at < hoy)
    if client_id:
        q, caducados = q.filter(Certification.client_id == client_id), caducados.filter(
            Certification.client_id == client_id)
    total = {c: n for c, n, _x in q.group_by(Certification.client_id).all()}
    cad = dict(caducados.group_by(Certification.client_id).all())
    return {c: {"emitidos": total.get(c, 0), "caducados": cad.get(c, 0),
                "vigentes": total.get(c, 0) - cad.get(c, 0)} for c in set(total) | set(cad)}


def resumen(db, org: str) -> list[dict]:
    hoy = comun.hoy()
    filas = (db.query(CourseEnrollment.client_id, func.count(CourseEnrollment.id),
                      func.count(CourseEnrollment.completado_at), func.avg(CourseEnrollment.score))
             .join(Course, Course.id == CourseEnrollment.course_id)
             .filter(CourseEnrollment.organization_id == org, CourseEnrollment.client_id.isnot(None),
                     Course.destinatario == "portal").group_by(CourseEnrollment.client_id).all())
    vencidas = dict(db.query(CourseEnrollment.client_id, func.count(CourseEnrollment.id)).filter(
        CourseEnrollment.organization_id == org, CourseEnrollment.client_id.isnot(None),
        CourseEnrollment.obligatoria.is_(True), CourseEnrollment.completado_at.is_(None),
        CourseEnrollment.plazo < hoy).group_by(CourseEnrollment.client_id).all())
    refs = comun.refs_clientes(db, org, [f[0] for f in filas])
    certs = _certificados(db, org)
    adopcion_de = adopciones(db, org, [f[0] for f in filas])
    salida = []
    for client_id, n, h, m in filas:
        salida.append({"clave": client_id, "cliente": refs.get(client_id), "asignadas": n, "completadas": h,
                       "pct": round(100 * h / n) if n else None, "vencidas": vencidas.get(client_id, 0),
                       "nota_media": round(float(m), 1) if m is not None else None,
                       "certificados": certs.get(client_id, {"emitidos": 0, "caducados": 0, "vigentes": 0}),
                       "adopcion": adopcion_de[client_id]})
    return sorted(salida, key=lambda r: (r["cliente"] or {}).get("nombre") or "")


def personas(db, org: str, client_id: str) -> list[dict]:
    hoy = comun.hoy()
    filas = (db.query(CourseEnrollment, Course, ClientUser).join(Course, Course.id == CourseEnrollment.course_id)
             .join(ClientUser, ClientUser.id == CourseEnrollment.client_user_id)
             .filter(CourseEnrollment.organization_id == org, CourseEnrollment.client_id == client_id,
                     Course.destinatario == "portal").order_by(ClientUser.full_name, Course.title).limit(MAX_INFORME_COMPLETO).all())
    return [{"persona": u.full_name, "correo": u.email, "curso": c.codigo, "titulo": c.title,
             "obligatoria": bool(e.obligatoria), "plazo": comun.iso(e.plazo),
             "estado": getattr(e.status, "value", e.status), "avance_pct": int(e.avance_pct or 0), "nota": e.score,
             "completado": comun.iso(e.completado_at),
             "vencida": bool(e.plazo and e.plazo < hoy and not e.completado_at)} for e, c, u in filas]


def informe_cliente(db, org: str, client_id: str) -> dict:
    return {"cliente": comun.ref_cliente(db, org, client_id), "cursos": por_curso(db, org, client_id),
            "personas": personas(db, org, client_id),
            "certificados": _certificados(db, org, client_id).get(client_id, {"emitidos": 0, "caducados": 0,
                                                                              "vigentes": 0}),
            "adopcion": adopcion(db, org, client_id)}


def informe_csv(db, org: str, client_id: str, idioma: Optional[str] = None) -> str:
    cols = ("persona", "correo", "curso", "titulo", "obligatoria", "plazo", "estado", "avance_pct", "nota",
            "completado")
    # El exportador único: separador regional y fórmulas neutralizadas (`celdas_seguras`).
    return csv_texto([texto(f"ps.csv.{c}", idioma) for c in cols],
                     ([p[c] for c in cols] for p in personas(db, org, client_id)), idioma=idioma)


def informe_pdf(db, org: str, client_id: str, idioma: Optional[str] = None) -> bytes:
    """Evidencia para su auditor: por curso, con la adopción y los certificados."""
    inf = informe_cliente(db, org, client_id)
    cab = [texto(f"ps.csv.{c}", idioma) for c in ("curso", "titulo", "asignadas", "completadas", "pct", "vencidas")]
    filas = [cab] + [[c["codigo"], c["titulo"], c["asignadas"], c["completadas"], f"{c['pct'] or 0} %", c["vencidas"]]
                     for c in inf["cursos"]]
    nombre = (inf["cliente"] or {}).get("nombre") or ""
    a, ce = inf["adopcion"], inf["certificados"]
    parrafos = [texto("ps.evidencia.adopcion", idioma, pct=a["pct"] if a["pct"] is not None else "—",
                      activos=a["activos"], usuarios=a["usuarios"], dias=a["dias"]),
                texto("ps.evidencia.certificados", idioma, vigentes=ce["vigentes"], caducados=ce["caducados"]),
                texto("ps.evidencia.fecha", idioma, fecha=comun.hoy().isoformat())]
    return comun.pdf_sencillo(db, org, idioma, texto("ps.evidencia.formacion", idioma, cliente=nombre), parrafos,
                              filas)


# ── Trabajo diario ─────────────────────────────────────────────────────────────────────────────────────────────────

def recordatorios(db, org: str) -> int:
    dias = int(comun.ajustes(db, org).PORTAL_FORMACION_RECORDATORIO_DIAS or 0)
    if dias <= 0:
        return 0
    hoy, ahora = comun.hoy(), comun.ahora()
    filas = (db.query(CourseEnrollment, Course, ClientUser).join(Course, Course.id == CourseEnrollment.course_id)
             .join(ClientUser, ClientUser.id == CourseEnrollment.client_user_id)
             .filter(CourseEnrollment.organization_id == org, CourseEnrollment.obligatoria.is_(True),
                     CourseEnrollment.completado_at.is_(None), CourseEnrollment.plazo.isnot(None),
                     CourseEnrollment.plazo <= hoy + timedelta(days=dias), Course.estado_publicacion == "publicado",
                     ClientUser.is_active.isnot(False), ClientUser.archived_at.is_(None))
             .limit(MAX_EXPORTACION_POR_PETICION).all())
    n = 0
    vencidas: dict[str, int] = {}
    for e, c, u in filas:
        ultimo = e.recordado_at
        if ultimo is not None and ultimo.tzinfo is None:
            ultimo = ultimo.replace(tzinfo=timezone.utc)
        if e.plazo < hoy and e.client_id:
            vencidas[e.client_id] = vencidas.get(e.client_id, 0) + 1
        if ultimo and ultimo > ahora - timedelta(days=dias):
            continue
        comun.avisar_usuario(db, org, u, "ps.aviso.formacion_recordatorio", "formacion", titulo=c.title,
                             plazo=e.plazo.isoformat())
        e.recordado_at = ahora
        n += 1
    for client_id, total in vencidas.items():
        for r in comun.usuarios_con_papel(db, org, client_id, comun.PAPEL_FORMACION):
            comun.avisar_usuario(db, org, r, "ps.aviso.formacion_vencidas_equipo", "formacion", n=total)
    return n


def renovar_caducados(db, org: str) -> int:
    """Certificado caducado de un curso que el usuario tiene como obligatorio: vuelve a empezar (renovación)."""
    hoy = comun.hoy()
    n = 0
    for cert in db.query(Certification).filter(Certification.organization_id == org,
                                               Certification.client_user_id.isnot(None),
                                               Certification.course_id.isnot(None),
                                               Certification.expires_at < hoy).limit(MAX_LISTA_SIN_PAGINAR):
        e = db.query(CourseEnrollment).filter(CourseEnrollment.course_id == cert.course_id,
                                              CourseEnrollment.client_user_id == cert.client_user_id,
                                              CourseEnrollment.obligatoria.is_(True),
                                              CourseEnrollment.completado_at.isnot(None)).first()
        if e is not None and e.completado_at.date() <= cert.expires_at:
            e.status, e.completado_at, e.avance_pct, e.recordado_at = CourseStatus.planned, None, 0, None
            e.plazo = hoy + timedelta(days=settings.PORTAL_FORMACION_PLAZO_RENOVACION_DIAS)
            n += 1
    return n


def purgar(db, org: str) -> int:
    """Retención: avance, notas y certificados de usuarios del portal archivados hace más de N días."""
    dias = int(comun.ajustes(db, org).PORTAL_FORMACION_RETENCION_DIAS or 0)
    if dias <= 0:
        return 0
    archivados = db.query(ClientUser.id).filter(ClientUser.organization_id == org,
                                                ClientUser.archived_at.isnot(None),
                                                ClientUser.archived_at < comun.ahora() - timedelta(days=dias))
    bloqueos = bloqueos_activos(db, org)
    certs = db.query(Certification).filter(Certification.organization_id == org,
                                           Certification.client_user_id.in_(archivados),
                                           ~_condicion_bloqueada("portal_formacion_certificados", Certification,
                                                                 bloqueos)).all()
    for c in certs:
        comun.borrar_fichero(c.pdf_clave, org)
        db.delete(c)
    n = len(certs)
    n += int(db.query(CourseEnrollment).filter(
        CourseEnrollment.organization_id == org, CourseEnrollment.client_user_id.in_(archivados),
        ~_condicion_bloqueada("portal_formacion", CourseEnrollment, bloqueos)).delete(synchronize_session=False) or 0)
    return n
