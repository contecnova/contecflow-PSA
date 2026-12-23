"""Formación del portal: asignaciones en 4 niveles y reglas automáticas (PENDIENTE 76, bloque 7; FORMACION_DEL_PORTAL.md §3).

Niveles: `todos` (todos los clientes), `cliente` (una empresa), `rol` (un papel de `portal_papeles`, de una empresa
o de todas) y `persona`. Cada asignación es recomendada u obligatoria, con plazo (días desde que se asigna a cada
persona o una fecha). `materializar` crea la inscripción (`training_enrollments.client_user_id`) de cada persona que
encaja y no la tenía; si ya la tenía y la nueva es obligatoria, la sube a obligatoria con el plazo más corto. El
trabajo diario lo repite (idempotente), así entra quien se da de alta después sin tocar el alta de usuarios.

Reglas (`portal_formacion_reglas`): `alta_usuario` (ruta de bienvenida: asignación a la persona nueva), `alerta`
(al publicar una alerta del tipo: a los clientes que la reciben) y `despliegue` (al haber un despliegue activo del
FDE en el cliente: formación de uso, una vez por cliente y curso).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from app.core.codigos_de_error import error
from app.models.portal_formacion import (EVENTOS_DE_REGLA, NIVELES_DE_ASIGNACION, AsignacionDeFormacion,
                                         ReglaDeFormacion)
from app.models.training import Course, CourseEnrollment, CourseStatus
from app.services.portal_servicio import comun
from app.core.constantes import MAX_EXPORTACION_POR_PETICION, MAX_LISTA_COMPLETA
from app.core.paginacion import avisar_si_tope
from app.models.client_portal import ClientUser
from app.services.portal_servicio.alertas_destinos import clientes_afectados, resolver


# ── A quién llega ──────────────────────────────────────────────────────────────────────────────────────────────────

def usuarios(db, org: str, a: AsignacionDeFormacion) -> dict[str, str]:
    """`{client_user_id: client_id}` de quien encaja ahora en la asignación."""
    if a.nivel == "todos":
        return resolver(db, org, {"modo": "todos"})
    if a.nivel == "cliente":
        return resolver(db, org, {"modo": "clientes", "clientes": [a.client_id]})
    if a.nivel == "rol":
        return resolver(db, org, {"modo": "rol", "papeles": [a.papel], "clientes": [a.client_id] if a.client_id else []})
    if a.nivel == "persona":
        return resolver(db, org, {"modo": "personas", "personas": [a.client_user_id]})
    return {}


def _plazo(a: AsignacionDeFormacion) -> Optional[date]:
    if a.plazo:
        return a.plazo
    return comun.hoy() + timedelta(days=int(a.plazo_dias)) if a.plazo_dias else None


def _cursos_de(db, org: str, c: Course) -> list[Course]:
    """El curso y, si es una ruta, cada curso de la ruta (cada uno con su inscripción y su avance)."""
    salida = [c]
    if c.tipo_contenido == "ruta" and c.ruta:
        hijos = {h.codigo: h for h in db.query(Course).filter(Course.organization_id == org,
                                                              Course.codigo.in_(list(c.ruta)),
                                                              Course.estado_publicacion == "publicado")}
        salida += [hijos[x] for x in c.ruta if x in hijos]
    return salida


def materializar(db, org: str, a: AsignacionDeFormacion, avisar: bool = True) -> int:
    """Crea las inscripciones que falten de una asignación activa. Devuelve cuántas creó."""
    c = db.query(Course).filter(Course.id == a.course_id).first()
    if c is None or not a.activa or c.estado_publicacion != "publicado":
        return 0
    quienes = usuarios(db, org, a)
    if not quienes:
        return 0
    plazo = _plazo(a)
    cursos = _cursos_de(db, org, c)
    ids = [x.id for x in cursos]
    existentes = {(e.course_id, e.client_user_id): e for e in db.query(CourseEnrollment).filter(
        CourseEnrollment.organization_id == org, CourseEnrollment.course_id.in_(ids),
        CourseEnrollment.client_user_id.in_(list(quienes)))}
    nuevas = 0
    avisar_a: list[str] = []
    for cu_id, client_id in quienes.items():
        for x in cursos:
            e = existentes.get((x.id, cu_id))
            if e is None:
                db.add(CourseEnrollment(organization_id=org, course_id=x.id, client_user_id=cu_id,
                                        client_id=client_id, asignacion_id=a.id, obligatoria=bool(a.obligatoria),
                                        plazo=plazo, status=CourseStatus.planned, start_date=comun.hoy(),
                                        avance_pct=0))
                nuevas += 1
                if x.id == c.id:
                    avisar_a.append(cu_id)
            elif a.obligatoria and (not e.obligatoria or (plazo and (e.plazo is None or plazo < e.plazo))):
                e.obligatoria, e.plazo = True, plazo if plazo and (e.plazo is None or plazo < e.plazo) else e.plazo
    db.flush()
    if avisar and avisar_a:
        _avisar(db, org, c, avisar_a, a, plazo)
    return nuevas


def _avisar(db, org: str, c: Course, usuarios_: list[str], a: AsignacionDeFormacion, plazo: Optional[date]) -> None:
    for i in range(0, len(usuarios_), 500):
        for cu in db.query(ClientUser).filter(ClientUser.id.in_(usuarios_[i:i + 500])):
            if a.obligatoria and plazo:
                comun.avisar_usuario(db, org, cu, "ps.aviso.formacion_obligatoria", "formacion", titulo=c.title,
                                     plazo=plazo.isoformat())
            else:
                comun.avisar_usuario(db, org, cu, "ps.aviso.formacion_asignada", "formacion", titulo=c.title)


def materializar_curso(db, org: str, c: Course) -> int:
    return sum(materializar(db, org, a) for a in db.query(AsignacionDeFormacion).filter(
        AsignacionDeFormacion.organization_id == org, AsignacionDeFormacion.course_id == c.id,
        AsignacionDeFormacion.activa.is_(True)).all())


def materializar_todas(db, org: str) -> int:
    """Trabajo diario: quien entró después (altas, nuevos papeles) recibe lo que le toca."""
    return sum(materializar(db, org, a) for a in db.query(AsignacionDeFormacion).filter(
        AsignacionDeFormacion.organization_id == org, AsignacionDeFormacion.activa.is_(True)).limit(MAX_EXPORTACION_POR_PETICION).all())


# ── Asignaciones (back) ────────────────────────────────────────────────────────────────────────────────────────────

def _publica(db, org: str, a: AsignacionDeFormacion, cursos: dict, refs: dict, personas: dict) -> dict:
    c = cursos.get(a.course_id)
    return {"clave": a.id, "curso": {"codigo": c.codigo, "titulo": c.title} if c else None, "nivel": a.nivel,
            "cliente": refs.get(a.client_id), "papel": a.papel, "persona": personas.get(a.client_user_id),
            "obligatoria": bool(a.obligatoria), "plazo_dias": a.plazo_dias, "plazo": comun.iso(a.plazo),
            "origen": a.origen, "activa": bool(a.activa), "creada": comun.iso(a.created_at)}


def listar(db, org: str, curso_codigo: Optional[str] = None, client_id: Optional[str] = None) -> list[dict]:
    q = db.query(AsignacionDeFormacion).filter(AsignacionDeFormacion.organization_id == org,
                                               AsignacionDeFormacion.activa.is_(True))
    if curso_codigo:
        q = q.filter(AsignacionDeFormacion.course_id == comun.curso_del_portal(db, org, curso_codigo).id)
    if client_id:
        q = q.filter(AsignacionDeFormacion.client_id == client_id)
    filas = avisar_si_tope(q.order_by(AsignacionDeFormacion.created_at.desc()).limit(MAX_LISTA_COMPLETA).all(), MAX_LISTA_COMPLETA, "formacion_asignar.filas")
    cursos = {c.id: c for c in db.query(Course).filter(Course.id.in_({a.course_id for a in filas} or {""}))}
    refs = comun.refs_clientes(db, org, {a.client_id for a in filas})
    personas = {u.id: comun.ref_persona_portal(u) for u in db.query(ClientUser).filter(
        ClientUser.id.in_({a.client_user_id for a in filas if a.client_user_id} or {""}))}
    return [_publica(db, org, a, cursos, refs, personas) for a in filas]


def asignar(db, user, datos: dict) -> dict:
    org = user.organization_id
    c = comun.curso_del_portal(db, org, datos["curso"])
    if c.estado_publicacion != "publicado":
        raise error(409, "formacion_curso_sin_aprobar")
    nivel = datos.get("nivel")
    if nivel not in NIVELES_DE_ASIGNACION:
        raise error(422, "valor_no_valido", valor=nivel)
    if nivel == "cliente" and not datos.get("client_id"):
        raise error(422, "valor_no_valido", valor="cliente")
    if nivel == "rol" and datos.get("papel") not in comun.papeles_validos(db, org):
        raise error(422, "valor_no_valido", valor=datos.get("papel"))
    if nivel == "persona" and not datos.get("client_user_id"):
        raise error(422, "valor_no_valido", valor="persona")
    a = AsignacionDeFormacion(organization_id=org, course_id=c.id, nivel=nivel,
                              client_id=datos.get("client_id") if nivel in ("cliente", "rol") else None,
                              papel=datos.get("papel") if nivel == "rol" else None,
                              client_user_id=datos.get("client_user_id") if nivel == "persona" else None,
                              obligatoria=bool(datos.get("obligatoria")), plazo_dias=datos.get("plazo_dias"),
                              plazo=datos.get("plazo"), origen="manual", creado_por=user.id)
    db.add(a)
    db.flush()
    n = materializar(db, org, a)
    comun.auditar(db, user, "assign", "training_course", c.id, c.codigo,
                  {"nivel": nivel, "obligatoria": a.obligatoria, "inscripciones": n})
    db.commit()
    return {"clave": a.id, "inscripciones": n}


def _asignacion(db, user, clave: str) -> AsignacionDeFormacion:
    a = db.query(AsignacionDeFormacion).filter(AsignacionDeFormacion.organization_id == user.organization_id,
                                               AsignacionDeFormacion.id == clave).first()
    if a is None:
        raise error(404, "no_encontrado", que="asignacion")
    return a


def cambiar_plazo(db, user, clave: str, plazo_dias: Optional[int], plazo: Optional[date]) -> dict:
    """Cambia el plazo de una asignación viva y el de sus inscripciones sin terminar (los días, desde que se asignó)."""
    if plazo_dias and plazo:
        raise error(422, "valor_no_valido", valor="plazo")
    a = _asignacion(db, user, clave)
    if not a.activa:
        raise error(404, "no_encontrado", que="asignacion")
    antes = {"plazo_dias": a.plazo_dias, "plazo": comun.iso(a.plazo)}
    a.plazo_dias, a.plazo = plazo_dias, plazo
    pendientes = db.query(CourseEnrollment).filter(
        CourseEnrollment.organization_id == a.organization_id, CourseEnrollment.asignacion_id == a.id,
        CourseEnrollment.status.in_((CourseStatus.planned, CourseStatus.in_progress))).all()
    for e in pendientes:
        e.plazo = (e.start_date or comun.hoy()) + timedelta(days=plazo_dias) if plazo_dias else plazo
        e.recordado_at = None
    comun.auditar(db, user, "update", "portal_formacion_asignacion", a.id, a.nivel,
                  {"plazo_dias": plazo_dias, "plazo": comun.iso(plazo), "inscripciones": len(pendientes)}, antes)
    db.commit()
    return {"plazo_dias": plazo_dias, "plazo": comun.iso(plazo), "inscripciones": len(pendientes)}


def quitar(db, user, clave: str) -> dict:
    """Desactiva la asignación (las inscripciones y su avance se conservan: son historia del usuario)."""
    a = _asignacion(db, user, clave)
    a.activa = False
    comun.auditar(db, user, "unassign", "portal_formacion_asignacion", a.id, a.nivel, {"activa": False})
    db.commit()
    return {"quitada": True}


# ── Reglas ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def listar_reglas(db, org: str) -> list[dict]:
    filas = db.query(ReglaDeFormacion).filter(ReglaDeFormacion.organization_id == org).order_by(
        ReglaDeFormacion.created_at).all()
    cursos = {c.id: c for c in db.query(Course).filter(Course.id.in_({r.course_id for r in filas} or {""}))}
    return [{"clave": r.id, "evento": r.evento, "tipo_alerta": r.tipo_alerta, "obligatoria": bool(r.obligatoria),
             "plazo_dias": r.plazo_dias, "activa": bool(r.activa),
             "curso": {"codigo": cursos[r.course_id].codigo, "titulo": cursos[r.course_id].title}
             if r.course_id in cursos else None} for r in filas]


def crear_regla(db, user, datos: dict) -> dict:
    org = user.organization_id
    if datos.get("evento") not in EVENTOS_DE_REGLA:
        raise error(422, "valor_no_valido", valor=datos.get("evento"))
    c = comun.curso_del_portal(db, org, datos["curso"])
    r = ReglaDeFormacion(organization_id=org, evento=datos["evento"], course_id=c.id,
                         tipo_alerta=datos.get("tipo_alerta") or None, obligatoria=bool(datos.get("obligatoria", True)),
                         plazo_dias=datos.get("plazo_dias"), activa=True, creado_por=user.id)
    db.add(r)
    db.flush()
    comun.auditar(db, user, "create", "portal_formacion_regla", r.id, r.evento, {"curso": c.codigo})
    db.commit()
    return {"clave": r.id}


def activar_regla(db, user, clave: str, activa: bool) -> dict:
    r = db.query(ReglaDeFormacion).filter(ReglaDeFormacion.organization_id == user.organization_id,
                                          ReglaDeFormacion.id == clave).first()
    if r is None:
        raise error(404, "no_encontrado", que="regla")
    r.activa = bool(activa)
    comun.auditar(db, user, "update", "portal_formacion_regla", r.id, r.evento, {"activa": r.activa})
    db.commit()
    return {"activa": r.activa}


def _por_regla(db, org: str, r: ReglaDeFormacion, nivel: str, user_id: Optional[str], *, client_id=None,
               client_user_id=None, origen: str, alerta_id=None) -> int:
    a = AsignacionDeFormacion(organization_id=org, course_id=r.course_id if r else None, nivel=nivel,
                              client_id=client_id, client_user_id=client_user_id, obligatoria=bool(r.obligatoria),
                              plazo_dias=r.plazo_dias, origen=origen, regla_id=r.id, alerta_id=alerta_id,
                              creado_por=user_id)
    db.add(a)
    db.flush()
    return materializar(db, org, a)


def por_alerta(db, user, alerta, clientes: list[str]) -> int:
    """Curso de la alerta y reglas `alerta` de su tipo: a los clientes que la reciben."""
    org = alerta.organization_id
    reglas = [r for r in db.query(ReglaDeFormacion).filter(ReglaDeFormacion.organization_id == org,
                                                           ReglaDeFormacion.evento == "alerta",
                                                           ReglaDeFormacion.activa.is_(True))
              if not r.tipo_alerta or r.tipo_alerta == alerta.tipo]
    if alerta.curso_id and alerta.curso_id not in {r.course_id for r in reglas}:
        reglas.append(ReglaDeFormacion(id=None, course_id=alerta.curso_id, obligatoria=True, plazo_dias=14))
    n = 0
    for r in reglas:
        for client_id in clientes:
            a = AsignacionDeFormacion(organization_id=org, course_id=r.course_id, nivel="cliente",
                                      client_id=client_id, obligatoria=bool(r.obligatoria), plazo_dias=r.plazo_dias,
                                      origen="alerta", regla_id=r.id, alerta_id=alerta.id,
                                      creado_por=getattr(user, "id", None))
            db.add(a)
            db.flush()
            n += materializar(db, org, a)
    return n


def por_altas(db, org: str) -> int:
    """Reglas `alta_usuario`: cada usuario del portal sin la asignación de bienvenida la recibe (una vez)."""
    reglas = db.query(ReglaDeFormacion).filter(ReglaDeFormacion.organization_id == org,
                                               ReglaDeFormacion.evento == "alta_usuario",
                                               ReglaDeFormacion.activa.is_(True)).all()
    if not reglas:
        return 0
    todos = resolver(db, org, {"modo": "todos"})
    n = 0
    for r in reglas:
        ya = {u for (u,) in db.query(AsignacionDeFormacion.client_user_id).filter(
            AsignacionDeFormacion.organization_id == org, AsignacionDeFormacion.regla_id == r.id)}
        for cu_id in [u for u in todos if u not in ya][:2000]:
            n += _por_regla(db, org, r, "persona", None, client_user_id=cu_id, origen="alta_usuario")
    return n


def al_dar_de_alta(db, org: str, client_user_id: str) -> int:
    """Alta desde el autoservicio: la ruta de bienvenida sin esperar al trabajo diario."""
    n = 0
    for r in db.query(ReglaDeFormacion).filter(ReglaDeFormacion.organization_id == org,
                                               ReglaDeFormacion.evento == "alta_usuario",
                                               ReglaDeFormacion.activa.is_(True)).all():
        n += _por_regla(db, org, r, "persona", None, client_user_id=client_user_id, origen="alta_usuario")
    return n


def por_despliegues(db, org: str) -> int:
    """Reglas `despliegue`: cada cliente con un despliegue activo del FDE recibe la formación de uso (una vez)."""
    reglas = db.query(ReglaDeFormacion).filter(ReglaDeFormacion.organization_id == org,
                                               ReglaDeFormacion.evento == "despliegue",
                                               ReglaDeFormacion.activa.is_(True)).all()
    if not reglas:
        return 0
    clientes = clientes_afectados(db, org, None, despliegues=True)
    n = 0
    for r in reglas:
        ya = {c for (c,) in db.query(AsignacionDeFormacion.client_id).filter(
            AsignacionDeFormacion.organization_id == org, AsignacionDeFormacion.regla_id == r.id)}
        for client_id in [c for c in clientes if c not in ya]:
            n += _por_regla(db, org, r, "cliente", None, client_id=client_id, origen="despliegue")
    return n
