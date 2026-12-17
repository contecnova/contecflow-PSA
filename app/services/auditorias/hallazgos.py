"""Auditorías F2: hallazgos y acciones de cualquier auditoría (docs/AUDITORIAS.md §11.4; BPM
`audit_nonconformity_capa`).

Generaliza lo de Certificaciones (`certificaciones/auditorias.py`) sin duplicarlo:

- **Hallazgo**: clasificación permitida por el tipo (`aud_tipos.clasificaciones`), crítica, respuesta de origen,
  plazo; `abierto → en_correccion → corregido → cerrado`. «Corregido en el sitio» nace corregido (LPA).
- **Destino** (D12): `accion` (por defecto), `riesgo` (enlaza un riesgo de `risks` o lo crea en el registro de
  riesgos del proyecto) o `mejora` (enlaza o crea una lección aprendida). No hay registros paralelos.
- **Acción**: clase `contencion / correctiva / preventiva / mejora` y método de causa (D10: `simple`,
  `cinco_porques`, `ishikawa`, `ocho_d`; A3 más adelante) con su análisis estructurado y validado. **Nace como
  TAREA** (no hay un gestor de tareas aparte): proyecto de `aud_configuracion.proyecto_acciones_id`, o el proyecto al
  que apunta el ámbito, o el del programa de certificación; al marcarla hecha, la tarea pasa a `done`.
- **Verificación de eficacia diferida**: al hacerse, `verificar_el` = hoy + `dias_verificacion_eficacia` (las
  correctivas y preventivas); antes de esa fecha no se verifica (409).
- **SoD** (reglas en `grc_sod_rules`): quien corrigió un hallazgo (o hizo alguna de sus acciones) no lo cierra;
  quien hizo una acción no verifica su eficacia. Una NC no se cierra con acciones sin verificar.

Lo de origen `certificacion` (bandeja única) se hace con la fachada de Certificaciones, que aplica las mismas
reglas (y exige además `certificaciones.auditar`): una sola lógica por origen hasta retirar los alias (F6).
"""
from __future__ import annotations

from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session, lazyload

from app.core.codigos_de_error import error
from app.db.precarga import precargar
from app.models.auditorias import (
    CLASES_ACCION, CLASIFICACIONES, ORIGEN_MODULO, AudAccion, AudAmbito, AudAuditoria, AudHallazgo, AudRespuesta,
)
from app.services.auditorias.comun import (
    auditar, avisar, exigir_capacidad, exigir_segregacion, nombre_de, org_de, puede, usuario_de_la_empresa,
)
from app.services.auditorias.datos import config, siguiente_codigo
from app.services.auditorias.nucleo import TERMINADOS, ahora, cargar, fecha, hoy, iso, participa, tipo_de

#: Métodos de causa disponibles en F2 (D10). `a3` está en el modelo y llegará si se pide.
METODOS_DISPONIBLES = ("simple", "cinco_porques", "ishikawa", "ocho_d")
#: Ramas del diagrama de Ishikawa (6M).
RAMAS_ISHIKAWA = ("metodo", "maquina", "material", "mano_de_obra", "medicion", "medio_ambiente")
#: Disciplinas del 8D.
DISCIPLINAS_8D = ("d1_equipo", "d2_problema", "d3_contencion", "d4_causa_raiz", "d5_acciones", "d6_implantacion",
                  "d7_prevencion", "d8_reconocimiento")
#: Clases que esperan a verificar la eficacia pasados los días de la configuración.
CLASES_CON_ESPERA = ("correctiva", "preventiva")
URL = "/auditorias/{id}"
URL_CERT = "/certificaciones?tab=auditorias"


# ── Serialización ────────────────────────────────────────────────────────────

def ser_accion(db: Session, x: AudAccion) -> dict:
    task = None
    if x.task_id:
        from app.models.task import Task
        t = db.get(Task, x.task_id)
        if t is not None:
            task = {"id": t.id, "code": t.code, "status": getattr(t.status, "value", t.status),
                    "project_id": t.project_id}
    vencida = x.estado in ("abierta", "en_curso") and x.fecha_limite is not None and x.fecha_limite < hoy()
    return {"id": x.id, "origen": x.origen, "hallazgo_id": x.hallazgo_id, "clase": x.clase, "metodo": x.metodo,
            "analisis": x.analisis, "analisis_causa": x.analisis_causa, "plan": x.plan,
            "responsable_id": x.responsable_id, "responsable": nombre_de(db, x.responsable_id),
            "fecha_limite": iso(x.fecha_limite), "estado": x.estado, "vencida": vencida, "tarea": task,
            "hecho_por": x.hecho_por, "hecho": nombre_de(db, x.hecho_por), "hecho_en": iso(x.hecho_en),
            "verificar_el": iso(x.verificar_el), "verificacion": x.verificacion, "verificado_por": x.verificado_por,
            "verificado": nombre_de(db, x.verificado_por), "verificado_en": iso(x.verificado_en)}


