"""Versiones de formulario: contenido, huella, congelado, validación, guardado, copia y diferencias.

F0 (migración 225): `contenido`, `huella`, `publicar`, `exigir_editable`, `intacta`.
F1 (30-11-2026, docs/AUDITORIAS.md §10):

- `normalizar(datos)`: lo que llega del constructor o de un fichero importado, limpio y con
  forma fija (rechaza con 422 `frm_contenido_no_valido` solo lo que no se puede guardar:
  claves mal formadas o repetidas, tipos o evidencias desconocidos, tamaños fuera de límite).
- `validar(definicion, idiomas, nombres)`: la validación completa que se exige para publicar
  (textos en cada idioma de la versión, opciones, escala, tolerancias, pesos, muestras, niveles
  LPA, clasificación, lógica bien formada, que apunte a preguntas que existen y SIN ciclos).
  Devuelve la lista de problemas (`nivel` `error` o `aviso`); no lanza.
- `guardar(db, version, datos)`: escribe el contenido en un BORRADOR conservando las filas por
  clave (la clave es estable entre versiones; las respuestas apuntan a la clave).
- `copiar(db, origen, destino)`: la copia de una versión en otra (nueva versión, duplicar).
- `diferencias(a, b)`: qué secciones y preguntas se añadieron, quitaron o cambiaron (y qué campos).

Una versión publicada es INMUTABLE: su contenido tiene una huella SHA-256 que se guarda al
publicar; las ejecuciones apuntan a la versión con la que se hicieron. Además de
`exigir_editable` en cada escritura del servicio, `app/db/formularios_congelados.py` lo impide
en `before_flush` venga de donde venga el cambio.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.formularios import EVIDENCIAS, TIPOS_DE_PREGUNTA, FrmPregunta, FrmSeccion, FrmVersion
from app.services.formularios.evaluar import COMBINADORES, OPERADORES, PUNTUABLES, es_numero

#: Campos de una pregunta que forman parte del contenido (y de la huella).
CAMPOS_PREGUNTA = (
    "clave", "orden", "tipo", "textos", "ayudas", "imagen_document_id", "opciones", "escala", "unidad",
    "tolerancia_min", "tolerancia_max", "obligatoria", "critica", "peso", "puntos_max", "permite_na", "evidencia",
    "evidencia_solo_si_falla", "visible_si", "obligatoria_si", "clasificacion_hallazgo", "control_clave_comun",
    "niveles_lpa", "etiquetas_riesgo", "muestras", "extra",
)
CAMPOS_SECCION = ("clave", "orden", "titulos", "descripciones", "peso", "visible_si")

#: Idiomas obligatorios de la interfaz del operador; el formulario puede llevar más (portal, F5).
IDIOMAS = ("es", "en", "zh")
CLAVE = re.compile(r"^[a-z][a-z0-9_]{0,79}$")
_IDIOMA = re.compile(r"^[a-z]{2}(-[A-Z]{2})?$")
#: Límites de lo que se guarda (no son reglas de negocio: evitan contenidos desmesurados).
LIMITES = {"secciones": 100, "preguntas": 1000, "opciones": 50, "texto": 4000, "idiomas": 10,
           "profundidad": 8, "reglas": 50, "etiquetas": 20, "muestras": 100, "peso": 1000}
#: Alias del formato de las semillas y de la exportación (`app/data/auditorias/plantillas/*.yaml`).
ALIAS = {"clasificacion": "clasificacion_hallazgo", "control": "control_clave_comun"}


# ── F0: contenido, huella y congelado ────────────────────────────────────────

def contenido(db: Session, version: FrmVersion) -> dict:
    """El contenido de una versión, ordenado y estable (lo que se firma con la huella)."""
    return contenidos(db, [version])[version.id]


def contenidos(db: Session, versiones: list[FrmVersion]) -> dict[str, dict]:
    """`contenido` de varias versiones de una empresa con dos consultas (10-12-2026: la siembra de la biblioteca
    publicaba sus plantillas con dos consultas por versión). {version_id: contenido}."""
    if not versiones:
        return {}
    org, ids = versiones[0].organization_id, [v.id for v in versiones]
    secciones = (db.query(FrmSeccion).filter(FrmSeccion.organization_id == org, FrmSeccion.version_id.in_(ids))
                 .order_by(FrmSeccion.orden, FrmSeccion.clave).all())
    preguntas = (db.query(FrmPregunta).filter(FrmPregunta.organization_id == org, FrmPregunta.version_id.in_(ids))
                 .order_by(FrmPregunta.orden, FrmPregunta.clave).all())
    por_seccion: dict[tuple, list] = {}
    for p in preguntas:
        # F7: `extra` solo cuando lo hay, para que la huella de las versiones publicadas antes no cambie.
        por_seccion.setdefault((p.version_id, p.seccion_id), []).append(
            {k: getattr(p, k) for k in CAMPOS_PREGUNTA if k != "extra" or getattr(p, "extra", None) is not None})
    por_version: dict[str, list] = {i: [] for i in ids}
    for s in secciones:
        por_version[s.version_id].append({**{k: getattr(s, k) for k in CAMPOS_SECCION},
                                          "preguntas": por_seccion.get((s.version_id, s.id), [])})
    return {i: {"secciones": por_version[i], "sin_seccion": por_seccion.get((i, None), [])} for i in ids}


def huella(datos: dict) -> str:
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def exigir_editable(version: FrmVersion) -> None:
    """Una versión publicada o retirada no se toca (se copia a borrador)."""
    if version.estado != "borrador":
        raise error(409, "frm_version_congelada", numero=version.numero)


def publicar(db: Session, version: FrmVersion, usuario_id: Optional[str] = None) -> str:
    """Congela la versión: huella del contenido, estado `publicada`, quién y cuándo. Devuelve la huella."""
    return publicar_varias(db, [version], usuario_id)[0]


def publicar_varias(db: Session, versiones: list[FrmVersion], usuario_id: Optional[str] = None) -> list[str]:
    """`publicar` de varias versiones de una empresa con las mismas dos consultas (`contenidos`). Sus huellas."""
    for v in versiones:
        exigir_editable(v)
    db.flush()
    por_id = contenidos(db, versiones)
    ahora = datetime.now(timezone.utc)
    for v in versiones:
        v.huella = huella(por_id[v.id])
        v.estado = "publicada"
        v.publicada_por = usuario_id
        v.publicada_en = ahora
    return [v.huella for v in versiones]


def intacta(db: Session, version: FrmVersion) -> bool:
    """La versión publicada sigue siendo la que se firmó (nadie ha tocado sus filas)."""
    return version.huella is not None and huella(contenido(db, version)) == version.huella


# ── F1: normalizar lo que llega ──────────────────────────────────────────────

def _mal(motivo: str, donde: str = "") -> Exception:
    return error(422, "frm_contenido_no_valido", motivo=motivo, donde=donde)


def _textos_limpios(v: dict, donde: str) -> dict:
    """Recorre `{idioma: texto}`: idioma con forma válida, texto acotado y recortado (vacíos y None fuera)."""
    salida = {}
    for idioma, texto in v.items():
        if not isinstance(idioma, str) or not _IDIOMA.match(idioma):
            raise _mal("idioma", donde)
        if texto is None:
            continue
        if not isinstance(texto, str) or len(texto) > LIMITES["texto"]:
            raise _mal("texto", donde)
        if texto.strip():
            salida[idioma] = texto.strip()
    return salida


def _textos(v: Any, donde: str, *, opcional: bool = False) -> Optional[dict]:
    """`{idioma: texto}` limpio (idiomas `xx` o `xx-YY`, textos recortados; vacíos fuera)."""
    if v is None and opcional:
        return None
    if isinstance(v, str):
        v = {"es": v}
    if not isinstance(v, dict):
        raise _mal("textos", donde)
    if len(v) > LIMITES["idiomas"]:
        raise _mal("idiomas", donde)
    salida = _textos_limpios(v, donde)
    if opcional and not salida:
        return None
    return salida


def _numero(v: Any, donde: str, campo: str) -> Optional[float]:
    if v is None or v == "":
        return None
    if not es_numero(v):
        raise _mal(campo, donde)
    return v


def _condicion(v: Any, donde: str) -> Optional[dict]:
    if v is None or v == {}:
        return None
    if not isinstance(v, dict):
        raise _mal("condicion", donde)
    if len(json.dumps(v, default=str)) > LIMITES["texto"]:
        raise _mal("condicion", donde)
    return v


def _clave(v: Any, donde: str) -> str:
    if not isinstance(v, str) or not CLAVE.match(v):
        raise _mal("clave", donde)
    return v


def _opciones(v: Any, donde: str) -> Optional[list]:
    if v is None:
        return None
    if not isinstance(v, list) or len(v) > LIMITES["opciones"]:
        raise _mal("opciones", donde)
    salida = []
    for o in v:
        if not isinstance(o, dict):
            raise _mal("opciones", donde)
        fila: dict = {"clave": o.get("clave"), "textos": _textos(o.get("textos") or {}, donde)}
        if not isinstance(fila["clave"], str) or not CLAVE.match(fila["clave"]):
            raise _mal("opcion_clave", donde)
        puntos = _numero(o.get("puntos"), donde, "puntos")
        if puntos is not None:
            fila["puntos"] = puntos
        if o.get("falla") is True:
            fila["falla"] = True
        salida.append(fila)
    return salida


def _escala(p: dict, donde: str) -> Optional[dict]:
    """La escala (`min`, `max`, `paso` numéricos; los ausentes fuera)."""
    escala = p.get("escala")
    if escala is None:
        return None
    if not isinstance(escala, dict):
        raise _mal("escala", donde)
    return {k: _numero(escala.get(k), donde, "escala") for k in ("min", "max", "paso")
            if escala.get(k) is not None}


def _texto_corto_no_valido(valor: Any, largo: int) -> bool:
    return valor is not None and (not isinstance(valor, str) or len(valor) > largo)


def _comprobar_limites(p: dict, donde: str) -> None:
    """Forma y tamaño de los campos sueltos de una pregunta (niveles, etiquetas, unidad, textos cortos…)."""
    niveles = p.get("niveles_lpa")
    if niveles is not None and (not isinstance(niveles, list) or len(niveles) > 20):
        raise _mal("niveles_lpa", donde)
    etiquetas = p.get("etiquetas_riesgo")
    if etiquetas is not None and (not isinstance(etiquetas, list) or len(etiquetas) > LIMITES["etiquetas"]
                                  or not all(isinstance(e, str) and len(e) <= 60 for e in etiquetas)):
        raise _mal("etiquetas_riesgo", donde)
    if _texto_corto_no_valido(p.get("unidad"), 20):
        raise _mal("unidad", donde)
    for campo, largo in (("clasificacion_hallazgo", 30), ("control_clave_comun", 80), ("imagen_document_id", 36)):
        if _texto_corto_no_valido(p.get(campo), largo):
            raise _mal(campo, donde)
    muestras = p.get("muestras")
    if muestras is not None and (not isinstance(muestras, int) or isinstance(muestras, bool)):
        raise _mal("muestras", donde)
    extra = p.get("extra")
    if extra is not None and (not isinstance(extra, dict)
                              or len(json.dumps(extra, ensure_ascii=False, default=str)) > LIMITES["texto"]):
        raise _mal("extra", donde)


def _pregunta(p: Any, donde: str) -> dict:
    if not isinstance(p, dict):
        raise _mal("pregunta", donde)
    p = {ALIAS.get(k, k): v for k, v in p.items()}
    clave = _clave(p.get("clave"), donde)
    donde = f"{donde}.{clave}"
    tipo = p.get("tipo")
    if tipo not in TIPOS_DE_PREGUNTA:
        raise _mal("tipo", donde)
    evidencia = p.get("evidencia") or "ninguna"
    if evidencia not in EVIDENCIAS:
        raise _mal("evidencia", donde)
    escala = _escala(p, donde)
    _comprobar_limites(p, donde)
    instruccion = tipo == "instruccion"
    return {
        "clave": clave, "tipo": tipo, "textos": _textos(p.get("textos") or {}, donde),
        "ayudas": _textos(p.get("ayudas"), donde, opcional=True),
        "imagen_document_id": p.get("imagen_document_id") or None,
        "opciones": _opciones(p.get("opciones"), donde) if tipo in ("opcion_unica", "opcion_multiple") else None,
        "escala": escala if tipo == "escala" else None,
        "unidad": p.get("unidad") or None,
        "tolerancia_min": _numero(p.get("tolerancia_min"), donde, "tolerancia_min"),
        "tolerancia_max": _numero(p.get("tolerancia_max"), donde, "tolerancia_max"),
        "obligatoria": False if instruccion else p.get("obligatoria") is not False,
        "critica": False if instruccion else p.get("critica") is True,
        "peso": 1.0 if p.get("peso") is None else _numero(p.get("peso"), donde, "peso"),
        "puntos_max": _numero(p.get("puntos_max"), donde, "puntos_max"),
        "permite_na": p.get("permite_na") is not False,
        "evidencia": evidencia,
        "evidencia_solo_si_falla": p.get("evidencia_solo_si_falla") is not False,
        "visible_si": _condicion(p.get("visible_si"), donde),
        "obligatoria_si": _condicion(p.get("obligatoria_si"), donde),
        "clasificacion_hallazgo": p.get("clasificacion_hallazgo") or None,
        "control_clave_comun": p.get("control_clave_comun") or None,
        "niveles_lpa": p.get("niveles_lpa") or None,
        "etiquetas_riesgo": p.get("etiquetas_riesgo") or None,
        "muestras": p.get("muestras") if tipo == "muestreo" else None,
        "extra": p.get("extra") or None,
    }


def normalizar(datos: Any) -> dict:
    """`{"secciones": [{clave, titulos, descripciones, peso, visible_si, preguntas: [...]}]}` limpio."""
    if not isinstance(datos, dict):
        raise _mal("contenido")
    secciones = datos.get("secciones") or []
    if not isinstance(secciones, list) or len(secciones) > LIMITES["secciones"]:
        raise _mal("secciones")
    vistas_s: set = set()
    vistas_p: set = set()
    salida = []
    total = 0
    for s in secciones:
        if not isinstance(s, dict):
            raise _mal("seccion")
        clave = _clave(s.get("clave"), "seccion")
        if clave in vistas_s:
            raise _mal("seccion_repetida", clave)
        vistas_s.add(clave)
        preguntas = s.get("preguntas") or []
        if not isinstance(preguntas, list):
            raise _mal("preguntas", clave)
        filas = []
        for p in preguntas:
            fila = _pregunta(p, clave)
            if fila["clave"] in vistas_p:
                raise _mal("pregunta_repetida", f"{clave}.{fila['clave']}")
            vistas_p.add(fila["clave"])
            filas.append(fila)
        total += len(filas)
        if total > LIMITES["preguntas"]:
            raise _mal("preguntas")
        salida.append({"clave": clave, "titulos": _textos(s.get("titulos") or {}, clave),
                       "descripciones": _textos(s.get("descripciones"), clave, opcional=True),
                       "peso": 1.0 if s.get("peso") is None else _numero(s.get("peso"), clave, "peso"),
                       "visible_si": _condicion(s.get("visible_si"), clave), "preguntas": filas})
    return {"secciones": salida}


# ── F1: validación completa (la que se exige para publicar) ──────────────────

def _problema(lista: list, codigo: str, nivel: str = "error", **donde) -> None:
    lista.append({"codigo": codigo, "nivel": nivel, **{k: v for k, v in donde.items() if v is not None}})


def _referencias_combinadas(cond: dict, c: str, prof: int, problemas: list, donde: dict) -> set:
    """Referencias de `{"all"|"any": [...]}` o `{"not": {...}}` (el combinador debe ir solo)."""
    if len(cond) != 1:
        _problema(problemas, "condicion_no_valida", **donde)
        return set()
    if c == "not":
        return _referencias(cond["not"], prof + 1, problemas, donde)
    if not isinstance(cond[c], list) or len(cond[c]) > LIMITES["reglas"]:
        _problema(problemas, "condicion_no_valida", **donde)
        return set()
    refs: set = set()
    for sub in cond[c]:
        refs |= _referencias(sub, prof + 1, problemas, donde)
    return refs


def _valor_de_regla_valido(op: str, x: Any) -> bool:
    """El valor de la regla tiene la forma que pide su operador."""
    if op in ("in", "not_in"):
        return isinstance(x, list)
    if op in ("gt", "gte", "lt", "lte"):
        return es_numero(x)
    if op == "answered":
        return isinstance(x, bool)
    return True


def _referencias_de_regla(cond: dict, problemas: list, donde: dict) -> set:
    """`{"field": clave, operador: valor}` con un único operador: apunta a `clave`."""
    ops = [o for o in OPERADORES if o in cond]
    campo = cond.get("field")
    if not isinstance(campo, str) or len(ops) != 1 or set(cond) != {"field", ops[0]}:
        _problema(problemas, "condicion_no_valida", **donde)
        return set()
    if not _valor_de_regla_valido(ops[0], cond[ops[0]]):
        _problema(problemas, "condicion_no_valida", **donde)
    return {campo}


def _referencias(cond: Any, prof: int, problemas: list, donde: dict) -> set:
    """Claves a las que apunta una condición; apunta los problemas de forma."""
    if cond is None:
        return set()
    if prof > LIMITES["profundidad"] or not isinstance(cond, dict):
        _problema(problemas, "condicion_no_valida", **donde)
        return set()
    if not cond:
        return set()
    combinadores = [c for c in COMBINADORES if c in cond]
    if combinadores:
        return _referencias_combinadas(cond, combinadores[0], prof, problemas, donde)
    return _referencias_de_regla(cond, problemas, donde)


def _textos_completos(textos: Any, idiomas: list, problemas: list, campo: str, **donde) -> None:
    textos = textos if isinstance(textos, dict) else {}
    for idioma in idiomas:
        if not (isinstance(textos.get(idioma), str) and textos[idioma].strip()):
            _problema(problemas, "texto_falta", campo=campo, idioma=idioma, **donde)


def _peso_no_valido(peso: Any) -> bool:
    return peso is not None and (not es_numero(peso) or peso < 0 or peso > LIMITES["peso"])


def _indice_de_preguntas(secciones: list) -> tuple[dict, dict]:
    """(tipo de cada pregunta, sección de cada pregunta), por clave."""
    tipo_de: dict = {}
    seccion_de: dict = {}
    for s in secciones:
        for p in s.get("preguntas") or []:
            tipo_de[p.get("clave")] = p.get("tipo")
            seccion_de[p.get("clave")] = s.get("clave")
    return tipo_de, seccion_de


def _validar_opciones(p: dict, idiomas: list, problemas: list, donde: dict) -> None:
    opciones = p.get("opciones") or []
    if len(opciones) < 2:
        _problema(problemas, "opciones_insuficientes", **donde)
    vistas: set = set()
    for o in opciones:
        if o.get("clave") in vistas:
            _problema(problemas, "opcion_repetida", opcion=o.get("clave"), **donde)
        vistas.add(o.get("clave"))
        _textos_completos(o.get("textos"), idiomas, problemas, "opcion", opcion=o.get("clave"), **donde)
        if o.get("puntos") is not None and not es_numero(o.get("puntos")):
            _problema(problemas, "puntos_no_validos", opcion=o.get("clave"), **donde)


def _escala_valida(p: dict) -> bool:
    e = p.get("escala") or {}
    mn, mx, paso = e.get("min", 1), e.get("max", 5), e.get("paso", 1)
    return es_numero(mn) and es_numero(mx) and mn < mx and es_numero(paso) and paso > 0


def _validar_tolerancias(p: dict, tipo: Any, problemas: list, donde: dict) -> None:
    tmin, tmax = p.get("tolerancia_min"), p.get("tolerancia_max")
    if tmin is None and tmax is None:
        return
    if tipo not in ("numero", "escala"):
        _problema(problemas, "tolerancias_sin_numero", "aviso", **donde)
    if es_numero(tmin) and es_numero(tmax) and tmin > tmax:
        _problema(problemas, "tolerancias_no_validas", **donde)


def _validar_puntuacion(p: dict, tipo: Any, idiomas: list, problemas: list, donde: dict) -> None:
    """Peso, puntos, opciones, escala y tolerancias de una pregunta."""
    if _peso_no_valido(p.get("peso")):
        _problema(problemas, "peso_no_valido", **donde)
    pm = p.get("puntos_max")
    if pm is not None and (not es_numero(pm) or pm < 0):
        _problema(problemas, "puntos_no_validos", **donde)
    if tipo in ("opcion_unica", "opcion_multiple"):
        _validar_opciones(p, idiomas, problemas, donde)
    if tipo == "escala" and not _escala_valida(p):
        _problema(problemas, "escala_no_valida", **donde)
    _validar_tolerancias(p, tipo, problemas, donde)


def _entero_positivo(n: Any) -> bool:
    return isinstance(n, int) and not isinstance(n, bool) and n >= 1


def _validar_muestreo_y_hallazgo(p: dict, tipo: Any, problemas: list, donde: dict, clasificaciones) -> None:
    """Muestras, niveles LPA, clasificación del hallazgo y criticidad de una pregunta."""
    if tipo == "muestreo":
        n = p.get("muestras")
        if not (_entero_positivo(n) and n <= LIMITES["muestras"]):
            _problema(problemas, "muestras_no_validas", **donde)
    niveles = p.get("niveles_lpa")
    if niveles is not None and not all(_entero_positivo(n) for n in niveles):
        _problema(problemas, "niveles_lpa_no_validos", **donde)
    clasif = p.get("clasificacion_hallazgo")
    if clasif is not None and clasif not in clasificaciones:
        _problema(problemas, "clasificacion_no_valida", **donde)
    if p.get("critica") and tipo not in PUNTUABLES:
        _problema(problemas, "critica_sin_puntuacion", "aviso", **donde)


def _puntuable(p: dict, tipo: Any) -> bool:
    """Puntúa (un `numero` solo si tiene tolerancias)."""
    sin_tolerancias = p.get("tolerancia_min") is None and p.get("tolerancia_max") is None
    return tipo in PUNTUABLES and not (tipo == "numero" and sin_tolerancias)


def _validar_condiciones_de_pregunta(p: dict, refs_seccion: set, tipo_de: dict, problemas: list,
                                     donde: dict) -> set:
    """Referencias de `visible_si` y `obligatoria_si`; devuelve de qué preguntas depende su visibilidad."""
    pc = donde["pregunta"]
    depende: set = set()
    for campo in ("visible_si", "obligatoria_si"):
        refs = _referencias(p.get(campo), 0, problemas, {**donde, "campo": campo})
        for r in refs:
            if r == pc:
                _problema(problemas, "condicion_a_si_misma", campo=campo, **donde)
            elif r not in tipo_de:
                _problema(problemas, "condicion_referencia_desconocida", campo=campo, referencia=r, **donde)
            elif tipo_de[r] == "instruccion":
                _problema(problemas, "condicion_a_instruccion", campo=campo, referencia=r, **donde)
        if campo == "visible_si":
            depende = {r for r in refs if r in tipo_de} | {r for r in refs_seccion if r in tipo_de}
    return depende


def _validar_seccion(s: dict, idiomas: list, tipo_de: dict, depende: dict, problemas: list,
                     clasificaciones) -> int:
    """Valida una sección y sus preguntas (anota en `depende`); devuelve cuántas preguntas puntúan."""
    sc = s.get("clave")
    _textos_completos(s.get("titulos"), idiomas, problemas, "titulos", seccion=sc)
    if _peso_no_valido(s.get("peso")):
        _problema(problemas, "peso_no_valido", seccion=sc)
    refs_seccion = _referencias(s.get("visible_si"), 0, problemas, {"seccion": sc, "campo": "visible_si"})
    for r in refs_seccion:
        if r not in tipo_de:
            _problema(problemas, "condicion_referencia_desconocida", seccion=sc, campo="visible_si", referencia=r)
        elif tipo_de[r] == "instruccion":
            _problema(problemas, "condicion_a_instruccion", seccion=sc, campo="visible_si", referencia=r)
    if not s.get("preguntas"):
        _problema(problemas, "seccion_sin_preguntas", "aviso", seccion=sc)
    puntuables = 0
    for p in s.get("preguntas") or []:
        pc, tipo = p.get("clave"), p.get("tipo")
        donde = {"seccion": sc, "pregunta": pc}
        _textos_completos(p.get("textos"), idiomas, problemas, "textos", **donde)
        _validar_puntuacion(p, tipo, idiomas, problemas, donde)
        _validar_muestreo_y_hallazgo(p, tipo, problemas, donde, clasificaciones)
        if _puntuable(p, tipo):
            puntuables += 1
        depende[pc] = _validar_condiciones_de_pregunta(p, refs_seccion, tipo_de, problemas, donde)
    return puntuables


def validar(definicion: dict, idiomas: Optional[list] = None, nombres: Optional[dict] = None) -> list[dict]:
    """Problemas de la versión (`nivel` `error` impide publicar; `aviso` no). No lanza."""
    from app.models.auditorias import CLASIFICACIONES
    idiomas = list(idiomas or IDIOMAS)
    if "es" not in idiomas:
        idiomas.insert(0, "es")
    problemas: list[dict] = []
    if nombres is not None:
        _textos_completos(nombres, idiomas, problemas, "nombres")
    secciones = (definicion or {}).get("secciones") or []
    if not secciones:
        _problema(problemas, "sin_secciones")
        return problemas
    tipo_de, seccion_de = _indice_de_preguntas(secciones)
    if not tipo_de:
        _problema(problemas, "sin_preguntas")
    puntuables = 0
    depende: dict = {}            # pregunta -> claves de las que depende su visibilidad
    for s in secciones:
        puntuables += _validar_seccion(s, idiomas, tipo_de, depende, problemas, CLASIFICACIONES)
    if tipo_de and puntuables == 0:
        _problema(problemas, "sin_puntuables", "aviso")
    for pc in _en_ciclo(depende):
        _problema(problemas, "ciclo", pregunta=pc, seccion=seccion_de.get(pc))
    return problemas


def _en_ciclo(depende: dict) -> list:
    """Preguntas cuya visibilidad depende, directa o indirectamente, de sí mismas."""
    salida = []
    for inicio in sorted(depende):
        pila, vistos = list(depende.get(inicio, ())), set()
        while pila:
            n = pila.pop()
            if n == inicio:
                salida.append(inicio)
                break
            if n in vistos:
                continue
            vistos.add(n)
            pila.extend(depende.get(n, ()))
    return salida


def errores(problemas: list[dict]) -> list[dict]:
    return [p for p in problemas if p.get("nivel") == "error"]


# ── F1: guardar, copiar y comparar ───────────────────────────────────────────

#: Valor que se guarda cuando el contenido no trae el campo (los demás campos quedan en None).
_POR_DEFECTO_PREGUNTA = {"peso": 1.0, "obligatoria": True, "permite_na": True, "evidencia_solo_si_falla": True,
                         "critica": False, "evidencia": "ninguna"}


def _poner_seccion(db: Session, version: FrmVersion, secs: dict, orden: int, s: dict) -> FrmSeccion:
    """Crea o pone al día la fila de la sección `s` (por clave) y la devuelve con su id."""
    sec = secs.get(s["clave"])
    if sec is None:
        sec = FrmSeccion(organization_id=version.organization_id, version_id=version.id, clave=s["clave"])
        db.add(sec)
    sec.orden = orden
    for k in ("titulos", "descripciones", "peso", "visible_si"):
        setattr(sec, k, s.get(k) if k != "peso" else (s.get("peso") if s.get("peso") is not None else 1.0))
    db.flush()
    return sec


def _poner_pregunta(db: Session, version: FrmVersion, pregs: dict, sec: FrmSeccion, orden: int, p: dict) -> None:
    """Crea o pone al día la fila de la pregunta `p` (por clave) dentro de la sección `sec`."""
    fila = pregs.get(p["clave"])
    if fila is None:
        fila = FrmPregunta(organization_id=version.organization_id, version_id=version.id, clave=p["clave"])
        db.add(fila)
    fila.seccion_id = sec.id
    fila.orden = orden
    for k in CAMPOS_PREGUNTA:
        if k in ("clave", "orden"):
            continue
        valor = p.get(k)
        if valor is None:
            valor = _POR_DEFECTO_PREGUNTA.get(k)
        setattr(fila, k, valor)


def _borrar_sobrantes(db: Session, filas: dict, nuevas: set) -> None:
    for clave, fila in filas.items():
        if clave not in nuevas:
            db.delete(fila)
    db.flush()


def guardar(db: Session, version: FrmVersion, datos: dict) -> None:
    """Escribe el contenido normalizado en el BORRADOR `version`, conservando las filas por clave."""
    exigir_editable(version)
    org = version.organization_id
    secs = {s.clave: s for s in db.query(FrmSeccion).filter(FrmSeccion.organization_id == org,
                                                           FrmSeccion.version_id == version.id)}
    pregs = {p.clave: p for p in db.query(FrmPregunta).filter(FrmPregunta.organization_id == org,
                                                             FrmPregunta.version_id == version.id)}
    nuevas_s, nuevas_p = set(), set()
    # Primero se crea y se pone al día (una pregunta puede cambiar de sección) y después se borra lo
    # que ya no está: así el borrado en cascada de una sección no se lleva una pregunta movida.
    for i, s in enumerate(datos.get("secciones") or []):
        sec = _poner_seccion(db, version, secs, i, s)
        nuevas_s.add(s["clave"])
        for j, p in enumerate(s.get("preguntas") or []):
            _poner_pregunta(db, version, pregs, sec, j, p)
            nuevas_p.add(p["clave"])
    db.flush()
    _borrar_sobrantes(db, pregs, nuevas_p)
    _borrar_sobrantes(db, secs, nuevas_s)


def copiar(db: Session, origen: FrmVersion, destino: FrmVersion) -> None:
    """Copia el contenido de `origen` (cualquier estado) en el borrador `destino`."""
    datos = contenido(db, origen)
    guardar(db, destino, {"secciones": datos["secciones"]})


def _pregunta_plana(p: dict) -> dict:
    return {k: p.get(k) for k in CAMPOS_PREGUNTA if k != "orden"}


def diferencias(a: dict, b: dict) -> dict:
    """Qué cambia de `a` (antes) a `b` (después): secciones y preguntas por clave, con sus campos."""
    sa = {s["clave"]: s for s in a.get("secciones") or []}
    sb = {s["clave"]: s for s in b.get("secciones") or []}
    pa = {p["clave"]: (s["clave"], i, p) for s in a.get("secciones") or [] for i, p in enumerate(s.get("preguntas") or [])}
    pb = {p["clave"]: (s["clave"], i, p) for s in b.get("secciones") or [] for i, p in enumerate(s.get("preguntas") or [])}
    cambiadas_s = []
    for clave in sb:
        if clave in sa:
            campos = [k for k in CAMPOS_SECCION if k not in ("clave", "orden") and sa[clave].get(k) != sb[clave].get(k)]
            if list(sa).index(clave) != list(sb).index(clave):
                campos.append("orden")
            if campos:
                cambiadas_s.append({"clave": clave, "campos": campos})
    cambiadas_p = []
    for clave, (sec_b, orden_b, p) in pb.items():
        if clave not in pa:
            continue
        sec_a, orden_a, q = pa[clave]
        plana_a, plana_b = _pregunta_plana(q), _pregunta_plana(p)
        campos = [k for k in plana_b if plana_a.get(k) != plana_b.get(k)]
        if sec_a != sec_b:
            campos.append("seccion")
        elif orden_a != orden_b:
            campos.append("orden")
        if campos:
            cambiadas_p.append({"clave": clave, "seccion": sec_b, "campos": campos,
                                "antes": {k: plana_a.get(k) for k in campos if k in plana_a},
                                "despues": {k: plana_b.get(k) for k in campos if k in plana_b}})
    return {
        "secciones": {"anadidas": [k for k in sb if k not in sa], "quitadas": [k for k in sa if k not in sb],
                      "cambiadas": cambiadas_s},
        "preguntas": {"anadidas": [{"clave": k, "seccion": v[0]} for k, v in pb.items() if k not in pa],
                      "quitadas": [{"clave": k, "seccion": v[0]} for k, v in pa.items() if k not in pb],
                      "cambiadas": cambiadas_p},
        "iguales": huella({"s": a.get("secciones")}) == huella({"s": b.get("secciones")}),
    }


def exportable(datos: dict) -> list:
    """Secciones en el formato de las semillas (alias, sin vacíos, sin ids ni el documento de la imagen)."""
    inverso = {v: k for k, v in ALIAS.items()}
    salida = []
    for s in datos.get("secciones") or []:
        sec = {k: s.get(k) for k in ("clave", "titulos", "descripciones", "peso", "visible_si") if s.get(k) is not None}
        sec["preguntas"] = []
        for p in s.get("preguntas") or []:
            fila = {}
            for k in CAMPOS_PREGUNTA:
                if k in ("orden", "imagen_document_id") or p.get(k) is None:
                    continue
                fila[inverso.get(k, k)] = p[k]
            sec["preguntas"].append(fila)
        salida.append(sec)
    return salida
