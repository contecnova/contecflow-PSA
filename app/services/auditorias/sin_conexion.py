"""Auditorías F4: trabajo sin conexión en el móvil (PWA, D7; docs/AUDITORIAS.md §13).

El servidor no ejecuta nada «sin conexión»: el dispositivo descarga lo necesario, trabaja con la evaluación
común (`lib/formularios/evaluar.ts`, gemela de `formularios/evaluar.py`) y, al volver la red, sube lo hecho por
las rutas de siempre de F2 (empezar, respuestas en lotes idempotentes, evidencias, firmas, enviar); el servidor
vuelve a evaluar siempre. Aquí está lo que añade F4:

- **Lista para llevar** (`descargables`): las auditorías del módulo que la persona puede ejecutar (auditor,
  equipo o quien la tiene bloqueada; sin auditor, quien gestiona) planificadas, asignadas o en curso por ella,
  con fecha prevista hasta hoy + `dias_descarga` de la empresa, y la política de la copia local
  (`dias_copia_local`, `borrar_local_al_salir`).
- **Paquete** (`paquete`): la definición CONGELADA de la versión (con la copia de las preguntas LPA, igual que
  la ficha), los datos mínimos del ámbito, lo ya respondido, las imágenes del estándar que usa y los límites
  de la empresa. Caduca en `dias_copia_local` días: el dispositivo la borra entonces. La descarga queda en la
  auditoría encadenada (`DOWNLOAD_OFFLINE`, con el dispositivo).
- **Registro de la sincronización** (`sincronizacion.registrar_sincronizacion`): las rutas de F2 aceptan un bloque
  `sin_conexion` ({dispositivo, lote, capturado_desde, capturado_hasta}) y lo dejan en la auditoría encadenada
  (`SYNC_OFFLINE`): quién, desde qué dispositivo, cuándo se capturó y cuándo se sincronizó. La auditoría queda
  marcada `sin_conexion` con su dispositivo.
- **Copias en conflicto** (`aud_copias_sin_conexion`): si al sincronizar otro auditor tiene el bloqueo, la
  auditoría cambió de estado o ya no se puede escribir, el dispositivo deposita lo hecho (respuestas y, aparte,
  los ficheros de sus evidencias en Documentos, confidencial como mínimo) en vez de perderlo. Quien la hizo o
  quien gestiona la ve y la resuelve: **aplicar** (si quien la hizo vuelve a tener la auditoría en curso: crea
  las evidencias y manda las respuestas por `ejecucion.responder`, que reevalúa) o **descartar** con motivo.
  Nada se borra: queda como registro (retención `auditoria_copias_sin_conexion`).

Multitenant: todo filtra por la empresa del usuario (fila de otra empresa = 404).
"""
from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session, lazyload

from app.core.codigos_de_error import error
from app.db.precarga import precargar
from app.models.auditorias import (
    ESTADOS_DE_COPIA, MOTIVOS_DE_COPIA, ORIGEN_MODULO, AudAmbito, AudAuditoria,
    AudCopiaSinConexion, AudEvidencia, AudRespuesta,
)
from app.services.auditorias import catalogo
from app.services.auditorias.comun import auditar, nombre_de, org_de, org_o_nada, puede
from app.services.auditorias.datos import DEFECTOS, config, config_para_guardar
from app.services.auditorias.ejecucion import (
    PLANIFICACION, _preguntas, _ubicacion, definicion, opciones_de, resumen, respuestas_de, ubicacion_permitida,
)
from app.services.auditorias.nucleo import ahora, cargar, fecha_hora, hoy, iso, tipo_de, visible
from app.services.auditorias.sincronizacion import _meta_de_sincronizacion
from app.services.formato_regional import IDIOMA_DE_RESPALDO
from app.core.constantes import MAX_LISTA_SIN_PAGINAR