def _fichas_de_acciones(db: Session, acciones: list[AudAccion]) -> list:
    """Las tareas y personas que `ser_accion` nombra, de una vez (PENDIENTE 89). Quien llama guarda la lista."""
    from app.models.task import Task
    from app.models.user import User
    return [precargar(db, Task, (x.task_id for x in acciones), lazyload("*")),
            precargar(db, User, (i for x in acciones for i in (x.responsable_id, x.hecho_por, x.verificado_por)),
                      lazyload("*"))]


def ser_hallazgos(db: Session, filas: list[AudHallazgo]) -> list[dict]:
    """Una lista de hallazgos con sus acciones, sin consultas por fila (PENDIENTE 89)."""
    from app.models.user import User
    ids = [h.id for h in filas]
    acciones: dict[str, list[AudAccion]] = {i: [] for i in ids}
    if ids:
        for x in db.query(AudAccion).filter(AudAccion.organization_id == filas[0].organization_id,
                                            AudAccion.hallazgo_id.in_(ids)).order_by(AudAccion.created_at):
            acciones[x.hallazgo_id].append(x)
    _fichas = [_fichas_de_acciones(db, [x for grupo in acciones.values() for x in grupo]),
               precargar(db, AudAuditoria, (h.auditoria_id for h in filas)),
               precargar(db, AudRespuesta, (h.respuesta_id for h in filas)),
               precargar(db, User, (i for h in filas for i in (h.corregido_por, h.cerrado_por)), lazyload("*"))]
    return [ser_hallazgo(db, h) | {"acciones": [ser_accion(db, x) for x in acciones[h.id]]} for h in filas]


def ser_hallazgo(db: Session, h: AudHallazgo, con_acciones: bool = False) -> dict:
    a = db.get(AudAuditoria, h.auditoria_id)
    r = db.get(AudRespuesta, h.respuesta_id) if h.respuesta_id else None
    vencido = h.estado != "cerrado" and h.fecha_limite is not None and h.fecha_limite < hoy()
    d = {"id": h.id, "codigo": h.codigo, "origen": h.origen, "auditoria_id": h.auditoria_id,
         "auditoria": a.codigo if a else None, "programa_cert_id": h.programa_cert_id, "tipo": h.tipo,
         "critica": bool(h.critica), "pregunta": r.pregunta_clave if r else None, "titulo": h.titulo,
         "descripcion": h.descripcion, "estado": h.estado, "fecha_limite": iso(h.fecha_limite), "vencido": vencido,
         "destino": h.destino or "accion", "riesgo_id": h.riesgo_id, "leccion_id": h.leccion_id,
         "corregido_por": h.corregido_por, "corregido": nombre_de(db, h.corregido_por),
         "corregido_en": iso(h.corregido_en), "cerrado_por": h.cerrado_por, "cerrado": nombre_de(db, h.cerrado_por),
         "cerrado_en": iso(h.cerrado_en), "created_at": iso(h.created_at),
         "url": URL.format(id=h.auditoria_id) if h.origen == ORIGEN_MODULO else URL_CERT}
    if con_acciones:
        d["acciones"] = [ser_accion(db, x) for x in db.query(AudAccion).filter(
            AudAccion.organization_id == h.organization_id, AudAccion.hallazgo_id == h.id)
            .order_by(AudAccion.created_at).all()]
    return d


# ── Carga con visibilidad ────────────────────────────────────────────────────

def _hallazgo(db: Session, usuario, hallazgo_id: str) -> AudHallazgo:
    h = db.get(AudHallazgo, hallazgo_id) if hallazgo_id else None
    if h is None or h.organization_id != org_de(usuario):
        raise error(404, "no_encontrado", que="aud_hallazgo")
    a = db.get(AudAuditoria, h.auditoria_id)
    if not puede(db, usuario, "auditorias.gestionar") and not (a is not None and participa(a, usuario.id)) \
            and not _es_responsable_de_alguna(db, h, usuario.id):
        raise error(404, "no_encontrado", que="aud_hallazgo")
    return h


def _es_responsable_de_alguna(db: Session, h: AudHallazgo, uid: str) -> bool:
    return db.query(AudAccion.id).filter(AudAccion.organization_id == h.organization_id,
                                         AudAccion.hallazgo_id == h.id, AudAccion.responsable_id == uid).first() \
        is not None


