"""«Mi formación» en el portal (PENDIENTE 76, bloque 7; docs/portal/FORMACION_DEL_PORTAL.md §4).

- Lista: primero lo obligatorio por plazo (lo vencido arriba), después lo recomendado; con avance y estado.
- Visor integrado: documento, presentación o vídeo por URL firmada (S3/MinIO directo; vídeo en streaming), enlace o
  cuestionario; el avance y la posición (página, segundo) se guardan y el visor vuelve ahí.
- Cuestionario: se puntúa en el servidor (las respuestas correctas nunca viajan); aprobado desde
  `PORTAL_FORMACION_APROBADO_PCT`. Completar emite el certificado si el curso lo da (PDF con la marca, al almacén
  común; validez del curso o `PORTAL_FORMACION_CERTIFICADO_MESES`). Una ruta se completa al completar sus cursos.
- Responsable de formación del cliente (papel `responsable_formacion`): ve el avance de su gente y pide formación.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from app.core.codigos_de_error import error
from app.models.training import Certification, Course, CourseEnrollment, CourseStatus
from app.services.portal_servicio import comun
from app.core.constantes import MAX_EXPORTACION_POR_PETICION
from app.models.client_portal import ClientUser
from app.services.textos_de_salida import texto


def _estado(e: CourseEnrollment) -> str:
    return getattr(e.status, "value", e.status) or "planned"


def _fila(e: CourseEnrollment, c: Course, hoy: date) -> dict:
    vencida = bool(e.plazo and e.plazo < hoy and not e.completado_at)
    return {"codigo": c.codigo, "titulo": c.title, "descripcion": c.description, "tipo": c.tipo_contenido,
            "idioma": c.idioma, "nivel": c.nivel, "duracion_h": c.duration_h, "etiquetas": list(c.etiquetas or []),
            "version": c.version, "obligatoria": bool(e.obligatoria), "plazo": comun.iso(e.plazo),
            "vencida": vencida, "estado": _estado(e), "avance_pct": int(e.avance_pct or 0),
            "nota": e.score, "intentos": int(e.intentos or 0), "completado": comun.iso(e.completado_at),
            "con_certificado": bool(c.con_certificado), "con_cuestionario": bool(c.cuestionario),
            "en_ruta": None}


def _mias(db, cliente):
    return (db.query(CourseEnrollment, Course).join(Course, Course.id == CourseEnrollment.course_id)
            .filter(CourseEnrollment.organization_id == cliente.organization_id,
                    CourseEnrollment.client_user_id == cliente.id, Course.destinatario == "portal",
                    Course.estado_publicacion == "publicado", Course.is_active.isnot(False)))


def mi_formacion(db, cliente) -> dict:
    hoy = comun.hoy()
    filas = [_fila(e, c, hoy) for e, c in _mias(db, cliente).all()]
    rutas = {}
    for _e, c in _mias(db, cliente).filter(Course.tipo_contenido == "ruta").all():
        for cod in c.ruta or []:
            rutas.setdefault(cod, c.title)
    for f in filas:
        f["en_ruta"] = rutas.get(f["codigo"])
    obligatorias = sorted([f for f in filas if f["obligatoria"]],
                          key=lambda f: (f["completado"] is not None, not f["vencida"], f["plazo"] or "9999"))
    recomendadas = sorted([f for f in filas if not f["obligatoria"]],
                          key=lambda f: (f["completado"] is not None, f["titulo"]))
    total = len(filas)
    hechas = sum(1 for f in filas if f["completado"])
    return {"obligatorias": obligatorias, "recomendadas": recomendadas, "certificados": mis_certificados(db, cliente),
            "resumen": {"total": total, "completadas": hechas, "pct": round(100 * hechas / total) if total else None,
                        "vencidas": sum(1 for f in filas if f["vencida"])},
            "responsable": comun.tiene_papel(db, cliente, comun.PAPEL_FORMACION)}


def _inscripcion(db, cliente, codigo: str) -> tuple[CourseEnrollment, Course]:
    fila = _mias(db, cliente).filter(Course.codigo == codigo).first()
    if fila is None:
        raise error(404, "portal_formacion_no_asignada")
    return fila


def abrir(db, cliente, codigo: str) -> dict:
    """El contenido para el visor: URL firmada, enlace, preguntas (sin la correcta) o los cursos de la ruta."""
    e, c = _inscripcion(db, cliente, codigo)
    if _estado(e) == "planned":
        e.status = CourseStatus.in_progress
    e.ultima_actividad_at = comun.ahora()
    db.commit()
    d = _fila(e, c, comun.hoy())
    d["posicion"] = e.posicion or {}
    d["enlace"] = c.url if c.tipo_contenido == "enlace" or not c.contenido_clave else None
    d["url"] = comun.url_firmada(c.contenido_clave, cliente.organization_id) if c.contenido_clave else None
    d["mime"] = c.contenido_mime
    d["fichero"] = c.contenido_nombre
    d["preguntas"] = [{"texto": p["texto"], "opciones": p["opciones"]}
                      for p in (c.cuestionario or {}).get("preguntas") or []]
    if c.tipo_contenido == "ruta":
        mias = {cc.codigo: _fila(ee, cc, comun.hoy()) for ee, cc in _mias(db, cliente).filter(
            Course.codigo.in_(list(c.ruta or []) or [""])).all()}
        d["pasos"] = [mias[x] for x in c.ruta or [] if x in mias]
    return d


def guardar_avance(db, cliente, codigo: str, avance_pct: int, posicion: Optional[dict]) -> dict:
    e, c = _inscripcion(db, cliente, codigo)
    if e.completado_at:
        return _fila(e, c, comun.hoy())
    e.avance_pct = max(int(e.avance_pct or 0), max(0, min(100, int(avance_pct))))
    e.posicion = {k: v for k, v in (posicion or {}).items() if k in ("pagina", "segundo", "diapositiva")} or e.posicion
    e.status = CourseStatus.in_progress
    e.ultima_actividad_at = comun.ahora()
    if e.avance_pct >= 100 and not c.cuestionario and c.tipo_contenido != "ruta":
        _completar(db, cliente, e, c, None)
    db.commit()
    return _fila(e, c, comun.hoy())


def responder(db, cliente, codigo: str, respuestas: list[int]) -> dict:
    e, c = _inscripcion(db, cliente, codigo)
    preguntas = (c.cuestionario or {}).get("preguntas") or []
    if not preguntas:
        raise error(409, "estado_no_valido_valor", estado="sin_cuestionario")
    if len(respuestas) != len(preguntas) or any(r is None for r in respuestas):
        raise error(422, "portal_cuestionario_incompleto")
    aciertos = sum(1 for p, r in zip(preguntas, respuestas, strict=True) if int(r) == int(p["correcta"]))
    nota = round(100 * aciertos / len(preguntas))
    minimo = int(comun.ajustes(db, cliente.organization_id).PORTAL_FORMACION_APROBADO_PCT or 0)
    e.intentos = int(e.intentos or 0) + 1
    e.score = max(float(e.score or 0), float(nota))
    e.ultima_actividad_at = comun.ahora()
    aprobado = nota >= minimo
    comun.auditar_cliente(db, cliente, "quiz", "training_course", c.id, c.codigo,
                          {"nota": nota, "aprobado": aprobado, "intento": e.intentos})
    if aprobado and not e.completado_at:
        e.avance_pct = 100
        _completar(db, cliente, e, c, nota)
    db.commit()
    return {"nota": nota, "aprobado": aprobado, "minimo": minimo, "aciertos": aciertos, "preguntas": len(preguntas),
            "intentos": e.intentos, "completado": comun.iso(e.completado_at)}


def _completar(db, cliente, e: CourseEnrollment, c: Course, nota: Optional[int]) -> None:
    e.status, e.completado_at, e.end_date, e.avance_pct = CourseStatus.completed, comun.ahora(), comun.hoy(), 100
    comun.auditar_cliente(db, cliente, "complete", "training_course", c.id, c.codigo, {"nota": nota})
    if c.con_certificado:
        emitir_certificado(db, cliente, e, c, nota)
    db.flush()
    _cerrar_rutas(db, cliente)


def _cerrar_rutas(db, cliente) -> None:
    """Rutas cuyo último curso acaba de completarse: se completan (y certifican si lo dan)."""
    hechos = {c.codigo for e, c in _mias(db, cliente).filter(CourseEnrollment.completado_at.isnot(None)).all()}
    for e, c in _mias(db, cliente).filter(Course.tipo_contenido == "ruta",
                                         CourseEnrollment.completado_at.is_(None)).all():
        if c.ruta and set(c.ruta) <= hechos:
            _completar(db, cliente, e, c, None)


def emitir_certificado(db, cliente, e: CourseEnrollment, c: Course, nota: Optional[int]) -> Certification:
    org = cliente.organization_id
    meses = c.validez_meses if c.validez_meses is not None else int(
        comun.ajustes(db, org).PORTAL_FORMACION_CERTIFICADO_MESES or 0)
    hoy = comun.hoy()
    caduca = hoy + timedelta(days=round(30.44 * meses)) if meses else None
    codigo = comun.codigo_nuevo(db, "portal_certificado", org)
    idioma = getattr(cliente, "language", None)
    parrafos = [texto("ps.certificado.texto", idioma, nombre=cliente.full_name, curso=c.title, fecha=hoy.isoformat())]
    if nota is not None:
        parrafos.append(texto("ps.certificado.nota", idioma, nota=nota))
    if caduca:
        parrafos.append(texto("ps.certificado.caduca", idioma, fecha=caduca.isoformat()))
    contenido = comun.pdf_sencillo(db, org, idioma, texto("ps.certificado.titulo", idioma), parrafos,
                                   pie=texto("ps.certificado.codigo", idioma, codigo=codigo))
    clave, huella = comun.guardar_fichero(contenido, f"{codigo}.pdf", f"certificado-{e.id}", org, 1,
                                          "application/pdf")
    cert = Certification(organization_id=org, client_user_id=cliente.id, client_id=e.client_id, course_id=c.id,
                         name=c.title, issuer=None, cert_id=codigo, obtained_at=hoy, expires_at=caduca,
                         pdf_clave=clave, pdf_sha256=huella)
    db.add(cert)
    db.flush()
    comun.avisar_usuario(db, org, cliente, "ps.aviso.certificado", "formacion", titulo=c.title)
    comun.auditar_cliente(db, cliente, "certify", "user_certification", cert.id, codigo, {"curso": c.codigo,
                                                                                          "sha256": huella})
    return cert


def mis_certificados(db, cliente) -> list[dict]:
    hoy = comun.hoy()
    filas = db.query(Certification).filter(Certification.organization_id == cliente.organization_id,
                                           Certification.client_user_id == cliente.id).order_by(
        Certification.obtained_at.desc()).all()
    return [{"codigo": c.cert_id, "nombre": c.name, "obtenido": comun.iso(c.obtained_at),
             "caduca": comun.iso(c.expires_at), "caducado": bool(c.expires_at and c.expires_at < hoy),
             "con_pdf": bool(c.pdf_clave)} for c in filas]


def pdf_certificado(db, cliente, codigo: str) -> tuple[bytes, str]:
    c = db.query(Certification).filter(Certification.organization_id == cliente.organization_id,
                                       Certification.client_user_id == cliente.id,
                                       Certification.cert_id == codigo).first()
    if c is None or not c.pdf_clave:
        raise error(404, "no_encontrado", que="certificacion")
    return comun.bytes_de(c.pdf_clave, cliente.organization_id), c.cert_id


# ── Responsable de formación del cliente ───────────────────────────────────────────────────────────────────────────

def equipo(db, cliente) -> dict:
    """Avance de los usuarios de su empresa (solo el papel `responsable_formacion`)."""
    comun.exigir_papel(db, cliente, comun.PAPEL_FORMACION)
    client_id = comun.cliente_de(db, cliente)
    hoy = comun.hoy()
    filas = (db.query(CourseEnrollment, Course, ClientUser).join(Course, Course.id == CourseEnrollment.course_id)
             .join(ClientUser, ClientUser.id == CourseEnrollment.client_user_id)
             .filter(CourseEnrollment.organization_id == cliente.organization_id,
                     CourseEnrollment.client_id == client_id, Course.estado_publicacion == "publicado")
             .order_by(ClientUser.full_name, Course.title).limit(MAX_EXPORTACION_POR_PETICION).all())
    personas: dict[str, dict] = {}
    for e, c, u in filas:
        p = personas.setdefault(u.id, {"nombre": u.full_name, "correo": u.email, "asignadas": 0, "completadas": 0,
                                       "vencidas": 0, "cursos": []})
        f = _fila(e, c, hoy)
        p["asignadas"] += 1
        p["completadas"] += 1 if f["completado"] else 0
        p["vencidas"] += 1 if f["vencida"] else 0
        p["cursos"].append({k: f[k] for k in ("codigo", "titulo", "obligatoria", "plazo", "vencida", "estado",
                                               "avance_pct", "nota", "completado")})
    lista = list(personas.values())
    for p in lista:
        p["pct"] = round(100 * p["completadas"] / p["asignadas"]) if p["asignadas"] else None
    asignadas = sum(p["asignadas"] for p in lista)
    return {"personas": lista, "resumen": {"personas": len(lista), "asignadas": asignadas,
                                           "completadas": sum(p["completadas"] for p in lista),
                                           "vencidas": sum(p["vencidas"] for p in lista),
                                           "pct": round(100 * sum(p["completadas"] for p in lista) / asignadas)
                                           if asignadas else None},
            "catalogo": [{"codigo": c.codigo, "titulo": c.title, "tipo": c.tipo_contenido} for c in db.query(Course)
                         .filter(Course.organization_id == cliente.organization_id, Course.destinatario == "portal",
                                 Course.estado_publicacion == "publicado").order_by(Course.title).limit(500)]}
