"""Cuestionario y respuestas de las evaluaciones sobre el motor de formularios común (Auditorías F7, 30-11-2026).

Docs: docs/AUDITORIAS.md §16 y docs/EVALUACIONES.md. Antes, `review_questions` (una tabla propia) y
`performance_reviews.answers_json`; desde la migración 242:

- el cuestionario de un ciclo es una plantilla del motor con el MISMO id que el ciclo
  (`uso = desempeno`). Mientras el ciclo está en borrador, sus preguntas son las del BORRADOR de
  la plantilla (se editan una a una, con el MISMO id que tenían en `review_questions`); al activar
  el ciclo, el borrador se publica y queda congelado con su huella (antes se «congelaba» porque el
  ciclo pasaba a solo lectura);
- las respuestas de cada evaluación son su envío (`frm_envios`, MISMO id que la evaluación), con la
  nota, el progreso y lo que falta según la evaluación común (`evaluar`).

`PreguntaDeCiclo` da a los demás ficheros del paquete la forma de siempre (`key`, `label`, `kind`,
`required`, `scale_min`, `scale_max`…), así que la agregación 360 y las rutas no cambian.

Cierre de F7 (01-12-2026, docs/AUDITORIAS.md §16.8):

- el cuestionario se edita entero con el constructor común (`EditorDeLista`/`EditorDePregunta`):
  `formulario` lo da y `guardar_formulario` lo escribe en el BORRADOR (mismos ids, ciclo en borrador;
  activo o cerrado = congelado, 400 `preguntas_solo_borrador` como siempre);
- los textos son por idioma (`textos`/`ayudas` del motor, es/en/zh y los que tenga la empresa); `label` y
  `hint` siguen siendo el texto en el idioma de la empresa, y las rutas de una en una no borran las
  traducciones al cambiar el texto;
- las listas leen respuestas y resultados en bloque (`respuestas_y_resultados`: una consulta de envíos y
  dos de definiciones para todas las versiones), sin N+1 por evaluación ni por ciclo.
"""
from __future__ import annotations

from typing import Iterable, Optional

import uuid
from sqlalchemy.orm import Session

from app.models.formularios import FrmPlantilla, FrmPregunta, FrmVersion
from app.services.formularios import adaptadores, modulos

#: Tipos del motor que admite el cuestionario de un ciclo (el constructor común solo ofrece estos) y la
#: clase del módulo que les corresponde (la escala, según su clase anterior o su máximo).
TIPOS_DEL_CICLO = {"escala": None, "si_no_na": "yes_no", "texto_corto": "text_short", "texto_largo": "text_long"}
CLASES_DE_ESCALA = ("rating_5", "rating_10", "scale_likert")

USO = "desempeno"
ORIGEN_FRM = "evaluacion_desempeno"
SECCION = "cuestionario"


class PreguntaDeCiclo:
    """Una pregunta del cuestionario de un ciclo con los nombres de siempre (`serialize_question`)."""

    __slots__ = ("id", "cycle_id", "organization_id", "key", "label", "hint", "kind", "order", "required", "scale_min", "scale_max",
                 "clave", "textos", "ayudas")

    def __init__(self, cycle_id: str, datos: dict, clave: str, textos: Optional[dict] = None,
                 ayudas: Optional[dict] = None, organization_id: Optional[str] = None):
        self.cycle_id = cycle_id
        self.organization_id = organization_id   # la de la fila del motor (la del ciclo)
        self.clave = clave                       # la del motor (la de las respuestas)
        self.textos = dict(textos or {})         # cierre de F7: el texto en cada idioma
        self.ayudas = dict(ayudas or {}) or None
        for k in ("id", "key", "label", "hint", "kind", "order", "required", "scale_min", "scale_max"):
            setattr(self, k, datos.get(k))


def _idioma(db: Session, ciclo) -> str:
    from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma
    return idioma(db, org_id=getattr(ciclo, "organization_id", None)) or IDIOMA_DE_RESPALDO