def _accion(db: Session, usuario, accion_id: str) -> AudAccion:
    x = db.get(AudAccion, accion_id) if accion_id else None
    if x is None or x.organization_id != org_de(usuario):
        raise error(404, "no_encontrado", que="aud_accion")
    if x.responsable_id != usuario.id:
        _hallazgo(db, usuario, x.hallazgo_id)      # 404 si no la puede ver
    return x


def _de_certificacion(db: Session, usuario, fila) -> bool:
    """Las filas de Certificaciones van por su fachada (misma regla) y exigen además `certificaciones.auditar`."""
    if fila.origen == ORIGEN_MODULO:
        return False
    exigir_capacidad(db, usuario, "certificaciones.auditar")
    return True


def clasificacion_permitida(db: Session, a: AudAuditoria, clasif: str) -> str:
    t = tipo_de(db, a)
    permitidas = (t.clasificaciones if t is not None and t.clasificaciones else None) or list(CLASIFICACIONES)
    if clasif not in CLASIFICACIONES or clasif not in permitidas:
        raise error(422, "aud_clasificacion_no_permitida", clasificacion=str(clasif or ""))
    return clasif


# ── Listas ───────────────────────────────────────────────────────────────────

def listar_hallazgos(db: Session, usuario, *, auditoria_id: Optional[str] = None, estado: Optional[str] = None,
                     origen: Optional[str] = None, solo_abiertos: bool = False, limite: int = 300) -> list[dict]:
    org = getattr(usuario, "organization_id", None)
    if not org:
        return []
    q = db.query(AudHallazgo).filter(AudHallazgo.organization_id == org)
    if auditoria_id:
        q = q.filter(AudHallazgo.auditoria_id == auditoria_id)
    if estado:
        q = q.filter(AudHallazgo.estado == estado)
    if origen:
        q = q.filter(AudHallazgo.origen == origen)
    if solo_abiertos:
        q = q.filter(AudHallazgo.estado != "cerrado")
    filas = q.order_by(AudHallazgo.created_at.desc()).limit(max(1, min(int(limite or 300), 1000))).all()
    if not puede(db, usuario, "auditorias.gestionar"):
        auditorias = {a.id: a for a in precargar(db, AudAuditoria, (h.auditoria_id for h in filas))}
        suyos = {i for (i,) in db.query(AudAccion.hallazgo_id).filter(AudAccion.organization_id == org,
                                                                      AudAccion.responsable_id == usuario.id)}
        filas = [h for h in filas if h.id in suyos
                 or (h.auditoria_id in auditorias and participa(auditorias[h.auditoria_id], usuario.id))]
    return ser_hallazgos(db, filas)


def listar_acciones(db: Session, usuario, *, estado: Optional[str] = None, origen: Optional[str] = None,
                    solo_vencidas: bool = False, mias: bool = False, limite: int = 300) -> list[dict]:
    org = getattr(usuario, "organization_id", None)
    if not org:
        return []
    q = db.query(AudAccion).filter(AudAccion.organization_id == org)
    if estado:
        q = q.filter(AudAccion.estado == estado)
    if origen:
        q = q.filter(AudAccion.origen == origen)
    if mias or not puede(db, usuario, "auditorias.gestionar"):
        q = q.filter(AudAccion.responsable_id == usuario.id)
    acciones = q.order_by(AudAccion.fecha_limite.asc().nullslast()).limit(max(1, min(int(limite or 300), 1000))).all()
    _fichas = _fichas_de_acciones(db, acciones)
    filas = [ser_accion(db, x) for x in acciones]
    return [f for f in filas if f["vencida"]] if solo_vencidas else filas


# ── Hallazgos ────────────────────────────────────────────────────────────────