#: Límites de la política de la copia local (días).
DIAS_COPIA_MIN, DIAS_COPIA_MAX = 1, 90
DIAS_DESCARGA_MIN, DIAS_DESCARGA_MAX = 0, 60
#: Versión del formato del paquete (si cambia, el dispositivo vuelve a descargar).
VERSION_DEL_PAQUETE = 1
#: Errores que, al sincronizar, convierten lo hecho sin conexión en una copia en conflicto.
CONFLICTOS = ("aud_bloqueada", "aud_estado_no_permite", "aud_no_eres_el_auditor", "no_encontrado")


# ── Quién puede llevársela ───────────────────────────────────────────────────

def _puede_ejecutar(db: Session, usuario, a: AudAuditoria) -> bool:
    """Lo mismo que el permiso `empezar`/`responder` de la ficha: del equipo, o sin auditor y gestiona."""
    if a.estado == "en_curso":
        return a.bloqueada_por == usuario.id
    if a.estado not in PLANIFICACION:
        return False
    if a.bloqueada_por and a.bloqueada_por != usuario.id:
        return False
    if a.ejecutor_externo:      # F5: la hace alguien de fuera (enlace o portal)
        return False
    del_equipo = usuario.id == a.auditor_usuario_id or usuario.id in (a.equipo or [])
    return del_equipo or (not a.auditor_usuario_id and puede(db, usuario, "auditorias.gestionar"))


def politica(db: Session, org: str) -> dict:
    c = config(db, org)
    return {"dias_copia_local": int(c.dias_copia_local or DEFECTOS["dias_copia_local"]),
            "dias_descarga": int(c.dias_descarga if c.dias_descarga is not None else DEFECTOS["dias_descarga"]),
            "borrar_local_al_salir": bool(c.borrar_local_al_salir),
            "fotos_max": int(c.fotos_max or 0), "foto_max_kb": int(c.foto_max_kb or 0),
            "firma_exigida": bool(c.firma_exigida), "ubicacion_permitida": bool(c.ubicacion_permitida),
            # PENDIENTE 37: tope del vídeo, que el dispositivo comprime antes de subirlo (migración 274).
            "video_max_kb": int(c.video_max_kb if c.video_max_kb is not None else DEFECTOS["video_max_kb"])}


def descargables(db: Session, usuario) -> dict:
    """Las auditorías que esta persona puede llevarse al móvil y la política de la copia local."""
    org = org_o_nada(usuario)
    if not org:
        return {"auditorias": [], "politica": None}
    pol = politica(db, org)
    limite = hoy() + timedelta(days=pol["dias_descarga"])
    q = (db.query(AudAuditoria)
         .filter(AudAuditoria.organization_id == org, AudAuditoria.origen == ORIGEN_MODULO,
                 AudAuditoria.estado.in_(PLANIFICACION + ("en_curso",)))
         .order_by(AudAuditoria.fecha_prevista.is_(None), AudAuditoria.fecha_prevista, AudAuditoria.codigo))
    salida = []
    for a in q.limit(MAX_LISTA_SIN_PAGINAR):
        if a.fecha_prevista is not None and a.fecha_prevista > limite and a.estado != "en_curso":
            continue
        if not _puede_ejecutar(db, usuario, a):
            continue
        salida.append(resumen(db, a))
        if len(salida) >= 200:
            break
    return {"auditorias": salida, "politica": pol}


# ── El paquete que se lleva el dispositivo ───────────────────────────────────

def _ambito_minimo(db: Session, a: AudAuditoria) -> Optional[dict]:
    """Solo lo que hace falta en el sitio: nombre, código, nivel, la ruta por nombres y la HUELLA del QR (PENDIENTE
    37: el dispositivo comprueba lo leído con la cámara sin conocer el código, y el servidor lo vuelve a comprobar al
    empezar o enviar). Ni responsables ni enlaces a otras entidades."""
    amb = db.get(AudAmbito, a.ambito_id) if a.ambito_id else None
    if amb is None or amb.organization_id != a.organization_id:
        return None
    ids = [x for x in (amb.ruta or "").split("/") if x]
    nombres = {x.id: x.nombre for x in db.query(AudAmbito).filter(AudAmbito.organization_id == a.organization_id,
                                                                 AudAmbito.id.in_(ids))} if ids else {}
    return {"id": amb.id, "codigo": amb.codigo, "nombre": amb.nombre, "nivel": amb.nivel,
            "ruta": [nombres[x] for x in ids if x in nombres] or [amb.nombre],
            "qr_huella": hashlib.sha256(amb.codigo_qr.encode()).hexdigest() if amb.codigo_qr else None}


