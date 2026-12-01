"""Biblioteca de plantillas de la empresa: constructor, versiones, publicación, copia e intercambio (F1).

Docs: docs/AUDITORIAS.md §10. Todo por empresa (`organization_id` del usuario; una fila de otra
empresa da 404, como si no existiera) y todo lo que cambia queda en la auditoría encadenada
(recurso `auditorias`, entidad `plantilla`, `version` o `banco`).

Ciclo de una plantilla (proceso BPM `audit_template_publication`):
borrador (versión 1) → publicar (congelada con huella SHA-256; la versión vigente pasa a ser esa)
→ nueva versión desde la publicada (otro borrador; solo uno a la vez) → publicar … Las versiones
publicadas no se borran: hay auditorías que apuntan a ellas. Una plantilla que nunca se publicó se
puede borrar; si no, se retira (deja de ofrecerse) y se puede reactivar.

Segregación opcional (`aud_configuracion.disenador_no_publica`): quien creó o guardó el borrador no
lo publica (se mira el creador y la auditoría encadenada de la versión).
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.formularios import USOS, USOS_DE_MODULO, FrmPlantilla, FrmPregunta, FrmSeccion, FrmVersion
from app.services.auditorias.comun import auditar, org_de, propio
from app.services.formularios import biblioteca, esquema
from app.services.formularios.evaluar import evaluar as _evaluar

#: Formato del fichero de intercambio (exportar / importar).
FORMATO = "contecflow.formulario"
VERSION_FORMATO = 1


# ── Serialización ────────────────────────────────────────────────────────────

def _fecha(v) -> Optional[str]:
    return v.isoformat() if v is not None else None


def ser_version(v: FrmVersion) -> dict:
    return {"id": v.id, "plantilla_id": v.plantilla_id, "numero": v.numero, "estado": v.estado,
            "idiomas": v.idiomas or list(esquema.IDIOMAS), "huella": v.huella, "notas_cambio": v.notas_cambio,
            "publicada_por": v.publicada_por, "publicada_en": _fecha(v.publicada_en), "created_by": v.created_by,
            "created_at": _fecha(v.created_at)}


def ser_plantilla(p: FrmPlantilla, versiones: Optional[list] = None) -> dict:
    d = {"id": p.id, "clave": p.clave, "nombres": p.nombres, "descripciones": p.descripciones, "uso": p.uso,
         "familia": p.familia, "estado": p.estado, "version_vigente": p.version_vigente, "sembrada": p.sembrada,
         "editada": p.editada, "autor_id": p.autor_id, "created_at": _fecha(p.created_at),
         "updated_at": _fecha(p.updated_at)}
    if versiones is not None:
        d["versiones"] = [ser_version(v) for v in sorted(versiones, key=lambda v: -v.numero)]
        d["borrador"] = next((v.numero for v in versiones if v.estado == "borrador"), None)
    return d


# ── Lectura ──────────────────────────────────────────────────────────────────

def _versiones(db: Session, org: str, plantilla_id: str) -> list[FrmVersion]:
    return (db.query(FrmVersion).filter(FrmVersion.organization_id == org, FrmVersion.plantilla_id == plantilla_id)
            .order_by(FrmVersion.numero.desc()).all())


def asegurar_biblioteca(db: Session, org: str) -> None:
    """Una empresa creada después del arranque aún no tiene la biblioteca sembrada: se siembra al entrar."""
    from sqlalchemy.exc import IntegrityError

    def hay() -> bool:
        return db.query(FrmPlantilla.id).filter(FrmPlantilla.organization_id == org,
                                                FrmPlantilla.sembrada.is_(True)).first() is not None
    if hay():
        return
    # La pantalla pide varias cosas a la vez al abrirse: si otra petición ya sembró, se deshace
    # lo propio y se sigue (como `certificaciones.catalogo.asegurar_sembrado`).
    try:
        biblioteca.sembrar(db, org)
        db.commit()
    except IntegrityError:
        db.rollback()
        if not hay():
            raise


def listar(db: Session, usuario, *, uso: Optional[str] = None, estado: Optional[str] = None,
           origen: Optional[str] = None, q: Optional[str] = None) -> list[dict]:
    org = org_de(usuario)
    asegurar_biblioteca(db, org)
    query = db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == org)
    if uso:
        query = query.filter(FrmPlantilla.uso == uso)
    else:
        # F7: los formularios de otros módulos (PIR, desempeño, actas, públicos, Service Desk) los
        # mantiene su módulo; la biblioteca de Auditorías no los ofrece salvo que se pidan por uso.
        query = query.filter(FrmPlantilla.uso.notin_(USOS_DE_MODULO))
    if estado:
        query = query.filter(FrmPlantilla.estado == estado)
    if origen == "sembradas":
        query = query.filter(FrmPlantilla.sembrada.is_(True))
    elif origen == "empresa":
        query = query.filter(FrmPlantilla.sembrada.is_(False))
    filas = query.order_by(FrmPlantilla.clave).all()
    versiones: dict[str, list] = {}
    for v in db.query(FrmVersion).filter(FrmVersion.organization_id == org).all():
        versiones.setdefault(v.plantilla_id, []).append(v)
    salida = []
    texto = (q or "").strip().lower()
    for p in filas:
        if texto and texto not in p.clave.lower() and not any(texto in (n or "").lower()
                                                              for n in (p.nombres or {}).values()):
            continue
        d = ser_plantilla(p)
        vs = versiones.get(p.id, [])
        d["versiones"] = len(vs)
        d["borrador"] = next((v.numero for v in vs if v.estado == "borrador"), None)
        salida.append(d)
    return salida


def detalle(db: Session, usuario, plantilla_id: str) -> dict:
    p = propio(db, FrmPlantilla, plantilla_id, usuario, "plantilla")
    return ser_plantilla(p, _versiones(db, p.organization_id, p.id))


def version(db: Session, usuario, version_id: str) -> dict:
    """La versión con su contenido, su plantilla y la validación (para el constructor y la vista previa)."""
    v = propio(db, FrmVersion, version_id, usuario, "version")
    p = db.get(FrmPlantilla, v.plantilla_id)
    datos = esquema.contenido(db, v)
    problemas = esquema.validar(datos, v.idiomas, p.nombres)
    return {"version": ser_version(v), "plantilla": ser_plantilla(p), "contenido": {"secciones": datos["secciones"]},
            "problemas": problemas, "publicable": not esquema.errores(problemas),
            "intacta": esquema.intacta(db, v) if v.estado != "borrador" else None}


def diferencias(db: Session, usuario, a_id: str, b_id: str) -> dict:
    a = propio(db, FrmVersion, a_id, usuario, "version")
    b = propio(db, FrmVersion, b_id, usuario, "version")
    if a.plantilla_id != b.plantilla_id:
        raise error(422, "frm_versiones_de_otra_plantilla")
    return {"a": ser_version(a), "b": ser_version(b),
            **esquema.diferencias(esquema.contenido(db, a), esquema.contenido(db, b))}


def evaluar(db: Session, usuario, version_id: str, respuestas: Optional[dict], opciones: Optional[dict]) -> dict:
    """La misma evaluación que hace el navegador (vista previa), hecha por el servidor."""
    v = propio(db, FrmVersion, version_id, usuario, "version")
    return _evaluar({"secciones": esquema.contenido(db, v)["secciones"]}, respuestas or {}, opciones or {})


def catalogo(db: Session, usuario) -> dict:
    """Lo que el constructor necesita para ofrecer: tipos, evidencias, usos, familias, clasificaciones y niveles LPA."""
    from app.models.auditorias import CLASIFICACIONES, FAMILIAS, AudNivelLpa
    from app.models.formularios import EVIDENCIAS, TIPOS_DE_PREGUNTA
    from app.services.formularios.evaluar import COMBINADORES, OPERADORES, PUNTUABLES
    org = org_de(usuario)
    niveles = (db.query(AudNivelLpa).filter(AudNivelLpa.organization_id == org, AudNivelLpa.activo.is_(True))
               .order_by(AudNivelLpa.nivel).all())
    return {"tipos": list(TIPOS_DE_PREGUNTA), "puntuables": list(PUNTUABLES), "evidencias": list(EVIDENCIAS),
            "usos": list(USOS), "familias": list(FAMILIAS), "clasificaciones": list(CLASIFICACIONES),
            "operadores": list(OPERADORES), "combinadores": list(COMBINADORES), "idiomas": list(esquema.IDIOMAS),
            "niveles_lpa": [{"nivel": n.nivel, "nombres": n.nombres} for n in niveles]}


# ── Escritura ────────────────────────────────────────────────────────────────

def _nombres(v: Any, campo: str = "nombres") -> dict:
    textos = esquema._textos(v or {}, campo)
    if not textos.get("es"):
        raise error(422, "frm_nombre_obligatorio")
    if any(len(t) > 300 for t in textos.values()):
        raise error(422, "frm_contenido_no_valido", motivo="texto", donde=campo)
    return textos


def _clave_libre(db: Session, org: str, clave: Any) -> str:
    if not isinstance(clave, str) or not esquema.CLAVE.match(clave):
        raise error(422, "frm_contenido_no_valido", motivo="clave", donde="plantilla")
    if db.query(FrmPlantilla.id).filter(FrmPlantilla.organization_id == org, FrmPlantilla.clave == clave).first():
        raise error(409, "frm_clave_repetida", clave=clave)
    return clave


def _idiomas(v: Any) -> list:
    if v is None:
        return list(esquema.IDIOMAS)
    if not isinstance(v, list) or not v or len(v) > esquema.LIMITES["idiomas"]:
        raise error(422, "frm_contenido_no_valido", motivo="idiomas", donde="version")
    salida = []
    for i in v:
        if not isinstance(i, str) or not esquema._IDIOMA.match(i):
            raise error(422, "frm_contenido_no_valido", motivo="idioma", donde="version")
        if i not in salida:
            salida.append(i)
    if "es" not in salida:
        salida.insert(0, "es")
    return salida


def _uso_y_familia(datos: dict, p: Optional[FrmPlantilla] = None) -> tuple:
    from app.models.auditorias import FAMILIAS
    uso = datos.get("uso", p.uso if p else "auditoria") or "auditoria"
    if uso not in USOS:
        raise error(422, "frm_contenido_no_valido", motivo="uso", donde="plantilla")
    familia = datos.get("familia", p.familia if p else None) or None
    if familia is not None and familia not in FAMILIAS:
        raise error(422, "frm_contenido_no_valido", motivo="familia", donde="plantilla")
    return uso, familia


def _comprobar_documentos(db: Session, org: str, datos: dict) -> None:
    """La imagen del estándar tiene que ser un documento de la empresa."""
    from app.models.documents import Document
    ids = {p.get("imagen_document_id") for s in datos.get("secciones") or [] for p in s.get("preguntas") or []
           if p.get("imagen_document_id")}
    for doc_id in ids:
        d = db.get(Document, doc_id)
        # D-27: ni de otra empresa ni propiedad de un módulo (un adjunto de chat no es una imagen del gestor).
        if d is None or getattr(d, "organization_id", None) != org or getattr(d, "modulo", None):
            raise error(404, "no_encontrado", que="documento")


def _resumen(datos: dict) -> dict:
    secciones = datos.get("secciones") or []
    return {"secciones": len(secciones), "preguntas": sum(len(s.get("preguntas") or []) for s in secciones),
            "huella": esquema.huella({"s": secciones})}


def _tocada(p: FrmPlantilla) -> None:
    """Lo sembrado que la empresa toca deja de ponerse al día con la semilla."""
    if p.sembrada:
        p.editada = True


def _nueva_plantilla(db: Session, usuario, org: str, *, clave: str, nombres: dict, descripciones: Optional[dict],
                     uso: str, familia: Optional[str], idiomas: list, contenido: Optional[dict],
                     notas: Optional[str] = None) -> tuple[FrmPlantilla, FrmVersion]:
    p = FrmPlantilla(organization_id=org, clave=clave, nombres=nombres, descripciones=descripciones, uso=uso,
                     familia=familia, estado="borrador", sembrada=False, editada=False, autor_id=usuario.id)
    db.add(p)
    db.flush()
    v = FrmVersion(organization_id=org, plantilla_id=p.id, numero=1, estado="borrador", idiomas=idiomas,
                   notas_cambio=notas, created_by=usuario.id)
    db.add(v)
    db.flush()
    if contenido:
        _comprobar_documentos(db, org, contenido)
        esquema.guardar(db, v, contenido)
    return p, v


def crear(db: Session, usuario, datos: dict) -> dict:
    org = org_de(usuario)
    clave = _clave_libre(db, org, datos.get("clave"))
    uso, familia = _uso_y_familia(datos)
    contenido = esquema.normalizar(datos["contenido"]) if datos.get("contenido") else None
    p, v = _nueva_plantilla(db, usuario, org, clave=clave, nombres=_nombres(datos.get("nombres")),
                            descripciones=esquema._textos(datos.get("descripciones"), "descripciones", opcional=True),
                            uso=uso, familia=familia, idiomas=_idiomas(datos.get("idiomas")), contenido=contenido)
    auditar(db, usuario, "CREATE", "plantilla", p.id, p.clave, despues={"uso": uso, "familia": familia,
                                                                         **_resumen(contenido or {})})
    db.commit()
    return detalle(db, usuario, p.id)


def editar(db: Session, usuario, plantilla_id: str, datos: dict) -> dict:
    p = propio(db, FrmPlantilla, plantilla_id, usuario, "plantilla")
    antes = {"nombres": p.nombres, "descripciones": p.descripciones, "familia": p.familia, "uso": p.uso}
    if "nombres" in datos and datos["nombres"] is not None:
        p.nombres = _nombres(datos["nombres"])
    if "descripciones" in datos:
        p.descripciones = esquema._textos(datos["descripciones"], "descripciones", opcional=True)
    if "familia" in datos or "uso" in datos:
        uso, familia = _uso_y_familia(datos, p)
        if uso != p.uso and p.version_vigente is not None:
            raise error(409, "frm_uso_fijo")
        p.uso, p.familia = uso, familia
    _tocada(p)
    auditar(db, usuario, "UPDATE", "plantilla", p.id, p.clave, antes=antes,
            despues={"nombres": p.nombres, "descripciones": p.descripciones, "familia": p.familia, "uso": p.uso})
    db.commit()
    return detalle(db, usuario, p.id)


def _borrar_version(db: Session, v: FrmVersion) -> None:
    for fila in db.query(FrmPregunta).filter(FrmPregunta.organization_id == v.organization_id,
                                             FrmPregunta.version_id == v.id).all():
        db.delete(fila)
    db.flush()
    for fila in db.query(FrmSeccion).filter(FrmSeccion.organization_id == v.organization_id,
                                            FrmSeccion.version_id == v.id).all():
        db.delete(fila)
    db.flush()
    db.delete(v)
    db.flush()


def borrar(db: Session, usuario, plantilla_id: str) -> None:
    """Solo una plantilla que nunca se publicó (si no, se retira: hay auditorías que apuntan a sus versiones)."""
    p = propio(db, FrmPlantilla, plantilla_id, usuario, "plantilla")
    versiones = _versiones(db, p.organization_id, p.id)
    if p.sembrada or any(v.estado != "borrador" for v in versiones):
        raise error(409, "frm_plantilla_publicada")
    for v in versiones:
        _borrar_version(db, v)
    auditar(db, usuario, "DELETE", "plantilla", p.id, p.clave, antes={"nombres": p.nombres, "versiones": len(versiones)})
    db.delete(p)
    db.commit()


def retirar(db: Session, usuario, plantilla_id: str, retirada: bool = True) -> dict:
    p = propio(db, FrmPlantilla, plantilla_id, usuario, "plantilla")
    antes = p.estado
    if retirada:
        p.estado = "retirada"
    else:
        p.estado = "publicada" if p.version_vigente is not None else "borrador"
    _tocada(p)
    auditar(db, usuario, "UPDATE", "plantilla", p.id, p.clave, antes={"estado": antes}, despues={"estado": p.estado},
            meta={"accion": "retirar" if retirada else "reactivar"})
    db.commit()
    return detalle(db, usuario, p.id)


def guardar_version(db: Session, usuario, version_id: str, datos: dict) -> dict:
    """Guarda el contenido del BORRADOR (lo que manda el constructor; la validación completa, al publicar)."""
    v = propio(db, FrmVersion, version_id, usuario, "version")
    esquema.exigir_editable(v)
    p = db.get(FrmPlantilla, v.plantilla_id)
    antes = _resumen(esquema.contenido(db, v))
    contenido = esquema.normalizar({"secciones": datos.get("secciones") or []})
    _comprobar_documentos(db, v.organization_id, contenido)
    esquema.guardar(db, v, contenido)
    if "idiomas" in datos and datos["idiomas"] is not None:
        v.idiomas = _idiomas(datos["idiomas"])
    if "notas_cambio" in datos:
        notas = datos.get("notas_cambio")
        v.notas_cambio = notas[:2000] if isinstance(notas, str) else None
    _tocada(p)
    auditar(db, usuario, "UPDATE", "version", v.id, f"{p.clave} v{v.numero}", antes=antes,
            despues=_resumen(contenido), meta={"plantilla_id": p.id})
    db.commit()
    return version(db, usuario, v.id)


def nueva_version(db: Session, usuario, plantilla_id: str, desde_id: Optional[str] = None) -> dict:
    """Otro borrador copiado de la versión pedida (por defecto, la vigente o la última)."""
    p = propio(db, FrmPlantilla, plantilla_id, usuario, "plantilla")
    versiones = _versiones(db, p.organization_id, p.id)
    borrador = next((x for x in versiones if x.estado == "borrador"), None)
    if borrador is not None:
        raise error(409, "frm_hay_borrador", numero=borrador.numero)
    if desde_id:
        origen = next((x for x in versiones if x.id == desde_id), None)
        if origen is None:
            raise error(404, "no_encontrado", que="aud_version")
    else:
        origen = next((x for x in versiones if x.numero == p.version_vigente), None) or (versiones[0] if versiones
                                                                                       else None)
    numero = (max((x.numero for x in versiones), default=0)) + 1
    v = FrmVersion(organization_id=p.organization_id, plantilla_id=p.id, numero=numero, estado="borrador",
                   idiomas=list(origen.idiomas or esquema.IDIOMAS) if origen else list(esquema.IDIOMAS),
                   created_by=usuario.id)
    db.add(v)
    db.flush()
    if origen is not None:
        esquema.copiar(db, origen, v)
    _tocada(p)
    auditar(db, usuario, "CREATE", "version", v.id, f"{p.clave} v{numero}",
            despues={"numero": numero, "desde": origen.numero if origen else None}, meta={"plantilla_id": p.id})
    db.commit()
    return version(db, usuario, v.id)


def descartar(db: Session, usuario, version_id: str) -> None:
    """Borra un borrador (no la única versión de la plantilla: entonces se borra la plantilla)."""
    v = propio(db, FrmVersion, version_id, usuario, "version")
    esquema.exigir_editable(v)
    p = db.get(FrmPlantilla, v.plantilla_id)
    if db.query(func.count(FrmVersion.id)).filter(FrmVersion.organization_id == v.organization_id,
                                                  FrmVersion.plantilla_id == p.id).scalar() <= 1:
        raise error(409, "frm_unica_version")
    auditar(db, usuario, "DELETE", "version", v.id, f"{p.clave} v{v.numero}", antes=_resumen(esquema.contenido(db, v)),
            meta={"plantilla_id": p.id})
    _borrar_version(db, v)
    db.commit()


def _disenadores(db: Session, v: FrmVersion) -> set:
    """Quién creó o guardó el borrador (creador y auditoría encadenada de la versión)."""
    from app.models.enterprise import AuditLog
    from app.services.auditorias.comun import RECURSO
    ids = {v.created_by} if v.created_by else set()
    filas = (db.query(AuditLog.user_id).filter(AuditLog.organization_id == v.organization_id,
                                               AuditLog.resource == RECURSO, AuditLog.resource_id == v.id,
                                               AuditLog.action.in_(("CREATE", "UPDATE", "TRANSLATE"))).all())
    return ids | {u for (u,) in filas if u}


def publicar(db: Session, usuario, version_id: str, notas: Optional[str] = None) -> dict:
    """Valida, congela con huella y pasa a ser la versión vigente."""
    from app.services.auditorias.datos import config
    v = propio(db, FrmVersion, version_id, usuario, "version")
    esquema.exigir_editable(v)
    p = db.get(FrmPlantilla, v.plantilla_id)
    datos = esquema.contenido(db, v)
    malos = esquema.errores(esquema.validar(datos, v.idiomas, p.nombres))
    if malos:
        raise error(422, "frm_no_valida", n=len(malos))
    if config(db, v.organization_id).disenador_no_publica:
        # F2: la regla `auditorias.disenar` ↔ `auditorias.publicar` de `grc_sod_rules` registra la infracción.
        from app.services.auditorias.comun import exigir_segregacion
        exigir_segregacion(db, usuario, _disenadores(db, v), "disenar", "publicar", "version", v.id)
    if isinstance(notas, str) and notas.strip():
        v.notas_cambio = notas.strip()[:2000]
    anterior = p.version_vigente
    huella = esquema.publicar(db, v, usuario.id)
    p.version_vigente = v.numero
    p.estado = "publicada"
    _tocada(p)
    auditar(db, usuario, "PUBLISH", "version", v.id, f"{p.clave} v{v.numero}",
            antes={"version_vigente": anterior}, despues={"version_vigente": v.numero, "huella": huella},
            meta={"plantilla_id": p.id, **_resumen(datos)})
    db.commit()
    return version(db, usuario, v.id)


def duplicar(db: Session, usuario, plantilla_id: str, datos: dict) -> dict:
    """Plantilla nueva (borrador, versión 1) con el contenido de la vigente o de la versión pedida."""
    p = propio(db, FrmPlantilla, plantilla_id, usuario, "plantilla")
    org = p.organization_id
    clave = _clave_libre(db, org, datos.get("clave"))
    versiones = _versiones(db, org, p.id)
    origen = (next((x for x in versiones if x.id == datos.get("version_id")), None) if datos.get("version_id")
              else next((x for x in versiones if x.numero == p.version_vigente), None)) or (versiones[0] if versiones
                                                                                          else None)
    nueva, v = _nueva_plantilla(
        db, usuario, org, clave=clave, nombres=_nombres(datos.get("nombres") or p.nombres),
        descripciones=p.descripciones, uso=p.uso, familia=p.familia,
        idiomas=list(origen.idiomas or esquema.IDIOMAS) if origen else list(esquema.IDIOMAS), contenido=None)
    if origen is not None:
        esquema.copiar(db, origen, v)
    auditar(db, usuario, "CREATE", "plantilla", nueva.id, nueva.clave,
            despues={"duplicada_de": p.clave, "version": origen.numero if origen else None})
    db.commit()
    return detalle(db, usuario, nueva.id)


# ── Intercambio (JSON) ───────────────────────────────────────────────────────

def exportar(db: Session, usuario, plantilla_id: str, version_id: Optional[str] = None) -> dict:
    """Fichero JSON con la cabecera y el contenido (mismo formato que las semillas; sin ids)."""
    p = propio(db, FrmPlantilla, plantilla_id, usuario, "plantilla")
    versiones = _versiones(db, p.organization_id, p.id)
    v = (next((x for x in versiones if x.id == version_id), None) if version_id
         else next((x for x in versiones if x.numero == p.version_vigente), None)) or (versiones[0] if versiones
                                                                                      else None)
    if v is None:
        raise error(404, "no_encontrado", que="aud_version")
    datos = esquema.contenido(db, v)
    salida = {"formato": FORMATO, "version_formato": VERSION_FORMATO, "clave": p.clave, "uso": p.uso,
              "familia": p.familia, "nombres": p.nombres, "descripciones": p.descripciones,
              "idiomas": v.idiomas or list(esquema.IDIOMAS), "version": v.numero, "estado": v.estado,
              "huella": v.huella, "secciones": esquema.exportable(datos)}
    auditar(db, usuario, "EXPORT", "plantilla", p.id, p.clave, meta={"version": v.numero})
    db.commit()
    return {k: val for k, val in salida.items() if val is not None}


def importar(db: Session, usuario, datos: Any, clave: Optional[str] = None) -> dict:
    """Plantilla nueva (borrador) desde un fichero exportado o con el formato de las semillas."""
    org = org_de(usuario)
    if not isinstance(datos, dict) or not isinstance(datos.get("secciones"), list):
        raise error(422, "frm_importacion_no_valida")
    if datos.get("formato") not in (None, FORMATO) or datos.get("version_formato", VERSION_FORMATO) != VERSION_FORMATO:
        raise error(422, "frm_importacion_no_valida")
    clave = _clave_libre(db, org, clave or datos.get("clave"))
    uso, familia = _uso_y_familia(datos)
    contenido = esquema.normalizar({"secciones": datos["secciones"]})
    p, v = _nueva_plantilla(db, usuario, org, clave=clave, nombres=_nombres(datos.get("nombres")),
                            descripciones=esquema._textos(datos.get("descripciones"), "descripciones", opcional=True),
                            uso=uso, familia=familia, idiomas=_idiomas(datos.get("idiomas")), contenido=contenido)
    auditar(db, usuario, "CREATE", "plantilla", p.id, p.clave,
            despues={"importada": True, "clave_original": datos.get("clave"), "huella_original": datos.get("huella"),
                     **_resumen(contenido)})
    db.commit()
    return detalle(db, usuario, p.id)