def crear_hallazgo_de_respuesta(db: Session, usuario, a: AudAuditoria, r: Optional[AudRespuesta], p: dict,
                                clasif: str, *, critica: bool, titulo: str, descripcion: Optional[str] = None,
                                muestras: Optional[list] = None) -> Optional[AudHallazgo]:
    """Un hallazgo propuesto (respuesta que falla) pasa a hallazgo. Idempotente por respuesta."""
    if r is not None and db.query(AudHallazgo.id).filter(AudHallazgo.organization_id == a.organization_id,
                                                         AudHallazgo.auditoria_id == a.id,
                                                         AudHallazgo.respuesta_id == r.id).first() is not None:
        return None
    control_id = None
    if p.get("control_clave_comun"):
        from app.models.certificaciones import CertControl
        c = db.query(CertControl).filter(CertControl.organization_id == a.organization_id,
                                         CertControl.clave_comun == p["control_clave_comun"]).first()
        control_id = c.id if c else None
    if muestras and not descripcion:
        descripcion = ", ".join(str(m + 1) for m in muestras)
    h = AudHallazgo(organization_id=a.organization_id, origen=ORIGEN_MODULO, auditoria_id=a.id,
                    respuesta_id=r.id if r is not None else None,
                    codigo=siguiente_codigo(db, AudHallazgo, a.organization_id, "HAL"), tipo=clasif,
                    critica=bool(critica), control_id=control_id, titulo=(titulo or "")[:300] or "—",
                    descripcion=descripcion, estado="abierto", destino="accion", creado_por=usuario.id)
    if clasif == "corregido_en_sitio":
        # LPA: se corrigió en el momento (con su evidencia); queda corregido y lo cierra otra persona.
        h.estado = "corregido"
        h.corregido_por = a.bloqueada_por or a.auditor_usuario_id
        h.corregido_en = ahora()
    db.add(h)
    db.flush()
    auditar(db, usuario, "CREATE", "hallazgo", h.id, h.codigo,
            despues={"tipo": h.tipo, "auditoria": a.codigo, "pregunta": r.pregunta_clave if r else None})
    return h


def crear_hallazgo(db: Session, usuario, auditoria_id: str, datos: dict) -> dict:
    a = cargar(db, usuario, auditoria_id)
    if a.estado in TERMINADOS:
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    clasif = clasificacion_permitida(db, a, datos.get("tipo") or "")
    titulo = (datos.get("titulo") or "").strip()
    if not titulo:
        raise error(422, "aud_campo_no_valido", campo="titulo")
    r = None
    if datos.get("pregunta"):
        r = db.query(AudRespuesta).filter(AudRespuesta.organization_id == a.organization_id,
                                          AudRespuesta.auditoria_id == a.id,
                                          AudRespuesta.pregunta_clave == datos["pregunta"],
                                          AudRespuesta.muestra == 0).first()
        if r is None:
            raise error(422, "aud_pregunta_desconocida", pregunta=str(datos["pregunta"]))
    h = crear_hallazgo_de_respuesta(db, usuario, a, r, {}, clasif, critica=bool(datos.get("critica")),
                                    titulo=titulo, descripcion=datos.get("descripcion"))
    if h is None:
        raise error(409, "aud_hallazgo_repetido")
    h.fecha_limite = fecha(datos.get("fecha_limite"), "fecha_limite")
    db.commit()
    return ser_hallazgo(db, h, True)


def editar_hallazgo(db: Session, usuario, hallazgo_id: str, datos: dict) -> dict:
    h = _hallazgo(db, usuario, hallazgo_id)
    if _de_certificacion(db, usuario, h):
        from app.services.certificaciones import auditorias as cert
        return cert.editar_hallazgo(db, usuario, h.id, datos)
    if h.estado == "cerrado":
        raise error(409, "aud_hallazgo_cerrado")
    a = db.get(AudAuditoria, h.auditoria_id)
    antes = {"tipo": h.tipo, "estado": h.estado, "titulo": h.titulo, "fecha_limite": iso(h.fecha_limite)}
    for k in ("titulo", "descripcion"):
        if k in datos and datos[k] is not None:
            setattr(h, k, str(datos[k])[:300] if k == "titulo" else datos[k])
    if datos.get("tipo"):
        h.tipo = clasificacion_permitida(db, a, datos["tipo"])
    if "critica" in datos and datos["critica"] is not None:
        h.critica = bool(datos["critica"])
    if "fecha_limite" in datos:
        h.fecha_limite = fecha(datos["fecha_limite"], "fecha_limite")
    if datos.get("estado") in ("abierto", "en_correccion"):
        h.estado = datos["estado"]
    auditar(db, usuario, "UPDATE", "hallazgo", h.id, h.codigo, antes=antes,
            despues={"tipo": h.tipo, "estado": h.estado, "titulo": h.titulo, "fecha_limite": iso(h.fecha_limite)})
    db.commit()
    return ser_hallazgo(db, h, True)


def marcar_corregido(db: Session, usuario, hallazgo_id: str) -> dict:
    h = _hallazgo(db, usuario, hallazgo_id)
    if _de_certificacion(db, usuario, h):
        from app.services.certificaciones import auditorias as cert
        return cert.marcar_corregido(db, usuario, h.id)
    if h.estado == "cerrado":
        raise error(409, "aud_hallazgo_cerrado")
    h.estado = "corregido"
    h.corregido_por = usuario.id
    h.corregido_en = ahora()
    auditar(db, usuario, "CORRECT", "hallazgo", h.id, h.codigo)
    db.commit()
    return ser_hallazgo(db, h, True)