def _imagenes(defi: dict) -> list[str]:
    vistas: list[str] = []
    for s in defi.get("secciones") or []:
        for p in s.get("preguntas") or []:
            d = p.get("imagen_document_id")
            if isinstance(d, str) and d and d not in vistas:
                vistas.append(d)
    return vistas


def sello(a: AudAuditoria) -> str:
    """Huella del estado que importa para ejecutar (estado, bloqueo, versión, envío): si cambia en el servidor,
    lo descargado ya no vale y el dispositivo lo avisa."""
    base = "|".join(str(x or "") for x in (a.estado, a.bloqueada_por, a.version_id, a.auditor_usuario_id,
                                           iso(a.enviada_en)))
    return hashlib.sha256(base.encode()).hexdigest()[:32]


def paquete(db: Session, usuario, auditoria_id: str, dispositivo: Optional[str] = None) -> dict:
    a = cargar(db, usuario, auditoria_id)
    if a.estado == "en_curso" and a.bloqueada_por and a.bloqueada_por != usuario.id:
        raise error(409, "aud_bloqueada", quien=nombre_de(db, a.bloqueada_por) or "")
    if not _puede_ejecutar(db, usuario, a):
        if a.estado not in PLANIFICACION + ("en_curso",):
            raise error(409, "aud_estado_no_permite", estado=a.estado)
        raise error(403, "aud_no_eres_el_auditor")
    pol = politica(db, a.organization_id)
    defi = definicion(db, a)
    respuestas, filas = respuestas_de(db, a)
    por_id = {r.id: k for k, r in filas.items()}
    evid = db.query(AudEvidencia).filter(AudEvidencia.organization_id == a.organization_id,
                                         AudEvidencia.auditoria_id == a.id).all()
    from app.models.formularios import FrmPlantilla, FrmVersion
    v = db.get(FrmVersion, a.version_id) if a.version_id else None
    p = db.get(FrmPlantilla, v.plantilla_id) if v else None
    t = tipo_de(db, a)
    ahora_ = ahora()
    salida = {
        "version_paquete": VERSION_DEL_PAQUETE,
        "organization_id": a.organization_id, "user_id": usuario.id,
        "descargado_en": iso(ahora_), "caduca_en": iso(ahora_ + timedelta(days=pol["dias_copia_local"])),
        "sello": sello(a),
        "auditoria": {**resumen(db, a), "idioma": a.idioma or IDIOMA_DE_RESPALDO, "bloqueada_por": a.bloqueada_por,
                      "iniciada_en": iso(a.iniciada_en)},
        "version": {"id": v.id, "numero": v.numero, "huella": v.huella, "idiomas": v.idiomas or [IDIOMA_DE_RESPALDO]} if v else None,
        "plantilla": {"id": p.id, "clave": p.clave, "nombres": p.nombres} if p else None,
        "tipo_def": catalogo.a_dict(t) if t else None,
        "definicion": defi,
        "opciones": opciones_de(db, a),
        "ambito": _ambito_minimo(db, a),
        "respuestas": respuestas,
        "evidencias": [{"id": e.id, "tipo": e.tipo, "pregunta": por_id.get(e.respuesta_id)} for e in evid],
        "firma_auditor": bool(a.firma_auditor_document_id),
        "imagenes": _imagenes(defi),
        # D8: la ubicación solo si el tipo la exige Y la empresa la permite.
        "ubicacion_permitida": ubicacion_permitida(db, a),
        "politica": pol,
    }
    auditar(db, usuario, "DOWNLOAD_OFFLINE", "auditoria", a.id, a.codigo,
            meta={"dispositivo": (dispositivo or "")[:200] or None, "caduca_en": salida["caduca_en"],
                  "version_id": a.version_id})
    db.commit()
    return salida


