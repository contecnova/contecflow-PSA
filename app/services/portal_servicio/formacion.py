"""Formación del portal: catálogo y publicación (PENDIENTE 76, bloque 7; docs/portal/FORMACION_DEL_PORTAL.md §2).

Reutiliza `training_courses` con `destinatario = "portal"`. Tipos de contenido: curso, documento, presentación,
vídeo, enlace, cuestionario y ruta (serie ordenada de otros cursos). Cada uno lleva idioma, duración, nivel,
etiquetas, versión y caducidad; el fichero (documento, presentación o vídeo) va SIEMPRE al almacén común
(`s3_service`, solo la clave y su huella) y se ve con URL firmada.

Circuito de publicación: **borrador → aprobado → publicado** (→ retirado). Aprobar exige `formacion.gestionar` y
SoD: quien creó el curso no lo aprueba. Una versión nueva de un curso publicado vuelve a borrador con `version + 1`
(las inscripciones y su avance se conservan). Solo lo publicado se asigna y se ve en el portal.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import or_

from app.core.codigos_de_error import error
from app.models.training import (NIVELES_DE_CURSO, TIPOS_DE_CONTENIDO, Course, CourseEnrollment, CourseStatus)
from app.services.portal_servicio import comun

_EDITABLES = ("title", "description", "category", "duration_h", "url", "tipo_contenido", "idioma", "nivel",
              "etiquetas", "caduca_el", "cuestionario", "ruta", "con_certificado", "validez_meses", "provider")
#: Del nombre de la API al de la columna.
_NOMBRES = {"titulo": "title", "descripcion": "description", "categoria": "category", "duracion_h": "duration_h",
            "enlace": "url", "proveedor": "provider", "tipo": "tipo_contenido"}


def curso(db, org: str, codigo: str) -> Course:
    c = db.query(Course).filter(Course.organization_id == org, Course.destinatario == "portal",
                                or_(Course.codigo == codigo, Course.id == codigo)).first()   # ficha: id
    if c is None:
        raise error(404, "no_encontrado", que="curso")
    return c


def _cuestionario_valido(cuestionario: Optional[dict]) -> Optional[dict]:
    if not cuestionario:
        return None
    preguntas = []
    for p in (cuestionario.get("preguntas") or [])[:100]:
        opciones = [str(o)[:300] for o in (p.get("opciones") or [])][:10]
        correcta = p.get("correcta")
        if not p.get("texto") or len(opciones) < 2 or not isinstance(correcta, int) or not 0 <= correcta < len(opciones):
            raise error(422, "valor_no_valido", valor="cuestionario")
        preguntas.append({"texto": str(p["texto"])[:500], "opciones": opciones, "correcta": correcta})
    return {"preguntas": preguntas} if preguntas else None


def _limpiar(db, org: str, datos: dict) -> dict:
    limpio = {}
    for k, v in datos.items():
        k = _NOMBRES.get(k, k)
        if k in _EDITABLES:
            limpio[k] = v
    if "tipo_contenido" in limpio and limpio["tipo_contenido"] not in TIPOS_DE_CONTENIDO:
        raise error(422, "valor_no_valido", valor=limpio["tipo_contenido"])
    if limpio.get("nivel") and limpio["nivel"] not in NIVELES_DE_CURSO:
        raise error(422, "valor_no_valido", valor=limpio["nivel"])
    if "cuestionario" in limpio:
        limpio["cuestionario"] = _cuestionario_valido(limpio["cuestionario"])
    if limpio.get("ruta"):
        codigos = [str(c) for c in limpio["ruta"]][:50]
        existentes = {c for (c,) in db.query(Course.codigo).filter(Course.organization_id == org,
                                                                    Course.destinatario == "portal",
                                                                    Course.codigo.in_(codigos))}
        if set(codigos) - existentes:
            raise error(422, "valor_no_valido", valor="ruta")
        limpio["ruta"] = codigos
    return limpio


def _contar(db, org: str, ids: list[str]) -> dict:
    from sqlalchemy import func
    if not ids:
        return {}
    filas = (db.query(CourseEnrollment.course_id, func.count(CourseEnrollment.id),
                      func.count(CourseEnrollment.completado_at))
             .filter(CourseEnrollment.organization_id == org, CourseEnrollment.course_id.in_(ids),
                     CourseEnrollment.client_user_id.isnot(None)).group_by(CourseEnrollment.course_id).all())
    return {i: (n, h) for i, n, h in filas}


def publico(c: Course, cuenta: tuple = (0, 0)) -> dict:
    return {"codigo": c.codigo, "titulo": c.title, "descripcion": c.description, "tipo": c.tipo_contenido,
            "idioma": c.idioma, "nivel": c.nivel, "etiquetas": list(c.etiquetas or []), "version": c.version,
            "duracion_h": c.duration_h, "caduca_el": comun.iso(c.caduca_el), "estado": c.estado_publicacion,
            "categoria": c.category, "enlace": c.url, "con_fichero": bool(c.contenido_clave),
            "fichero": c.contenido_nombre, "con_cuestionario": bool(c.cuestionario),
            "preguntas": len((c.cuestionario or {}).get("preguntas") or []), "ruta": list(c.ruta or []),
            "con_certificado": bool(c.con_certificado), "validez_meses": c.validez_meses,
            "asignados": cuenta[0], "completados": cuenta[1], "publicado": comun.iso(c.publicado_at),
            "creado": comun.iso(c.created_at)}


def listar(db, org: str, estado: Optional[str] = None, tipo: Optional[str] = None) -> list[dict]:
    q = db.query(Course).filter(Course.organization_id == org, Course.destinatario == "portal",
                                Course.is_active.isnot(False))
    if estado:
        q = q.filter(Course.estado_publicacion == estado)
    if tipo:
        q = q.filter(Course.tipo_contenido == tipo)
    filas = q.order_by(Course.title).limit(1000).all()
    cuentas = _contar(db, org, [c.id for c in filas])
    return [publico(c, cuentas.get(c.id, (0, 0))) for c in filas]


def ver(db, org: str, codigo: str, user=None) -> dict:
    c = curso(db, org, codigo)
    d = publico(c, _contar(db, org, [c.id]).get(c.id, (0, 0)))
    d["cuestionario"] = c.cuestionario
    d["url_contenido"] = comun.url_firmada(c.contenido_clave, org) if c.contenido_clave else None
    d["puede_aprobar"] = bool(user) and c.estado_publicacion == "borrador" and user.id != c.creado_por
    return d


def crear(db, user, datos: dict) -> dict:
    org = user.organization_id
    limpio = _limpiar(db, org, datos)
    if not limpio.get("title"):
        raise error(422, "valor_no_valido", valor="titulo")
    c = Course(organization_id=org, codigo=comun.codigo_nuevo(db, "portal_curso", org), destinatario="portal",
               estado_publicacion="borrador", creado_por=user.id, is_active=True, version=1, **limpio)
    db.add(c)
    db.flush()
    comun.auditar(db, user, "create", "training_course", c.id, c.codigo,
                  {"tipo": c.tipo_contenido, "destinatario": "portal", "estado": "borrador"})
    db.commit()
    return ver(db, org, c.codigo, user)


def editar(db, user, codigo: str, datos: dict) -> dict:
    c = curso(db, user.organization_id, codigo)
    if c.estado_publicacion not in ("borrador", "aprobado"):
        raise error(409, "estado_no_valido_valor", estado=c.estado_publicacion)
    limpio = _limpiar(db, user.organization_id, datos)
    if c.codigo in (limpio.get("ruta") or []):
        raise error(422, "valor_no_valido", valor="ruta")
    for k, v in limpio.items():
        setattr(c, k, v)
    c.estado_publicacion = "borrador"     # lo aprobado que cambia se vuelve a aprobar
    comun.auditar(db, user, "update", "training_course", c.id, c.codigo, {k: str(v)[:200] for k, v in limpio.items()})
    db.commit()
    return ver(db, user.organization_id, codigo, user)


def subir_contenido(db, user, codigo: str, contenido: bytes, nombre: str, mime: str) -> dict:
    """El fichero del curso (documento, presentación, vídeo) al almacén común; el anterior se borra."""
    c = curso(db, user.organization_id, codigo)
    if c.estado_publicacion not in ("borrador", "aprobado"):
        raise error(409, "estado_no_valido_valor", estado=c.estado_publicacion)
    anterior = c.contenido_clave
    clave, huella = comun.guardar_fichero(contenido, nombre, f"curso-{c.id}", user.organization_id, c.version, mime)
    c.contenido_clave, c.contenido_sha256, c.contenido_nombre, c.contenido_mime = clave, huella, nombre[:255], mime
    c.estado_publicacion = "borrador"
    comun.auditar(db, user, "upload", "training_course", c.id, c.codigo, {"fichero": nombre, "sha256": huella})
    db.commit()
    if anterior and anterior != clave:
        comun.borrar_fichero(anterior, user.organization_id)
    return ver(db, user.organization_id, codigo, user)


def aprobar(db, user, codigo: str) -> dict:
    from app.services.approval_engine._base import exigir_que_no_sea_suyo
    c = curso(db, user.organization_id, codigo)
    if c.estado_publicacion != "borrador":
        raise error(409, "estado_no_valido_valor", estado=c.estado_publicacion)
    exigir_que_no_sea_suyo(db, c.creado_por, user, "training_course", c.id)
    c.estado_publicacion, c.aprobado_por, c.aprobado_at = "aprobado", user.id, comun.ahora()
    comun.auditar(db, user, "approve", "training_course", c.id, c.codigo, {"estado": "aprobado",
                                                                            "version": c.version})
    db.commit()
    return ver(db, user.organization_id, codigo, user)


def publicar(db, user, codigo: str) -> dict:
    c = curso(db, user.organization_id, codigo)
    if c.estado_publicacion != "aprobado":
        raise error(409, "formacion_curso_sin_aprobar")
    c.estado_publicacion, c.publicado_at = "publicado", comun.ahora()
    comun.auditar(db, user, "publish", "training_course", c.id, c.codigo, {"estado": "publicado",
                                                                            "version": c.version})
    db.flush()
    from app.services.portal_servicio import formacion_asignar
    formacion_asignar.materializar_curso(db, user.organization_id, c)
    db.commit()
    return ver(db, user.organization_id, codigo, user)


def nueva_version(db, user, codigo: str) -> dict:
    c = curso(db, user.organization_id, codigo)
    if c.estado_publicacion != "publicado":
        raise error(409, "estado_no_valido_valor", estado=c.estado_publicacion)
    c.version = (c.version or 1) + 1
    c.estado_publicacion, c.aprobado_por, c.aprobado_at = "borrador", None, None
    comun.auditar(db, user, "new_version", "training_course", c.id, c.codigo, {"version": c.version})
    db.commit()
    return ver(db, user.organization_id, codigo, user)


def retirar(db, user, codigo: str) -> dict:
    c = curso(db, user.organization_id, codigo)
    antes = c.estado_publicacion
    c.estado_publicacion = "retirado"
    comun.auditar(db, user, "withdraw", "training_course", c.id, c.codigo, {"estado": "retirado"}, {"estado": antes})
    db.commit()
    return ver(db, user.organization_id, codigo, user)


def estado_de(e: CourseEnrollment) -> str:
    return getattr(e.status, "value", e.status) or CourseStatus.planned.value