def cerrar_hallazgo(db: Session, usuario, hallazgo_id: str, comentario: Optional[str] = None) -> dict:
    """SoD: quien lo corrigió (o hizo alguna de sus acciones) no lo cierra. Una NC exige sus acciones verificadas."""
    h = _hallazgo(db, usuario, hallazgo_id)
    if _de_certificacion(db, usuario, h):
        from app.services.certificaciones import auditorias as cert
        return cert.cerrar_hallazgo(db, usuario, h.id, comentario)
    if h.estado != "corregido":
        raise error(409, "aud_hallazgo_sin_corregir")
    acciones = db.query(AudAccion).filter(AudAccion.organization_id == h.organization_id,
                                          AudAccion.hallazgo_id == h.id).all()
    exigir_segregacion(db, usuario, {h.corregido_por} | {x.hecho_por for x in acciones}, "corregir",
                       "cerrar_hallazgo", "hallazgo", h.id)
    if h.tipo in ("nc_mayor", "nc_menor") and any(x.estado != "verificada" for x in acciones):
        raise error(409, "aud_hallazgo_con_acciones_sin_verificar")
    h.estado = "cerrado"
    h.cerrado_por = usuario.id
    h.cerrado_en = ahora()
    auditar(db, usuario, "CLOSE", "hallazgo", h.id, h.codigo, despues={"comentario": comentario})
    db.commit()
    return ser_hallazgo(db, h, True)


def destino(db: Session, usuario, hallazgo_id: str, datos: dict) -> dict:
    """D12: el hallazgo va a una acción (por defecto), a un RIESGO o a una MEJORA (lección aprendida), enlazando
    lo que ya existe o creándolo en su registro de siempre (nunca uno paralelo)."""
    h = _hallazgo(db, usuario, hallazgo_id)
    if h.origen != ORIGEN_MODULO:
        raise error(409, "aud_de_certificacion")
    if h.estado == "cerrado":
        raise error(409, "aud_hallazgo_cerrado")
    org = h.organization_id
    que = datos.get("destino")
    if que not in ("accion", "riesgo", "mejora"):
        raise error(422, "aud_campo_no_valido", campo="destino")
    antes = {"destino": h.destino, "riesgo_id": h.riesgo_id, "leccion_id": h.leccion_id}
    if que == "riesgo":
        from app.models.pipeline import Risk
        if datos.get("riesgo_id"):
            r = db.get(Risk, datos["riesgo_id"])
            if r is None or r.organization_id != org:
                raise error(404, "no_encontrado", que="riesgo")
            h.riesgo_id = r.id
        else:
            h.riesgo_id = _crear_riesgo(db, usuario, h, datos)
    elif que == "mejora":
        from app.models.lecciones import Leccion
        if datos.get("leccion_id"):
            l = db.get(Leccion, datos["leccion_id"])  # noqa: E741
            if l is None or l.organization_id != org:
                raise error(404, "no_encontrado", que="leccion")
            h.leccion_id = l.id
        else:
            h.leccion_id = _crear_leccion(db, usuario, h, datos)
    h.destino = que
    auditar(db, usuario, "ROUTE", "hallazgo", h.id, h.codigo, antes=antes,
            despues={"destino": que, "riesgo_id": h.riesgo_id, "leccion_id": h.leccion_id})
    db.commit()
    return ser_hallazgo(db, h, True)


def _crear_riesgo(db: Session, usuario, h: AudHallazgo, datos: dict) -> str:
    """En el registro de riesgos del proyecto (el riesgo es del proyecto; `risks.project_id` es obligatorio)."""
    from app.models.pipeline import RiskImpact, RiskProbability
    from app.models.project import Project
    from app.services.risk_service import create_risk
    p = db.get(Project, datos.get("project_id")) if datos.get("project_id") else None
    if p is None or p.organization_id != h.organization_id:
        raise error(422, "aud_campo_no_valido", campo="project_id")
    try:
        prob = RiskProbability(datos.get("probability") or "medium")
        imp = RiskImpact(datos.get("impact") or ("major" if h.tipo == "nc_mayor" else "moderate"))
    except ValueError as exc:
        raise error(422, "aud_campo_no_valido", campo="probability") from exc
    r = create_risk(db, p.id, usuario.id, organization_id=h.organization_id, title=f"{h.codigo}: {h.titulo}"[:255],
                    description=h.descripcion, category="compliance", probability=prob, impact=imp,
                    owner_id=usuario_de_la_empresa(db, h.organization_id, datos.get("owner_id"), "owner_id"))
    return r.id