# ── Copias en conflicto ──────────────────────────────────────────────────────

def _ser_copia(db: Session, c: AudCopiaSinConexion, a: Optional[AudAuditoria] = None) -> dict:
    a = a or db.get(AudAuditoria, c.auditoria_id)
    return {"id": c.id, "auditoria_id": c.auditoria_id, "codigo": a.codigo if a else None,
            "estado_auditoria_ahora": a.estado if a else None, "user_id": c.user_id,
            # PENDIENTE 37: la copia de una persona de fuera lleva el nombre de su entidad (auditor, proveedor o
            # cliente), nunca su clave.
            "autor": nombre_de(db, c.user_id) if c.user_id else _autor_externo(db, c, a),
            "de_fuera": bool(c.externo),
            "dispositivo": c.dispositivo, "motivo": c.motivo, "estado_auditoria": c.estado_auditoria,
            "bloqueada_por": nombre_de(db, c.bloqueada_por) if c.bloqueada_por else None,
            "respuestas": c.respuestas or [], "evidencias": c.evidencias or [],
            "capturado_desde": iso(c.capturado_desde), "capturado_hasta": iso(c.capturado_hasta),
            "recibida_en": iso(c.recibida_en), "estado": c.estado, "resuelta_por": nombre_de(db, c.resuelta_por),
            "resuelta_en": iso(c.resuelta_en), "resolucion": c.resolucion}


def _autor_externo(db: Session, c: AudCopiaSinConexion, a: Optional[AudAuditoria]) -> Optional[str]:
    if not c.externo or a is None:
        return None
    from app.services.auditorias.externos import _nombre_del_destino
    return _nombre_del_destino(db, a)


def _copia_visible(db: Session, usuario, copia_id: str) -> tuple[AudCopiaSinConexion, AudAuditoria]:
    c = db.get(AudCopiaSinConexion, copia_id) if copia_id else None
    if c is None or c.organization_id != org_de(usuario):
        raise error(404, "no_encontrado", que="aud_copia_sin_conexion")
    if c.user_id != usuario.id and not puede(db, usuario, "auditorias.gestionar"):
        raise error(404, "no_encontrado", que="aud_copia_sin_conexion")
    return c, db.get(AudAuditoria, c.auditoria_id)


def _respuestas_de_la_copia(lista) -> list:
    if not isinstance(lista, list) or len(lista) > 1000:
        raise error(422, "aud_campo_no_valido", campo="respuestas")
    salida = []
    for x in lista:
        if not isinstance(x, dict) or not isinstance(x.get("pregunta"), str) or not x["pregunta"]:
            raise error(422, "aud_campo_no_valido", campo="respuestas")
        salida.append({"pregunta": x["pregunta"][:80], "valor": x.get("valor"), "na": bool(x.get("na")),
                       "comentario": (str(x["comentario"])[:4000] if x.get("comentario") not in (None, "") else None),
                       "respondida_en": iso(fecha_hora(x.get("respondida_en"), "respondida_en"))})
    return salida


def _evidencias_de_la_copia(lista, permitir_ubicacion: bool) -> list:
    if lista is None:
        return []
    if not isinstance(lista, list) or len(lista) > 200:
        raise error(422, "aud_campo_no_valido", campo="evidencias")
    salida = []
    for x in lista:
        if not isinstance(x, dict) or not isinstance(x.get("local_id"), str) or x.get("tipo") not in (
                "foto", "video", "adjunto", "firma"):
            raise error(422, "aud_campo_no_valido", campo="evidencias")
        salida.append({"local_id": x["local_id"][:80], "tipo": x["tipo"],
                       "pregunta": (str(x["pregunta"])[:80] if x.get("pregunta") else None),
                       "rol": x.get("rol") if x.get("rol") in ("auditor", "auditado") else None,
                       "tomada_en": iso(fecha_hora(x.get("tomada_en"), "tomada_en")),
                       "anotada": bool(x.get("anotada")),
                       # D8: la ubicación de la foto solo si el tipo la exige y la empresa la permite.
                       "ubicacion": _ubicacion(x.get("ubicacion")) if permitir_ubicacion and x.get("ubicacion")
                       else None,
                       "document_id": None, "huella": None})
    return salida


