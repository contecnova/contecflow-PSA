"""Adaptadores de los cinco formularios de otros módulos al motor común (Auditorías F7, 30-11-2026).

Docs: docs/AUDITORIAS.md §16. Funciones PURAS (sin base de datos): pasan la forma guardada de
cada módulo a la del motor (`definicion` como la da `esquema.contenido`, `respuestas` como las
recibe `evaluar`) y de vuelta, sin perder nada. Las usan los servicios de cada módulo (para
seguir respondiendo con la misma forma por sus rutas) y, CONGELADAS en su propio fichero, la
migración `241_formularios_comunes` (que nunca importa `app.services`); `tests/test_formularios_f7.py`
comprueba que las dos copias dan lo mismo.

Reglas comunes:

- La clave del motor ha de cumplir `^[a-z][a-z0-9_]{0,79}$` y ser única en la versión. Si la del
  módulo no vale (o se repite), se deriva una (`clave_segura`) y la original se guarda en
  `extra.clave`; de vuelta se usa siempre `extra.clave` si está.
- Los textos de los módulos son de un solo idioma (los escribió la empresa en el suyo): van en
  `textos` con la clave del idioma en que se escribieron (`idioma`; la migración usa `es`, el
  texto de partida, porque no sabe en cuál se escribió). De vuelta se toma ese texto
  (`texto_unico`). El traductor del motor puede completar los demás idiomas.
- Lo que el motor no interpreta pero el módulo necesita (la clase exacta de una pregunta de
  desempeño, la fuente de un campo de contexto del Service Desk, el elemento de un acta) va en
  `extra`, que el motor guarda y no toca.
- Un valor que el motor representa distinto (un «sí» de desempeño es `yes` en el módulo y `si`
  en el motor; el «ok» de un acta es un booleano) se convierte; si la conversión no es exacta,
  el valor original va en `respuesta.origen` y de vuelta se usa ese.
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Optional
from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma_en_curso

CLAVE = re.compile(r"^[a-z][a-z0-9_]{0,79}$")

#: Textos de las opciones fijas de cada módulo (los valores que guarda el módulo no cambian).
OPCIONES_PIR = (
    {"clave": "si", "textos": {"es": "Sí", "en": "Yes", "zh": "是"}, "puntos": 1},
    {"clave": "parcial", "textos": {"es": "Parcial", "en": "Partly", "zh": "部分"}, "puntos": 0.5},
    {"clave": "no", "textos": {"es": "No", "en": "No", "zh": "否"}, "puntos": 0, "falla": True},
)
SECCIONES = {
    "pir_criterios": {"es": "Criterios", "en": "Criteria", "zh": "标准"},
    "pir_preguntas": {"es": "Preguntas", "en": "Questions", "zh": "问题"},
    "desempeno": {"es": "Cuestionario", "en": "Questionnaire", "zh": "问卷"},
    "acta": {"es": "Comprobaciones", "en": "Checks", "zh": "检查项"},
    "publico": {"es": "Campos adicionales", "en": "Additional fields", "zh": "附加字段"},
    "service_desk": {"es": "Campos dinámicos", "en": "Dynamic fields", "zh": "动态字段"},
}
NOMBRES = {
    "acta": {"es": "Comprobaciones del acta de ALM", "en": "ALM handover checks", "zh": "资产交接检查项"},
    "service_desk": {"es": "Campos dinámicos del ticket", "en": "Ticket dynamic fields", "zh": "工单动态字段"},
    "pir_change": {"es": "PIR de cambios (de fábrica)", "en": "Change PIR (default)", "zh": "变更 PIR（默认）"},
    "pir_project": {"es": "PIR de proyectos (de fábrica)", "en": "Project PIR (default)", "zh": "项目 PIR（默认）"},
}

#: Desempeño: clase del módulo → (tipo del motor, escala por defecto).
CLASES_DESEMPENO = {
    "rating_5": ("escala", 1, 5),
    "rating_10": ("escala", 1, 10),
    "scale_likert": ("escala", 1, 5),
    "yes_no": ("si_no_na", None, None),
    "text_short": ("texto_corto", None, None),
    "text_long": ("texto_largo", None, None),
}
#: Service Desk: tipo del campo → tipo del motor (lo demás, `texto_corto` con su tipo en `extra`).
TIPOS_SD = {"select": "opcion_unica", "textarea": "texto_largo", "date": "fecha", "text": "texto_corto"}
#: Formularios públicos: tipo del campo → tipo del motor (mismo criterio que el Service Desk).
TIPOS_PUBLICOS = {"select": "opcion_unica", "textarea": "texto_largo", "date": "fecha", "text": "texto_corto",
                  "number": "numero", "checkbox": "si_no_na", "email": "texto_corto"}


# ── Comunes ──────────────────────────────────────────────────────────────────

def clave_segura(original: Any, usadas: set, prefijo: str = "") -> str:
    """Una clave válida del motor, única en `usadas` (que se actualiza)."""
    base = f"{prefijo}{original if original is not None else ''}".strip().lower()
    base = re.sub(r"[^a-z0-9_]+", "_", base).strip("_")
    if not base or not base[0].isalpha():
        base = f"k_{base}" if base else "k"
    base = base[:72]
    clave, n = base, 2
    while clave in usadas:
        clave = f"{base}_{n}"
        n += 1
    usadas.add(clave)
    return clave


def texto_unico(textos: Any, idioma: Optional[str] = None) -> str:
    """El texto del módulo: el del idioma pedido, el único que haya, el castellano o el primero."""
    if isinstance(textos, str):
        return textos
    if not isinstance(textos, dict) or not textos:
        return ""
    if idioma and textos.get(idioma):
        return textos[idioma]
    if len(textos) == 1:
        return next(iter(textos.values())) or ""
    return textos.get("es") or next((v for v in textos.values() if v), "")


def _textos(texto: Any, idioma: str) -> dict:
    t = "" if texto is None else str(texto)
    return {idioma or IDIOMA_DE_RESPALDO: t} if t else {}


def preguntas_de(definicion: dict) -> list:
    """Todas las preguntas de una definición, en orden."""
    salida = []
    for s in (definicion or {}).get("secciones") or []:
        salida.extend(s.get("preguntas") or [])
    return salida


def clave_de_origen(p: dict) -> str:
    extra = p.get("extra") if isinstance(p.get("extra"), dict) else {}
    return extra.get("clave") if extra.get("clave") is not None else p.get("clave")


def mapa_de_claves(definicion: dict) -> dict:
    """{clave del módulo: clave del motor}."""
    return {clave_de_origen(p): p.get("clave") for p in preguntas_de(definicion)}


def _r(valor: Any, original: Any = None, *, convertido: bool = False, **resto) -> dict:
    r = {"valor": valor}
    if convertido:
        r["origen"] = original
    r.update({k: v for k, v in resto.items() if v is not None})
    return r


def _valor(r: Any) -> Any:
    return r.get("valor") if isinstance(r, dict) else r


def resumen(evaluacion: dict) -> dict:
    """Lo que se guarda de `evaluar` con el envío (y lo que devuelven las rutas de los módulos)."""
    faltan = [k for k, e in (evaluacion.get("preguntas") or {}).items() if "falta" in (e.get("errores") or [])]
    errores = {k: e.get("errores") for k, e in (evaluacion.get("preguntas") or {}).items() if e.get("errores")}
    return {"nota": evaluacion.get("nota"), "semaforo": evaluacion.get("semaforo"),
            "completa": bool(evaluacion.get("completa")), "errores": evaluacion.get("errores", 0),
            "critica_fallada": bool(evaluacion.get("critica_fallada")),
            "progreso": evaluacion.get("progreso"), "faltan": faltan, "errores_por_pregunta": errores,
            "visibles": [k for k, e in (evaluacion.get("preguntas") or {}).items() if e.get("visible")]}


# ── PIR: criterios {clave, texto[, resultado, comentario]} y preguntas {clave, texto[, respuesta]} ──

def pir_definicion(criterios: Iterable, preguntas: Iterable, idioma: str = "es") -> dict:
    usadas: set = set()
    crit, preg = [], []
    for i, c in enumerate(criterios or []):
        if not isinstance(c, dict):
            continue
        clave = clave_segura(c.get("clave"), usadas, "c_")
        crit.append({"clave": clave, "orden": i, "tipo": "opcion_unica", "textos": _textos(c.get("texto"), idioma),
                     "opciones": [dict(o) for o in OPCIONES_PIR], "obligatoria": True, "permite_na": False,
                     "extra": {"modulo": "pir", "parte": "criterio", "clave": c.get("clave")}})
    for i, p in enumerate(preguntas or []):
        if not isinstance(p, dict):
            continue
        clave = clave_segura(p.get("clave"), usadas, "p_")
        preg.append({"clave": clave, "orden": i, "tipo": "texto_largo", "textos": _textos(p.get("texto"), idioma),
                     "obligatoria": False, "extra": {"modulo": "pir", "parte": "pregunta", "clave": p.get("clave")}})
    return {"secciones": [
        {"clave": "criterios", "orden": 0, "titulos": dict(SECCIONES["pir_criterios"]), "preguntas": crit},
        {"clave": "preguntas", "orden": 1, "titulos": dict(SECCIONES["pir_preguntas"]), "preguntas": preg}]}


def pir_respuestas(definicion: dict, criterios: Iterable, preguntas: Iterable) -> dict:
    mapa = {}
    for p in preguntas_de(definicion):
        extra = p.get("extra") or {}
        mapa[(extra.get("parte"), clave_de_origen(p))] = p["clave"]
    salida = {}
    for c in criterios or []:
        if isinstance(c, dict) and ("criterio", c.get("clave")) in mapa:
            salida[mapa[("criterio", c.get("clave"))]] = _r(c.get("resultado") or None,
                                                            comentario=c.get("comentario") or "")
    for p in preguntas or []:
        if isinstance(p, dict) and ("pregunta", p.get("clave")) in mapa:
            salida[mapa[("pregunta", p.get("clave"))]] = _r(p.get("respuesta") or "")
    return salida


def pir_desde_motor(definicion: dict, respuestas: Optional[dict] = None, idioma: Optional[str] = None,
                    *, con_respuestas: bool = True) -> tuple[list, list]:
    """(criterios, preguntas) en la forma del módulo. Sin respuestas: la de la plantilla ({clave, texto})."""
    respuestas = respuestas or {}
    criterios, preguntas = [], []
    for p in preguntas_de(definicion):
        extra = p.get("extra") or {}
        base = {"clave": clave_de_origen(p), "texto": texto_unico(p.get("textos"), idioma)}
        r = respuestas.get(p["clave"]) if isinstance(respuestas.get(p["clave"]), dict) else {}
        if extra.get("parte") == "pregunta" or (not extra and p.get("tipo") != "opcion_unica"):
            if con_respuestas:
                base["respuesta"] = r.get("valor") or ""
            preguntas.append(base)
        else:
            if con_respuestas:
                base["resultado"] = r.get("valor") or None
                base["comentario"] = r.get("comentario") or ""
            criterios.append(base)
    return criterios, preguntas


# ── Desempeño: preguntas del ciclo (review_questions) y answers_json ─────────

def desempeno_pregunta(q: dict, usadas: set, idioma: str = "es") -> dict:
    """Una pregunta del ciclo `{id, key, label, hint, kind, order, required, scale_min, scale_max}`."""
    kind = q.get("kind") or "rating_5"
    tipo, mn, mx = CLASES_DESEMPENO.get(kind, ("texto_corto", None, None))
    clave = q.get("key") if isinstance(q.get("key"), str) and CLAVE.match(q.get("key")) \
        and q.get("key") not in usadas else None
    if clave:
        usadas.add(clave)
    else:
        clave = clave_segura(q.get("key"), usadas)
    p = {"clave": clave, "orden": q.get("order") or 0, "tipo": tipo, "textos": _textos(q.get("label"), idioma),
         "ayudas": _textos(q.get("hint"), idioma) or None, "obligatoria": bool(q.get("required")),
         "permite_na": False,
         "extra": {"modulo": "desempeno", "kind": kind, "clave": q.get("key"),
                   "scale_min": q.get("scale_min"), "scale_max": q.get("scale_max")}}
    if q.get("id"):
        p["id"] = q["id"]
    if tipo == "escala":
        p["escala"] = {"min": q.get("scale_min") if q.get("scale_min") is not None else mn,
                       "max": q.get("scale_max") if q.get("scale_max") is not None else mx, "paso": 1}
    return p


def desempeno_definicion(preguntas: Iterable, idioma: str = "es") -> dict:
    usadas: set = set()
    filas = sorted([q for q in preguntas or [] if isinstance(q, dict)],
                   key=lambda q: (q.get("order") or 0, q.get("label") or ""))
    return {"secciones": [{"clave": "cuestionario", "orden": 0, "titulos": dict(SECCIONES["desempeno"]),
                           "preguntas": [desempeno_pregunta(q, usadas, idioma) for q in filas]}]}


def desempeno_desde_pregunta(p: dict, idioma: Optional[str] = None) -> dict:
    """La pregunta del motor en la forma del módulo (`serialize_question` sin `cycle_id`)."""
    extra = p.get("extra") or {}
    kind = extra.get("kind")
    if kind is None:
        kind = {"escala": "rating_5", "si_no_na": "yes_no", "texto_largo": "text_long"}.get(p.get("tipo"),
                                                                                          "text_short")
    escala = p.get("escala") or {}
    return {"id": p.get("id"), "key": clave_de_origen(p), "label": texto_unico(p.get("textos"), idioma),
            "hint": texto_unico(p.get("ayudas"), idioma) or None, "kind": kind, "order": p.get("orden") or 0,
            "required": bool(p.get("obligatoria")),
            "scale_min": extra["scale_min"] if "scale_min" in extra else escala.get("min"),
            "scale_max": extra["scale_max"] if "scale_max" in extra else escala.get("max")}


def _numero_o_none(v: Any) -> Any:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        try:
            f = float(v.strip().replace(",", "."))
            return int(f) if f.is_integer() else f
        except ValueError:
            return None
    return None


def desempeno_respuestas(definicion: dict, answers: Optional[dict]) -> dict:
    """`answers_json` {key: valor} → respuestas del motor. Las claves sin pregunta se guardan tal cual."""
    por_clave = {clave_de_origen(p): p for p in preguntas_de(definicion)}
    salida = {}
    for k, v in (answers or {}).items():
        p = por_clave.get(k)
        if p is None:
            salida[str(k)] = {"valor": v, "fuera": True}
            continue
        tipo = p.get("tipo")
        if tipo == "si_no_na":
            m = {"yes": "si", "no": "no", True: "si", False: "no"}.get(v) if isinstance(v, (str, bool)) else None
            salida[p["clave"]] = _r(m, v, convertido=(m is None or v not in ("yes", "no")))
        elif tipo == "escala":
            n = _numero_o_none(v)
            salida[p["clave"]] = _r(n, v, convertido=(n is None and v is not None) or isinstance(v, str))
        else:
            salida[p["clave"]] = _r(v if isinstance(v, str) or v is None else str(v), v,
                                    convertido=not (isinstance(v, str) or v is None))
    return salida


def desempeno_desde_respuestas(definicion: dict, respuestas: Optional[dict]) -> dict:
    """Respuestas del motor → `answers` {key: valor} del módulo."""
    por_clave = {p.get("clave"): p for p in preguntas_de(definicion)}
    salida = {}
    for k, r in (respuestas or {}).items():
        if not isinstance(r, dict):
            r = {"valor": r}
        if r.get("fuera"):
            salida[k] = r.get("valor")
            continue
        p = por_clave.get(k)
        clave = clave_de_origen(p) if p else k
        if "origen" in r:
            salida[clave] = r["origen"]
        elif p is not None and p.get("tipo") == "si_no_na":
            salida[clave] = {"si": "yes", "no": "no"}.get(r.get("valor"), r.get("valor"))
        else:
            salida[clave] = r.get("valor")
    return salida


# ── Actas de ALM: checklist [{item, ok, note}] ───────────────────────────────

def acta_definicion(items: Iterable, idioma: str = "es") -> dict:
    """Las preguntas de un acta: un `ok_nok_na` (sin N/A) por elemento del checklist."""
    usadas: set = set()
    preguntas = []
    for i, it in enumerate(items or []):
        item = it.get("item") if isinstance(it, dict) else it
        if item is None:
            continue
        preguntas.append({"clave": clave_segura(item, usadas, "i_"), "orden": i, "tipo": "ok_nok_na",
                          "textos": _textos(item, idioma), "obligatoria": False, "permite_na": False,
                          "extra": {"modulo": "acta", "item": item}})
    return {"secciones": [{"clave": "comprobaciones", "orden": 0, "titulos": dict(SECCIONES["acta"]),
                           "preguntas": preguntas}]}


def acta_respuestas(definicion: dict, checklist: Iterable) -> dict:
    por_item = {(p.get("extra") or {}).get("item"): p["clave"] for p in preguntas_de(definicion)}
    salida = {}
    for fila in checklist or []:
        if not isinstance(fila, dict) or fila.get("item") not in por_item:
            continue
        ok = fila.get("ok")
        valor = "ok" if ok is True else "nok"
        salida[por_item[fila["item"]]] = _r(valor, ok, convertido=not isinstance(ok, bool),
                                            comentario=fila.get("note") if fila.get("note") is not None else "")
    return salida


def acta_desde_motor(definicion: dict, respuestas: Optional[dict]) -> list:
    respuestas = respuestas or {}
    salida = []
    for p in preguntas_de(definicion):
        r = respuestas.get(p["clave"])
        r = r if isinstance(r, dict) else {}
        ok = r["origen"] if "origen" in r else r.get("valor") == "ok"
        salida.append({"item": (p.get("extra") or {}).get("item", texto_unico(p.get("textos"))), "ok": ok,
                       "note": r.get("comentario") if r.get("comentario") is not None else ""})
    return salida


# ── Campos de definición libre (Service Desk y formularios públicos) ─────────

def _opciones_libres(opciones: Any, idioma: str) -> tuple[list, dict]:
    usadas: set = set()
    salida, mapa = [], {}
    for o in opciones or []:
        valor = o.get("value", o.get("clave")) if isinstance(o, dict) else o
        etiqueta = o.get("label", valor) if isinstance(o, dict) else o
        clave = valor if isinstance(valor, str) and CLAVE.match(valor) and valor not in usadas else None
        if clave:
            usadas.add(clave)
        else:
            clave = clave_segura(valor, usadas, "o_")
            mapa[clave] = valor
        salida.append({"clave": clave, "textos": _textos(etiqueta, idioma) or {idioma or IDIOMA_DE_RESPALDO: str(valor)}})
    return salida, mapa


def _remapear(cond: Any, ids: dict) -> Any:
    """Cambia en una condición las referencias a campos cuya clave del motor es otra."""
    if isinstance(cond, list):
        return [_remapear(c, ids) for c in cond]
    if not isinstance(cond, dict):
        return cond
    salida = {}
    for k, v in cond.items():
        if k == "field" and isinstance(v, str) and v in ids:
            salida[k] = ids[v]
        else:
            salida[k] = _remapear(v, ids) if isinstance(v, (dict, list)) else v
    return salida


def campos_definicion(campos: Iterable, modulo: str, idioma: str = "es") -> dict:
    """Campos `[{id, label, type, required, options, visible_when, ...}]` → una sección del motor."""
    tipos = TIPOS_SD if modulo == "service_desk" else TIPOS_PUBLICOS
    usadas: set = set()
    filas = [c for c in campos or [] if isinstance(c, dict)]
    ids = {}
    claves = []
    for c in filas:
        original = c.get("id", c.get("key", c.get("name")))
        if isinstance(original, str) and CLAVE.match(original) and original not in usadas:
            usadas.add(original)
            claves.append(original)
        else:
            k = clave_segura(original, usadas, "f_")
            claves.append(k)
            if isinstance(original, str):
                ids[original] = k
    preguntas = []
    for i, c in enumerate(filas):
        tipo_mod = c.get("type") or "text"
        tipo = tipos.get(tipo_mod, "texto_corto")
        extra = {"modulo": modulo, "id": c.get("id", c.get("key", c.get("name"))), "tipo": tipo_mod,
                 "resto": {k: v for k, v in c.items()
                           if k not in ("id", "label", "type", "required", "options", "visible_when")}}
        p = {"clave": claves[i], "orden": i, "tipo": tipo,
             "textos": _textos(c.get("label"), idioma) or _textos(extra["id"], idioma),
             "obligatoria": bool(c.get("required")), "permite_na": False,
             "visible_si": _remapear(c.get("visible_when"), ids) if c.get("visible_when") else None,
             "extra": extra}
        if "label" not in c:
            extra["sin_etiqueta"] = True
        if tipo == "opcion_unica":
            p["opciones"], mapa = _opciones_libres(c.get("options"), idioma)
            extra["opciones"] = c.get("options")
            if mapa:
                extra["valores"] = mapa
        elif c.get("options") is not None:
            extra["opciones"] = c.get("options")
        if ids:
            extra["ids"] = ids
        preguntas.append(p)
    return {"secciones": [{"clave": "campos", "orden": 0, "titulos": dict(SECCIONES[modulo]),
                           "preguntas": preguntas}]}


def campos_desde_motor(definicion: dict, idioma: Optional[str] = None) -> list:
    """La lista de campos del módulo (la que guardaba el Service Desk o el formulario público)."""
    salida = []
    for p in preguntas_de(definicion):
        extra = p.get("extra") or {}
        tipo = extra.get("tipo")
        if tipo is None:
            tipo = {v: k for k, v in TIPOS_SD.items()}.get(p.get("tipo"), "text")
        campo = {"id": extra.get("id", p.get("clave"))}
        if not extra.get("sin_etiqueta"):
            campo["label"] = texto_unico(p.get("textos"), idioma)
        campo["type"] = tipo
        campo["required"] = bool(p.get("obligatoria"))
        if "opciones" in extra:
            campo["options"] = extra["opciones"]
        elif p.get("tipo") == "opcion_unica":
            campo["options"] = [o.get("clave") for o in p.get("opciones") or []]
        if p.get("visible_si"):
            inverso = {v: k for k, v in (extra.get("ids") or {}).items()}
            campo["visible_when"] = _remapear(p["visible_si"], inverso) if inverso else p["visible_si"]
        campo.update(extra.get("resto") or {})
        salida.append(campo)
    return salida


def campos_respuestas(definicion: dict, valores: Optional[dict]) -> dict:
    """Valores {id del campo: valor} → respuestas del motor (lo que no es campo, tal cual y marcado)."""
    por_id = {}
    for p in preguntas_de(definicion):
        extra = p.get("extra") or {}
        por_id[extra.get("id", p.get("clave"))] = p
    salida = {}
    for k, v in (valores or {}).items():
        p = por_id.get(k)
        if p is None:
            salida[str(k)] = {"valor": v, "fuera": True}
            continue
        mapa = {orig: clave for clave, orig in ((p.get("extra") or {}).get("valores") or {}).items()}
        if p.get("tipo") == "opcion_unica" and v in mapa:
            salida[p["clave"]] = _r(mapa[v], v, convertido=True)
        elif p.get("tipo") == "si_no_na" and isinstance(v, bool):
            salida[p["clave"]] = _r("si" if v else "no", v, convertido=True)
        elif p.get("tipo") == "numero" and not (isinstance(v, (int, float)) and not isinstance(v, bool)):
            n = _numero_o_none(v)
            salida[p["clave"]] = _r(n, v, convertido=True)
        else:
            salida[p["clave"]] = _r(v)
    return salida


def campos_desde_respuestas(definicion: dict, respuestas: Optional[dict]) -> dict:
    por_clave = {p.get("clave"): p for p in preguntas_de(definicion)}
    salida = {}
    for k, r in (respuestas or {}).items():
        if not isinstance(r, dict):
            r = {"valor": r}
        if r.get("fuera"):
            salida[k] = r.get("valor")
            continue
        p = por_clave.get(k)
        clave = (p.get("extra") or {}).get("id", k) if p else k
        if "origen" in r:
            salida[clave] = r["origen"]
        else:
            v = r.get("valor")
            valores = ((p or {}).get("extra") or {}).get("valores") or {}
            salida[clave] = valores.get(v, v) if isinstance(v, str) else v
    return salida


def pir_desde_editor(definicion: dict) -> dict:
    """Cierre de F7 (01-12-2026, docs/AUDITORIAS.md §16.8): la definición que manda el constructor común para
    una plantilla de PIR, con las reglas del módulo. Sección `criterios`: resultado sí / parcial / no (las
    opciones y los puntos de siempre, `OPCIONES_PIR`), obligatorio salvo que se marque lo contrario, sin N/A.
    Sección `preguntas`: respuesta libre (`texto_largo`), opcional salvo que se marque. Se conservan los textos
    y las ayudas en cada idioma y la clave del módulo (`extra.clave`, la de las respuestas de siempre); lo
    demás que llegue (tipo, opciones, condiciones) no se acepta porque el módulo no lo interpreta.
    No está en la copia congelada de la migración 242 (es posterior).
    """
    secciones = {s.get("clave"): s for s in (definicion or {}).get("secciones") or [] if isinstance(s, dict)}
    usadas: set = set()
    partes = {"criterio": [], "pregunta": []}
    for parte, seccion, prefijo in (("criterio", "criterios", "c_"), ("pregunta", "preguntas", "p_")):
        for i, p in enumerate((secciones.get(seccion) or {}).get("preguntas") or []):
            if not isinstance(p, dict):
                continue
            extra = p.get("extra") if isinstance(p.get("extra"), dict) else {}
            clave = p.get("clave") if isinstance(p.get("clave"), str) and CLAVE.match(p["clave"]) \
                and p["clave"] not in usadas else None
            if clave:
                usadas.add(clave)
            else:
                clave = clave_segura(p.get("clave"), usadas, prefijo)
            origen = extra.get("clave") if extra.get("parte") == parte and extra.get("clave") else clave
            textos = {k: v for k, v in (p.get("textos") or {}).items() if isinstance(v, str) and v.strip()} \
                if isinstance(p.get("textos"), dict) else {}
            ayudas = {k: v for k, v in (p.get("ayudas") or {}).items() if isinstance(v, str) and v.strip()} \
                if isinstance(p.get("ayudas"), dict) else {}
            fila = {"clave": clave, "orden": i, "textos": textos, "ayudas": ayudas or None,
                    "extra": {"modulo": "pir", "parte": parte, "clave": origen}}
            if parte == "criterio":
                fila.update({"tipo": "opcion_unica", "opciones": [dict(o) for o in OPCIONES_PIR],
                             "obligatoria": p.get("obligatoria") is not False, "permite_na": False})
            else:
                fila.update({"tipo": "texto_largo", "obligatoria": p.get("obligatoria") is True})
            partes[parte].append(fila)
    return {"secciones": [
        {"clave": "criterios", "orden": 0, "titulos": dict(SECCIONES["pir_criterios"]), "preguntas": partes["criterio"]},
        {"clave": "preguntas", "orden": 1, "titulos": dict(SECCIONES["pir_preguntas"]), "preguntas": partes["pregunta"]}]}


def pir_combinada(actual: Optional[dict], criterios: Iterable, preguntas: Iterable, idioma: Optional[str] = None) -> dict:
    """Cierre de F7: el cuestionario propio de una PIR cuando se le añaden o quitan criterios o preguntas
    (`PATCH /pir/{id}` con `criterios`/`preguntas`, forma `{clave, texto}`). Lo que ya estaba y no cambió de
    texto se conserva TAL CUAL (traducciones, ayudas, obligatoriedad); lo nuevo se escribe en `idioma`.
    Sin definición actual es `pir_definicion`. No está en la copia congelada de la migración 242.
    """
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    nueva = pir_definicion(criterios, preguntas, idioma)
    if not actual:
        return nueva
    previas = {}
    for p in preguntas_de(actual):
        extra = p.get("extra") or {}
        previas[(extra.get("parte"), clave_de_origen(p))] = p
    reservadas = set()
    filas_por_seccion = []
    for s in nueva["secciones"]:
        filas = []
        for p in s["preguntas"]:
            extra = p.get("extra") or {}
            previa = previas.get((extra.get("parte"), extra.get("clave")))
            if previa is not None and texto_unico(previa.get("textos"), idioma) == texto_unico(p.get("textos"), idioma):
                fila = {k: v for k, v in previa.items() if k != "id"}
                fila["orden"] = p["orden"]
                reservadas.add(fila["clave"])
                filas.append((fila, True))
            else:
                filas.append((dict(p), False))
        filas_por_seccion.append(filas)
    usadas = set(reservadas)
    for s, filas in zip(nueva["secciones"], filas_por_seccion, strict=False):
        salida = []
        for fila, conservada in filas:
            if not conservada:
                if fila["clave"] in usadas:
                    prefijo = "c_" if (fila.get("extra") or {}).get("parte") == "criterio" else "p_"
                    fila["clave"] = clave_segura((fila.get("extra") or {}).get("clave"), usadas, prefijo)
                else:
                    usadas.add(fila["clave"])
            salida.append(fila)
        s["preguntas"] = salida
    return nueva