def plantilla(db: Session, ciclo, crear: bool = False, usuario_id: Optional[str] = None) -> Optional[FrmPlantilla]:
    p = db.get(FrmPlantilla, ciclo.id)
    if p is None and crear:
        p = modulos.plantilla_de_modulo(db, ciclo.organization_id, uso=USO, plantilla_id=ciclo.id,
                                        nombres={"es": ciclo.name}, usuario_id=usuario_id)
    return p


def version(db: Session, ciclo, *, para_editar: bool = False) -> Optional[FrmVersion]:
    """El borrador si lo hay (ciclo en borrador); si no, la vigente. `para_editar` crea el borrador."""
    p = plantilla(db, ciclo, crear=para_editar)
    if p is None:
        return None
    v = modulos.borrador(db, p)
    if v is None and para_editar:
        actual = modulos.vigente(db, p)
        v = modulos._nueva_version(db, p, None)
        if actual is not None:
            from app.services.formularios import esquema
            esquema.copiar(db, actual, v)
    return v or modulos.vigente(db, p)


_CAMPOS = ("clave", "orden", "tipo", "textos", "ayudas", "escala", "obligatoria", "extra")


def _de_datos(ciclo_id: str, filas: Iterable[dict], idioma: Optional[str] = None) -> list[PreguntaDeCiclo]:
    """Preguntas del motor (dicts con `id` y los campos de `_CAMPOS`) en la forma del módulo."""
    salida = []
    for d in filas:
        salida.append(PreguntaDeCiclo(ciclo_id, adaptadores.desempeno_desde_pregunta(d, idioma), d.get("clave"),
                                      d.get("textos"), d.get("ayudas"), d.get("organization_id")))
    salida.sort(key=lambda q: (q.order or 0, q.label or ""))
    return salida


def _de_filas(ciclo_id: str, filas: Iterable[FrmPregunta], idioma: Optional[str] = None) -> list[PreguntaDeCiclo]:
    datos = []
    for f in filas:
        d = {k: getattr(f, k) for k in _CAMPOS}
        d["id"] = f.id
        d["organization_id"] = f.organization_id
        datos.append(d)
    return _de_datos(ciclo_id, datos, idioma)


def preguntas(db: Session, ciclo) -> list[PreguntaDeCiclo]:
    v = version(db, ciclo)
    if v is None:
        return []
    filas = db.query(FrmPregunta).filter(FrmPregunta.organization_id == v.organization_id,
                                         FrmPregunta.version_id == v.id).all()
    return _de_filas(ciclo.id, filas, _idioma(db, ciclo))


def _version_de_lectura(db: Session, ciclo) -> Optional[FrmVersion]:
    """La versión que se lee (borrador o vigente) sin crear nada."""
    return version(db, ciclo) if ciclo is not None else None


def preguntas_por_ciclo(db: Session, ciclos: Iterable) -> dict:
    """{cycle_id: [PreguntaDeCiclo]} de varios ciclos: las preguntas de todas sus versiones en UNA consulta."""
    unicos = {}
    for c in ciclos or []:
        if c is not None and c.id not in unicos:
            unicos[c.id] = c
    versiones = {cid: _version_de_lectura(db, c) for cid, c in unicos.items()}
    ids = [v.id for v in versiones.values() if v is not None]
    filas_por_version: dict = {}
    if ids:
        for f in db.query(FrmPregunta).filter(FrmPregunta.version_id.in_(ids)).all():
            filas_por_version.setdefault(f.version_id, []).append(f)
    salida = {}
    for cid, c in unicos.items():
        v = versiones[cid]
        salida[cid] = _de_filas(cid, filas_por_version.get(v.id, []), _idioma(db, c)) if v is not None else []
    return salida