def _la_descargo(db: Session, usuario, a: AudAuditoria) -> bool:
    """¿Esta persona descargó esta auditoría para trabajar sin conexión? (registro `DOWNLOAD_OFFLINE`)."""
    from app.models.enterprise import AuditLog
    from app.services.auditorias.comun import RECURSO
    from sqlalchemy import or_
    return db.query(AuditLog.id).filter(or_(AuditLog.organization_id == a.organization_id,
                                            AuditLog.organization_id.is_(None)),
                                        AuditLog.resource == RECURSO, AuditLog.action == "DOWNLOAD_OFFLINE",
                                        AuditLog.resource_id == a.id, AuditLog.user_id == usuario.id).first() is not None


def depositar(db: Session, usuario, auditoria_id: str, datos: dict) -> dict:
    """Guarda lo hecho sin conexión que no se pudo aplicar. Idempotente por `clave` (la pone el dispositivo):
    un reintento devuelve la misma copia. Lo puede hacer quien trabajó sin conexión aunque ya no tenga la
    auditoría (es lo que se quiere conservar), siempre que la vea."""
    a = db.get(AudAuditoria, auditoria_id) if auditoria_id else None
    if a is None or a.organization_id != org_de(usuario):
        raise error(404, "no_encontrado", que="aud_auditoria")
    if not _la_descargo(db, usuario, a):
        # Quien ya no participa (se la reasignaron) puede depositar si la descargó: es su trabajo y no se pierde.
        a = visible(db, usuario, a)
    if a.origen != ORIGEN_MODULO:
        raise error(409, "aud_de_certificacion")
    clave = str(datos.get("clave") or "").strip()[:80]
    if not clave:
        raise error(422, "aud_campo_no_valido", campo="clave")
    previa = db.query(AudCopiaSinConexion).filter(AudCopiaSinConexion.organization_id == a.organization_id,
                                                  AudCopiaSinConexion.clave == clave).first()
    if previa is not None:
        if previa.user_id != usuario.id or previa.auditoria_id != a.id:
            raise error(409, "aud_copia_repetida")
        return _ser_copia(db, previa, a)
    motivo = datos.get("motivo") if datos.get("motivo") in MOTIVOS_DE_COPIA else "error"
    meta = _meta_de_sincronizacion(datos.get("sin_conexion")) or {}
    c = AudCopiaSinConexion(
        organization_id=a.organization_id, auditoria_id=a.id, clave=clave, user_id=usuario.id,
        dispositivo=meta.get("dispositivo"), motivo=motivo, estado_auditoria=a.estado, bloqueada_por=a.bloqueada_por,
        respuestas=_respuestas_de_la_copia(datos.get("respuestas") or []),
        evidencias=_evidencias_de_la_copia(datos.get("evidencias"), ubicacion_permitida(db, a)),
        capturado_desde=fecha_hora(meta.get("capturado_desde"), "capturado_desde"),
        capturado_hasta=fecha_hora(meta.get("capturado_hasta"), "capturado_hasta"), estado="pendiente")
    db.add(c)
    db.flush()
    auditar(db, usuario, "CONFLICT_OFFLINE", "copia_sin_conexion", c.id, a.codigo,
            despues={"motivo": motivo, "respuestas": len(c.respuestas or []), "evidencias": len(c.evidencias or []),
                     "estado_auditoria": a.estado},
            meta={**meta, "auditoria_id": a.id, "sincronizado_en": iso(ahora())})
    if a.responsable_id and a.responsable_id != usuario.id:
        from app.services.auditorias.comun import avisar
        from app.services.auditorias.ejecucion import URL
        avisar(db, a.responsable_id, "copia_sin_conexion", a.codigo, a.id, URL.format(id=a.id))
    db.commit()
    return _ser_copia(db, c, a)


