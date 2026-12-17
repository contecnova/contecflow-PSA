"""Auditorías F2: ejecución web de una auditoría del módulo (docs/AUDITORIAS.md §11).

Ciclo (proceso BPM `audit_execution`):

    planificada → asignada → en_curso → enviada → en_revision → cerrada   (+ anulada)

- **Crear / editar** (`auditorias.gestionar`): tipo de la empresa (`aud_tipos`), versión PUBLICADA del formulario
  (la vigente de la plantilla elegida o la del tipo), ámbito, auditor, equipo, auditado (por defecto el
  responsable del ámbito) y fechas. Independencia del auditor por tipo (D14): si el tipo la exige, el auditor no
  es el auditado (403 `aud_sod_auditor_es_auditado`, regla SoD registrada).
- **Empezar** (`auditorias.ejecutar`): un auditor por auditoría (`bloqueada_por`); la ubicación de inicio solo se
  guarda si el tipo la exige y la empresa la permite (D8, minimización).
- **Responder** por lotes idempotentes (`clave_idempotencia`): se guardan filas en `aud_respuestas` y el servidor
  vuelve a evaluar SIEMPRE con `formularios/evaluar.py` (la misma lógica que la gemela TypeScript del navegador:
  no hay una tercera). Tras enviar, solo el auditor cambia una respuesta y con motivo (`cambiada_tras_envio`).
- **Evidencias y firmas** (`auditorias/evidencias.py`): en Documentos, con su clasificación.
- **Enviar**: obligatorias, valores y evidencias completos (422 `aud_incompleta`), firma del auditor si la empresa
  la exige; se guardan nota y semáforo con los umbrales del tipo.
- **Revisar** (`auditorias.gestionar`): otra persona si el tipo exige independencia (403
  `aud_sod_ejecutor_no_cierra`); los hallazgos propuestos de cada respuesta que falla pasan a hallazgos (los que
  acepte quien revisa; «corregido en el sitio» nace corregido).
- **Cerrar**: conclusión; nunca favorable con una NC mayor abierta (409); firma del auditado si el tipo la exige;
  la misma SoD que revisar. **Anular** con motivo.

Todo por empresa (fila ajena = 404) y en la auditoría encadenada (recurso `auditorias`, entidad `auditoria`).
Las auditorías de Certificaciones (`origen = 'certificacion'`) se leen aquí (bandeja, lista, panel) pero se
ejecutan por su fachada (`certificaciones/auditorias.py`) hasta F6 (D2).
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session, lazyload

from app.core.codigos_de_error import error
from app.db.precarga import precargar
from app.models.auditorias import (
    ORIGEN_MODULO, AudAccion, AudAmbito, AudAuditoria, AudEvidencia, AudHallazgo, AudRespuesta, AudTipo,
)
from app.models.formularios import FrmPlantilla, FrmVersion
from app.services.auditorias import catalogo
from app.services.auditorias.comun import (
    auditar, avisar, denegar_por_sod, exigir_segregacion, nombre_de, org_de, puede, texto, usuario_de_la_empresa,
)
from app.services.auditorias.datos import config, siguiente_codigo
from app.services.auditorias.hallazgos import (
    METODOS_DISPONIBLES, clasificacion_permitida, crear_hallazgo_de_respuesta, ser_hallazgo,
)
from app.services.auditorias.nucleo import (
    TERMINADOS, ahora, cargar, fecha, fecha_hora, hoy, iso, participa, tipo_de, visible,
)
from app.services.auditorias.sincronizacion import registrar_sincronizacion
from app.services.formularios import esquema
from app.services.formularios.evaluar import evaluar as _evaluar
from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma_de_quien_pide

CONCLUSIONES = ("favorable", "con_condiciones", "desfavorable")
#: Estados en los que la auditoría aún se planifica (se puede editar la cabecera).
PLANIFICACION = ("planificada", "asignada")
URL = "/auditorias/{id}"


# ── Utilidades ───────────────────────────────────────────────────────────────

def _ubicacion(v) -> Optional[dict]:
    if not isinstance(v, dict):
        return None
    lat, lon = v.get("lat"), v.get("lon")
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)) or not (-90 <= lat <= 90) \
            or not (-180 <= lon <= 180):
        raise error(422, "aud_campo_no_valido", campo="ubicacion")
    salida = {"lat": float(lat), "lon": float(lon)}
    if isinstance(v.get("precision"), (int, float)):
        salida["precision"] = float(v["precision"])
    return salida


def ubicacion_permitida(db: Session, a: AudAuditoria) -> bool:
    """D8: solo si el tipo la exige Y la empresa la permite (apagada por defecto en los dos)."""
    t = tipo_de(db, a)
    return bool(t and t.exige_ubicacion and config(db, a.organization_id).ubicacion_permitida)


def independencia(db: Session, a: AudAuditoria) -> bool:
    """D14: independencia del auditor por tipo (si el tipo no está, la de la configuración de la empresa)."""
    t = tipo_de(db, a)
    if t is not None:
        return bool(t.exige_independencia)
    return bool(config(db, a.organization_id).independencia_por_defecto)


def ejecutores(a: AudAuditoria) -> set:
    """Quien ejecuta la auditoría: el auditor y quien la tiene bloqueada (para la SoD de revisar y cerrar)."""
    return {x for x in (a.auditor_usuario_id, a.bloqueada_por) if x}


# ── Definición, respuestas y evaluación (una sola lógica: formularios/evaluar.py) ──

def definicion(db: Session, a: AudAuditoria) -> dict:
    """Las secciones de la versión congelada y, si el planificador sacó preguntas de un banco (LPA, F3), esa copia
    como una sección más al final (docs/AUDITORIAS.md §12.4): la misma evaluación común las puntúa."""
    from app.services.auditorias.lpa import seccion_de_banco
    v = db.get(FrmVersion, a.version_id) if a.version_id else None
    secciones = esquema.contenido(db, v)["secciones"] if v is not None else []
    extra = seccion_de_banco(a, {s["clave"] for s in secciones})
    return {"secciones": secciones + ([extra] if extra else [])}


def _preguntas(defi: dict) -> dict:
    return {p["clave"]: p for s in defi["secciones"] for p in s.get("preguntas") or []}


def respuestas_de(db: Session, a: AudAuditoria) -> tuple[dict, dict]:
    """Las respuestas en la forma de `evaluar` (`{clave: {valor, na, comentario, evidencias}}`) y las filas."""
    filas = db.query(AudRespuesta).filter(AudRespuesta.organization_id == a.organization_id,
                                          AudRespuesta.auditoria_id == a.id, AudRespuesta.muestra == 0).all()
    cuenta: dict[str, int] = {}
    for (rid,) in db.query(AudEvidencia.respuesta_id).filter(AudEvidencia.organization_id == a.organization_id,
                                                             AudEvidencia.auditoria_id == a.id,
                                                             AudEvidencia.respuesta_id.isnot(None)):
        cuenta[rid] = cuenta.get(rid, 0) + 1
    respuestas = {}
    for r in filas:
        respuestas[r.pregunta_clave] = {"valor": r.valor, "na": bool(r.na), "comentario": r.comentario,
                                        "evidencias": cuenta.get(r.id, 0)}
    return respuestas, {r.pregunta_clave: r for r in filas}


def opciones_de(db: Session, a: AudAuditoria) -> dict:
    t = tipo_de(db, a)
    o: dict[str, Any] = {}
    if t is not None:
        o["umbral_verde"], o["umbral_ambar"] = t.umbral_verde, t.umbral_ambar
    if a.nivel_lpa is not None:
        o["nivel_lpa"] = a.nivel_lpa
    return o


def evaluacion(db: Session, a: AudAuditoria, defi: Optional[dict] = None) -> dict:
    defi = defi if defi is not None else definicion(db, a)
    respuestas, _ = respuestas_de(db, a)
    return _evaluar(defi, respuestas, opciones_de(db, a))


def _guardar_resultado(db: Session, a: AudAuditoria, ev: dict, filas: dict) -> None:
    """Puntos y falla por respuesta, y nota y semáforo de la auditoría (lo que se mide en analítica, F6)."""
    for clave, e in ev["preguntas"].items():
        r = filas.get(clave)
        if r is None:
            continue
        r.puntos, r.puntos_max, r.falla = e["puntos"], e["puntos_max"], bool(e["falla"])
    a.nota, a.semaforo = ev["nota"], ev["semaforo"]


# ── Serialización ────────────────────────────────────────────────────────────

def resumen(db: Session, a: AudAuditoria, tipos: Optional[dict] = None) -> dict:
    t = (tipos or {}).get(a.tipo) if tipos is not None else tipo_de(db, a)
    ambito = db.get(AudAmbito, a.ambito_id) if a.ambito_id else None
    vencida = a.estado in PLANIFICACION + ("en_curso",) and (a.ventana_hasta or a.fecha_prevista) is not None \
        and (a.ventana_hasta or a.fecha_prevista) < hoy()
    return {"id": a.id, "codigo": a.codigo, "origen": a.origen, "tipo": a.tipo,
            "tipo_nombres": (t.nombres if t else None) or {}, "familia": t.familia if t else None,
            "titulo": a.titulo, "estado": a.estado, "ambito_id": a.ambito_id,
            "ambito": ambito.nombre if ambito else None, "nivel_lpa": a.nivel_lpa,
            "fecha_prevista": iso(a.fecha_prevista), "ventana_hasta": iso(a.ventana_hasta),
            "fecha_inicio": iso(a.fecha_inicio), "fecha_fin": iso(a.fecha_fin), "nota": a.nota,
            "plan_id": a.plan_id, "programa_aud_id": a.programa_aud_id,
            "semaforo": a.semaforo, "conclusion": a.conclusion, "auditor_usuario_id": a.auditor_usuario_id,
            "auditor": nombre_de(db, a.auditor_usuario_id), "auditado_id": a.auditado_id,
            "auditado": nombre_de(db, a.auditado_id), "responsable_id": a.responsable_id,
            "responsable": nombre_de(db, a.responsable_id), "programa_cert_id": a.programa_cert_id,
            "vencida": bool(vencida), "cerrada_en": iso(a.cerrada_en),
            "ejecutor_externo": a.ejecutor_externo, "externo_objeto_id": a.externo_objeto_id}


def resumenes(db: Session, filas: list[AudAuditoria], tipos: dict) -> list[dict]:
    """`resumen` de muchas auditorías con sus ámbitos y personas en una consulta de cada (PENDIENTE 89)."""
    from app.models.user import User
    _fichas = [precargar(db, AudAmbito, (a.ambito_id for a in filas)),
               precargar(db, User, (i for a in filas for i in (a.auditor_usuario_id, a.auditado_id, a.responsable_id)),
                         lazyload("*"))]
    return [resumen(db, a, tipos) for a in filas]


def ficha(db: Session, usuario, auditoria_id: str) -> dict:
    """Todo lo que necesita la pantalla de la auditoría (cabecera, formulario, respuestas, evidencias,
    evaluación, hallazgos, acciones y lo que este usuario puede hacer)."""
    a = visible(db, usuario, db.get(AudAuditoria, auditoria_id) if auditoria_id else None)
    d = resumen(db, a)
    lista_h = db.query(AudHallazgo).filter(AudHallazgo.organization_id == a.organization_id,
                                           AudHallazgo.auditoria_id == a.id).order_by(AudHallazgo.codigo).all()
    d["hallazgos"] = [ser_hallazgo(db, h, con_acciones=True) for h in lista_h]
    if a.origen != ORIGEN_MODULO:
        d["permisos"] = {}
        return d
    defi = definicion(db, a)
    respuestas, filas = respuestas_de(db, a)
    ev = _evaluar(defi, respuestas, opciones_de(db, a))
    v = db.get(FrmVersion, a.version_id) if a.version_id else None
    p = db.get(FrmPlantilla, v.plantilla_id) if v else None
    t = tipo_de(db, a)
    evid = db.query(AudEvidencia).filter(AudEvidencia.organization_id == a.organization_id,
                                         AudEvidencia.auditoria_id == a.id).order_by(AudEvidencia.created_at).all()
    por_id = {r.id: k for k, r in filas.items()}
    gestiona = puede(db, usuario, "auditorias.gestionar")
    ejecuta = puede(db, usuario, "auditorias.ejecutar")
    soy_ejecutor = usuario.id in ejecutores(a) or usuario.id in (a.equipo or [])
    independiente = not independencia(db, a) or usuario.id not in ejecutores(a)
    enlaces = _enlaces_in_situ(db, a)
    d.update({
        "version": {"id": v.id, "numero": v.numero, "huella": v.huella, "idiomas": v.idiomas or [IDIOMA_DE_RESPALDO]} if v else None,
        "plantilla": {"id": p.id, "clave": p.clave, "nombres": p.nombres} if p else None,
        "tipo_def": catalogo.a_dict(t) if t else None,
        "definicion": defi, "idioma": a.idioma or IDIOMA_DE_RESPALDO, "equipo": a.equipo or [],
        "bloqueada_por": a.bloqueada_por, "ejecutor": nombre_de(db, a.bloqueada_por),
        "iniciada_en": iso(a.iniciada_en), "enviada_en": iso(a.enviada_en), "resultado": a.resultado,
        "respuestas": {k: {**r, "id": filas[k].id, "cambiada_tras_envio": bool(filas[k].cambiada_tras_envio),
                           "motivo_cambio": filas[k].motivo_cambio} for k, r in respuestas.items()},
        "evidencias": [{"id": e.id, "tipo": e.tipo, "pregunta": por_id.get(e.respuesta_id),
                        "hallazgo_id": e.hallazgo_id, "document_id": e.document_id, "huella": e.huella,
                        "anotada": bool(e.anotada), "tomada_en": iso(e.tomada_en),
                        "subida_por": nombre_de(db, e.subida_por), "created_at": iso(e.created_at)} for e in evid],
        "firma_auditor": bool(a.firma_auditor_document_id), "firma_auditado": bool(a.firma_auditado_document_id),
        "evaluacion": ev,
        "ubicacion_permitida": ubicacion_permitida(db, a),
        # F5: quién la ejecuta desde fuera (auditor por enlace, proveedor o cliente por su portal).
        "bloqueada_por_externo": a.bloqueada_por_externo,
        # PENDIENTE 37: QR del ámbito leído en el sitio y la auditoría in situ que nace de una autoevaluación.
        "ambito_qr_en": iso(a.ambito_qr_en), "ambito_qr_coincide": a.ambito_qr_coincide,
        "ambito_qr_huella": _huella_qr(db, a),
        "politica_evidencias": _politica_evidencias(db, a.organization_id),
        **enlaces,
        "permisos": {
            "empezar": ejecuta and not a.ejecutor_externo and a.estado in PLANIFICACION and (soy_ejecutor or (not a.auditor_usuario_id
                                                                                 and gestiona)),
            "responder": ejecuta and a.estado == "en_curso" and a.bloqueada_por == usuario.id,
            "cambiar_tras_envio": ejecuta and a.estado in ("enviada", "en_revision")
            and a.bloqueada_por == usuario.id,
            "firmar_auditado": ejecuta and a.auditado_id == usuario.id and a.estado in ("en_curso", "enviada",
                                                                                          "en_revision")
            and not a.firma_auditado_document_id,
            "editar": gestiona and a.estado in PLANIFICACION,
            "revisar": gestiona and a.estado == "enviada" and independiente,
            "cerrar": gestiona and a.estado == "en_revision" and independiente,
            "anular": gestiona and a.estado not in TERMINADOS,
            "hallazgos": gestiona and a.estado not in TERMINADOS,
            "informe": True,
            # PENDIENTE 37: auditoría in situ desde una autoevaluación ya respondida (una viva por autoevaluación).
            "in_situ": gestiona and a.ejecutor_externo in ("proveedor", "cliente")
            and a.estado in ("enviada", "en_revision", "cerrada")
            and not any(x["estado"] != "anulada" for x in enlaces["auditorias_in_situ"]),
        },
    })
    return d


def _huella_qr(db: Session, a: AudAuditoria) -> Optional[str]:
    """La huella del QR del ámbito (el navegador comprueba lo leído sin conocer el código; PENDIENTE 37)."""
    amb = db.get(AudAmbito, a.ambito_id) if a.ambito_id else None
    if amb is None or amb.organization_id != a.organization_id or not amb.codigo_qr:
        return None
    return hashlib.sha256(amb.codigo_qr.encode()).hexdigest()


def _politica_evidencias(db: Session, org: str) -> dict:
    """Topes de la empresa que el navegador aplica antes de subir (foto sin EXIF y vídeo comprimido; PENDIENTE 37)."""
    c = config(db, org)
    return {"fotos_max": int(c.fotos_max or 0), "foto_max_kb": int(c.foto_max_kb or 0),
            "video_max_kb": int(c.video_max_kb or 0)}


def _enlaces_in_situ(db: Session, a: AudAuditoria) -> dict:
    """La autoevaluación de la que nace (si es una in situ) y las in situ que nacieron de ella (código y título)."""
    origen = db.get(AudAuditoria, a.origen_auditoria_id) if a.origen_auditoria_id else None
    derivadas = db.query(AudAuditoria).filter(AudAuditoria.organization_id == a.organization_id,
                                              AudAuditoria.origen_auditoria_id == a.id).order_by(
        AudAuditoria.created_at).all()
    def ser(x):
        return {"id": x.id, "codigo": x.codigo, "titulo": x.titulo, "estado": x.estado}
    return {"origen_auditoria": ser(origen) if origen is not None and origen.organization_id == a.organization_id
            else None, "auditorias_in_situ": [ser(x) for x in derivadas]}


# ── Lista y panel ────────────────────────────────────────────────────────────

def _consulta(db: Session, usuario, org: str, *, solo_mias: bool):
    q = db.query(AudAuditoria).filter(AudAuditoria.organization_id == org)
    if solo_mias or not puede(db, usuario, "auditorias.gestionar"):
        uid = usuario.id
        q = q.filter(or_(AudAuditoria.auditor_usuario_id == uid, AudAuditoria.bloqueada_por == uid,
                         AudAuditoria.responsable_id == uid, AudAuditoria.auditado_id == uid,
                         AudAuditoria.creado_por == uid))
    return q


def listar(db: Session, usuario, *, tipo: Optional[str] = None, estado: Optional[str] = None,
           origen: Optional[str] = None, ambito_id: Optional[str] = None, semaforo: Optional[str] = None,
           q: Optional[str] = None, solo_mias: bool = False, limite: int = 200) -> list[dict]:
    org = getattr(usuario, "organization_id", None)
    if not org:
        return []
    consulta = _consulta(db, usuario, org, solo_mias=solo_mias)
    if tipo:
        consulta = consulta.filter(AudAuditoria.tipo == tipo)
    if estado:
        consulta = consulta.filter(AudAuditoria.estado == estado)
    if origen:
        consulta = consulta.filter(AudAuditoria.origen == origen)
    if ambito_id:
        consulta = consulta.filter(AudAuditoria.ambito_id == ambito_id)
    if semaforo:
        consulta = consulta.filter(AudAuditoria.semaforo == semaforo)
    if q and q.strip():
        patron = f"%{q.strip()}%"
        consulta = consulta.filter(or_(AudAuditoria.codigo.ilike(patron), AudAuditoria.titulo.ilike(patron)))
    tipos = {t.clave: t for t in db.query(AudTipo).filter(AudTipo.organization_id == org)}
    filas = consulta.order_by(AudAuditoria.fecha_prevista.desc().nullslast(), AudAuditoria.created_at.desc()) \
        .limit(max(1, min(int(limite or 200), 1000))).all()
    # Comprobación de seguridad: una fila que no se pueda ver no sale (la consulta ya acota).
    gestiona = puede(db, usuario, "auditorias.gestionar")
    return resumenes(db, [a for a in filas if gestiona or participa(a, usuario.id)], tipos)


def panel(db: Session, usuario, *, origen: Optional[str] = None) -> dict:
    """Panel de gestión: estados, semáforos, nota media, hallazgos abiertos por clasificación, acciones
    vencidas y eficacia de las acciones (de los dos orígenes, o del pedido)."""
    org = getattr(usuario, "organization_id", None)
    vacio = {"estados": {}, "semaforos": {}, "nota_media": None, "auditorias": 0, "vencidas": 0,
             "cumplimiento_plan": None, "nc_repetidas": 0, "semaforo_rojo_pct": None, "escalados_abiertos": 0,
             "hallazgos_abiertos": {}, "acciones_vencidas": 0, "acciones_abiertas": 0, "eficacia": None,
             "recientes": []}
    if not org:
        return vacio
    q = db.query(AudAuditoria).filter(AudAuditoria.organization_id == org)
    if origen:
        q = q.filter(AudAuditoria.origen == origen)
    filas = q.all()
    estados: dict[str, int] = {}
    semaforos: dict[str, int] = {}
    notas = []
    vencidas = 0
    for a in filas:
        estados[a.estado] = estados.get(a.estado, 0) + 1
        if a.semaforo and a.estado not in ("anulada",):
            semaforos[a.semaforo] = semaforos.get(a.semaforo, 0) + 1
        if a.nota is not None and a.estado == "cerrada":
            notas.append(a.nota)
        limite = a.ventana_hasta or a.fecha_prevista
        if a.estado in PLANIFICACION + ("en_curso",) and limite is not None and limite < hoy():
            vencidas += 1
    hq = db.query(AudHallazgo).filter(AudHallazgo.organization_id == org, AudHallazgo.estado != "cerrado")
    if origen:
        hq = hq.filter(AudHallazgo.origen == origen)
    abiertos: dict[str, int] = {}
    for h in hq.all():
        abiertos[h.tipo] = abiertos.get(h.tipo, 0) + 1
    aq = db.query(AudAccion).filter(AudAccion.organization_id == org)
    if origen:
        aq = aq.filter(AudAccion.origen == origen)
    acciones = aq.all()
    pendientes = [x for x in acciones if x.estado in ("abierta", "en_curso")]
    verificadas = sum(1 for x in acciones if x.estado == "verificada")
    no_eficaces = sum(1 for x in acciones if x.estado == "no_eficaz")
    tipos = {t.clave: t for t in db.query(AudTipo).filter(AudTipo.organization_id == org)}
    recientes = sorted(filas, key=lambda a: (a.updated_at or a.created_at or ahora()).isoformat()
                       if (a.updated_at or a.created_at) else "", reverse=True)[:10]
    from app.services.formularios.evaluar import redondear
    # F6 (docs/AUDITORIAS.md §15.1): las cifras nuevas del panel salen de las MISMAS funciones que las métricas del
    # catálogo (cumplimiento del plan y NC repetidas del año en curso, % de semáforo rojo, escalados abiertos), para
    # que la tesela del catálogo y su respaldo digan lo mismo.
    from app.models.auditorias import AudEscalado
    from app.services.auditorias.lpa import nc_repetidas_de
    from app.services.auditorias.planificacion import cumplimiento_de
    anio = (date(hoy().year, 1, 1), date(hoy().year, 12, 31))
    con_semaforo = [a for a in filas if a.semaforo and a.estado != "anulada"]
    rojas = sum(1 for a in con_semaforo if a.semaforo == "rojo")
    extra = {
        "cumplimiento_plan": cumplimiento_de(db, org, *anio, agrupar="tipo")["total"]["cumplimiento"],
        "nc_repetidas": nc_repetidas_de(db, org, *anio),
        "semaforo_rojo_pct": redondear(100 * rojas / len(con_semaforo)) if con_semaforo else None,
        "escalados_abiertos": db.query(AudEscalado).filter(AudEscalado.organization_id == org,
                                                           AudEscalado.resuelto_en.is_(None)).count(),
    }
    return {
        **extra,
        "auditorias": len(filas), "estados": estados, "semaforos": semaforos,
        "nota_media": redondear(sum(notas) / len(notas)) if notas else None, "vencidas": vencidas,
        "hallazgos_abiertos": abiertos, "acciones_abiertas": len(pendientes),
        "acciones_vencidas": sum(1 for x in pendientes if x.fecha_limite is not None and x.fecha_limite < hoy()),
        "eficacia": redondear(100 * verificadas / (verificadas + no_eficaces)) if verificadas + no_eficaces else None,
        "recientes": resumenes(db, recientes, tipos),
    }


def catalogo_de_ejecucion(db: Session, usuario) -> dict:
    """Lo que la pantalla ofrece al crear o filtrar: tipos activos, plantillas publicadas de uso `auditoria`,
    ámbitos, estados, conclusiones, clasificaciones, clases y métodos de acción."""
    from app.models.auditorias import CLASES_ACCION, CLASIFICACIONES, DESTINOS_HALLAZGO, ESTADOS, METODOS_CAUSA
    from app.services.auditorias.datos import arbol
    from app.services.formularios.plantillas import asegurar_biblioteca
    org = org_de(usuario)
    catalogo.asegurar_tipos(db, org)
    asegurar_biblioteca(db, org)
    tipos = db.query(AudTipo).filter(AudTipo.organization_id == org, AudTipo.activo.is_(True)) \
        .order_by(AudTipo.orden, AudTipo.clave).all()
    plantillas = db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == org, FrmPlantilla.uso == "auditoria",
                                               FrmPlantilla.estado == "publicada") \
        .order_by(FrmPlantilla.clave).all()
    return {"tipos": [catalogo.a_dict(t) for t in tipos],
            "plantillas": [{"id": p.id, "clave": p.clave, "nombres": p.nombres, "familia": p.familia,
                            "version_vigente": p.version_vigente} for p in plantillas],
            "ambitos": arbol(db, usuario), "estados": list(ESTADOS), "conclusiones": list(CONCLUSIONES),
            "clasificaciones": list(CLASIFICACIONES), "clases_accion": list(CLASES_ACCION),
            "metodos": [m for m in METODOS_CAUSA if m in METODOS_DISPONIBLES], "destinos": list(DESTINOS_HALLAZGO)}


# ── Crear y editar (planificación a mano; los planes RRULE son de F3) ────────

def _version_para(db: Session, org: str, datos: dict, t: AudTipo) -> FrmVersion:
    """La versión PUBLICADA con la que se hará: la pedida, la vigente de la plantilla pedida o la del tipo."""
    if datos.get("version_id"):
        v = db.get(FrmVersion, datos["version_id"])
        if v is None or v.organization_id != org:
            raise error(404, "no_encontrado", que="aud_version")
    else:
        if datos.get("plantilla_id"):
            p = db.get(FrmPlantilla, datos["plantilla_id"])
            if p is None or p.organization_id != org:
                raise error(404, "no_encontrado", que="aud_plantilla")
        elif t.plantilla_clave:
            p = db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == org,
                                              FrmPlantilla.clave == t.plantilla_clave).first()
            if p is None:
                raise error(422, "aud_sin_plantilla", tipo=t.clave)
        else:
            raise error(422, "aud_sin_plantilla", tipo=t.clave)
        v = db.query(FrmVersion).filter(FrmVersion.organization_id == org, FrmVersion.plantilla_id == p.id,
                                        FrmVersion.numero == p.version_vigente).first() \
            if p.version_vigente else None
        if v is None:
            raise error(422, "aud_sin_plantilla", tipo=t.clave)
    if v.estado != "publicada":
        raise error(409, "aud_version_no_publicada", numero=v.numero)
    return v


def _equipo(db: Session, org: str, v) -> Optional[list]:
    if v is None:
        return None
    if not isinstance(v, list):
        raise error(422, "aud_campo_no_valido", campo="equipo")
    return [usuario_de_la_empresa(db, org, x, "equipo") for x in dict.fromkeys(v) if x]


def _comprobar_independencia(db: Session, usuario, a: AudAuditoria) -> None:
    """D14 / ISO 19011: si el tipo exige independencia, ni el auditor ni nadie del equipo es el auditado
    (responsable del ámbito). Se comprueba al crear, al asignar y al empezar, sea quien sea quien lo pida."""
    if independencia(db, a) and a.auditado_id and a.auditado_id in ({a.auditor_usuario_id} | set(a.equipo or [])):
        denegar_por_sod(db, usuario, a.auditado_id, "ser_auditado", "auditar", "auditoria", a.id)


def _aplicar_ambito(db: Session, a: AudAuditoria, datos: dict) -> None:
    """El ámbito (propio) y, si no se pide otro auditado, su responsable como auditado."""
    amb = None
    if datos["ambito_id"]:
        amb = db.get(AudAmbito, datos["ambito_id"])
        if amb is None or amb.organization_id != a.organization_id:
            raise error(404, "no_encontrado", que="aud_ambito")
    a.ambito_id = amb.id if amb else None
    if amb is not None and "auditado_id" not in datos and amb.responsable_id:
        a.auditado_id = amb.responsable_id


def _aplicar_fechas(a: AudAuditoria, datos: dict) -> None:
    """Fecha prevista y fin de la ventana (que no puede ser anterior a la prevista)."""
    for k in ("fecha_prevista", "ventana_hasta"):
        if k in datos:
            setattr(a, k, fecha(datos[k], k))
    if a.fecha_prevista and a.ventana_hasta and a.ventana_hasta < a.fecha_prevista:
        raise error(422, "aud_campo_no_valido", campo="ventana_hasta")


def _aplicar_nivel_lpa(a: AudAuditoria, n) -> None:
    if n is not None and (not isinstance(n, int) or isinstance(n, bool) or n < 1):
        raise error(422, "aud_campo_no_valido", campo="nivel_lpa")
    a.nivel_lpa = n


def _aplicar_idioma(db: Session, a: AudAuditoria, valor) -> None:
    """Idioma de la ejecución: uno de los de la versión (o de los del sistema si la versión no los fija)."""
    idioma = str(valor)
    v = db.get(FrmVersion, a.version_id) if a.version_id else None
    if v is not None and idioma not in (v.idiomas or list(esquema.IDIOMAS)):
        raise error(422, "frm_idioma_no_de_la_version", idioma=idioma)
    a.idioma = idioma


def _aplicar(db: Session, usuario, a: AudAuditoria, datos: dict) -> None:
    org = a.organization_id
    if "titulo" in datos:
        a.titulo = (datos["titulo"] or "").strip()[:300] or None
    if "ambito_id" in datos:
        _aplicar_ambito(db, a, datos)
    for k in ("auditor_usuario_id", "auditado_id", "responsable_id"):
        if k in datos:
            setattr(a, k, usuario_de_la_empresa(db, org, datos[k], k))
    if "equipo" in datos:
        a.equipo = _equipo(db, org, datos["equipo"])
    _aplicar_fechas(a, datos)
    if "nivel_lpa" in datos:
        _aplicar_nivel_lpa(a, datos["nivel_lpa"])
    if "idioma" in datos and datos["idioma"]:
        _aplicar_idioma(db, a, datos["idioma"])
    if a.estado in PLANIFICACION:
        a.estado = "asignada" if (a.auditor_usuario_id or a.ejecutor_externo) else "planificada"


def nueva(db: Session, usuario, datos: dict, *, familias: Optional[tuple] = None,
          externo: Optional[dict] = None) -> AudAuditoria:
    """Crea la auditoría SIN confirmar (la usan `crear` y, en F5, la asignación de autoevaluaciones a proveedores y
    clientes, `externos.asignar_autoevaluaciones`). `familias` limita el tipo; `externo` = {ejecutor, objeto_id}."""
    org = org_de(usuario)
    catalogo.asegurar_tipos(db, org)
    t = catalogo.tipo(db, org, datos.get("tipo") or "")
    if t is None or not t.activo or (familias and t.familia not in familias):
        raise error(422, "aud_tipo_desconocido", tipo=datos.get("tipo") or "")
    v = _version_para(db, org, datos, t)
    a = AudAuditoria(organization_id=org, origen=ORIGEN_MODULO, codigo=siguiente_codigo(db, AudAuditoria, org, "AUD"),
                     tipo=t.clave, version_id=v.id, estado="planificada", creado_por=usuario.id,
                     responsable_id=usuario.id, idioma=idioma_de_quien_pide(db, usuario))  # PENDIENTE 64
    if externo:
        a.ejecutor_externo, a.externo_objeto_id = externo["ejecutor"], externo["objeto_id"]
    _aplicar(db, usuario, a, {k: v_ for k, v_ in datos.items() if k not in ("tipo", "version_id", "plantilla_id")})
    db.add(a)
    db.flush()
    _comprobar_independencia(db, usuario, a)
    auditar(db, usuario, "CREATE", "auditoria", a.id, a.codigo,
            despues={"tipo": a.tipo, "version": v.numero, "huella": v.huella, "auditor": a.auditor_usuario_id,
                     "auditado": a.auditado_id, "estado": a.estado, "externo": externo})
    return a


def crear(db: Session, usuario, datos: dict) -> dict:
    a = nueva(db, usuario, datos)
    if a.auditor_usuario_id:
        avisar(db, a.auditor_usuario_id, "asignada", a.codigo, a.id, URL.format(id=a.id),
               fecha=iso(a.fecha_prevista) or "—")
    db.commit()
    return ficha(db, usuario, a.id)


def editar(db: Session, usuario, auditoria_id: str, datos: dict) -> dict:
    a = cargar(db, usuario, auditoria_id)
    if a.estado not in PLANIFICACION:
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    antes = {"auditor": a.auditor_usuario_id, "auditado": a.auditado_id, "fecha_prevista": iso(a.fecha_prevista),
             "estado": a.estado}
    auditor_antes = a.auditor_usuario_id
    _aplicar(db, usuario, a, datos)
    _comprobar_independencia(db, usuario, a)
    auditar(db, usuario, "ASSIGN" if a.auditor_usuario_id != auditor_antes else "UPDATE", "auditoria", a.id,
            a.codigo, antes=antes, despues={"auditor": a.auditor_usuario_id, "auditado": a.auditado_id,
                                            "fecha_prevista": iso(a.fecha_prevista), "estado": a.estado})
    if a.auditor_usuario_id and a.auditor_usuario_id != auditor_antes:
        avisar(db, a.auditor_usuario_id, "asignada", a.codigo, a.id, URL.format(id=a.id),
               fecha=iso(a.fecha_prevista) or "—")
    db.commit()
    return ficha(db, usuario, a.id)


# ── Ejecutar ─────────────────────────────────────────────────────────────────

def empezar(db: Session, usuario, auditoria_id: str, datos: Optional[dict] = None,
            dispositivo: Optional[str] = None) -> dict:
    """Un auditor por auditoría: quien empieza la bloquea. Sin auditor asignado, quien gestiona la toma."""
    datos = datos or {}
    a = cargar(db, usuario, auditoria_id)
    if a.estado == "en_curso" and a.bloqueada_por == usuario.id:
        return ficha(db, usuario, a.id)       # idempotente
    if a.ejecutor_externo:
        # F5: la hace alguien de fuera (enlace o portal); nadie de dentro la toma (docs/AUDITORIAS.md §14).
        raise error(409, "aud_ejecucion_externa")
    if a.estado not in PLANIFICACION:
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    if a.bloqueada_por and a.bloqueada_por != usuario.id:
        raise error(409, "aud_bloqueada", quien=nombre_de(db, a.bloqueada_por) or "")
    del_equipo = usuario.id == a.auditor_usuario_id or usuario.id in (a.equipo or [])
    if not del_equipo:
        if a.auditor_usuario_id or not puede(db, usuario, "auditorias.gestionar"):
            raise error(403, "aud_no_eres_el_auditor")
        a.auditor_usuario_id = usuario.id
    _comprobar_independencia(db, usuario, a)
    a.bloqueada_por = usuario.id
    a.estado = "en_curso"
    a.iniciada_en = ahora()
    a.fecha_inicio = a.fecha_inicio or hoy()
    a.dispositivo = (dispositivo or "")[:120] or None
    if datos.get("idioma"):
        _aplicar(db, usuario, a, {"idioma": datos["idioma"]})
    # D8: la ubicación solo si el tipo la exige y la empresa la permite; si no, ni se guarda.
    if ubicacion_permitida(db, a) and datos.get("ubicacion"):
        a.ubicacion_inicio = _ubicacion(datos["ubicacion"])
    # PENDIENTE 37: el QR del ámbito leído con la cámara en el sitio (lo compara el servidor).
    from app.services.auditorias import ambitos
    qr = ambitos.comprobar(db, a, datos.get("ambito_qr"))
    auditar(db, usuario, "START", "auditoria", a.id, a.codigo,
            despues={"estado": a.estado, "ubicacion": bool(a.ubicacion_inicio), **(qr or {})})
    # F4: si se empezó sin conexión, quién, desde qué dispositivo y cuándo (captura frente a sincronización).
    registrar_sincronizacion(db, usuario, a, "empezar", datos.get("sin_conexion"))
    db.commit()
    return ficha(db, usuario, a.id)


def responder(db: Session, usuario, auditoria_id: str, lote: list, motivo: Optional[str] = None,
              sin_conexion: Optional[dict] = None, ia: Optional[dict] = None) -> dict:
    """Guarda un lote de respuestas (idempotente por `clave_idempotencia`) y devuelve la evaluación del servidor.

    En curso, solo quien la ejecuta. Enviada o en revisión, el mismo auditor y con motivo: la fila queda marcada
    `cambiada_tras_envio` y el cambio, con su motivo, en la auditoría encadenada."""
    a = cargar(db, usuario, auditoria_id)
    if a.bloqueada_por != usuario.id:
        raise error(403, "aud_no_eres_el_auditor")
    tras_envio = a.estado in ("enviada", "en_revision")
    if a.estado != "en_curso" and not tras_envio:
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    motivo = (motivo or "").strip() or None
    if tras_envio and not motivo:
        raise error(422, "aud_motivo_obligatorio")
    ev, cambios = aplicar_lote(db, a, lote, respondida_por=usuario.id, tras_envio=tras_envio, motivo=motivo)
    if tras_envio and cambios:
        auditar(db, usuario, "UPDATE_AFTER_SUBMIT", "auditoria", a.id, a.codigo,
                meta={"motivo": motivo, "cambios": cambios, "nota": ev["nota"], "semaforo": ev["semaforo"]})
    # PENDIENTE 49: si el lote lleva respuestas tomadas de la propuesta de la IA, qué se aceptó y qué se editó.
    from app.services.formularios.ia_respuestas import registrar_decision
    registrar_decision(db, usuario, ia, org=a.organization_id, recurso="auditorias", ident=a.id,
                       nombre=f"auditoria:{a.codigo or a.id}",
                       guardadas={i.get("pregunta"): i for i in lote if isinstance(i, dict)})
    # F4: lote que llega del dispositivo tras trabajar sin conexión (registro de la sincronización).
    registrar_sincronizacion(db, usuario, a, "respuestas", sin_conexion, n=len(lote))
    db.commit()
    return {"evaluacion": ev, "guardadas": len(lote)}


def aplicar_lote(db: Session, a: AudAuditoria, lote: list, *, respondida_por: Optional[str] = None,
                 externo: Optional[str] = None, tras_envio: bool = False,
                 motivo: Optional[str] = None) -> tuple[dict, list]:
    """El núcleo de `responder` (sin comprobar quién ni confirmar): guarda el lote idempotente y reevalúa con la
    evaluación común. Lo usan la ejecución interna (F2/F4) y la externa (F5: enlace y portales), sin otra lógica."""
    if not isinstance(lote, list) or len(lote) > 1000:
        raise error(422, "aud_campo_no_valido", campo="respuestas")
    defi = definicion(db, a)
    preguntas = _preguntas(defi)
    _, filas = respuestas_de(db, a)
    cambios = []
    for item in lote:
        cambio = _aplicar_respuesta(db, a, item, preguntas, filas, respondida_por=respondida_por, externo=externo,
                                    tras_envio=tras_envio, motivo=motivo)
        if cambio is not None:
            cambios.append(cambio)
    db.flush()
    respuestas, filas = respuestas_de(db, a)
    ev = _evaluar(defi, respuestas, opciones_de(db, a))
    _guardar_resultado(db, a, ev, filas)
    return ev, cambios


def _aplicar_respuesta(db: Session, a: AudAuditoria, item, preguntas: dict, filas: dict, *,
                      respondida_por: Optional[str], externo: Optional[str], tras_envio: bool,
                      motivo: Optional[str]) -> Optional[dict]:
    """Guarda una respuesta del lote (salvo que su clave de idempotencia ya llegara). Tras el envío devuelve el
    cambio (antes / después) para la auditoría encadenada; si no, None."""
    if not isinstance(item, dict):
        raise error(422, "aud_campo_no_valido", campo="respuestas")
    clave = item.get("pregunta")
    p = preguntas.get(clave)
    if p is None or p.get("tipo") == "instruccion":
        raise error(422, "aud_pregunta_desconocida", pregunta=str(clave or ""))
    idem = (str(item["clave_idempotencia"])[:80] if item.get("clave_idempotencia") else None)
    if idem and db.query(AudRespuesta.id).filter(AudRespuesta.organization_id == a.organization_id,
                                                 AudRespuesta.clave_idempotencia == idem).first():
        return None                            # ya recibido (reintento del navegador o de la PWA)
    r = filas.get(clave)
    if r is None:
        r = AudRespuesta(organization_id=a.organization_id, auditoria_id=a.id, pregunta_clave=clave, muestra=0,
                         pregunta_id=None)
        db.add(r)
        filas[clave] = r
    antes = {"valor": r.valor, "na": bool(r.na), "comentario": r.comentario}
    _copiar_respuesta(r, item)
    r.respondida_por = respondida_por
    r.respondida_por_externo = externo
    r.respondida_en = fecha_hora(item.get("respondida_en"), "respondida_en") or ahora()
    r.recibida_en = ahora()
    r.clave_idempotencia = idem
    if not tras_envio:
        return None
    r.cambiada_tras_envio = True
    r.motivo_cambio = motivo[:2000]
    return {"pregunta": clave, "antes": antes, "despues": {"valor": r.valor, "na": bool(r.na), "comentario": r.comentario}}


def _copiar_respuesta(r: AudRespuesta, item: dict) -> None:
    if "valor" in item:
        r.valor = item["valor"]
    if "na" in item:
        r.na = bool(item["na"])
    if "comentario" in item:
        c = item["comentario"]
        r.comentario = (str(c)[:4000] if c not in (None, "") else None)


def enviar(db: Session, usuario, auditoria_id: str, datos: Optional[dict] = None) -> dict:
    datos = datos or {}
    a = cargar(db, usuario, auditoria_id)
    if a.estado == "enviada" and a.bloqueada_por == usuario.id and datos.get("sin_conexion"):
        return ficha(db, usuario, a.id)       # F4: reintento del dispositivo (el envío ya llegó)
    if a.estado != "en_curso":
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    if a.bloqueada_por != usuario.id:
        raise error(403, "aud_no_eres_el_auditor")
    ev, huella = completar_envio(db, a, datos)
    from app.services.auditorias import ambitos
    qr = ambitos.comprobar(db, a, datos.get("ambito_qr"))
    auditar(db, usuario, "SUBMIT", "auditoria", a.id, a.codigo,
            despues={"nota": ev["nota"], "semaforo": ev["semaforo"], "huella_respuestas": huella,
                     "hallazgos_propuestos": len(ev["hallazgos_propuestos"]), **(qr or {})})
    if a.responsable_id and a.responsable_id != usuario.id:
        avisar(db, a.responsable_id, "enviada", a.codigo, a.id, URL.format(id=a.id),
               nota="—" if ev["nota"] is None else str(ev["nota"]))
    registrar_sincronizacion(db, usuario, a, "enviar", datos.get("sin_conexion"))
    db.commit()
    return ficha(db, usuario, a.id)


def completar_envio(db: Session, a: AudAuditoria, datos: Optional[dict] = None) -> tuple[dict, str]:
    """El núcleo de `enviar` (sin comprobar quién ni confirmar): completa (422 `aud_incompleta`), firma del auditor
    si la empresa la exige, nota y semáforo, estado `enviada` y la huella de las respuestas. También para F5."""
    datos = datos or {}
    defi = definicion(db, a)
    respuestas, filas = respuestas_de(db, a)
    ev = _evaluar(defi, respuestas, opciones_de(db, a))
    if not ev["completa"]:
        raise error(422, "aud_incompleta", n=ev["errores"])
    if config(db, a.organization_id).firma_exigida and not a.firma_auditor_document_id:
        raise error(409, "aud_falta_firma_auditor")
    if ubicacion_permitida(db, a) and datos.get("ubicacion"):
        a.ubicacion_fin = _ubicacion(datos["ubicacion"])
    _guardar_resultado(db, a, ev, filas)
    a.estado = "enviada"
    a.enviada_en = ahora()
    a.fecha_fin = hoy()
    huella = hashlib.sha256(json.dumps(respuestas, sort_keys=True, ensure_ascii=False, default=str)
                            .encode()).hexdigest()
    return ev, huella


# ── Revisar, cerrar y anular (auditorias.gestionar, con SoD) ─────────────────

def _titulo_de_pregunta(p: dict, idioma: str) -> str:
    return (texto(p.get("textos"), idioma) or p.get("clave") or "")[:300]


def revisar(db: Session, usuario, auditoria_id: str, decisiones: Optional[list] = None) -> dict:
    """Pasa a revisión y convierte los hallazgos propuestos en hallazgos (los aceptados; por defecto, todos)."""
    a = cargar(db, usuario, auditoria_id)
    if a.estado != "enviada":
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    if independencia(db, a):
        exigir_segregacion(db, usuario, ejecutores(a), "ejecutar", "cerrar", "auditoria", a.id)
    defi = definicion(db, a)
    preguntas = _preguntas(defi)
    respuestas, filas = respuestas_de(db, a)
    ev = _evaluar(defi, respuestas, opciones_de(db, a))
    por_pregunta = {}
    for d in decisiones or []:
        if isinstance(d, dict) and d.get("pregunta"):
            por_pregunta[d["pregunta"]] = d
    creados = []
    for prop in ev["hallazgos_propuestos"]:
        d = por_pregunta.get(prop["pregunta"], {})
        if d.get("aceptar") is False:
            continue
        clasif = d.get("clasificacion") or prop["clasificacion"]
        clasificacion_permitida(db, a, clasif)
        p = preguntas.get(prop["pregunta"]) or {}
        h = crear_hallazgo_de_respuesta(db, usuario, a, filas.get(prop["pregunta"]), p, clasif,
                                        critica=bool(prop.get("critica")),
                                        titulo=d.get("titulo") or _titulo_de_pregunta(p, a.idioma or IDIOMA_DE_RESPALDO),
                                        descripcion=d.get("descripcion"), muestras=prop.get("muestras") or [])
        if h is not None:
            creados.append(h.codigo)
    a.estado = "en_revision"
    auditar(db, usuario, "REVIEW", "auditoria", a.id, a.codigo, despues={"hallazgos": creados})
    db.commit()
    return ficha(db, usuario, a.id)


def cerrar(db: Session, usuario, auditoria_id: str, conclusion: Optional[str], resultado: Optional[str] = None) -> dict:
    a = cargar(db, usuario, auditoria_id)
    if a.estado != "en_revision":
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    if conclusion not in CONCLUSIONES:
        raise error(422, "aud_campo_no_valido", campo="conclusion")
    if independencia(db, a):
        exigir_segregacion(db, usuario, ejecutores(a), "ejecutar", "cerrar", "auditoria", a.id)
    t = tipo_de(db, a)
    if t is not None and t.exige_firma_auditado and not a.firma_auditado_document_id:
        raise error(409, "aud_falta_firma_auditado")
    nc_mayor = db.query(AudHallazgo.id).filter(AudHallazgo.organization_id == a.organization_id,
                                               AudHallazgo.auditoria_id == a.id, AudHallazgo.tipo == "nc_mayor",
                                               AudHallazgo.estado != "cerrado").first()
    if conclusion == "favorable" and nc_mayor is not None:
        raise error(409, "aud_nc_mayor_abierta")
    a.conclusion = conclusion
    if resultado is not None:
        a.resultado = str(resultado)[:20000] or None
    a.estado = "cerrada"
    a.cerrada_en = ahora()
    auditar(db, usuario, "CLOSE", "auditoria", a.id, a.codigo,
            despues={"conclusion": conclusion, "nota": a.nota, "semaforo": a.semaforo})
    db.commit()
    return ficha(db, usuario, a.id)


def anular(db: Session, usuario, auditoria_id: str, motivo: Optional[str]) -> dict:
    a = cargar(db, usuario, auditoria_id)
    if a.estado in TERMINADOS:
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    motivo = (motivo or "").strip()
    if not motivo:
        raise error(422, "aud_motivo_obligatorio")
    antes = a.estado
    a.estado = "anulada"
    a.cerrada_en = ahora()
    a.resultado = motivo[:20000]
    auditar(db, usuario, "CANCEL", "auditoria", a.id, a.codigo, antes={"estado": antes},
            despues={"estado": "anulada", "motivo": motivo[:500]})
    db.commit()
    return ficha(db, usuario, a.id)