def _crear_leccion(db: Session, usuario, h: AudHallazgo, datos: dict) -> str:
    from app.services import lecciones
    cats = lecciones.categorias(db, h.organization_id)
    categoria = datos.get("categoria") or (cats[0] if cats else None)
    l = lecciones.crear(db, usuario, {  # noqa: E741
        "titulo": f"{h.codigo}: {h.titulo}"[:300], "tipo": "evitar", "categoria": categoria,
        "severidad": "alta" if h.tipo == "nc_mayor" else "media", "que_paso": h.descripcion or h.titulo,
        "recomendacion": datos.get("recomendacion") or h.titulo, "origen_tipo": "manual",
        "etiquetas": "auditoria"})
    return l["id"]


# ── Acciones (nacen como tarea) ──────────────────────────────────────────────

def _texto(v, campo: str, maximo: int = 4000) -> str:
    if not isinstance(v, str) or not v.strip():
        raise error(422, "aud_analisis_no_valido", campo=campo)
    return v.strip()[:maximo]


def _analisis_cinco_porques(analisis: dict) -> dict:
    porques = analisis.get("porques")
    if not isinstance(porques, list) or not 1 <= len(porques) <= 5:
        raise error(422, "aud_analisis_no_valido", campo="porques")
    return {"porques": [_texto(x, "porques", 1000) for x in porques],
            "causa_raiz": _texto(analisis.get("causa_raiz"), "causa_raiz")}


def _analisis_ishikawa(analisis: dict) -> dict:
    ramas = analisis.get("ramas")
    if not isinstance(ramas, dict) or not ramas or not set(ramas) <= set(RAMAS_ISHIKAWA):
        raise error(422, "aud_analisis_no_valido", campo="ramas")
    limpias = {}
    for k, v in ramas.items():
        if not isinstance(v, list):
            raise error(422, "aud_analisis_no_valido", campo=k)
        causas = [_texto(x, k, 1000) for x in v if isinstance(x, str) and x.strip()]
        if causas:
            limpias[k] = causas
    if not limpias:
        raise error(422, "aud_analisis_no_valido", campo="ramas")
    return {"ramas": limpias, "causa_raiz": _texto(analisis.get("causa_raiz"), "causa_raiz")}


def _analisis_ocho_d(analisis: dict) -> dict:
    """D2 (problema) y D4 (causa raíz) son obligatorias; las demás se rellenan según avanza."""
    limpio = {}
    for d in DISCIPLINAS_8D:
        v = analisis.get(d)
        if d in ("d2_problema", "d4_causa_raiz"):
            limpio[d] = _texto(v, d)
        elif isinstance(v, str) and v.strip():
            limpio[d] = v.strip()[:4000]
    return limpio


#: Validación del análisis estructurado por método (el resto de métodos disponibles, 8D).
_ANALISIS_POR_METODO = {"cinco_porques": _analisis_cinco_porques, "ishikawa": _analisis_ishikawa}


def validar_analisis(metodo: str, analisis) -> Optional[dict]:
    """El análisis estructurado de cada método (D10). Devuelve el análisis limpio."""
    if metodo not in METODOS_DISPONIBLES:
        raise error(422, "aud_metodo_no_disponible", metodo=str(metodo or ""))
    if metodo == "simple":
        if analisis in (None, {}):
            return None
        if not isinstance(analisis, dict):
            raise error(422, "aud_analisis_no_valido", campo="analisis")
        return {"causa": _texto(analisis.get("causa"), "causa")}
    if not isinstance(analisis, dict):
        raise error(422, "aud_analisis_no_valido", campo="analisis")
    return _ANALISIS_POR_METODO.get(metodo, _analisis_ocho_d)(analisis)


def _causa_en_texto(metodo: str, analisis: Optional[dict], defecto: Optional[str]) -> Optional[str]:
    if not analisis:
        return defecto
    return analisis.get("causa") or analisis.get("causa_raiz") or analisis.get("d4_causa_raiz") or defecto