def subir_fichero(db: Session, usuario, copia_id: str, local_id: str, fichero, contenido: bytes) -> dict:
    """El fichero de una evidencia de la copia (foto, vídeo, adjunto o firma) en Documentos, clasificado como
    cualquier evidencia (confidencial como mínimo si es dato personal). Idempotente por huella."""
    from app.services.auditorias.evidencias import _clasificacion, _guardar_documento, _limite_kb
    c, a = _copia_visible(db, usuario, copia_id)
    if c.user_id != usuario.id:
        raise error(403, "aud_no_eres_el_auditor")
    if c.estado != "pendiente":
        raise error(409, "aud_copia_resuelta")
    if not contenido:
        raise error(422, "aud_campo_no_valido", campo="fichero")
    lista = [dict(x) for x in (c.evidencias or [])]
    item = next((x for x in lista if x.get("local_id") == local_id), None)
    if item is None:
        raise error(422, "aud_campo_no_valido", campo="local_id")
    huella = hashlib.sha256(contenido).hexdigest()
    if item.get("document_id") and item.get("huella") == huella:
        return _ser_copia(db, c, a)
    _limite_kb(db, a.organization_id, item["tipo"], contenido)
    from app.services.textos_de_salida import texto_para  # 30-11-2026: en el idioma de quien la sube
    titulo = texto_para(db, "auditoria.copia_sin_conexion", user_id=usuario.id, codigo=a.codigo,
                        que=item["pregunta"] or item["tipo"])
    doc_id = _guardar_documento(db, usuario, fichero, contenido, titulo,
                                _clasificacion(db, a.organization_id, item["tipo"]), "auditoria,evidencia,sin_conexion")
    item["document_id"], item["huella"] = doc_id, huella
    c.evidencias = lista
    auditar(db, usuario, "CREATE", "copia_sin_conexion_fichero", c.id, a.codigo,
            despues={"local_id": local_id, "tipo": item["tipo"], "huella": huella, "document_id": doc_id})
    db.commit()
    return _ser_copia(db, c, a)


def listar_copias(db: Session, usuario, *, auditoria_id: Optional[str] = None,
                  estado: Optional[str] = None) -> list:
    """Las copias propias; con `auditorias.gestionar`, las de la empresa."""
    org = org_o_nada(usuario)
    if not org:
        return []
    q = db.query(AudCopiaSinConexion).filter(AudCopiaSinConexion.organization_id == org)
    if not puede(db, usuario, "auditorias.gestionar"):
        q = q.filter(AudCopiaSinConexion.user_id == usuario.id)
    if auditoria_id:
        q = q.filter(AudCopiaSinConexion.auditoria_id == auditoria_id)
    if estado:
        if estado not in ESTADOS_DE_COPIA:
            raise error(422, "aud_campo_no_valido", campo="estado")
        q = q.filter(AudCopiaSinConexion.estado == estado)
    filas = q.order_by(AudCopiaSinConexion.recibida_en.desc()).limit(500).all()
    from app.models.user import User
    _fichas = [precargar(db, AudAuditoria, (c.auditoria_id for c in filas)),                     # PENDIENTE 89
               precargar(db, User, (i for c in filas for i in (c.user_id, c.bloqueada_por, c.resuelta_por)),
                         lazyload("*"))]
    return [_ser_copia(db, c) for c in filas]


def contenido_de_fichero(db: Session, usuario, copia_id: str, document_id: str) -> tuple[bytes, str, str]:
    from app.services.auditorias.evidencias import _bytes_de_documento
    c, a = _copia_visible(db, usuario, copia_id)
    if not any(x.get("document_id") == document_id for x in (c.evidencias or [])):
        raise error(404, "no_encontrado", que="documento")
    auditar(db, usuario, "VIEW", "copia_sin_conexion_fichero", c.id, a.codigo if a else None,
            meta={"document_id": document_id})
    db.commit()
    return _bytes_de_documento(db, document_id, c.organization_id)