def pregunta_por_id(db: Session, org: Optional[str], pregunta_id: str):
    """(fila del motor, ciclo) de una pregunta de cuestionario de desempeño de la empresa, o (None, None)."""
    from app.models.performance import ReviewCycle
    fila = db.query(FrmPregunta).filter(FrmPregunta.id == pregunta_id, FrmPregunta.organization_id == org).first()
    if fila is None or not fila.version_id:
        return None, None
    v = db.get(FrmVersion, fila.version_id)
    p = db.get(FrmPlantilla, v.plantilla_id) if v is not None else None
    if p is None or p.uso != USO:
        return None, None
    ciclo = db.query(ReviewCycle).filter(ReviewCycle.id == p.id, ReviewCycle.organization_id == org).first()
    return (fila, ciclo) if ciclo is not None else (None, None)


def a_pregunta(fila: FrmPregunta, ciclo) -> PreguntaDeCiclo:
    from sqlalchemy.orm import object_session
    db = object_session(fila)
    return _de_filas(ciclo.id, [fila], _idioma(db, ciclo) if db is not None else None)[0]


def escribir_pregunta(db: Session, ciclo, datos: dict, fila: Optional[FrmPregunta] = None,
                      pregunta_id: Optional[str] = None) -> FrmPregunta:
    """Crea o pone al día una pregunta en el BORRADOR del ciclo con los campos de siempre."""
    v = version(db, ciclo, para_editar=True)
    s = modulos.seccion_unica(db, v, SECCION, dict(adaptadores.SECCIONES["desempeno"]))
    from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma
    lengua = idioma(db, org_id=ciclo.organization_id) or IDIOMA_DE_RESPALDO
    actual = adaptadores.desempeno_desde_pregunta(
        {k: getattr(fila, k) for k in ("clave", "orden", "tipo", "textos", "ayudas", "escala", "obligatoria",
                                       "extra")}, lengua) if fila is not None else {}
    nuevos = {**actual, **datos}
    usadas = {c for (c,) in db.query(FrmPregunta.clave).filter(FrmPregunta.organization_id == v.organization_id,
                                                               FrmPregunta.version_id == v.id)}
    if fila is not None:
        usadas.discard(fila.clave)
    p = adaptadores.desempeno_pregunta(nuevos, usadas, lengua)
    # Cierre de F7: los textos son por idioma. Si llegan (`textos`/`ayudas`, del constructor común) se guardan
    # tal cual; si llega solo `label`/`hint` (rutas de una en una), cambia el del idioma de la empresa y las
    # traducciones de los demás idiomas se conservan.
    textos_previos = dict(fila.textos or {}) if fila is not None else {}
    ayudas_previas = dict(fila.ayudas or {}) if fila is not None and fila.ayudas else {}
    if isinstance(datos.get("textos"), dict) and datos["textos"]:
        textos = dict(datos["textos"])
    else:
        textos = {**textos_previos, **(p["textos"] or {})}
    if "ayudas" in datos and (datos["ayudas"] is None or isinstance(datos["ayudas"], dict)):
        ayudas = dict(datos["ayudas"] or {}) or None
    elif "hint" in datos:
        ayudas = {k: v for k, v in ayudas_previas.items() if k != lengua}
        ayudas.update(p.get("ayudas") or {})
        ayudas = ayudas or None
    else:
        ayudas = ayudas_previas or p.get("ayudas")
    if fila is None:
        fila = FrmPregunta(organization_id=v.organization_id, version_id=v.id, seccion_id=s.id)
        if pregunta_id:
            fila.id = pregunta_id
        db.add(fila)
    fila.clave = p["clave"]
    fila.orden = int(p.get("orden") or 0)
    fila.tipo = p["tipo"]
    fila.textos = textos or {lengua: str(nuevos.get("label") or p["clave"])}
    fila.ayudas = ayudas
    fila.escala = p.get("escala")
    fila.obligatoria = bool(p.get("obligatoria"))
    fila.permite_na = False
    fila.peso = 1.0
    fila.critica = False
    fila.evidencia = "ninguna"
    fila.evidencia_solo_si_falla = True
    fila.extra = p.get("extra")
    db.flush()
    return fila