def _proyecto_de(db: Session, h: AudHallazgo) -> Optional[str]:
    """Proyecto de la tarea: configuración del módulo, el proyecto al que apunta el ámbito o el del programa."""
    cfg = config(db, h.organization_id)
    if cfg.proyecto_acciones_id:
        return cfg.proyecto_acciones_id
    a = db.get(AudAuditoria, h.auditoria_id)
    amb = db.get(AudAmbito, a.ambito_id) if a is not None and a.ambito_id else None
    if amb is not None and amb.objeto_tipo == "proyecto" and amb.objeto_id:
        return amb.objeto_id
    if a is not None and a.programa_cert_id:
        from app.models.certificaciones import CertPrograma
        p = db.get(CertPrograma, a.programa_cert_id)
        return p.project_id if p else None
    return None


def _crear_tarea(db: Session, usuario, h: AudHallazgo, x: AudAccion) -> Optional[str]:
    """La acción ES una tarea del gestor de tareas de siempre (no hay otro)."""
    from app.models.task import Task, TaskPriority, TaskStatus
    from app.services.numbering import next_numbered_code
    project_id = _proyecto_de(db, h)
    if not project_id:
        return None
    alta = h.tipo == "nc_mayor" or x.clase == "contencion"
    t = Task(organization_id=h.organization_id, project_id=project_id,
             code=next_numbered_code(db, "task", prefix="TSK", padding=5),
             title=f"{h.codigo}: {h.titulo}"[:255],
             description=f"{x.plan}\n\n{x.analisis_causa or ''}".strip(),
             assignee_id=x.responsable_id, due_date=x.fecha_limite, status=TaskStatus.todo,
             priority=TaskPriority.high if alta else TaskPriority.medium, created_by=usuario.id)
    db.add(t)
    db.flush()
    return t.id


def crear_accion(db: Session, usuario, hallazgo_id: str, datos: dict) -> dict:
    h = _hallazgo(db, usuario, hallazgo_id)
    if _de_certificacion(db, usuario, h):
        from app.services.certificaciones import auditorias as cert
        return cert.crear_accion(db, usuario, h.id, datos)
    exigir_capacidad(db, usuario, "auditorias.gestionar")
    if h.estado == "cerrado":
        raise error(409, "aud_hallazgo_cerrado")
    plan = (datos.get("plan") or "").strip()
    if not plan:
        raise error(422, "aud_campo_no_valido", campo="plan")
    clase = datos.get("clase") or "correctiva"
    if clase not in CLASES_ACCION:
        raise error(422, "aud_campo_no_valido", campo="clase")
    metodo = datos.get("metodo") or "simple"
    analisis = validar_analisis(metodo, datos.get("analisis"))
    x = AudAccion(organization_id=h.organization_id, origen=ORIGEN_MODULO, hallazgo_id=h.id, clase=clase,
                  metodo=metodo, analisis=analisis,
                  analisis_causa=_causa_en_texto(metodo, analisis, datos.get("analisis_causa")), plan=plan[:8000],
                  responsable_id=usuario_de_la_empresa(db, h.organization_id, datos.get("responsable_id"),
                                                       "responsable_id"),
                  fecha_limite=fecha(datos.get("fecha_limite"), "fecha_limite") or h.fecha_limite,
                  estado="abierta", creado_por=usuario.id)
    db.add(x)
    db.flush()
    x.task_id = _crear_tarea(db, usuario, h, x)
    if h.estado == "abierto":
        h.estado = "en_correccion"
    auditar(db, usuario, "CREATE", "accion", x.id, h.codigo,
            despues={"clase": clase, "metodo": metodo, "task_id": x.task_id, "fecha_limite": iso(x.fecha_limite)})
    avisar(db, x.responsable_id, "accion_asignada", h.codigo, x.id, URL.format(id=h.auditoria_id),
           titulo=h.titulo, fecha=iso(x.fecha_limite) or "—")
    db.commit()
    return ser_accion(db, x)


def _responsable_o_gestor(db: Session, usuario, x: AudAccion) -> None:
    if x.responsable_id != usuario.id:
        exigir_capacidad(db, usuario, "auditorias.gestionar")


def _resumen_de_accion(x: AudAccion) -> dict:
    return {"estado": x.estado, "clase": x.clase, "metodo": x.metodo, "plan": x.plan, "responsable_id": x.responsable_id,
            "fecha_limite": iso(x.fecha_limite)}