def _exigir_aplicable(db: Session, usuario, c: AudCopiaSinConexion, a) -> None:
    """La copia está pendiente, es de quien la aplica y su auditoría (del módulo) está en curso y bloqueada por él."""
    if c.estado != "pendiente":
        raise error(409, "aud_copia_resuelta")
    if c.user_id != usuario.id:
        raise error(403, "aud_no_eres_el_auditor")
    if a is None or a.origen != ORIGEN_MODULO:
        raise error(404, "no_encontrado", que="aud_auditoria")
    if a.estado != "en_curso":
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    if a.bloqueada_por != usuario.id:
        raise error(409, "aud_bloqueada", quien=nombre_de(db, a.bloqueada_por) or "")


def _respuesta_de_la_evidencia(db: Session, usuario, a, x: dict, preguntas: dict) -> Optional[AudRespuesta]:
    """La respuesta (muestra 0) de la pregunta de la evidencia; se crea vacía si aún no existe."""
    if not (x.get("pregunta") and x["pregunta"] in preguntas):
        return None
    respuesta = db.query(AudRespuesta).filter(AudRespuesta.organization_id == a.organization_id,
                                              AudRespuesta.auditoria_id == a.id,
                                              AudRespuesta.pregunta_clave == x["pregunta"],
                                              AudRespuesta.muestra == 0).first()
    if respuesta is None:
        respuesta = AudRespuesta(organization_id=a.organization_id, auditoria_id=a.id,
                                 pregunta_clave=x["pregunta"], muestra=0, respondida_por=usuario.id,
                                 respondida_en=ahora())
        db.add(respuesta)
        db.flush()
    return respuesta


def _pasar_evidencias(db: Session, usuario, c: AudCopiaSinConexion, a, preguntas: dict) -> dict[str, str]:
    """Las evidencias con fichero de la copia pasan a evidencias de la auditoría: {local_id: id de la evidencia}."""
    mapa: dict[str, str] = {}
    for x in c.evidencias or []:
        if not x.get("document_id") or (x.get("tipo") == "firma" and x.get("rol")):
            continue                                   # sin fichero no hay evidencia; las firmas se vuelven a hacer
        respuesta = _respuesta_de_la_evidencia(db, usuario, a, x, preguntas)
        e = AudEvidencia(organization_id=a.organization_id, auditoria_id=a.id,
                         respuesta_id=respuesta.id if respuesta else None,
                         tipo=x["tipo"] if x["tipo"] != "firma" else "adjunto", document_id=x["document_id"],
                         huella=x.get("huella"), anotada=bool(x.get("anotada")),
                         ubicacion=x.get("ubicacion") if ubicacion_permitida(db, a) else None,
                         tomada_en=fecha_hora(x.get("tomada_en"), "tomada_en"), subida_por=usuario.id)
        db.add(e)
        db.flush()
        mapa[x["local_id"]] = e.id
    return mapa


def _lote_de_la_copia(c: AudCopiaSinConexion, preguntas: dict, mapa: dict) -> list:
    """Las respuestas de la copia como lote de `responder` (las evidencias locales, por su id ya guardado)."""
    lote = []
    for r in c.respuestas or []:
        if r["pregunta"] not in preguntas or preguntas[r["pregunta"]].get("tipo") == "instruccion":
            continue
        valor = r.get("valor")
        if isinstance(valor, list):
            valor = [mapa.get(v, v) if isinstance(v, str) else v for v in valor]
        lote.append({"pregunta": r["pregunta"], "valor": valor, "na": r.get("na"), "comentario": r.get("comentario"),
                     "respondida_en": r.get("respondida_en"),
                     "clave_idempotencia": f"copia:{c.id[:8]}:{r['pregunta']}"[:80]})
    return lote