def activar(db: Session, ciclo, usuario_id: Optional[str] = None) -> None:
    """Al activar el ciclo, su cuestionario queda publicado y congelado."""
    p = plantilla(db, ciclo)
    if p is not None:
        modulos.publicar_borrador(db, p, usuario_id)


def formulario(db: Session, ciclo) -> dict:
    """El cuestionario del ciclo para el constructor común: `{version_id, version, estado, editable, definicion}`.
    Editable solo con el ciclo en borrador (activo o cerrado = congelado)."""
    from app.models.performance import ReviewCycleStatus
    v = version(db, ciclo)
    return {"version_id": v.id if v is not None else None, "version": v.numero if v is not None else None,
            "estado": v.estado if v is not None else None,
            "editable": getattr(ciclo, "status", None) == ReviewCycleStatus.draft,
            "idioma": _idioma(db, ciclo), "tipos": list(TIPOS_DEL_CICLO),
            "definicion": modulos.definicion(db, v)}


def _clase(p: dict, fila: Optional[FrmPregunta]) -> str:
    """La clase del módulo de una pregunta del constructor (la escala conserva la suya si ya era escala)."""
    tipo = p["tipo"]
    if tipo != "escala":
        return TIPOS_DEL_CICLO[tipo]
    anterior = ((fila.extra or {}) if fila is not None else {}).get("kind")
    if anterior in CLASES_DE_ESCALA:
        return anterior
    maximo = (p.get("escala") or {}).get("max")
    return "rating_10" if isinstance(maximo, (int, float)) and maximo > 5 else "rating_5"


def guardar_formulario(db: Session, ciclo, preguntas_: list, usuario_id: Optional[str] = None) -> None:
    """Escribe todo el cuestionario del ciclo desde el constructor común (en su borrador). Quien llama ha
    comprobado que el ciclo está en borrador. Las preguntas que traen `id` de una pregunta del borrador
    la conservan (mismo id: las respuestas ya dadas siguen casando); las que faltan se quitan."""
    from app.core.codigos_de_error import error
    from app.services.formularios import esquema
    if not isinstance(preguntas_, list):
        raise error(422, "frm_contenido_no_valido", motivo="preguntas", donde=SECCION)
    limpia = esquema.normalizar({"secciones": [{"clave": SECCION, "titulos": dict(adaptadores.SECCIONES["desempeno"]),
                                                "preguntas": preguntas_}]})["secciones"][0]["preguntas"]
    for p in limpia:
        if p["tipo"] not in TIPOS_DEL_CICLO:
            raise error(422, "frm_contenido_no_valido", motivo="tipo", donde=f"{SECCION}.{p['clave']}")
        if not p["textos"]:
            raise error(422, "frm_contenido_no_valido", motivo="textos", donde=f"{SECCION}.{p['clave']}")
    v = version(db, ciclo, para_editar=True)
    existentes = {f.id: f for f in db.query(FrmPregunta).filter(FrmPregunta.organization_id == v.organization_id,
                                                                FrmPregunta.version_id == v.id)}
    pedidas = [(orig.get("id") if isinstance(orig, dict) else None) for orig in preguntas_]
    # Quita las que ya no están y aparta las claves de las que siguen (dos preguntas pueden intercambiarlas).
    claves_previas = {}
    for fid, f in list(existentes.items()):
        if fid not in pedidas:
            db.delete(f)
            del existentes[fid]
        else:
            claves_previas[fid] = f.clave
            f.clave = f"z{uuid.uuid4().hex[:20]}"
    db.flush()
    lengua = _idioma(db, ciclo)
    for i, (p, fid) in enumerate(zip(limpia, pedidas, strict=False)):
        fila = existentes.get(fid) if fid else None
        extra = (fila.extra or {}) if fila is not None else {}
        # La clave del módulo (`key`, la de las respuestas de siempre): la de antes si la del motor no cambió.
        clave = extra.get("clave") if fila is not None and claves_previas.get(fid) == p["clave"] \
            and extra.get("clave") is not None else p["clave"]
        clase = _clase(p, fila)
        escala = p.get("escala") or {}
        datos = {"key": clave, "label": adaptadores.texto_unico(p["textos"], lengua),
                 "hint": adaptadores.texto_unico(p.get("ayudas"), lengua) or None, "kind": clase, "order": i,
                 "required": bool(p.get("obligatoria")),
                 "scale_min": escala.get("min") if clase in CLASES_DE_ESCALA else None,
                 "scale_max": escala.get("max") if clase in CLASES_DE_ESCALA else None,
                 "textos": p["textos"], "ayudas": p.get("ayudas")}
        escribir_pregunta(db, ciclo, datos, fila=fila, pregunta_id=None if fila is not None else str(uuid.uuid4()))
    db.flush()