def editar_accion(db: Session, usuario, accion_id: str, datos: dict) -> dict:
    x = _accion(db, usuario, accion_id)
    if _de_certificacion(db, usuario, x):
        from app.services.certificaciones import auditorias as cert
        return cert.editar_accion(db, usuario, x.id, datos)
    _responsable_o_gestor(db, usuario, x)
    if x.estado == "verificada":
        raise error(409, "aud_accion_verificada")
    antes = _resumen_de_accion(x)
    if "metodo" in datos or "analisis" in datos:
        metodo = datos.get("metodo") or x.metodo
        x.analisis = validar_analisis(metodo, datos.get("analisis", x.analisis))
        x.metodo = metodo
        x.analisis_causa = _causa_en_texto(metodo, x.analisis, x.analisis_causa)
    if datos.get("plan"):
        x.plan = str(datos["plan"])[:8000]
    if datos.get("clase"):
        if datos["clase"] not in CLASES_ACCION:
            raise error(422, "aud_campo_no_valido", campo="clase")
        x.clase = datos["clase"]
    if "fecha_limite" in datos:
        x.fecha_limite = fecha(datos["fecha_limite"], "fecha_limite")
    if "responsable_id" in datos:
        exigir_capacidad(db, usuario, "auditorias.gestionar")
        x.responsable_id = usuario_de_la_empresa(db, x.organization_id, datos["responsable_id"], "responsable_id")
    estado_antes = x.estado
    if datos.get("estado") in ("abierta", "en_curso"):
        x.estado = datos["estado"]
    sincronizar_tarea(db, x, con_estado=x.estado != estado_antes)
    auditar(db, usuario, "UPDATE", "accion", x.id, x.hallazgo_id, antes=antes, despues=_resumen_de_accion(x))
    db.commit()
    return ser_accion(db, x)


def sincronizar_tarea(db: Session, x: AudAccion, *, con_estado: bool = True) -> None:
    """La tarea refleja la acción (responsable, plazo y estado): es la misma cosa en el gestor de tareas.
    `con_estado=False`: corregir el plan o el plazo no devuelve a «por hacer» una tarea ya empezada."""
    if not x.task_id:
        return
    from app.models.task import Task, TaskStatus
    t = db.get(Task, x.task_id)
    if t is None:
        return
    t.assignee_id = x.responsable_id
    t.due_date = x.fecha_limite
    if not con_estado:
        return
    if x.estado == "en_curso":
        t.status = TaskStatus.in_progress
    elif x.estado in ("hecha", "verificada"):
        t.status = TaskStatus.done
    elif x.estado in ("abierta", "no_eficaz"):
        t.status = TaskStatus.todo


def marcar_hecha(db: Session, usuario, accion_id: str) -> dict:
    x = _accion(db, usuario, accion_id)
    if _de_certificacion(db, usuario, x):
        from app.services.certificaciones import auditorias as cert
        return cert.marcar_hecha(db, usuario, x.id)
    _responsable_o_gestor(db, usuario, x)
    if x.estado not in ("abierta", "en_curso", "no_eficaz"):
        raise error(409, "aud_transicion_no_permitida", desde=x.estado, hasta="hecha")
    x.estado = "hecha"
    x.hecho_por = usuario.id
    x.hecho_en = ahora()
    dias = config(db, x.organization_id).dias_verificacion_eficacia if x.clase in CLASES_CON_ESPERA else 0
    x.verificar_el = hoy() + timedelta(days=int(dias or 0))
    sincronizar_tarea(db, x)
    auditar(db, usuario, "DONE", "accion", x.id, x.hallazgo_id, despues={"verificar_el": iso(x.verificar_el)})
    db.commit()
    return ser_accion(db, x)


def verificar(db: Session, usuario, accion_id: str, eficaz: bool, verificacion: Optional[str]) -> dict:
    """Verificación de eficacia: pasado el plazo y por otra persona (SoD)."""
    x = _accion(db, usuario, accion_id)
    if _de_certificacion(db, usuario, x):
        from app.services.certificaciones import auditorias as cert
        return cert.verificar(db, usuario, x.id, eficaz, verificacion)
    exigir_capacidad(db, usuario, "auditorias.gestionar")
    if x.estado != "hecha":
        raise error(409, "aud_transicion_no_permitida", desde=x.estado, hasta="verificada")
    exigir_segregacion(db, usuario, x.hecho_por, "hacer_accion", "verificar", "accion", x.id)
    if x.verificar_el is not None and x.verificar_el > hoy():
        raise error(409, "aud_verificacion_antes_de_plazo", fecha=iso(x.verificar_el))
    x.estado = "verificada" if eficaz else "no_eficaz"
    x.verificacion = (verificacion or "").strip()[:4000] or None
    x.verificado_por = usuario.id
    x.verificado_en = ahora()
    sincronizar_tarea(db, x)
    auditar(db, usuario, "VERIFY", "accion", x.id, x.hallazgo_id, despues={"eficaz": bool(eficaz)})
    db.commit()
    return ser_accion(db, x)