def aplicar(db: Session, usuario, copia_id: str) -> dict:
    """Quien hizo la copia, si vuelve a tener la auditoría en curso (p. ej. tras reasignársela), la aplica: las
    evidencias con fichero pasan a evidencias de la auditoría y las respuestas van por `ejecucion.responder` (lote
    idempotente; el servidor reevalúa)."""
    from app.services.auditorias import ejecucion
    c, a = _copia_visible(db, usuario, copia_id)
    _exigir_aplicable(db, usuario, c, a)
    preguntas = _preguntas(definicion(db, a))
    mapa = _pasar_evidencias(db, usuario, c, a, preguntas)
    lote = _lote_de_la_copia(c, preguntas, mapa)
    c.estado, c.resuelta_por, c.resuelta_en, c.resolucion = "aplicada", usuario.id, ahora(), None
    auditar(db, usuario, "APPLY_OFFLINE", "copia_sin_conexion", c.id, a.codigo,
            despues={"respuestas": len(lote), "evidencias": len(mapa)})
    db.flush()
    # `responder` hace commit de todo (evidencias, copia y respuestas) y devuelve la evaluación del servidor.
    r = ejecucion.responder(db, usuario, a.id, lote) if lote else None
    if r is None:
        db.commit()
    return {"copia": _ser_copia(db, c, a), "evaluacion": (r or {}).get("evaluacion")}


def descartar(db: Session, usuario, copia_id: str, motivo: Optional[str]) -> dict:
    """Quien la hizo o quien gestiona la da por resuelta sin aplicarla (con motivo). La copia y sus ficheros se
    conservan como registro (retención)."""
    c, a = _copia_visible(db, usuario, copia_id)
    if c.estado != "pendiente":
        raise error(409, "aud_copia_resuelta")
    motivo = (motivo or "").strip()
    if not motivo:
        raise error(422, "aud_motivo_obligatorio")
    c.estado, c.resuelta_por, c.resuelta_en, c.resolucion = "descartada", usuario.id, ahora(), motivo[:2000]
    auditar(db, usuario, "DISCARD_OFFLINE", "copia_sin_conexion", c.id, a.codigo if a else None,
            meta={"motivo": motivo[:2000]})
    db.commit()
    return _ser_copia(db, c, a)


# ── Configuración de la empresa (auditorias.administrar) ─────────────────────

CAMPOS_DE_CONFIGURACION = ("dias_copia_local", "dias_descarga", "borrar_local_al_salir", "ubicacion_permitida",
                           "fotos_max", "foto_max_kb", "video_max_kb")
#: Tope del vídeo (KB) que puede fijar la empresa (PENDIENTE 37).
VIDEO_MAX_KB = 512000


def ver_configuracion(db: Session, usuario) -> dict:
    return politica(db, org_de(usuario))


def guardar_configuracion(db: Session, usuario, datos: dict) -> dict:
    org = org_de(usuario)
    c = config_para_guardar(db, org)
    antes = politica(db, org)
    rangos = {"dias_copia_local": (DIAS_COPIA_MIN, DIAS_COPIA_MAX),
              "dias_descarga": (DIAS_DESCARGA_MIN, DIAS_DESCARGA_MAX), "fotos_max": (0, 100),
              "foto_max_kb": (0, 51200), "video_max_kb": (0, VIDEO_MAX_KB)}
    for k in CAMPOS_DE_CONFIGURACION:
        if k not in datos or datos[k] is None:
            continue
        if k in rangos:
            mn, mx = rangos[k]
            try:
                v = int(datos[k])
            except (TypeError, ValueError) as exc:
                raise error(422, "aud_campo_no_valido", campo=k) from exc
            if not mn <= v <= mx:
                raise error(422, "aud_campo_no_valido", campo=k)
            setattr(c, k, v)
        else:
            setattr(c, k, bool(datos[k]))
    c.updated_por = usuario.id
    db.flush()
    auditar(db, usuario, "UPDATE", "configuracion", c.id, "sin_conexion", antes=antes, despues=politica(db, org))
    db.commit()
    return politica(db, org)