# ── Respuestas ───────────────────────────────────────────────────────────────

def _definicion(db: Session, ciclo_id: str, cache: dict) -> dict:
    if ciclo_id not in cache:
        from app.models.performance import ReviewCycle
        c = db.get(ReviewCycle, ciclo_id)
        cache[ciclo_id] = modulos.definicion(db, version(db, c)) if c is not None else {"secciones": []}
    return cache[ciclo_id]


def respuestas_y_resultados(db: Session, evaluaciones: Iterable) -> dict:
    """{review_id: (answers, resultado)} de varias evaluaciones EN BLOQUE (cierre de F7, 01-12-2026): una
    consulta de envíos y dos para las definiciones de todas sus versiones (`modulos.definiciones`). El
    resultado que falta (envíos copiados por la migración 242) se calcula y se guarda, como
    `modulos.resultado`."""
    evaluaciones = [r for r in evaluaciones or [] if r is not None]
    if not evaluaciones:
        return {}
    envios = modulos.envios(db, ORIGEN_FRM, [r.id for r in evaluaciones])
    defs = modulos.definiciones(db, [e.version_id for e in envios.values() if e.version_id])
    cache: dict = {}
    salida = {}
    for r in evaluaciones:
        e = envios.get(r.id)
        if e is None:
            salida[r.id] = ({}, None)
            continue
        d = defs.get(e.version_id) if e.version_id else None
        respuestas = e.respuestas or {}
        answers = adaptadores.desempeno_desde_respuestas(d if d is not None else _definicion(db, r.cycle_id, cache),
                                                         respuestas)
        if e.resultado is None:
            e.resultado = adaptadores.resumen(modulos.evaluar_envio(d if d is not None else {"secciones": []},
                                                                    respuestas))
        salida[r.id] = (answers, e.resultado)
    return salida


def respuestas_por_evaluacion(db: Session, evaluaciones: Iterable) -> dict:
    """{review_id: answers} (forma de siempre) de varias evaluaciones, en bloque."""
    return {k: v[0] for k, v in respuestas_y_resultados(db, evaluaciones).items()}


def respuestas_de(db: Session, evaluacion) -> dict:
    return respuestas_por_evaluacion(db, [evaluacion]).get(evaluacion.id, {})


def resultado_de(db: Session, evaluacion) -> Optional[dict]:
    return modulos.resultado(db, modulos.envio(db, evaluacion.organization_id, ORIGEN_FRM, evaluacion.id))


def guardar_respuestas(db: Session, evaluacion, answers: dict, usuario_id: Optional[str] = None,
                       estado: Optional[str] = None):
    """Mezcla `answers` (forma de siempre) con lo guardado y lo evalúa con la evaluación común."""
    from app.models.performance import ReviewCycle
    ciclo = db.get(ReviewCycle, evaluacion.cycle_id)
    v = version(db, ciclo) if ciclo is not None else None
    d = modulos.definicion(db, v)
    actuales = respuestas_de(db, evaluacion)
    actuales.update(answers or {})
    return modulos.guardar_envio(db, evaluacion.organization_id, uso=USO, origen_tipo=ORIGEN_FRM,
                                 origen_id=evaluacion.id, version=v,
                                 respuestas=adaptadores.desempeno_respuestas(d, actuales), usuario_id=usuario_id,
                                 estado=estado, definicion_=d)
